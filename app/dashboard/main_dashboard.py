"""
داشبورد مدیریتی + دستیار هوشمند
شرکت پارس فولاد سبزوار
"""

import streamlit as st
import os
import sys
from pathlib import Path
from datetime import datetime
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

# اضافه کردن مسیر پروژه
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from app.database.connection import init_db, get_db
from app.database.models import Part, Supplier, CriticalityLevel
from app.database.seed_data import seed_all
from app.tools.srm_tools import (
    get_management_summary,
    get_critical_parts_at_risk,
    suggest_purchase,
    get_inventory_status
)
from app.agent.srm_agent import SRMAgent

# ============================================================
# تنظیمات صفحه
# ============================================================

st.set_page_config(
    page_title="دستیار هوشمند بازرگانی | پارس فولاد سبزوار",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded"
)

# استایل سفارشی
st.markdown("""
<style>
    .main-header {
        font-size: 1.8rem;
        font-weight: 700;
        color: #1e3a5f;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        color: #5a6a7a;
        font-size: 1rem;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #1e3a5f 0%, #2c5282 100%);
        padding: 1.2rem;
        border-radius: 12px;
        color: white;
        text-align: center;
    }
    .stChatMessage {
        direction: rtl;
        text-align: right;
    }
</style>
""", unsafe_allow_html=True)


# ============================================================
# مقداردهی اولیه
# ============================================================

@st.cache_resource
def init_system():
    init_db()
    # اگر دیتابیس خالی باشد، داده نمونه بریز
    with get_db() as db:
        count = db.query(Part).count()
        if count == 0:
            seed_all()
    return True

init_system()

@st.cache_resource
def get_agent():
    return SRMAgent()

agent = get_agent()


# ============================================================
# سایدبار
# ============================================================

with st.sidebar:
    st.image("https://img.icons8.com/color/96/factory.png", width=70)
    st.title("پارس فولاد سبزوار")
    st.caption("دستیار هوشمند بازرگانی")
    
    st.divider()
    
    page = st.radio(
        "منو",
        ["🏠 داشبورد مدیریتی", "🤖 گفتگو با ایجنت", "📦 موجودی و هشدارها", "🛒 پیشنهاد خرید", "🏅 تأمین‌کنندگان"],
        label_visibility="collapsed"
    )
    
    st.divider()
    st.caption(f"آخرین به‌روزرسانی: {datetime.now().strftime('%H:%M')}")
    
    if st.button("🔄 بارگذاری مجدد داده‌ها"):
        st.cache_resource.clear()
        st.rerun()


# ============================================================
# صفحه داشبورد مدیریتی
# ============================================================

if page == "🏠 داشبورد مدیریتی":
    st.markdown('<div class="main-header">📊 داشبورد مدیریتی بازرگانی</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">نمای کلی وضعیت موجودی، ریسک توقف و عملکرد تأمین</div>', unsafe_allow_html=True)

    # KPIها
    with get_db() as db:
        total_parts = db.query(Part).filter(Part.is_active == True).count()
        critical_risk = db.query(Part).filter(
            Part.is_active == True,
            Part.criticality == CriticalityLevel.CRITICAL,
            Part.current_stock <= Part.reorder_point
        ).count()
        high_risk = db.query(Part).filter(
            Part.is_active == True,
            Part.criticality == CriticalityLevel.HIGH,
            Part.current_stock <= Part.reorder_point
        ).count()
        zero_stock = db.query(Part).filter(Part.is_active == True, Part.current_stock <= 0).count()
        below_rop = db.query(Part).filter(
            Part.is_active == True,
            Part.current_stock <= Part.reorder_point
        ).count()

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("کل قطعات", total_parts)
    col2.metric("بحرانی در ریسک", critical_risk, delta=None if critical_risk == 0 else f"{critical_risk} مورد", delta_color="inverse")
    col3.metric("اهمیت بالا در ریسک", high_risk, delta_color="inverse")
    col4.metric("موجودی صفر", zero_stock, delta_color="inverse")
    col5.metric("زیر نقطه سفارش", below_rop, delta_color="inverse")

    st.divider()

    # دو ستون اصلی
    left, right = st.columns([1.2, 1])

    with left:
        st.subheader("🚨 قطعات بحرانی در ریسک توقف")
        risk_text = get_critical_parts_at_risk()
        st.markdown(risk_text)

    with right:
        st.subheader("📌 خلاصه اجرایی")
        summary = get_management_summary()
        st.markdown(summary)

        st.subheader("🛒 پیشنهاد سریع خرید")
        if st.button("تولید پیشنهاد خرید هوشمند"):
            with st.spinner("در حال تحلیل..."):
                suggestion = suggest_purchase(only_critical=True, top_n=5)
                st.markdown(suggestion)

    # نمودار توزیع بحرانی بودن
    st.divider()
    st.subheader("📈 توزیع قطعات بر اساس سطح بحرانی بودن")
    
    with get_db() as db:
        parts = db.query(Part).filter(Part.is_active == True).all()
        df = pd.DataFrame([{
            "سطح": p.criticality.value,
            "موجودی": p.current_stock,
            "نقطه سفارش": p.reorder_point,
            "تأثیر توقف": p.production_impact_score,
            "نام": p.name
        } for p in parts])

    if not df.empty:
        fig = px.pie(df, names="سطح", title="توزیع سطح بحرانی بودن قطعات",
                     color_discrete_map={
                         "critical": "#e53e3e",
                         "high": "#dd6b20",
                         "medium": "#d69e2e",
                         "low": "#38a169"
                     })
        st.plotly_chart(fig, use_container_width=True)


# ============================================================
# صفحه گفتگو با ایجنت
# ============================================================

