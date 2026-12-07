"""Secure Streamlit dashboard for Pars Foolad SRM."""

import os
import time
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

# Load project settings before importing modules that create the database engine.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(ROOT, ".env"))

from app.auth.service import (
    authenticate_user, create_user, ensure_bootstrap_admin,
    set_user_active, set_user_password, audit_event,
)
from app.database.connection import init_db, get_db
from app.database.models import Part, Supplier, CriticalityLevel, User, AuditLog
from app.database.seed_data import seed_all
from app.tools.srm_tools import (
    get_management_summary, get_critical_parts_at_risk,
    suggest_purchase, get_inventory_status, get_supplier_performance,
    recalculate_all_reorder_points,
)
st.set_page_config(
    page_title="دستیار هوشمند بازرگانی | پارس فولاد سبزوار",
    page_icon="🏭", layout="wide", initial_sidebar_state="expanded",
)


@st.cache_resource
def initialize_database():
    init_db()
    with get_db() as db:
        has_parts = db.query(Part).count() > 0
        has_suppliers = db.query(Supplier).count() > 0
    if not has_parts and not has_suppliers:
        seed_all()  # non-destructive: seed_data refuses to overwrite an existing data set
    ensure_bootstrap_admin()
    return True


initialize_database()


def logout(reason: str = "user_logout"):
    user = st.session_state.get("srm_user") or {}
    if user.get("username"):
        with get_db() as db:
            audit_event(db, user["username"], reason)
    for key in ("srm_user", "srm_login_time", "srm_agent", "srm_chat_messages"):
        st.session_state.pop(key, None)
    st.rerun()


def render_login():
    st.title("🏭 ورود به سامانه SRM پارس فولاد سبزوار")
    st.caption("برای مشاهده داشبورد، با حساب کاربری سازمانی وارد شوید.")
    with st.form("srm_login_form", clear_on_submit=True):
        username = st.text_input("نام کاربری", autocomplete="username")
        password = st.text_input("رمز عبور", type="password", autocomplete="current-password")
        submitted = st.form_submit_button("ورود", type="primary", use_container_width=True)
    if submitted:
        user = authenticate_user(username, password)
        if user:
            st.session_state["srm_user"] = user
            st.session_state["srm_login_time"] = time.time()
            st.session_state["srm_chat_messages"] = []
            st.session_state["srm_agent"] = None
            st.success("ورود موفق بود.")
            st.rerun()
        st.error("نام کاربری یا رمز عبور معتبر نیست یا حساب غیرفعال است.")

    with get_db() as db:
        user_count = db.query(User).count()
    if user_count == 0:
        st.warning("هنوز حساب مدیریتی ساخته نشده است. ابتدا یک مدیر با دستور زیر بسازید؛ رمز عبور را در مخزن کد قرار ندهید.")
        st.code("python -m app.auth.cli create-user admin --role admin")
        st.caption("این دستور در محیط سرور اجرا می‌شود و رمز را به‌صورت امن و بدون نمایش در ترمینال دریافت می‌کند.")
    st.divider()
    st.caption("حالت نمایشی از داده‌های نمونه استفاده می‌کند؛ پیش از ارائه به کارفرما، داده‌های نمایشی را با داده‌های مجاز سازمان جایگزین کنید.")


# Server-side Streamlit session state is per browser session. Each session owns its own agent.
user = st.session_state.get("srm_user")
try:
    ttl_minutes = int(os.getenv("SRM_SESSION_TTL_MINUTES", "60"))
except (TypeError, ValueError):
    ttl_minutes = 60
ttl_minutes = max(5, min(720, ttl_minutes))
if user and time.time() - float(st.session_state.get("srm_login_time", 0)) > ttl_minutes * 60:
    logout("session_expired")

if not st.session_state.get("srm_user"):
    render_login()
    st.stop()

