"""
ابزارهای هوشمند SRM برای ایجنت
این ابزارها به LangChain/LangGraph وصل می‌شوند
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
import pandas as pd

from app.database.connection import get_db
from app.database.models import (
    Part, Supplier, StockMovement, PurchaseOrder, PurchaseOrderItem,
    CriticalityLevel, OrderStatus
)


# ============================================================
# ۱. وضعیت موجودی و هشدارها
# ============================================================

def get_inventory_status(
    criticality: Optional[str] = None,
    only_below_reorder: bool = False,
    limit: int = 50
) -> str:
    """
    وضعیت موجودی انبار را برمی‌گرداند.
    می‌تواند فقط قطعات زیر نقطه سفارش یا بر اساس سطح بحرانی فیلتر کند.
    """
    with get_db() as db:
        query = db.query(Part).filter(Part.is_active == True)

        if criticality:
            try:
                crit = CriticalityLevel(criticality.lower())
                query = query.filter(Part.criticality == crit)
            except ValueError:
                return "سطح بحرانی نامعتبر است؛ یکی از critical, high, medium, low را وارد کنید."
        if only_below_reorder:
            # Apply the filter in SQL before limit; otherwise high-stock rows can hide alerts.
            query = query.filter(Part.current_stock <= Part.reorder_point)
        parts = query.order_by(Part.production_impact_score.desc()).limit(max(1, min(int(limit), 500))).all()

        if not parts:
            return "هیچ قطعه‌ای یافت نشد."

        rows = []
        alerts = []
        for p in parts:
            status = "✅ عادی"
            if p.current_stock <= 0:
                status = "🔴 تمام شده"
                alerts.append(p)
            elif p.current_stock <= p.reorder_point:
                status = "🟠 زیر نقطه سفارش"
                alerts.append(p)
            elif p.current_stock <= p.min_stock:
                status = "🟡 نزدیک حداقل"

            rows.append({
                "کد": p.code,
                "نام": p.name,
                "موجودی": f"{p.current_stock:.1f} {p.unit}",
                "نقطه سفارش": f"{p.reorder_point:.1f}",
                "وضعیت": status,
                "بحرانی بودن": p.criticality.value,
                "تأثیر توقف": p.production_impact_score
            })

        if not rows:
            return "همه قطعات در وضعیت مطلوب هستند. هیچ موردی زیر نقطه سفارش نیست."

        df = pd.DataFrame(rows)
        result = f"📊 وضعیت موجودی ({len(rows)} مورد):\n\n"
        result += df.to_string(index=False)
        
        if alerts:
            result += f"\n\n⚠️ تعداد {len(alerts)} قطعه نیاز به توجه فوری دارند."
        
        return result


def get_critical_parts_at_risk() -> str:
    """
    قطعات بحرانی که موجودی‌شان زیر نقطه سفارش است یا ریسک توقف تولید دارند را شناسایی می‌کند.
    """
    with get_db() as db:
        parts = db.query(Part).filter(
            Part.is_active == True,
            Part.criticality.in_([CriticalityLevel.CRITICAL, CriticalityLevel.HIGH]),
            Part.current_stock <= Part.reorder_point
        ).order_by(Part.production_impact_score.desc()).all()

        if not parts:
            return "✅ هیچ قطعه بحرانی در وضعیت ریسک نیست. وضعیت مطلوب است."

        result = f"🚨 {len(parts)} قطعه بحرانی در وضعیت ریسک توقف تولید:\n\n"
        
        for i, p in enumerate(parts, 1):
            days_left = (max(0.0, p.current_stock) / p.avg_daily_consumption) if p.avg_daily_consumption and p.avg_daily_consumption > 0 else None
            supplier_name = p.preferred_supplier.name if p.preferred_supplier else "نامشخص"
            
            result += f"{i}. **{p.name}** ({p.code})\n"
            result += f"   - موجودی فعلی: {p.current_stock:.1f} {p.unit}\n"
            result += f"   - نقطه سفارش: {p.reorder_point:.1f}\n"
            days_left_text = f"{days_left:.1f} روز" if days_left is not None else "مصرف روزانه ثبت نشده"
            result += f"   - روزهای باقی‌مانده تقریبی: {days_left_text}\n"
            result += f"   - تأمین‌کننده پیشنهادی: {supplier_name}\n"
            result += f"   - زمان تحویل: {p.lead_time_days} روز\n"
            result += f"   - امتیاز تأثیر توقف: {p.production_impact_score}/10\n"
            if p.is_single_source:
                result += f"   - ⚠️ منبع تأمین واحد (ریسک بالا)\n"
            result += "\n"

        return result


# ============================================================
# ۲. محاسبه نقطه سفارش
# ============================================================

def calculate_reorder_point(
    part_code: str,
    safety_days: int = 7,
    update_db: bool = False
) -> str:
    """
    نقطه سفارش را بر اساس فرمول کلاسیک محاسبه می‌کند:
    ROP = (متوسط مصرف روزانه × زمان تحویل) + موجودی ایمنی
    """
    if not isinstance(safety_days, int) or not 0 <= safety_days <= 365:
        return "تعداد روزهای موجودی ایمنی باید عدد صحیحی بین ۰ تا ۳۶۵ باشد."
    part_code = (part_code or "").strip()
    if not part_code:
        return "کد قطعه الزامی است."
    with get_db() as db:
        part = db.query(Part).filter(Part.code == part_code).first()
        if not part:
            return f"❌ قطعه‌ای با کد {part_code} یافت نشد."

        daily = part.avg_daily_consumption or 0
        lead = part.lead_time_days or 14
        safety_stock = daily * safety_days
        rop = (daily * lead) + safety_stock

        result = f"📐 محاسبه نقطه سفارش برای **{part.name}** ({part.code}):\n\n"
        result += f"- متوسط مصرف روزانه: {daily:.2f} {part.unit}\n"
        result += f"- زمان تحویل (Lead Time): {lead} روز\n"
        result += f"- موجودی ایمنی ({safety_days} روز): {safety_stock:.2f}\n"
        result += f"- **نقطه سفارش پیشنهادی: {rop:.2f} {part.unit}**\n"
        result += f"- موجودی فعلی: {part.current_stock:.2f}\n"
        result += f"- وضعیت: {'🟠 نیاز به سفارش' if part.current_stock <= rop else '✅ کافی'}\n"

        if update_db:
            part.reorder_point = rop
            part.safety_stock = safety_stock
            db.commit()
            result += "\n✅ مقدار نقطه سفارش در دیتابیس به‌روز شد."

        return result


def recalculate_all_reorder_points(safety_days: int = 7) -> str:
    """محاسبه مجدد نقطه سفارش برای همه قطعات فعال"""
    if not isinstance(safety_days, int) or not 0 <= safety_days <= 365:
        return "تعداد روزهای موجودی ایمنی باید عدد صحیحی بین ۰ تا ۳۶۵ باشد."
    with get_db() as db:
        parts = db.query(Part).filter(Part.is_active == True).all()
        updated = 0
        for p in parts:
            daily = p.avg_daily_consumption or 0
            lead = p.lead_time_days or 14
            p.safety_stock = daily * safety_days
            p.reorder_point = (daily * lead) + p.safety_stock
            updated += 1
        db.commit()
        return f"✅ نقطه سفارش {updated} قطعه با موفقیت recalculate شد (ایمنی: {safety_days} روز)."


# ============================================================
# ۳. پیشنهاد خرید هوشمند
# ============================================================

def suggest_purchase(
    only_critical: bool = True,
    top_n: int = 10
) -> str:
    """
    لیست پیشنهاد خرید هوشمند بر اساس اولویت ریسک توقف تولید.
    """
    if not isinstance(top_n, int) or not 1 <= top_n <= 50:
        return "تعداد پیشنهادها باید عدد صحیحی بین ۱ تا ۵۰ باشد."
    with get_db() as db:
        query = db.query(Part).filter(
            Part.is_active == True,
            Part.current_stock <= Part.reorder_point
        )
        if only_critical:
            query = query.filter(
                Part.criticality.in_([CriticalityLevel.CRITICAL, CriticalityLevel.HIGH])
            )

        parts = query.order_by(Part.production_impact_score.desc()).limit(top_n).all()

        if not parts:
            return "✅ هیچ نیاز فوری به خرید وجود ندارد. موجودی‌ها در وضعیت مطلوب هستند."

        result = f"🛒 پیشنهاد خرید هوشمند (اولویت‌بندی شده بر اساس ریسک توقف):\n\n"
        
        totals_by_currency = {}
        for i, p in enumerate(parts, 1):
            # مقدار پیشنهادی: تا رسیدن به حداکثر یا ۲ برابر نقطه سفارش
            target = max(p.max_stock, p.reorder_point * 2)
            qty = max(target - p.current_stock, p.economic_order_qty or (p.reorder_point * 1.5))
            qty = round(qty, 1)
            cost = qty * (p.unit_price or 0)
            currency = (p.currency or "نامشخص").upper()
            totals_by_currency[currency] = totals_by_currency.get(currency, 0) + cost

            supplier = p.preferred_supplier.name if p.preferred_supplier else "تعیین نشده"
            lead = p.lead_time_days or 14

            result += f"{i}. **{p.name}** (`{p.code}`)\n"
            result += f"   - موجودی فعلی: {p.current_stock:.1f} | نقطه سفارش: {p.reorder_point:.1f}\n"
            result += f"   - مقدار پیشنهادی خرید: **{qty} {p.unit}**\n"
            result += f"   - تأمین‌کننده: {supplier} (تحویل حدودی {lead} روز)\n"
            result += f"   - برآورد هزینه: {cost:,.0f} ریال\n"
            result += f"   - دلیل اولویت: تأثیر توقف {p.production_impact_score}/10 | سطح {p.criticality.value}\n\n"

        result += "💰 **جمع برآورد هزینه به تفکیک ارز:**\\n"
        for currency, total in sorted(totals_by_currency.items()):
            result += f"- {currency}: {total:,.0f}\\n"
        return result


# ============================================================
# ۴. تحلیل تأمین‌کننده
# ============================================================

def get_supplier_performance(supplier_code: Optional[str] = None) -> str:
    """تحلیل عملکرد تأمین‌کنندگان"""
    with get_db() as db:
        if supplier_code:
            suppliers = db.query(Supplier).filter(Supplier.code == supplier_code).all()
        else:
            suppliers = db.query(Supplier).filter(Supplier.is_active == True).order_by(Supplier.rating.desc()).all()

        if not suppliers:
            return "تأمین‌کننده‌ای یافت نشد."

        result = "🏅 عملکرد تأمین‌کنندگان:\n\n"
        for s in suppliers:
            parts_count = db.query(Part).filter(Part.preferred_supplier_id == s.id).count()
            result += f"**{s.name}** (`{s.code}`)\n"
            result += f"  - امتیاز کلی: {s.rating:.1f}/5\n"
            result += f"  - تحویل به موقع: {s.on_time_delivery_rate:.0f}%\n"
            result += f"  - کیفیت: {s.quality_score:.0f}%\n"
            result += f"  - رقابت‌پذیری قیمت: {s.price_competitiveness:.0f}%\n"
            result += f"  - زمان تحویل متوسط: {s.lead_time_days} روز\n"
            result += f"  - تعداد قطعات مرتبط: {parts_count}\n"
            result += f"  - شهر: {s.city}\n\n"

        return result


# ============================================================
# ۵. جستجوی قطعه
# ============================================================

def search_part(query: str) -> str:
    """جستجوی قطعه بر اساس کد یا نام"""
    with get_db() as db:
        parts = db.query(Part).filter(
            Part.is_active == True,
            or_(
                Part.code.ilike(f"%{query}%"),
                Part.name.ilike(f"%{query}%"),
                Part.name_en.ilike(f"%{query}%")
            )
        ).limit(15).all()

        if not parts:
            return f"هیچ قطعه‌ای با عبارت «{query}» یافت نشد."

        result = f"🔍 نتایج جستجو برای «{query}» ({len(parts)} مورد):\n\n"
        for p in parts:
            result += f"- **{p.name}** (`{p.code}`)\n"
            result += f"  موجودی: {p.current_stock:.1f} {p.unit} | نقطه سفارش: {p.reorder_point:.1f} | "
            result += f"سطح: {p.criticality.value} | تأثیر: {p.production_impact_score}/10\n\n"
        return result


# ============================================================
# ۶. داشبورد خلاصه مدیریتی
# ============================================================

def get_management_summary() -> str:
    """خلاصه اجرایی برای مدیر بازرگانی"""
    with get_db() as db:
        total_parts = db.query(Part).filter(Part.is_active == True).count()
        
        critical_at_risk = db.query(Part).filter(
            Part.is_active == True,
            Part.criticality == CriticalityLevel.CRITICAL,
            Part.current_stock <= Part.reorder_point
        ).count()

        high_at_risk = db.query(Part).filter(
            Part.is_active == True,
            Part.criticality == CriticalityLevel.HIGH,
            Part.current_stock <= Part.reorder_point
        ).count()

        below_rop = db.query(Part).filter(
            Part.is_active == True,
            Part.current_stock <= Part.reorder_point
        ).count()

        zero_stock = db.query(Part).filter(
            Part.is_active == True,
            Part.current_stock <= 0
        ).count()

        single_source_critical = db.query(Part).filter(
            Part.is_active == True,
            Part.criticality == CriticalityLevel.CRITICAL,
            Part.is_single_source == True
        ).count()

        # Values in different currencies must not be added without an exchange rate.
        currency_rows = db.query(Part.currency, func.sum(Part.current_stock * Part.unit_price)).filter(
            Part.is_active == True
        ).group_by(Part.currency).all()

        result = f"""
