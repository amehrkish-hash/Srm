"""
مدل‌های دیتابیس سامانه هوشمند SRM - پارس فولاد سبزوار
"""

from datetime import datetime, date
from typing import Optional
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date, 
    ForeignKey, Text, Enum as SQLEnum, CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import relationship, declarative_base
import enum

Base = declarative_base()


class User(Base):
    """Authenticated dashboard account; passwords are stored only as salted hashes."""
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin','purchasing','warehouse','viewer')", name="ck_user_role"),)

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="viewer")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class AuditLog(Base):
    """Append-only audit events for security-sensitive actions."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(120), index=True)
    action = Column(String(80), nullable=False)
    details = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class CriticalityLevel(str, enum.Enum):
    CRITICAL = "critical"       # بحرانی - توقف تولید
    HIGH = "high"               # بالا
    MEDIUM = "medium"           # متوسط
    LOW = "low"                 # معمولی


class PartCategory(str, enum.Enum):
    MECHANICAL = "mechanical"           # مکانیکی
    ELECTRICAL = "electrical"           # برقی
    HYDRAULIC = "hydraulic"             # هیدرولیک
    REFRACTORY = "refractory"           # نسوز
    CONSUMABLE = "consumable"           # مصرفی
    INSTRUMENT = "instrument"           # ابزاردقیق
    OTHER = "other"


class OrderStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"
    APPROVED = "approved"
    ORDERED = "ordered"
    PARTIAL = "partial"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    name_en = Column(String(200))
    contact_person = Column(String(100))
    phone = Column(String(50))
    email = Column(String(100))
    address = Column(Text)
    city = Column(String(100))
    rating = Column(Float, default=3.0)              # امتیاز کلی ۱ تا ۵
    on_time_delivery_rate = Column(Float, default=80.0)  # درصد تحویل به موقع
    quality_score = Column(Float, default=80.0)
    price_competitiveness = Column(Float, default=70.0)
    lead_time_days = Column(Integer, default=14)     # زمان تحویل متوسط
    is_active = Column(Boolean, default=True)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    parts = relationship("Part", back_populates="preferred_supplier")
    orders = relationship("PurchaseOrder", back_populates="supplier")


class Part(Base):
    __tablename__ = "parts"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(300), nullable=False)
    name_en = Column(String(300))
    description = Column(Text)
    category = Column(SQLEnum(PartCategory), default=PartCategory.MECHANICAL)
    criticality = Column(SQLEnum(CriticalityLevel), default=CriticalityLevel.MEDIUM)
    
    # موجودی
    unit = Column(String(20), default="عدد")          # واحد اندازه‌گیری
    current_stock = Column(Float, default=0.0)
    min_stock = Column(Float, default=0.0)            # حداقل موجودی (نقطه سفارش دستی)
    max_stock = Column(Float, default=0.0)
    reorder_point = Column(Float, default=0.0)        # نقطه سفارش محاسبه‌شده
    safety_stock = Column(Float, default=0.0)
    economic_order_qty = Column(Float, default=0.0)   # EOQ
    
    # مصرف
    avg_daily_consumption = Column(Float, default=0.0)
    avg_monthly_consumption = Column(Float, default=0.0)
    
    # تأمین
    preferred_supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    unit_price = Column(Float, default=0.0)
    currency = Column(String(10), default="IRR")
    lead_time_days = Column(Integer, default=14)
    
    # ریسک توقف
    production_impact_score = Column(Integer, default=5)  # ۱ تا ۱۰ (۱۰ = توقف کامل خط)
    is_single_source = Column(Boolean, default=False)     # فقط یک تأمین‌کننده
    last_stockout_date = Column(Date, nullable=True)
    stockout_count_12m = Column(Integer, default=0)
    
    location = Column(String(100))                    # محل انبار
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    preferred_supplier = relationship("Supplier", back_populates="parts")
    stock_movements = relationship("StockMovement", back_populates="part")
    order_items = relationship("PurchaseOrderItem", back_populates="part")


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id = Column(Integer, primary_key=True, index=True)
    part_id = Column(Integer, ForeignKey("parts.id"), nullable=False)
    movement_type = Column(String(20))                # in / out / adjust
    quantity = Column(Float, nullable=False)
    balance_after = Column(Float)
    reference = Column(String(100))                   # شماره حواله / فاکتور
    reason = Column(String(200))
    movement_date = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100))

    part = relationship("Part", back_populates="stock_movements")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    status = Column(SQLEnum(OrderStatus), default=OrderStatus.DRAFT)
    order_date = Column(Date, default=date.today)
    expected_delivery = Column(Date)
    actual_delivery = Column(Date, nullable=True)
    total_amount = Column(Float, default=0.0)
    currency = Column(String(10), default="IRR")
    notes = Column(Text)
    created_by = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier = relationship("Supplier", back_populates="orders")
    items = relationship("PurchaseOrderItem", back_populates="order")


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("purchase_orders.id"))
    part_id = Column(Integer, ForeignKey("parts.id"))
    quantity = Column(Float, nullable=False)
    unit_price = Column(Float)
    total_price = Column(Float)
    received_qty = Column(Float, default=0.0)

    order = relationship("PurchaseOrder", back_populates="items")
    part = relationship("Part", back_populates="order_items")


class AgentConversation(Base):
    """حافظه مکالمات مدیر با ایجنت"""
    __tablename__ = "agent_conversations"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(100), index=True)
    role = Column(String(20))                         # user / assistant / system
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class LoginAttempt(Base):
    """Persistent failed-login tracking for basic brute-force throttling."""
    __tablename__ = "login_attempts"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(120), nullable=False, index=True)
    succeeded = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