user = st.session_state["srm_user"]
# Revalidate the account on every rerun so password changes, role changes and
# administrative disabling revoke already-open dashboard sessions.
with get_db() as db:
    current_user = db.query(User).filter(User.id == user.get("id")).first()
    current_updated_at = current_user.updated_at.isoformat() if current_user and current_user.updated_at else ""
    is_valid_session = bool(current_user and current_user.is_active and current_updated_at == user.get("updated_at", ""))
if not is_valid_session:
    logout("session_revoked")
role = current_user.role

ROLE_PAGES = {
    "admin": ["🏠 داشبورد مدیریتی", "🤖 گفتگو با ایجنت", "📦 موجودی و هشدارها", "🛒 پیشنهاد خرید", "🏅 تأمین‌کنندگان", "⚙️ مدیریت کاربران"],
    "purchasing": ["🏠 داشبورد مدیریتی", "🤖 گفتگو با ایجنت", "📦 موجودی و هشدارها", "🛒 پیشنهاد خرید", "🏅 تأمین‌کنندگان"],
    "warehouse": ["🏠 داشبورد مدیریتی", "🤖 گفتگو با ایجنت", "📦 موجودی و هشدارها"],
    "viewer": ["🏠 داشبورد مدیریتی", "🤖 گفتگو با ایجنت"],
}

with st.sidebar:
    st.title("🏭 پارس فولاد سبزوار")
    st.caption("دستیار هوشمند بازرگانی")
    st.write(f"کاربر: **{user['username']}**")
    st.caption(f"نقش: {role} · انقضای نشست: {ttl_minutes} دقیقه")
    page = st.radio("منو", ROLE_PAGES.get(role, ROLE_PAGES["viewer"]), label_visibility="collapsed")
    st.divider()
    if st.button("خروج از حساب", use_container_width=True):
        logout()
    st.caption(f"آخرین به‌روزرسانی: {datetime.now().strftime('%Y-%m-%d %H:%M')}")


def require_role(*allowed_roles: str) -> bool:
    if role not in allowed_roles:
        st.error("شما مجوز دسترسی به این عملیات را ندارید.")
        return False
    return True


def current_agent():
    # Never use st.cache_resource for a mutable agent or conversation memory.
    if st.session_state.get("srm_agent") is None:
        from app.agent.srm_agent import SRMAgent
        st.session_state["srm_agent"] = SRMAgent()
    return st.session_state["srm_agent"]


if page == "🏠 داشبورد مدیریتی":
    st.title("📊 داشبورد مدیریتی بازرگانی")
    st.caption("نمای کلی موجودی، ریسک توقف تولید و عملکرد تأمین")
    with get_db() as db:
        active = db.query(Part).filter(Part.is_active.is_(True))
        total_parts = active.count()
        critical_risk = active.filter(Part.criticality == CriticalityLevel.CRITICAL, Part.current_stock <= Part.reorder_point).count()
        high_risk = active.filter(Part.criticality == CriticalityLevel.HIGH, Part.current_stock <= Part.reorder_point).count()
        zero_stock = active.filter(Part.current_stock <= 0).count()
        below_rop = active.filter(Part.current_stock <= Part.reorder_point).count()
    cols = st.columns(5)
    for col, label, value in zip(cols, ["کل قطعات", "بحرانی در ریسک", "اهمیت بالا در ریسک", "موجودی صفر", "زیر نقطه سفارش"], [total_parts, critical_risk, high_risk, zero_stock, below_rop]):
        col.metric(label, value)
    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("🚨 قطعات بحرانی در ریسک توقف")
        st.markdown(get_critical_parts_at_risk())
    with right:
        st.subheader("📌 خلاصه اجرایی")
        st.markdown(get_management_summary())
        if role in {"admin", "purchasing"} and st.button("تولید پیشنهاد خرید سریع"):
            st.markdown(suggest_purchase(only_critical=True, top_n=5))
    with get_db() as db:
        parts = db.query(Part).filter(Part.is_active.is_(True)).all()
        df = pd.DataFrame([{"سطح بحرانی": p.criticality.value, "نام": p.name, "موجودی": p.current_stock} for p in parts])
    if not df.empty:
        st.plotly_chart(px.pie(df, names="سطح بحرانی", title="توزیع قطعات بر اساس سطح بحرانی"), use_container_width=True)
    st.caption("توجه: مقادیر مالی و موجودی تا زمان اتصال به داده‌های تأییدشده سازمان، صرفاً نمونه نمایشی هستند.")

