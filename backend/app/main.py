import hashlib, hmac, json, secrets, time, base64, struct, re
from urllib.parse import parse_qsl
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.responses import JSONResponse
try:
    from redis import Redis
except ImportError:
    Redis = None
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, inspect, text
from .db import Base, engine, get_db
from .config import settings
from .models import *
from .seed import seed

if not settings.database_url.startswith('sqlite'):
    if len(settings.admin_api_key) < 32 or settings.admin_api_key == 'change-me':
        raise RuntimeError('Production startup blocked: set a unique ADMIN_API_KEY of at least 32 characters')
    if len(settings.admin_totp_secret) < 16:
        raise RuntimeError('Production startup blocked: set ADMIN_TOTP_SECRET (base32, 16+ characters)')
    try: base64.b32decode(settings.admin_totp_secret.upper()+'='*((8-len(settings.admin_totp_secret)%8)%8))
    except Exception as exc: raise RuntimeError('ADMIN_TOTP_SECRET must be valid Base32') from exc
    if not settings.telegram_bot_token:
        raise RuntimeError('Production startup blocked: TELEGRAM_BOT_TOKEN is required')
Base.metadata.create_all(bind=engine)
# Small forward-compatible schema patch for installations created by v1.0.
with engine.begin() as conn:
    cols = {c['name'] for c in inspect(engine).get_columns('player_vehicles')}
    if 'last_order_at' not in cols:
        conn.execute(text('ALTER TABLE player_vehicles ADD COLUMN last_order_at TIMESTAMP WITH TIME ZONE NULL'))
    user_cols = {c['name'] for c in inspect(engine).get_columns('users')}
    if 'reward_balance_nano' not in user_cols:
        conn.execute(text('ALTER TABLE users ADD COLUMN reward_balance_nano BIGINT NOT NULL DEFAULT 0'))
    payment_cols = {c['name'] for c in inspect(engine).get_columns('payments')}
    if 'catalog_id' not in payment_cols:
        conn.execute(text('ALTER TABLE payments ADD COLUMN catalog_id INTEGER NULL'))
    user_cols = {c['name'] for c in inspect(engine).get_columns('users')}
    if 'referral_code' not in user_cols: conn.execute(text('ALTER TABLE users ADD COLUMN referral_code VARCHAR(24) NULL'))
    if 'referred_by_id' not in user_cols: conn.execute(text('ALTER TABLE users ADD COLUMN referred_by_id INTEGER NULL'))
    if 'referral_rewarded' not in user_cols: conn.execute(text('ALTER TABLE users ADD COLUMN referral_rewarded BOOLEAN NOT NULL DEFAULT 0'))
    conn.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS ix_users_referral_code ON users (referral_code)'))
    conn.execute(text('CREATE INDEX IF NOT EXISTS ix_users_referred_by_id ON users (referred_by_id)'))
with Session(engine) as s: seed(s)
app=FastAPI(title='TAXI EMPIRE USA API',version='1.3.0')
rate_redis=Redis.from_url(settings.redis_url,decode_responses=True,socket_connect_timeout=0.5,socket_timeout=0.5) if Redis else None

@app.middleware('http')
async def redis_rate_limit(request:Request,call_next):
    if request.url.path=='/health': return await call_next(request)
    forwarded=request.headers.get('x-forwarded-for','').split(',')[-1].strip()
    ip=forwarded or (request.client.host if request.client else 'unknown')
    bucket='admin' if request.url.path.startswith('/admin') else 'api'
    limit=120 if bucket=='admin' else 180
    key=f'rate:{bucket}:{ip}:{int(time.time())//60}'
    try:
        if rate_redis is None: raise RuntimeError('redis package missing')
        count=rate_redis.incr(key)
        if count==1: rate_redis.expire(key,70)
        if count>limit: return JSONResponse(status_code=429,content={'detail':'Rate limit exceeded. Try again shortly.'})
    except Exception:
        if not settings.database_url.startswith('sqlite'):
            return JSONResponse(status_code=503,content={'detail':'Rate limiting service unavailable'})
    return await call_next(request)
app.add_middleware(CORSMiddleware,allow_origins=settings.cors_origins.split(','),allow_credentials=True,allow_methods=['*'],allow_headers=['*'])

class InitData(BaseModel): init_data: str
class BuyVehicle(BaseModel): catalog_id:int
class AssignDriver(BaseModel): driver_id:int|None
class Upgrade(BaseModel): vehicle_id:int
class Hire(BaseModel): name:str=Field(min_length=2,max_length=60)
class UnlockCity(BaseModel): city_id:int
class WithdrawRequest(BaseModel): address:str=Field(min_length=20,max_length=128); amount_nano:int=Field(gt=0)
class PaymentIntent(BaseModel):
    purpose:str=Field(pattern='^(vehicle|premium|cosmetic)$')
    catalog_id:int|None=None
