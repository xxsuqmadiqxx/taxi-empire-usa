from datetime import datetime, timezone
from sqlalchemy import String, Integer, BigInteger, Boolean, DateTime, ForeignKey, Text, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

def now(): return datetime.now(timezone.utc)

class User(Base):
    __tablename__='users'
    id: Mapped[int]=mapped_column(primary_key=True)
    telegram_id: Mapped[int]=mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str|None]=mapped_column(String(64), nullable=True)
    coins: Mapped[int]=mapped_column(BigInteger, default=1000)
    reward_balance_nano: Mapped[int]=mapped_column(BigInteger, default=0)
    reputation: Mapped[int]=mapped_column(Integer, default=0)
    company_level: Mapped[int]=mapped_column(Integer, default=1)
    city: Mapped[str]=mapped_column(String(64), default='New York')
    is_blocked: Mapped[bool]=mapped_column(Boolean, default=False)
    referral_code: Mapped[str|None]=mapped_column(String(24), unique=True, nullable=True, index=True)
    referred_by_id: Mapped[int|None]=mapped_column(ForeignKey('users.id'), nullable=True, index=True)
    referral_rewarded: Mapped[bool]=mapped_column(Boolean, default=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class VehicleCatalog(Base):
    __tablename__='vehicle_catalog'
    id: Mapped[int]=mapped_column(primary_key=True)
    model: Mapped[str]=mapped_column(String(100), unique=True)
    category: Mapped[str]=mapped_column(String(32))
    price: Mapped[int]=mapped_column(BigInteger)
    order_value: Mapped[int]=mapped_column(Integer)
    orders_per_day: Mapped[int]=mapped_column(Integer)
    maintenance: Mapped[int]=mapped_column(Integer)
    driver_salary: Mapped[int]=mapped_column(Integer)
    durability: Mapped[int]=mapped_column(Integer, default=100)
    image_url: Mapped[str]=mapped_column(Text, default='')
    ton_price_nano: Mapped[int]=mapped_column(BigInteger, default=0)
    enabled: Mapped[bool]=mapped_column(Boolean, default=True)

class City(Base):
    __tablename__='cities'
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(64), unique=True)
    unlock_cost: Mapped[int]=mapped_column(BigInteger)
    demand: Mapped[float]=mapped_column(Numeric(5,2), default=1)
    competition: Mapped[float]=mapped_column(Numeric(5,2), default=1)
    order_multiplier: Mapped[float]=mapped_column(Numeric(5,2), default=1)
    opened_by_default: Mapped[bool]=mapped_column(Boolean, default=False)

class PlayerCity(Base):
    __tablename__='player_cities'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'))
    city_id: Mapped[int]=mapped_column(ForeignKey('cities.id'))
    __table_args__=(UniqueConstraint('user_id','city_id'),)

class Driver(Base):
    __tablename__='drivers'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    name: Mapped[str]=mapped_column(String(80))
    rarity: Mapped[str]=mapped_column(String(20), default='Common')
    rating: Mapped[int]=mapped_column(Integer, default=60)
    level: Mapped[int]=mapped_column(Integer, default=1)
    salary: Mapped[int]=mapped_column(Integer, default=50)
    vehicle_id: Mapped[int|None]=mapped_column(ForeignKey('player_vehicles.id'), nullable=True)

class PlayerVehicle(Base):
    __tablename__='player_vehicles'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    catalog_id: Mapped[int]=mapped_column(ForeignKey('vehicle_catalog.id'))
    level: Mapped[int]=mapped_column(Integer, default=1)
    condition: Mapped[int]=mapped_column(Integer, default=100)
    total_orders: Mapped[int]=mapped_column(Integer, default=0)
    driver_id: Mapped[int|None]=mapped_column(ForeignKey('drivers.id'), nullable=True)
    purchased_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)
    last_order_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), default=now, nullable=True)

class Order(Base):
    __tablename__='orders'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    vehicle_id: Mapped[int]=mapped_column(ForeignKey('player_vehicles.id'))
    city: Mapped[str]=mapped_column(String(64))
    service_type: Mapped[str]=mapped_column(String(32))
    revenue: Mapped[int]=mapped_column(Integer)
    expense: Mapped[int]=mapped_column(Integer)
    profit: Mapped[int]=mapped_column(Integer)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Ledger(Base):
    __tablename__='ledger'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    amount: Mapped[int]=mapped_column(BigInteger)
    balance_after: Mapped[int]=mapped_column(BigInteger)
    reason: Mapped[str]=mapped_column(String(100))
    reference: Mapped[str|None]=mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Payment(Base):
    __tablename__='payments'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    purpose: Mapped[str]=mapped_column(String(40))
    catalog_id: Mapped[int|None]=mapped_column(ForeignKey('vehicle_catalog.id'), nullable=True)
    amount_nano: Mapped[int]=mapped_column(BigInteger)
    payload: Mapped[str]=mapped_column(String(100), unique=True)
    tx_hash: Mapped[str|None]=mapped_column(String(128), unique=True, nullable=True)
    status: Mapped[str]=mapped_column(String(20), default='Pending')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Withdrawal(Base):
    __tablename__='withdrawals'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    address: Mapped[str]=mapped_column(String(128))
    amount_nano: Mapped[int]=mapped_column(BigInteger)
    status: Mapped[str]=mapped_column(String(24), default='Pending')
    tx_hash: Mapped[str|None]=mapped_column(String(128), unique=True, nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Setting(Base):
    __tablename__='settings'
    key: Mapped[str]=mapped_column(String(80), primary_key=True)
    value: Mapped[str]=mapped_column(Text)
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now, onupdate=now)

class AuditLog(Base):
    __tablename__='audit_logs'
    id: Mapped[int]=mapped_column(primary_key=True)
    actor: Mapped[str]=mapped_column(String(80))
    action: Mapped[str]=mapped_column(String(100))
    details: Mapped[str]=mapped_column(Text)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)


class RewardLedger(Base):
    __tablename__='reward_ledger'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    amount_nano: Mapped[int]=mapped_column(BigInteger)
    balance_after_nano: Mapped[int]=mapped_column(BigInteger)
    reason: Mapped[str]=mapped_column(String(120))
    reference: Mapped[str|None]=mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)


class DailyClaim(Base):
    __tablename__='daily_claims'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    day_key: Mapped[str]=mapped_column(String(10), index=True)
    task_code: Mapped[str]=mapped_column(String(40))
    reward: Mapped[int]=mapped_column(Integer)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)
    __table_args__=(UniqueConstraint('user_id','day_key','task_code'),)