elif page == "🤖 گفتگو با ایجنت":
    st.title("🤖 گفتگو با دستیار هوشمند بازرگانی")
    st.caption("ابزارهای مکالمه فقط‌خواندنی هستند؛ هیچ سفارش خریدی از طریق گفتگو ثبت نمی‌شود.")
    if "srm_chat_messages" not in st.session_state:
        st.session_state["srm_chat_messages"] = []
    for msg in st.session_state["srm_chat_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    prompt = st.chat_input("سؤال خود را به فارسی بنویسید...")
    if prompt:
        st.session_state["srm_chat_messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("در حال تحلیل..."):
                try:
                    response = current_agent().chat(prompt)
                except Exception as exc:
                    response = f"در اجرای دستیار خطایی رخ داد: {exc}"
                st.markdown(response)
        st.session_state["srm_chat_messages"].append({"role": "assistant", "content": response})
    if st.button("پاک کردن تاریخچه گفتگو"):
        st.session_state["srm_chat_messages"] = []
        if st.session_state.get("srm_agent") is not None:
            st.session_state["srm_agent"].reset()
        st.rerun()

elif page == "📦 موجودی و هشدارها":
    st.title("📦 مدیریت موجودی و هشدارها")
    c1, c2 = st.columns(2)
    with c1:
        only_risk = st.checkbox("فقط موارد زیر نقطه سفارش", value=True)
    with c2:
        criticality = st.selectbox("سطح بحرانی", ["همه", "critical", "high", "medium", "low"])
    st.markdown(get_inventory_status(criticality=None if criticality == "همه" else criticality, only_below_reorder=only_risk))
    with get_db() as db:
        parts = db.query(Part).filter(Part.is_active.is_(True)).order_by(Part.production_impact_score.desc()).all()
        df = pd.DataFrame([{
            "کد": p.code, "نام قطعه": p.name, "موجودی": p.current_stock, "واحد": p.unit,
            "نقطه سفارش": round(p.reorder_point, 2), "حداقل": p.min_stock,
            "سطح": p.criticality.value, "تأثیر توقف": p.production_impact_score,
            "تأمین‌کننده": p.preferred_supplier.name if p.preferred_supplier else "-",
            "زمان تحویل (روز)": p.lead_time_days,
        } for p in parts])
    st.dataframe(df, use_container_width=True, hide_index=True)
    if role == "admin":
        with st.expander("عملیات مدیریتی — محاسبه مجدد نقطه سفارش"):
            confirm = st.checkbox("می‌دانم این عملیات نقطه سفارش قطعات فعال را تغییر می‌دهد.")
            safety_days = st.number_input("روزهای موجودی ایمنی", min_value=0, max_value=365, value=7)
            if st.button("اجرای محاسبه مجدد", disabled=not confirm):
                result = recalculate_all_reorder_points(int(safety_days))
                with get_db() as db:
                    audit_event(db, user["username"], "recalculate_reorder_points", result)
                st.success(result)

elif page == "🛒 پیشنهاد خرید":
    if not require_role("admin", "purchasing"):
        st.stop()
    st.title("🛒 پیشنهاد خرید هوشمند")
    st.caption("این خروجی پیشنهاد تحلیلی است، نه سفارش خرید ثبت‌شده.")
    only_critical = st.checkbox("فقط قطعات بحرانی و با اهمیت بالا", value=True)
    top_n = st.slider("تعداد پیشنهادها", 1, 50, 10)
    if st.button("تولید پیشنهاد خرید", type="primary"):
        st.markdown(suggest_purchase(only_critical=only_critical, top_n=top_n))

elif page == "🏅 تأمین‌کنندگان":
    if not require_role("admin", "purchasing"):
        st.stop()
    st.title("🏅 تحلیل عملکرد تأمین‌کنندگان")
    st.markdown(get_supplier_performance())
    with get_db() as db:
        suppliers = db.query(Supplier).filter(Supplier.is_active.is_(True)).all()
        df = pd.DataFrame([{
            "کد": s.code, "نام": s.name, "امتیاز": s.rating,
            "تحویل به موقع %": s.on_time_delivery_rate, "کیفیت %": s.quality_score,
            "رقابت قیمت %": s.price_competitiveness, "زمان تحویل": s.lead_time_days, "شهر": s.city,
        } for s in suppliers])
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        fig = go.Figure()
        for _, row in df.iterrows():
            fig.add_trace(go.Scatterpolar(
                r=[row["امتیاز"] * 20, row["تحویل به موقع %"], row["کیفیت %"], row["رقابت قیمت %"]],
                theta=["امتیاز کلی", "تحویل به موقع", "کیفیت", "رقابت قیمت"], fill="toself", name=row["نام"],
            ))
        fig.update_layout(title="مقایسه تأمین‌کنندگان", polar={"radialaxis": {"visible": True, "range": [0, 100]}})
        st.plotly_chart(fig, use_container_width=True)

elif page == "⚙️ مدیریت کاربران":
    if not require_role("admin"):
        st.stop()
    st.title("⚙️ مدیریت کاربران")
    with st.expander("ایجاد کاربر جدید", expanded=True):
        with st.form("create_user_form", clear_on_submit=True):
            new_username = st.text_input("نام کاربری")
            new_role = st.selectbox("نقش", ["viewer", "warehouse", "purchasing", "admin"])
            new_password = st.text_input("رمز عبور (حداقل ۱۲ نویسه)", type="password")
            submitted = st.form_submit_button("ایجاد کاربر")
        if submitted:
            try:
                with get_db() as db:
                    created = create_user(db, new_username, new_password, new_role)
                st.success(f"کاربر {created.username} با نقش {created.role} ایجاد شد.")
            except ValueError as exc:
                st.error(str(exc))
    with st.expander("تغییر رمز یا وضعیت کاربر"):
        with get_db() as db:
            users = db.query(User).order_by(User.username).all()
            user_options = {f"{u.username} ({u.role})": u.username for u in users}
        if user_options:
            selected_label = st.selectbox("حساب", list(user_options))
            target = user_options[selected_label]
            changed_password = st.text_input("رمز جدید (خالی بگذارید تا تغییر نکند)", type="password")
            c1, c2 = st.columns(2)
            if c1.button("ثبت رمز جدید"):
                try:
                    with get_db() as db:
                        set_user_password(db, target, changed_password)
                    st.success("رمز عبور به‌روز شد.")
                except ValueError as exc:
                    st.error(str(exc))
            if c2.button("فعال/غیرفعال کردن حساب"):
                if target == user["username"]:
                    st.error("نمی‌توانید حساب خودتان را از این صفحه غیرفعال کنید.")
                else:
                    try:
                        with get_db() as db:
                            target_user = db.query(User).filter(User.username == target).first()
                            set_user_active(db, target, not target_user.is_active)
                        st.success("وضعیت حساب به‌روز شد.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
    st.subheader("رویدادهای امنیتی اخیر")
    with get_db() as db:
        logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()
        audit_df = pd.DataFrame([{"زمان": x.created_at, "کاربر": x.username, "رویداد": x.action, "جزئیات": x.details} for x in logs])
    if not audit_df.empty:
        st.dataframe(audit_df, use_container_width=True, hide_index=True)
    else:
        st.info("هنوز رویداد امنیتی ثبت نشده است.")