📌 **خلاصه مدیریتی سامانه SRM - پارس فولاد سبزوار**
تاریخ: {datetime.now().strftime('%Y-%m-%d %H:%M')}

🔢 آمار کلی:
- تعداد کل قطعات فعال: {total_parts}
- ارزش تقریبی موجودی به تفکیک ارز:\n{chr(10).join(f'  - {currency or "نامشخص"}: {amount or 0:,.0f}' for currency, amount in currency_rows)}

⚠️ وضعیت ریسک:
- قطعات بحرانی زیر نقطه سفارش: **{critical_at_risk}** مورد
- قطعات با اهمیت بالا زیر نقطه سفارش: **{high_at_risk}** مورد
- کل قطعات زیر نقطه سفارش: {below_rop} مورد
- قطعات با موجودی صفر: {zero_stock} مورد
- قطعات بحرانی با منبع تأمین واحد: {single_source_critical} مورد

{"🟢 وضعیت کلی: مطلوب" if critical_at_risk == 0 else "🔴 وضعیت کلی: نیاز به اقدام فوری"}
"""
        return result.strip()


# ============================================================
# لیست ابزارها برای LangChain
# ============================================================

try:
    from langchain_core.tools import tool
except ImportError:  # allows data-backed demo mode without LangChain installed
    def tool(func):
        return func

@tool
def tool_get_inventory_status(criticality: str = "", only_below_reorder: bool = False) -> str:
    """وضعیت موجودی انبار را نشان می‌دهد. criticality می‌تواند critical, high, medium, low باشد."""
    return get_inventory_status(criticality or None, only_below_reorder)

@tool
def tool_get_critical_parts_at_risk() -> str:
    """لیست قطعات بحرانی که ریسک توقف تولید دارند را برمی‌گرداند."""
    return get_critical_parts_at_risk()

@tool
def tool_calculate_reorder_point(part_code: str, safety_days: int = 7) -> str:
    """نقطه سفارش یک قطعه را محاسبه می‌کند. کد قطعه را وارد کنید."""
    return calculate_reorder_point(part_code, safety_days, update_db=False)

@tool
def tool_suggest_purchase(only_critical: bool = True, top_n: int = 10) -> str:
    """پیشنهاد خرید هوشمند اولویت‌بندی شده بر اساس ریسک توقف تولید."""
    return suggest_purchase(only_critical, top_n)

@tool
def tool_get_supplier_performance(supplier_code: str = "") -> str:
    """عملکرد تأمین‌کنندگان را تحلیل می‌کند. اگر کد ندهید همه را نشان می‌دهد."""
    return get_supplier_performance(supplier_code or None)

@tool
def tool_search_part(query: str) -> str:
    """جستجوی قطعه بر اساس کد یا نام فارسی/انگلیسی."""
    return search_part(query)

@tool
def tool_get_management_summary() -> str:
    """خلاصه اجرایی و داشبورد مدیریتی برای مدیر بازرگانی."""
    return get_management_summary()

@tool
def tool_recalculate_all_rop(safety_days: int = 7) -> str:
    """محاسبه مجدد نقطه سفارش همه قطعات."""
    return recalculate_all_reorder_points(safety_days)


# لیست نهایی ابزارها
SRM_TOOLS = [
    tool_get_inventory_status,
    tool_get_critical_parts_at_risk,
    tool_calculate_reorder_point,
    tool_suggest_purchase,
    tool_get_supplier_performance,
    tool_search_part,
    tool_get_management_summary,
    # Mutating bulk recalculation is intentionally excluded from LLM tools.
]
