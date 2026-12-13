from sqlalchemy.orm import Session
from .models import VehicleCatalog, City, Setting

CITIES=[('New York',0,1.25,1.2,1.15),('Los Angeles',15000,1.15,1.1,1.12),('Miami',22000,1.12,1.05,1.1),('Chicago',28000,1.08,1.1,1.05),('Las Vegas',35000,1.2,1.15,1.18),('San Francisco',45000,1.15,1.2,1.2),('Washington DC',52000,1.0,1.0,1.08),('Boston',60000,1.0,1.0,1.05),('Seattle',70000,1.05,1.0,1.08),('Dallas',80000,1.1,.95,1.0),('Houston',90000,1.08,.95,1.0),('Atlanta',100000,1.05,1.0,1.02),('San Diego',115000,1.1,.95,1.08),('Orlando',130000,1.15,1.0,1.1),('Denver',145000,1.0,.95,1.05)]
CARS=[
('Toyota Prius 2012','ECONOMY',0,110,8,35,45,100),('Toyota Prius','ECONOMY',4200,145,10,45,55,100),('Honda Civic','ECONOMY',5200,155,10,48,58,100),('Hyundai Elantra','ECONOMY',5600,160,10,50,60,100),('Toyota Corolla','ECONOMY',6100,165,11,52,62,100),('Nissan Sentra','ECONOMY',4800,150,10,47,57,100),
('Toyota Camry','COMFORT',11500,260,12,75,85,110),('Honda Accord','COMFORT',12000,270,12,78,88,110),('Volkswagen Passat','COMFORT',12500,275,12,80,90,110),('Hyundai Sonata','COMFORT',11000,250,12,72,82,110),
('BMW 5 Series','BUSINESS',28000,520,14,145,155,120),('Mercedes-Benz E-Class','BUSINESS',31000,560,14,155,165,120),('Audi A6','BUSINESS',29000,530,14,150,160,120),('Genesis G80','BUSINESS',27000,500,14,140,150,120),
('Mercedes-Benz S-Class','PREMIUM',55000,900,15,250,240,130),('BMW 7 Series','PREMIUM',52000,870,15,245,235,130),('Audi A8','PREMIUM',50000,850,15,240,230,130),('Porsche Panamera','PREMIUM',62000,980,15,270,250,130),
('Mercedes-Maybach S-Class','LUXURY',110000,1550,16,480,400,140),('Bentley Flying Spur','LUXURY',125000,1700,16,520,420,140),('Rolls-Royce Ghost','LUXURY',160000,2100,16,650,500,140),
('Cadillac Escalade','SUV',65000,950,15,300,250,130),('Chevrolet Tahoe','SUV',42000,700,14,210,190,120),('Range Rover','SUV',85000,1200,15,360,300,135),('BMW X7','SUV',75000,1050,15,330,280,130)]

def image_slug(model:str)->str:
    return {
        'Toyota Prius 2012':'toyota-prius-2012','Toyota Prius':'toyota-prius','Honda Civic':'honda-civic',
        'Hyundai Elantra':'hyundai-elantra','Toyota Corolla':'toyota-corolla','Nissan Sentra':'nissan-sentra',
        'Toyota Camry':'toyota-camry','Honda Accord':'honda-accord','Volkswagen Passat':'volkswagen-passat',
        'Hyundai Sonata':'hyundai-sonata','BMW 5 Series':'bmw-5-series','Mercedes-Benz E-Class':'mercedes-e-class',
        'Audi A6':'audi-a6','Genesis G80':'genesis-g80','Mercedes-Benz S-Class':'mercedes-s-class',
        'BMW 7 Series':'bmw-7-series','Audi A8':'audi-a8','Porsche Panamera':'porsche-panamera',
        'Mercedes-Maybach S-Class':'maybach-s-class','Bentley Flying Spur':'bentley-flying-spur',
        'Rolls-Royce Ghost':'rolls-royce-ghost','Cadillac Escalade':'cadillac-escalade',
        'Chevrolet Tahoe':'chevrolet-tahoe','Range Rover':'range-rover','BMW X7':'bmw-x7'
    }.get(model,'toyota-prius-2012')

def seed(db:Session):
    if not db.query(City).first():
        for n,c,d,co,m in CITIES: db.add(City(name=n,unlock_cost=c,demand=d,competition=co,order_multiplier=m,opened_by_default=(n=='New York')))
    if not db.query(VehicleCatalog).first():
        for model,cat,price,val,count,maint,salary,dur in CARS:
            db.add(VehicleCatalog(model=model,category=cat,price=price,order_value=val,orders_per_day=count,maintenance=maint,driver_salary=salary,durability=dur,image_url=f'/cars/{image_slug(model)}.webp',enabled=True))
    else:
        for c in db.query(VehicleCatalog).all():
            if not c.image_url: c.image_url=f'/cars/{image_slug(c.model)}.webp'
    defaults={'coins_per_order':'1','orders_interval_minutes':'60','daily_reward_pool_nano':'0','minimum_withdrawal_nano':'100000000','maximum_withdrawal_nano':'5000000000','daily_withdrawal_limit_nano':'10000000000','maintenance_condition_loss':'1','economy_enabled':'true','premium_price_nano':'0','cosmetic_price_nano':'0'}
    for k,v in defaults.items():
        if not db.get(Setting,k): db.add(Setting(key=k,value=v))
    db.commit()