class AdminSetting(BaseModel): value:str
class AdminBalance(BaseModel): amount:int; reason:str=Field(min_length=3,max_length=100)
class AdminRewardGrant(BaseModel): amount_nano:int=Field(gt=0,le=100000000000); reason:str=Field(min_length=3,max_length=100)
class DriverUpgrade(BaseModel): driver_id:int
class CatalogUpdate(BaseModel):
    model:str|None=Field(default=None,min_length=2,max_length=100)
    category:str|None=Field(default=None,pattern='^(ECONOMY|COMFORT|BUSINESS|PREMIUM|LUXURY|SUV)$')
    price:int|None=Field(default=None,ge=0)
    order_value:int|None=Field(default=None,ge=1)
    orders_per_day:int|None=Field(default=None,ge=0,le=200)
    maintenance:int|None=Field(default=None,ge=0)
    driver_salary:int|None=Field(default=None,ge=0)
    durability:int|None=Field(default=None,ge=1,le=500)
    image_url:str|None=Field(default=None,max_length=1000)
    ton_price_nano:int|None=Field(default=None,ge=0)
    enabled:bool|None=None
class CityUpdate(BaseModel):
    unlock_cost:int|None=Field(default=None,ge=0)
    demand:float|None=Field(default=None,ge=0.1,le=5)
    competition:float|None=Field(default=None,ge=0.1,le=5)
    order_multiplier:float|None=Field(default=None,ge=0.1,le=5)

# Telegram WebApp initData validation. Local development may use DEV_TELEGRAM_ID only when bot token is absent.
def telegram_user(init_data:str):
    if not settings.telegram_bot_token and settings.database_url.startswith('sqlite'):
        try:
            obj=json.loads(init_data); return {'id':int(obj['id']),'username':obj.get('username')}
        except Exception: raise HTTPException(401,'Telegram authentication is not configured; provide valid initData JSON in local development')
    pairs=dict(parse_qsl(init_data,keep_blank_values=True)); received=pairs.pop('hash',None)
    if not received: raise HTTPException(401,'Missing Telegram hash')
    data='\n'.join(f'{k}={v}' for k,v in sorted(pairs.items()))
    secret=hmac.new(b'WebAppData',settings.telegram_bot_token.encode(),hashlib.sha256).digest()
    expected=hmac.new(secret,data.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,received): raise HTTPException(401,'Invalid Telegram initData')
    try: auth_date=int(pairs.get('auth_date','0'))
    except ValueError: raise HTTPException(401,'Invalid Telegram auth_date')
    if auth_date>int(time.time())+30 or int(time.time())-auth_date>86400: raise HTTPException(401,'Expired or future Telegram initData')
    try: return json.loads(pairs['user'])
    except Exception: raise HTTPException(401,'Invalid Telegram user')

def current_user(x_telegram_init_data:str=Header(default=''),x_referral_code:str=Header(default=''),db:Session=Depends(get_db)):
    if not x_telegram_init_data: raise HTTPException(401,'Telegram initData required')
    u=telegram_user(x_telegram_init_data)
    user=db.query(User).filter_by(telegram_id=int(u['id'])).first()
    if not user:
        referrer=db.query(User).filter_by(referral_code=x_referral_code).first() if x_referral_code else None
        user=User(telegram_id=int(u['id']),username=u.get('username'),referral_code=secrets.token_urlsafe(8),referred_by_id=referrer.id if referrer and referrer.telegram_id!=int(u['id']) else None)
        db.add(user); db.flush()
        city=db.query(City).filter_by(name='New York').one()
        db.add(PlayerCity(user_id=user.id,city_id=city.id))
        starter=db.query(VehicleCatalog).filter_by(model='Toyota Prius 2012').one()
        db.add(PlayerVehicle(user_id=user.id,catalog_id=starter.id))
        db.add(Ledger(user_id=user.id,amount=1000,balance_after=1000,reason='Welcome balance'))
        db.commit()
    if user.is_blocked: raise HTTPException(403,'Account blocked')
    if not user.referral_code:
        user.referral_code=secrets.token_urlsafe(8); db.commit()
    return user

def verify_totp(secret:str,code:str)->bool:
    if not code.isdigit() or len(code)!=6: return False
    try: key=base64.b32decode(secret.upper()+'='*((8-len(secret)%8)%8))
    except Exception: return False
    now=int(time.time())//30
    for counter in (now-1,now,now+1):
        digest=hmac.new(key,struct.pack('>Q',counter),hashlib.sha1).digest()
        offset=digest[-1]&0x0f
        value=(struct.unpack('>I',digest[offset:offset+4])[0]&0x7fffffff)%1000000
        if secrets.compare_digest(f'{value:06d}',code): return True
    return False

def admin_guard(x_admin_key:str=Header(default=''),x_admin_totp:str=Header(default='')):
    if not secrets.compare_digest(x_admin_key,settings.admin_api_key): raise HTTPException(403,'Admin access denied')
    if settings.admin_totp_secret and not verify_totp(settings.admin_totp_secret,x_admin_totp):
        raise HTTPException(403,'Valid administrator 2FA code required')
    return 'admin'

