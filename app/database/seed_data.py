"""
داده‌های نمونه واقعی‌گونه برای شرکت فولادسازی
قطعات مکانیکی، برقی، هیدرولیک، نسوز و مصرفی
"""

from datetime import datetime, date, timedelta
from sqlalchemy.orm import Session
from .models import (
    Supplier, Part, StockMovement, PurchaseOrder, PurchaseOrderItem,
    CriticalityLevel, PartCategory, OrderStatus
)
from .connection import init_db, get_db


def seed_all():
    init_db()
    with get_db() as db:
        # پاک کردن داده‌های قبلی (برای تست)
        db.query(PurchaseOrderItem).delete()
        db.query(PurchaseOrder).delete()
        db.query(StockMovement).delete()
        db.query(Part).delete()
        db.query(Supplier).delete()
        db.commit()

        # ===================== تأمین‌کنندگان =====================
        suppliers = [
            Supplier(
                code="SUP-001", name="شرکت یاتاقان ایران", name_en="Iran Bearing Co",
                contact_person="مهندس رضایی", phone="021-88776655",
                city="تهران", rating=4.5, on_time_delivery_rate=92.0,
                quality_score=95.0, price_competitiveness=75.0, lead_time_days=10
            ),
            Supplier(
                code="SUP-002", name="صنایع هیدرولیک پارس", name_en="Pars Hydraulic",
                contact_person="آقای کریمی", phone="031-33445566",
                city="اصفهان", rating=4.2, on_time_delivery_rate=88.0,
                quality_score=90.0, price_competitiveness=80.0, lead_time_days=12
            ),
            Supplier(
                code="SUP-003", name="الکتروموتور شرق", name_en="East Electromotor",
                contact_person="مهندس نوری", phone="051-31234567",
                city="مشهد", rating=4.0, on_time_delivery_rate=85.0,
                quality_score=88.0, price_competitiveness=85.0, lead_time_days=15
            ),
            Supplier(
                code="SUP-004", name="نسوز آذر", name_en="Azar Refractory",
                contact_person="دکتر حسینی", phone="021-44556677",
                city="تهران", rating=4.7, on_time_delivery_rate=95.0,
                quality_score=97.0, price_competitiveness=70.0, lead_time_days=21
            ),
            Supplier(
                code="SUP-005", name="تجهیزات صنعتی سبزوار", name_en="Sabzevar Industrial",
                contact_person="آقای محمدی", phone="051-44223344",
                city="سبزوار", rating=3.8, on_time_delivery_rate=78.0,
                quality_score=82.0, price_competitiveness=90.0, lead_time_days=7
            ),
            Supplier(
                code="SUP-006", name="واردات قطعات آلمانی (نماینده)", name_en="German Parts Agent",
                contact_person="خانم احمدی", phone="021-88889900",
                city="تهران", rating=4.8, on_time_delivery_rate=70.0,
                quality_score=98.0, price_competitiveness=55.0, lead_time_days=45
            ),
        ]
        db.add_all(suppliers)
        db.commit()

        # دریافت idها
        sup_map = {s.code: s.id for s in db.query(Supplier).all()}

        # ===================== قطعات =====================
        parts_data = [
            # --- قطعات بحرانی توقف تولید ---
            {
                "code": "BRG-6220", "name": "یاتاقان غلتکی ۶۲۲۰", "name_en": "Roller Bearing 6220",
                "category": PartCategory.MECHANICAL, "criticality": CriticalityLevel.CRITICAL,
                "unit": "عدد", "current_stock": 4, "min_stock": 6, "max_stock": 20,
                "avg_daily_consumption": 0.15, "avg_monthly_consumption": 4.5,
                "preferred_supplier_id": sup_map["SUP-001"], "unit_price": 18500000,
                "lead_time_days": 10, "production_impact_score": 10,
                "is_single_source": False, "location": "انبار A - قفسه ۱۲"
            },
            {
                "code": "MTR-55KW", "name": "الکتروموتور ۵۵ کیلووات", "name_en": "Electric Motor 55kW",
                "category": PartCategory.ELECTRICAL, "criticality": CriticalityLevel.CRITICAL,
                "unit": "عدد", "current_stock": 1, "min_stock": 2, "max_stock": 4,
                "avg_daily_consumption": 0.02, "avg_monthly_consumption": 0.6,
                "preferred_supplier_id": sup_map["SUP-003"], "unit_price": 420000000,
                "lead_time_days": 15, "production_impact_score": 10,
                "is_single_source": True, "location": "انبار برق"
            },
            {
                "code": "HYD-PMP-250", "name": "پمپ هیدرولیک ۲۵۰ بار", "name_en": "Hydraulic Pump 250bar",
                "category": PartCategory.HYDRAULIC, "criticality": CriticalityLevel.CRITICAL,
                "unit": "عدد", "current_stock": 2, "min_stock": 3, "max_stock": 6,
                "avg_daily_consumption": 0.03, "avg_monthly_consumption": 0.9,
                "preferred_supplier_id": sup_map["SUP-002"], "unit_price": 95000000,
                "lead_time_days": 12, "production_impact_score": 9,
                "is_single_source": False, "location": "انبار هیدرولیک"
            },
            {
                "code": "REF-BRK-300", "name": "آجر نسوز کوره ۳۰۰", "name_en": "Furnace Brick 300",
                "category": PartCategory.REFRACTORY, "criticality": CriticalityLevel.CRITICAL,
                "unit": "عدد", "current_stock": 850, "min_stock": 1200, "max_stock": 3000,
                "avg_daily_consumption": 25, "avg_monthly_consumption": 750,
                "preferred_supplier_id": sup_map["SUP-004"], "unit_price": 185000,
                "lead_time_days": 21, "production_impact_score": 10,
                "is_single_source": False, "location": "انبار نسوز"
            },
            {
                "code": "ENC-ROT-01", "name": "انکودر دور موتور اصلی", "name_en": "Main Motor Encoder",
                "category": PartCategory.INSTRUMENT, "criticality": CriticalityLevel.CRITICAL,
                "unit": "عدد", "current_stock": 1, "min_stock": 2, "max_stock": 5,
                "avg_daily_consumption": 0.01, "avg_monthly_consumption": 0.3,
                "preferred_supplier_id": sup_map["SUP-006"], "unit_price": 125000000,
                "lead_time_days": 45, "production_impact_score": 9,
                "is_single_source": True, "location": "انبار ابزاردقیق"
            },

            # --- قطعات با اهمیت بالا ---
            {
                "code": "BRG-22216", "name": "یاتاقان کروی ۲۲۲۱۶", "name_en": "Spherical Bearing 22216",
                "category": PartCategory.MECHANICAL, "criticality": CriticalityLevel.HIGH,
                "unit": "عدد", "current_stock": 8, "min_stock": 10, "max_stock": 30,
                "avg_daily_consumption": 0.2, "avg_monthly_consumption": 6,
                "preferred_supplier_id": sup_map["SUP-001"], "unit_price": 12500000,
                "lead_time_days": 10, "production_impact_score": 7,
                "location": "انبار A - قفسه ۸"
            },
            {
                "code": "HYD-VLV-34", "name": "شیر هیدرولیک ۳/۴", "name_en": "Hydraulic Valve 3/4",
                "category": PartCategory.HYDRAULIC, "criticality": CriticalityLevel.HIGH,
                "unit": "عدد", "current_stock": 12, "min_stock": 15, "max_stock": 40,
                "avg_daily_consumption": 0.25, "avg_monthly_consumption": 7.5,
                "preferred_supplier_id": sup_map["SUP-002"], "unit_price": 8750000,
                "lead_time_days": 12, "production_impact_score": 6,
                "location": "انبار هیدرولیک"
            },
            {
                "code": "CBL-PWR-95", "name": "کابل قدرت ۹۵ میلیمتر", "name_en": "Power Cable 95mm",
                "category": PartCategory.ELECTRICAL, "criticality": CriticalityLevel.HIGH,
                "unit": "متر", "current_stock": 180, "min_stock": 200, "max_stock": 500,
                "avg_daily_consumption": 3.5, "avg_monthly_consumption": 105,
                "preferred_supplier_id": sup_map["SUP-005"], "unit_price": 1250000,
                "lead_time_days": 7, "production_impact_score": 6,
                "location": "انبار برق"
            },

            # --- قطعات معمولی ---
            {
                "code": "FLT-HYD-10", "name": "فیلتر هیدرولیک ۱۰ میکرون", "name_en": "Hydraulic Filter 10μ",
                "category": PartCategory.CONSUMABLE, "criticality": CriticalityLevel.MEDIUM,
                "unit": "عدد", "current_stock": 45, "min_stock": 30, "max_stock": 100,
                "avg_daily_consumption": 1.2, "avg_monthly_consumption": 36,
                "preferred_supplier_id": sup_map["SUP-002"], "unit_price": 1850000,
                "lead_time_days": 7, "production_impact_score": 3,
                "location": "انبار مصرفی"
            },
            {
                "code": "GRS-EP2", "name": "گریس EP2 صنعتی", "name_en": "Industrial Grease EP2",
                "category": PartCategory.CONSUMABLE, "criticality": CriticalityLevel.LOW,
                "unit": "کیلوگرم", "current_stock": 120, "min_stock": 50, "max_stock": 200,
                "avg_daily_consumption": 2.0, "avg_monthly_consumption": 60,
                "preferred_supplier_id": sup_map["SUP-005"], "unit_price": 450000,
                "lead_time_days": 5, "production_impact_score": 2,
                "location": "انبار مصرفی"
            },
            {
                "code": "BLT-V13", "name": "تسمه وی ۱۳", "name_en": "V-Belt 13",
                "category": PartCategory.MECHANICAL, "criticality": CriticalityLevel.MEDIUM,
                "unit": "عدد", "current_stock": 28, "min_stock": 20, "max_stock": 60,
                "avg_daily_consumption": 0.4, "avg_monthly_consumption": 12,
                "preferred_supplier_id": sup_map["SUP-005"], "unit_price": 950000,
                "lead_time_days": 5, "production_impact_score": 4,
                "location": "انبار A - قفسه ۳"
            },
            {
                "code": "OIL-HYD-46", "name": "روغن هیدرولیک ۴۶", "name_en": "Hydraulic Oil 46",
                "category": PartCategory.CONSUMABLE, "criticality": CriticalityLevel.MEDIUM,
                "unit": "لیتر", "current_stock": 850, "min_stock": 400, "max_stock": 1500,
                "avg_daily_consumption": 15, "avg_monthly_consumption": 450,
                "preferred_supplier_id": sup_map["SUP-005"], "unit_price": 185000,
                "lead_time_days": 5, "production_impact_score": 3,
                "location": "انبار روغن"
            },
            {
                "code": "SEN-TEMP-K", "name": "سنسور دمای ترموکوپل K", "name_en": "Thermocouple K",
                "category": PartCategory.INSTRUMENT, "criticality": CriticalityLevel.HIGH,
                "unit": "عدد", "current_stock": 9, "min_stock": 12, "max_stock": 30,
                "avg_daily_consumption": 0.15, "avg_monthly_consumption": 4.5,
                "preferred_supplier_id": sup_map["SUP-006"], "unit_price": 4500000,
                "lead_time_days": 30, "production_impact_score": 5,
                "location": "انبار ابزاردقیق"
            },
            {
                "code": "BRG-NU322", "name": "یاتاقان استوانه‌ای NU322", "name_en": "Cylindrical Bearing NU322",
                "category": PartCategory.MECHANICAL, "criticality": CriticalityLevel.HIGH,
                "unit": "عدد", "current_stock": 3, "min_stock": 5, "max_stock": 15,
                "avg_daily_consumption": 0.08, "avg_monthly_consumption": 2.4,
                "preferred_supplier_id": sup_map["SUP-001"], "unit_price": 28500000,
                "lead_time_days": 10, "production_impact_score": 8,
                "location": "انبار A - قفسه ۱۵"
            },
            {
                "code": "COU-FLEX-50", "name": "کوپلینگ انعطاف‌پذیر ۵۰", "name_en": "Flexible Coupling 50",
                "category": PartCategory.MECHANICAL, "criticality": CriticalityLevel.MEDIUM,
                "unit": "عدد", "current_stock": 6, "min_stock": 4, "max_stock": 12,
                "avg_daily_consumption": 0.05, "avg_monthly_consumption": 1.5,
                "preferred_supplier_id": sup_map["SUP-005"], "unit_price": 12500000,
                "lead_time_days": 7, "production_impact_score": 4,
                "location": "انبار A"
            },
        ]

        parts = []
        for p in parts_data:
            part = Part(**p)
            # محاسبه اولیه نقطه سفارش
            part.safety_stock = part.avg_daily_consumption * 7  # یک هفته ایمنی
            part.reorder_point = (part.avg_daily_consumption * part.lead_time_days) + part.safety_stock
            parts.append(part)

        db.add_all(parts)
        db.commit()

        print(f"✅ {len(suppliers)} تأمین‌کننده و {len(parts)} قطعه با موفقیت اضافه شد.")
        print("✅ داده‌های نمونه آماده است.")


if __name__ == "__main__":
    seed_all()