elif page == "🤖 گفتگو با ایجنت":
    st.markdown('<div class="main-header">🤖 دستیار هوشمند بازرگانی</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">سوال خود را به زبان فارسی بپرسید. ایجنت از داده‌های واقعی استفاده می‌کند.</div>', unsafe_allow_html=True)

    # نمونه سوالات
    with st.expander("💡 نمونه سوالات پیشنهادی"):
        st.markdown("""
        - خلاصه وضعیت موجودی را بده
        - قطعات بحرانی که ریسک توقف دارند کدامند؟
        - برای یاتاقان ۶۲۲۰ نقطه سفارش را حساب کن
        - پیشنهاد خرید هوشمند بده
        - عملکرد تأمین‌کنندگان را مقایسه کن
        - قطعه پمپ هیدرولیک را پیدا کن
        - کدام قطعات موجودی‌شان صفر شده؟
        """)

    # تاریخچه چت
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "سلام! من دستیار هوشمند بازرگانی پارس فولاد سبزوار هستم. چطور می‌تونم کمکتون کنم؟"}
        ]

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # ورودی کاربر
    if prompt := st.chat_input("سوال خود را بنویسید..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("در حال تحلیل و فکر کردن..."):
                try:
                    response = agent.chat(prompt)
                except Exception as e:
                    response = f"متأسفانه خطایی رخ داد: {str(e)}\n\nلطفاً کلید API را در فایل .env بررسی کنید."
                st.markdown(response)
        
        st.session_state.messages.append({"role": "assistant", "content": response})

    if st.button("🧹 پاک کردن تاریخچه گفتگو"):
        st.session_state.messages = [
            {"role": "assistant", "content": "تاریخچه پاک شد. چطور می‌تونم کمکتون کنم؟"}
        ]
        agent.reset()
        st.rerun()


# ============================================================
# صفحه موجودی
# ============================================================

elif page == "📦 موجودی و هشدارها":
    st.markdown('<div class="main-header">📦 مدیریت موجودی و هشدارها</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        only_risk = st.checkbox("فقط موارد زیر نقطه سفارش", value=True)
    with col2:
        crit_filter = st.selectbox("فیلتر سطح بحرانی", ["همه", "critical", "high", "medium", "low"])

    criticality = None if crit_filter == "همه" else crit_filter
    status_text = get_inventory_status(criticality=criticality, only_below_reorder=only_risk)
    st.markdown(status_text)

    st.divider()
    st.subheader("جدول کامل موجودی")
    
    with get_db() as db:
        parts = db.query(Part).filter(Part.is_active == True).order_by(Part.production_impact_score.desc()).all()
        df = pd.DataFrame([{
            "کد": p.code,
            "نام قطعه": p.name,
            "موجودی": p.current_stock,
            "واحد": p.unit,
            "نقطه سفارش": round(p.reorder_point, 1),
            "حداقل": p.min_stock,
            "سطح": p.criticality.value,
            "تأثیر توقف": p.production_impact_score,
            "تأمین‌کننده": p.preferred_supplier.name if p.preferred_supplier else "-",
            "زمان تحویل (روز)": p.lead_time_days
        } for p in parts])
    
    st.dataframe(df, use_container_width=True, height=500)


# ============================================================
# صفحه پیشنهاد خرید
# ============================================================

elif page == "🛒 پیشنهاد خرید":
    st.markdown('<div class="main-header">🛒 پیشنهاد خرید هوشمند</div>', unsafe_allow_html=True)
    st.markdown("اولویت‌بندی بر اساس **ریسک توقف تولید** و سطح بحرانی بودن قطعات")

    only_crit = st.checkbox("فقط قطعات بحرانی و اهمیت بالا", value=True)
    top_n = st.slider("تعداد پیشنهادات", 5, 20, 10)

    if st.button("🚀 تولید پیشنهاد خرید", type="primary"):
        with st.spinner("در حال محاسبه اولویت‌ها و مقادیر بهینه..."):
            result = suggest_purchase(only_critical=only_crit, top_n=top_n)
            st.markdown(result)


# ============================================================
# صفحه تأمین‌کنندگان
# ============================================================

elif page == "🏅 تأمین‌کنندگان":
    st.markdown('<div class="main-header">🏅 تحلیل عملکرد تأمین‌کنندگان</div>', unsafe_allow_html=True)

    from app.tools.srm_tools import get_supplier_performance
    result = get_supplier_performance()
    st.markdown(result)

    st.divider()
    with get_db() as db:
        suppliers = db.query(Supplier).filter(Supplier.is_active == True).all()
        df = pd.DataFrame([{
            "کد": s.code,
            "نام": s.name,
            "امتیاز": s.rating,
            "تحویل به موقع %": s.on_time_delivery_rate,
            "کیفیت %": s.quality_score,
            "رقابت قیمت %": s.price_competitiveness,
            "زمان تحویل": s.lead_time_days,
            "شهر": s.city
        } for s in suppliers])
    
    st.dataframe(df, use_container_width=True)

    # نمودار راداری ساده
    if not df.empty:
        fig = go.Figure()
        for _, row in df.iterrows():
            fig.add_trace(go.Scatterpolar(
                r=[row["امتیاز"]*20, row["تحویل به موقع %"], row["کیفیت %"], row["رقابت قیمت %"]],
                theta=["امتیاز کلی", "تحویل به موقع", "کیفیت", "رقابت قیمت"],
                fill='toself',
                name=row["نام"]
            ))
        fig.update_layout(title="مقایسه تأمین‌کنندگان", polar=dict(radialaxis=dict(visible=True, range=[0, 100])))
        st.plotly_chart(fig, use_container_width=True)