def catalog_dict(c): return {'id':c.id,'model':c.model,'category':c.category,'price':c.price,'order_value':c.order_value,'orders_per_day':c.orders_per_day,'maintenance':c.maintenance,'driver_salary':c.driver_salary,'durability':c.durability,'image_url':c.image_url,'ton_price_nano':c.ton_price_nano,'enabled':c.enabled}
def player_vehicle(db,v):
    c=db.get(VehicleCatalog,v.catalog_id); d=db.get(Driver,v.driver_id) if v.driver_id else None
    return {'id':v.id,'catalog':catalog_dict(c),'level':v.level,'condition':v.condition,'total_orders':v.total_orders,'driver':({'id':d.id,'name':d.name,'level':d.level} if d else None),'estimated_daily_gross':int(c.order_value*c.orders_per_day*(v.condition/100)*(1+(v.level-1)*.08))}

def credit(db,user,amount,reason,reference=None):
    if amount==0:return
    user.coins+=amount; db.add(Ledger(user_id=user.id,amount=amount,balance_after=user.coins,reason=reason,reference=reference))

def debit(db,user,amount,reason,reference=None):
    if amount<0 or user.coins<amount: raise HTTPException(400,'Insufficient TAXI COINS')
    user.coins-=amount; db.add(Ledger(user_id=user.id,amount=-amount,balance_after=user.coins,reason=reason,reference=reference))

@app.get('/health')
def health(): return {'status':'ok','service':'taxi-empire-api'}
@app.get('/api/bootstrap')
def bootstrap(user:User=Depends(current_user),db:Session=Depends(get_db)):
    vehicles=db.query(PlayerVehicle).filter_by(user_id=user.id).all()
    cities=db.query(City).all(); owned={x.city_id for x in db.query(PlayerCity).filter_by(user_id=user.id).all()}
    return {'profile':{'telegram_id':user.telegram_id,'username':user.username,'coins':user.coins,'reward_balance_nano':user.reward_balance_nano,'reputation':user.reputation,'company_level':user.company_level,'city':user.city},'vehicles':[player_vehicle(db,v) for v in vehicles],'catalog':[catalog_dict(c) for c in db.query(VehicleCatalog).filter_by(enabled=True).all()],'cities':[{'id':c.id,'name':c.name,'unlock_cost':c.unlock_cost,'demand':float(c.demand),'competition':float(c.competition),'order_multiplier':float(c.order_multiplier),'unlocked':c.id in owned} for c in cities],'drivers':[{'id':d.id,'name':d.name,'rarity':d.rarity,'rating':d.rating,'level':d.level,'salary':d.salary,'vehicle_id':d.vehicle_id} for d in db.query(Driver).filter_by(user_id=user.id).all()], 'total_orders':sum(v.total_orders for v in vehicles), 'unlocked_cities':len(owned)}

@app.post('/api/vehicles/buy')
def buy_vehicle(body:BuyVehicle,user:User=Depends(current_user),db:Session=Depends(get_db)):
    c=db.get(VehicleCatalog,body.catalog_id)
    if not c or not c.enabled: raise HTTPException(404,'Vehicle unavailable')
    if c.price<=0: raise HTTPException(400,'Starter vehicle cannot be purchased again')
    debit(db,user,c.price,'Vehicle purchase',f'catalog:{c.id}')
    v=PlayerVehicle(user_id=user.id,catalog_id=c.id); db.add(v); db.commit(); db.refresh(v)
    return {'vehicle':player_vehicle(db,v),'coins':user.coins}

@app.post('/api/vehicles/repair/{vehicle_id}')
def repair(vehicle_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    v=db.query(PlayerVehicle).filter_by(id=vehicle_id,user_id=user.id).first()
    if not v: raise HTTPException(404,'Vehicle not found')
    c=db.get(VehicleCatalog,v.catalog_id); cost=max(10,(100-v.condition)*c.maintenance)
    if v.condition==100: raise HTTPException(400,'Vehicle is already in perfect condition')
    debit(db,user,cost,'Vehicle repair',str(v.id)); v.condition=100; db.commit()
    return {'condition':100,'repair_cost':cost,'coins':user.coins}

@app.post('/api/vehicles/upgrade')
def upgrade(body:Upgrade,user:User=Depends(current_user),db:Session=Depends(get_db)):
    v=db.query(PlayerVehicle).filter_by(id=body.vehicle_id,user_id=user.id).first()
    if not v: raise HTTPException(404,'Vehicle not found')
    cost=500*v.level
    debit(db,user,cost,'Vehicle upgrade',str(v.id)); v.level+=1; db.commit()
    return {'level':v.level,'cost':cost,'coins':user.coins}

@app.post('/api/drivers/hire')
def hire(body:Hire,user:User=Depends(current_user),db:Session=Depends(get_db)):
    if db.query(Driver).filter_by(user_id=user.id).count()>=50: raise HTTPException(400,'Driver capacity reached')
    cost=350; debit(db,user,cost,'Driver hiring')
    d=Driver(user_id=user.id,name=body.name,rarity='Common',rating=60,salary=50); db.add(d); db.commit(); db.refresh(d)
    return {'id':d.id,'name':d.name,'rarity':d.rarity,'rating':d.rating,'level':d.level,'salary':d.salary,'coins':user.coins}

@app.post('/api/drivers/{driver_id}/assign/{vehicle_id}')
def assign(driver_id:int,vehicle_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    d=db.query(Driver).filter_by(id=driver_id,user_id=user.id).first(); v=db.query(PlayerVehicle).filter_by(id=vehicle_id,user_id=user.id).first()
    if not d or not v: raise HTTPException(404,'Driver or vehicle not found')
    if d.vehicle_id:
        previous=db.query(PlayerVehicle).filter_by(id=d.vehicle_id,user_id=user.id).first()
        if previous: previous.driver_id=None
    if v.driver_id and v.driver_id!=d.id:
        previous_driver=db.query(Driver).filter_by(id=v.driver_id,user_id=user.id).first()
        if previous_driver: previous_driver.vehicle_id=None
    d.vehicle_id=v.id; v.driver_id=d.id; db.commit(); return {'assigned':True}

@app.post('/api/vehicles/sell/{vehicle_id}')
def sell_vehicle(vehicle_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    v=db.query(PlayerVehicle).filter_by(id=vehicle_id,user_id=user.id).with_for_update().first()
    if not v: raise HTTPException(404,'Vehicle not found')
    c=db.get(VehicleCatalog,v.catalog_id)
    if c.price<=0: raise HTTPException(400,'Starter vehicle cannot be sold')
    if db.query(PlayerVehicle).filter_by(user_id=user.id).count()<=1: raise HTTPException(400,'At least one vehicle must remain in the fleet')
    refund=int(c.price*0.35*(v.condition/100))
    if v.driver_id:
        d=db.get(Driver,v.driver_id)
        if d: d.vehicle_id=None
    db.delete(v); credit(db,user,refund,'Vehicle resale',f'vehicle:{vehicle_id}'); db.commit()
    return {'sold':True,'refund':refund,'coins':user.coins}

@app.post('/api/drivers/{driver_id}/upgrade')
def upgrade_driver(driver_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    d=db.query(Driver).filter_by(id=driver_id,user_id=user.id).with_for_update().first()
    if not d: raise HTTPException(404,'Driver not found')
    cost=250*d.level
    debit(db,user,cost,'Driver training',f'driver:{d.id}')
    d.level+=1; d.rating=min(100,d.rating+3); d.salary+=10
    db.commit(); return {'id':d.id,'level':d.level,'rating':d.rating,'salary':d.salary,'coins':user.coins,'cost':cost}

@app.delete('/api/drivers/{driver_id}')
def fire_driver(driver_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    d=db.query(Driver).filter_by(id=driver_id,user_id=user.id).first()
    if not d: raise HTTPException(404,'Driver not found')
    if d.vehicle_id:
        v=db.query(PlayerVehicle).filter_by(id=d.vehicle_id,user_id=user.id).first()
        if v: v.driver_id=None
    db.delete(d); db.commit(); return {'fired':True,'driver_id':driver_id}

@app.post('/api/cities/unlock')
def unlock_city(body:UnlockCity,user:User=Depends(current_user),db:Session=Depends(get_db)):
    c=db.get(City,body.city_id)
    if not c: raise HTTPException(404,'City not found')
    if db.query(PlayerCity).filter_by(user_id=user.id,city_id=c.id).first(): raise HTTPException(400,'City already unlocked')
    debit(db,user,c.unlock_cost,'City unlock',c.name); db.add(PlayerCity(user_id=user.id,city_id=c.id)); db.commit()
    return {'unlocked':c.name,'coins':user.coins}

@app.post('/api/cities/select/{city_id}')
def select_city(city_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    c=db.get(City,city_id)
    if not c or not db.query(PlayerCity).filter_by(user_id=user.id,city_id=city_id).first(): raise HTTPException(403,'City is not unlocked')
    user.city=c.name; db.commit(); return {'city':c.name}

@app.post('/api/income/collect')
def collect_income(user:User=Depends(current_user),db:Session=Depends(get_db)):
    """Collect elapsed, server-calculated ride income. Each vehicle has its own cursor."""
    enabled=db.query(Setting).filter_by(key='economy_enabled').first()
    if enabled and enabled.value.lower()!='true': raise HTTPException(503,'Economy engine is paused')
    now=datetime.now(timezone.utc); city=db.query(City).filter_by(name=user.city).first()
    if not city: raise HTTPException(409,'Active city configuration missing')
    vehicles=db.query(PlayerVehicle).filter_by(user_id=user.id).with_for_update().all()
    completed=[]; total_profit=0
    for v in vehicles:
        catalog=db.get(VehicleCatalog,v.catalog_id)
        if not catalog or v.condition<10 or catalog.orders_per_day<=0: continue
        cursor=v.last_order_at
        if cursor is None:
            v.last_order_at=now
            continue
        if cursor.tzinfo is None: cursor=cursor.replace(tzinfo=timezone.utc)
        # Discard any backlog older than 24h; repeated requests cannot drain an unlimited offline backlog.
        effective_start=max(cursor,now-timedelta(hours=24))
        elapsed=max(0,(now-effective_start).total_seconds())
        count=min(200,int((catalog.orders_per_day*(1.08 if v.driver_id else 1.0))*elapsed/86400))
        if count<=0: continue
        rate=catalog.orders_per_day*(1.08 if v.driver_id else 1.0)
        processed_seconds=(count/rate)*86400
        v.last_order_at=effective_start + timedelta(seconds=processed_seconds)
        for _ in range(count):
            if v.condition<10: break
            gross=max(1,int(catalog.order_value*float(city.order_multiplier)*float(city.demand)/max(0.5,float(city.competition))*(v.condition/100)*(1+(v.level-1)*.08)))
            driver=db.get(Driver,v.driver_id) if v.driver_id else None
            expense=catalog.maintenance + (driver.salary//max(1,catalog.orders_per_day) if driver else 0)
            profit=max(0,gross-expense)
            credit(db,user,profit,'Passive ride completed',f'vehicle:{v.id}')
            db.add(Order(user_id=user.id,vehicle_id=v.id,city=city.name,service_type=catalog.category,revenue=gross,expense=expense,profit=profit))
            v.total_orders+=1; loss_setting=db.get(Setting,'maintenance_condition_loss'); v.condition=max(0,v.condition-int(loss_setting.value if loss_setting else '1'))
            total_profit+=profit
            completed.append({'vehicle':catalog.model,'revenue':gross,'expense':expense,'profit':profit})
    if completed:
        user.reputation += len(completed)
        fleet_orders=sum(x.total_orders for x in db.query(PlayerVehicle).filter_by(user_id=user.id).all())
        user.company_level=min(50,1+fleet_orders//20)
        if fleet_orders>=10 and user.referred_by_id and not user.referral_rewarded:
            referrer=db.get(User,user.referred_by_id)
            if referrer and not referrer.is_blocked:
                credit(db,referrer,250,'Referral milestone bonus',f'referral:{user.id}:10-rides')
                db.add(AuditLog(actor='system',action='referral_milestone_reward',details=json.dumps({'inviter_user_id':referrer.id,'referred_user_id':user.id,'reward':250})))
            user.referral_rewarded=True
    db.commit()
    return {'completed':len(completed),'profit':total_profit,'coins':user.coins,'orders':completed,'notice':f'{len(completed)} rides collected'}

@app.get('/api/income/status')
def income_status(user:User=Depends(current_user),db:Session=Depends(get_db)):
    now=datetime.now(timezone.utc); result=[]
    for v in db.query(PlayerVehicle).filter_by(user_id=user.id).all():
        c=db.get(VehicleCatalog,v.catalog_id); cursor=v.last_order_at or now
        if cursor.tzinfo is None: cursor=cursor.replace(tzinfo=timezone.utc)
        effective_start=max(cursor,now-timedelta(hours=24))
        elapsed=max(0,(now-effective_start).total_seconds())
        count=0 if (not c or v.condition<10 or c.orders_per_day<=0) else min(200,int(c.orders_per_day*(1.08 if v.driver_id else 1)*elapsed/86400))
        result.append({'vehicle_id':v.id,'model':c.model if c else 'Unknown vehicle','ready_orders':count,'condition':v.condition})
    return {'vehicles':result,'ready_orders':sum(x['ready_orders'] for x in result)}

@app.post('/api/orders/run')
def run_orders_disabled():
    raise HTTPException(410,'Manual order minting is disabled. Use elapsed server-calculated income collection.')

@app.get('/api/orders')
def order_history(limit:int=50,user:User=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.query(Order).filter_by(user_id=user.id).order_by(desc(Order.created_at)).limit(min(limit,100)).all()
    return [{'id':o.id,'city':o.city,'type':o.service_type,'revenue':o.revenue,'expense':o.expense,'profit':o.profit,'created_at':o.created_at.isoformat()} for o in rows]
@app.get('/api/ledger')
def ledger(user:User=Depends(current_user),db:Session=Depends(get_db)):
    return [{'id':x.id,'amount':x.amount,'balance_after':x.balance_after,'reason':x.reason,'created_at':x.created_at.isoformat()} for x in db.query(Ledger).filter_by(user_id=user.id).order_by(desc(Ledger.created_at)).limit(100).all()]

@app.get('/api/referrals')
def referral_stats(user:User=Depends(current_user),db:Session=Depends(get_db)):
    code=user.referral_code or ''
    bot=settings.telegram_bot_username.strip().lstrip('@')
    link=f'https://t.me/{bot}?start=ref_{code}' if bot else f'{settings.cors_origins.split(",")[0].rstrip("/")}/?ref={code}'
    invited=db.query(User).filter_by(referred_by_id=user.id).all()
    rewarded=sum(1 for x in invited if x.referral_rewarded)
    return {'code':code,'link':link,'invited':len(invited),'qualified':rewarded,'reward_per_qualified':250,'qualification':'An invited company completes 10 rides. No deposit is required or rewarded.'}

@app.get('/api/tasks')
def daily_tasks(user:User=Depends(current_user),db:Session=Depends(get_db)):
    today=datetime.now(timezone.utc).date().isoformat()
    start=datetime.combine(datetime.now(timezone.utc).date(),datetime.min.time(),tzinfo=timezone.utc)
    orders=db.query(Order).filter(Order.user_id==user.id,Order.created_at>=start).all()
    ledger_rows=db.query(Ledger).filter(Ledger.user_id==user.id,Ledger.created_at>=start).all()
    hires=sum(1 for x in ledger_rows if x.reason=='Driver hiring')
    repairs=sum(1 for x in ledger_rows if x.reason=='Vehicle repair')
    earned=sum(max(0,x.profit) for x in orders)
    definitions=[
      ('daily_login','Daily check-in','Open your company dashboard today',1,100),
      ('rides_3','City rhythm','Complete 3 passenger rides',3,180),
      ('profit_250','Positive balance','Earn 250 TAXI COINS from rides',250,220),
      ('service_1','Fleet care','Repair one vehicle',1,120),
      ('hire_1','Build your team','Hire one driver',1,150),
    ]
    claims={x.task_code:x for x in db.query(DailyClaim).filter_by(user_id=user.id,day_key=today).all()}
    tasks=[]
    for code,title,description,target,reward in definitions:
        progress=1 if code=='daily_login' else len(orders) if code=='rides_3' else earned if code=='profit_250' else repairs if code=='service_1' else hires
        tasks.append({'code':code,'title':title,'description':description,'progress':min(progress,target),'target':target,'reward':reward,'completed':progress>=target,'claimed':code in claims})
    return {'day':today,'tasks':tasks}

@app.post('/api/tasks/{task_code}/claim')
def claim_task(task_code:str,user:User=Depends(current_user),db:Session=Depends(get_db)):
    data=daily_tasks(user,db)
    task=next((x for x in data['tasks'] if x['code']==task_code),None)
    if not task: raise HTTPException(404,'Task not found')
    if task['claimed']: raise HTTPException(409,'Task reward already claimed today')
    if not task['completed']: raise HTTPException(400,'Task is not completed yet')
    claim=DailyClaim(user_id=user.id,day_key=data['day'],task_code=task_code,reward=task['reward'])
    db.add(claim); credit(db,user,task['reward'],f'Daily task: {task_code}',f"task:{data['day']}:{task_code}")
    try: db.commit()
    except Exception:
        db.rollback(); raise HTTPException(409,'Task reward was already claimed')
    return {'claimed':True,'reward':task['reward'],'coins':user.coins}

@app.get('/api/leaderboard')
def leaderboard(db:Session=Depends(get_db)):
    users=db.query(User).filter_by(is_blocked=False).order_by(desc(User.company_level),desc(User.reputation)).limit(25).all()
    return [{'rank':i+1,'username':u.username or f'Company {str(u.telegram_id)[-4:]}','level':u.company_level,'reputation':u.reputation,'fleet':db.query(PlayerVehicle).filter_by(user_id=u.id).count(),'orders':sum(v.total_orders for v in db.query(PlayerVehicle).filter_by(user_id=u.id).all())} for i,u in enumerate(users)]

@app.post('/api/ton/payment-intent')
def payment_intent(body:PaymentIntent,user:User=Depends(current_user),db:Session=Depends(get_db)):
    raise HTTPException(410,'TON payment and withdrawal features are disabled in this game-only release.')

@app.post('/api/ton/verify/{payment_id}')
def verify_payment(payment_id:int,tx_hash:str,user:User=Depends(current_user),db:Session=Depends(get_db)):
    raise HTTPException(410,'TON payment and withdrawal features are disabled in this game-only release.')

@app.post('/api/ton/withdrawals')
def request_withdrawal(body:WithdrawRequest,user:User=Depends(current_user),db:Session=Depends(get_db)):
    raise HTTPException(410,'TON payment and withdrawal features are disabled in this game-only release.')

@app.get('/api/rewards')
def rewards_status(user:User=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.query(Withdrawal).filter_by(user_id=user.id).order_by(desc(Withdrawal.created_at)).limit(50).all()
    ledger=db.query(RewardLedger).filter_by(user_id=user.id).order_by(desc(RewardLedger.created_at)).limit(50).all()
    return {'available_nano':user.reward_balance_nano,'ledger':[{'id':x.id,'amount_nano':x.amount_nano,'balance_after_nano':x.balance_after_nano,'reason':x.reason,'created_at':x.created_at.isoformat()} for x in ledger],'withdrawals':[{'id':w.id,'amount_nano':w.amount_nano,'address':w.address,'status':w.status,'tx_hash':w.tx_hash,'created_at':w.created_at.isoformat()} for w in rows]}

# Admin endpoints: all mutations produce append-only audit records.
@app.get('/admin/overview')
def admin_overview(_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    users=db.query(User).count(); payments=db.query(Payment).count(); vehicles=db.query(PlayerVehicle).count()
    pool=int(db.get(Setting,'daily_reward_pool_nano').value)
    pending=db.query(func.coalesce(func.sum(Withdrawal.amount_nano),0)).filter(Withdrawal.status.in_(['Pending','Under Review','Approved','Processing'])).scalar()
    return {'users':users,'vehicles':vehicles,'payments':payments,'withdrawals_pending_nano':pending,'reward_pool_nano':pool,'available_reward_pool_nano':max(0,pool-pending),'orders':db.query(Order).count(),'taxi_coins_outstanding':db.query(func.coalesce(func.sum(User.coins),0)).scalar(),'ton_reward_balances_nano':db.query(func.coalesce(func.sum(User.reward_balance_nano),0)).scalar(),'reward_pool_liabilities_nano':pending+db.query(func.coalesce(func.sum(User.reward_balance_nano),0)).scalar(),'payments_received_nano':db.query(func.coalesce(func.sum(Payment.amount_nano),0)).filter(Payment.status=='Confirmed').scalar(),'withdrawals_completed_nano':db.query(func.coalesce(func.sum(Withdrawal.amount_nano),0)).filter(Withdrawal.status=='Completed').scalar(),'referrals_total':db.query(User).filter(User.referred_by_id.isnot(None)).count(),'referrals_qualified':db.query(User).filter_by(referral_rewarded=True).count()}
@app.get('/admin/users')
def admin_users(q:str='',_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    query=db.query(User)
    if q.isdigit(): query=query.filter(User.telegram_id==int(q))
    elif q: query=query.filter(User.username.ilike(f'%{q}%'))
    return [{'id':u.id,'telegram_id':u.telegram_id,'username':u.username,'coins':u.coins,'reward_balance_nano':u.reward_balance_nano,'level':u.company_level,'blocked':u.is_blocked,'referral_code':u.referral_code,'referred_by_id':u.referred_by_id} for u in query.order_by(desc(User.id)).limit(200).all()]
@app.post('/admin/users/{user_id}/balance')
def admin_balance(user_id:int,body:AdminBalance,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    u=db.get(User,user_id)
    if not u: raise HTTPException(404,'User not found')
    if u.coins+body.amount<0: raise HTTPException(400,'Balance cannot become negative')
    u.coins+=body.amount; db.add(Ledger(user_id=u.id,amount=body.amount,balance_after=u.coins,reason='Admin adjustment: '+body.reason)); db.add(AuditLog(actor=actor,action='balance_adjustment',details=json.dumps({'user_id':u.id,'amount':body.amount,'reason':body.reason}))); db.commit()
    return {'coins':u.coins}
@app.post('/admin/users/{user_id}/rewards')
def admin_reward_grant(user_id:int,body:AdminRewardGrant,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    raise HTTPException(410,'TON payment and withdrawal features are disabled in this game-only release.')

@app.get('/admin/users/{user_id}')
def admin_user_detail(user_id:int,_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    u=db.get(User,user_id)
    if not u: raise HTTPException(404,'User not found')
    return {'id':u.id,'telegram_id':u.telegram_id,'username':u.username,'coins':u.coins,'reward_balance_nano':u.reward_balance_nano,'reputation':u.reputation,'company_level':u.company_level,'city':u.city,'blocked':u.is_blocked,'vehicles':[player_vehicle(db,v) for v in db.query(PlayerVehicle).filter_by(user_id=u.id).all()],'drivers':[{'id':d.id,'name':d.name,'level':d.level,'salary':d.salary,'vehicle_id':d.vehicle_id} for d in db.query(Driver).filter_by(user_id=u.id).all()],'recent_orders':db.query(Order).filter_by(user_id=u.id).order_by(desc(Order.created_at)).limit(25).count(),'recent_ledger':[{'amount':x.amount,'balance_after':x.balance_after,'reason':x.reason,'created_at':x.created_at.isoformat()} for x in db.query(Ledger).filter_by(user_id=u.id).order_by(desc(Ledger.created_at)).limit(25).all()]}

@app.post('/admin/users/{user_id}/block')
def admin_block(user_id:int,blocked:bool,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    u=db.get(User,user_id)
    if not u: raise HTTPException(404,'User not found')
    u.is_blocked=blocked; db.add(AuditLog(actor=actor,action='user_block_status',details=json.dumps({'user_id':u.id,'blocked':blocked}))); db.commit(); return {'blocked':blocked}
@app.get('/admin/settings')
def admin_settings(_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    return {s.key:s.value for s in db.query(Setting).all()}
@app.put('/admin/settings/{key}')
def admin_set(key:str,body:AdminSetting,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    s=db.get(Setting,key)
    if not s: raise HTTPException(404,'Unknown setting')
    numeric_nonnegative={'daily_reward_pool_nano','minimum_withdrawal_nano','maximum_withdrawal_nano','daily_withdrawal_limit_nano','premium_price_nano','cosmetic_price_nano'}
    if key in numeric_nonnegative:
        try: parsed=int(body.value)
        except ValueError: raise HTTPException(422,'Setting must be an integer')
        if parsed<0: raise HTTPException(422,'Setting cannot be negative')
    if key=='maintenance_condition_loss':
        try: parsed=int(body.value)
        except ValueError: raise HTTPException(422,'Setting must be an integer')
        if not 0<=parsed<=20: raise HTTPException(422,'Condition loss must be between 0 and 20')
    if key=='economy_enabled' and body.value.lower() not in ['true','false']:
        raise HTTPException(422,'economy_enabled must be true or false')
    if key=='daily_reward_pool_nano':
        active=db.query(func.coalesce(func.sum(Withdrawal.amount_nano),0)).filter(Withdrawal.status.in_(['Pending','Under Review','Approved','Processing'])).scalar()
        earned=db.query(func.coalesce(func.sum(User.reward_balance_nano),0)).scalar()
        if int(body.value)<active+earned: raise HTTPException(409,'Reward pool cannot be reduced below outstanding reward liabilities')
    if key=='minimum_withdrawal_nano' and int(body.value)>int(db.get(Setting,'maximum_withdrawal_nano').value): raise HTTPException(422,'Minimum withdrawal cannot exceed maximum')
    if key=='maximum_withdrawal_nano' and int(body.value)<int(db.get(Setting,'minimum_withdrawal_nano').value): raise HTTPException(422,'Maximum withdrawal cannot be below minimum')
    old=s.value; s.value=body.value; db.add(AuditLog(actor=actor,action='setting_change',details=json.dumps({'key':key,'old':old,'new':body.value}))); db.commit(); return {'key':key,'value':s.value,'previous':old}
@app.get('/admin/payments')
def admin_payments(_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    return [{'id':p.id,'user_id':p.user_id,'purpose':p.purpose,'catalog_id':p.catalog_id,'amount_nano':p.amount_nano,'payload':p.payload,'tx_hash':p.tx_hash,'status':p.status,'created_at':p.created_at.isoformat()} for p in db.query(Payment).order_by(desc(Payment.created_at)).limit(300).all()]

@app.get('/admin/withdrawals')
def admin_withdrawals(_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    return [{'id':w.id,'user_id':w.user_id,'address':w.address,'amount_nano':w.amount_nano,'status':w.status,'tx_hash':w.tx_hash} for w in db.query(Withdrawal).order_by(desc(Withdrawal.created_at)).limit(200).all()]
@app.post('/admin/withdrawals/{wid}/review')
def review_withdrawal(wid:int,status:str,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    raise HTTPException(410,'TON payment and withdrawal features are disabled in this game-only release.')

@app.post('/admin/withdrawals/{wid}/complete')
def complete_withdrawal(wid:int,tx_hash:str,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    raise HTTPException(410,'TON payment and withdrawal features are disabled in this game-only release.')

@app.get('/admin/catalog')
def admin_catalog(_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    return [catalog_dict(c) for c in db.query(VehicleCatalog).order_by(VehicleCatalog.category,VehicleCatalog.price).all()]

@app.patch('/admin/catalog/{catalog_id}')
def admin_update_catalog(catalog_id:int,body:CatalogUpdate,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    c=db.get(VehicleCatalog,catalog_id)
    if not c: raise HTTPException(404,'Catalog vehicle not found')
    changes=body.model_dump(exclude_unset=True); old={k:getattr(c,k) for k in changes}
    if 'model' in changes and changes['model']!=c.model and db.query(VehicleCatalog).filter(VehicleCatalog.model==changes['model'],VehicleCatalog.id!=c.id).first(): raise HTTPException(409,'Vehicle model already exists')
    for key,value in changes.items(): setattr(c,key,value)
    db.add(AuditLog(actor=actor,action='catalog_vehicle_update',details=json.dumps({'catalog_id':c.id,'old':old,'new':changes})))
    db.commit(); return catalog_dict(c)

@app.get('/admin/cities')
def admin_cities(_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    return [{'id':c.id,'name':c.name,'unlock_cost':c.unlock_cost,'demand':float(c.demand),'competition':float(c.competition),'order_multiplier':float(c.order_multiplier)} for c in db.query(City).order_by(City.id).all()]

@app.patch('/admin/cities/{city_id}')
def admin_update_city(city_id:int,body:CityUpdate,actor:str=Depends(admin_guard),db:Session=Depends(get_db)):
    c=db.get(City,city_id)
    if not c: raise HTTPException(404,'City not found')
    changes=body.model_dump(exclude_unset=True); old={k:float(getattr(c,k)) if k!='unlock_cost' else getattr(c,k) for k in changes}
    for key,value in changes.items(): setattr(c,key,value)
    db.add(AuditLog(actor=actor,action='city_economy_update',details=json.dumps({'city_id':c.id,'old':old,'new':changes})))
    db.commit(); return {'id':c.id,'name':c.name,**changes}

@app.get('/admin/economy/simulation')
def economy_simulation(days:int=1,_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    days=max(1,min(days,30)); rows=[]
    for c in db.query(VehicleCatalog).filter_by(enabled=True).all():
        gross=c.order_value*c.orders_per_day*days
        costs=(c.maintenance+c.driver_salary/max(1,c.orders_per_day))*c.orders_per_day*days
        rows.append({'model':c.model,'days':days,'gross':round(gross),'estimated_costs':round(costs),'estimated_profit':round(gross-costs)})
    return {'days':days,'vehicles':rows,'note':'Simulation is an in-game balance estimate, not a TON yield or financial forecast.'}

@app.get('/admin/audit')
def audit(_:str=Depends(admin_guard),db:Session=Depends(get_db)):
    return [{'id':a.id,'actor':a.actor,'action':a.action,'details':a.details,'created_at':a.created_at.isoformat()} for a in db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(200).all()]
