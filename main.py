"""
نقطه ورود اصلی مگا-ایجنت SRM پارس فولاد سبزوار
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from app.database.connection import init_db
from app.database.seed_data import seed_all
from app.agent.srm_agent import SRMAgent


def main():
    print("=" * 60)
    print("🏭  مگا-ایجنت هوشمند SRM - پارس فولاد سبزوار")
    print("=" * 60)

    # آماده‌سازی دیتابیس
    print("\n📦 در حال آماده‌سازی دیتابیس...")
    init_db()
    
    from app.database.connection import get_db
    from app.database.models import Part
    with get_db() as db:
        if db.query(Part).count() == 0:
            print("📥 بارگذاری داده‌های نمونه...")
            seed_all()
        else:
            print("✅ داده‌ها از قبل موجود است.")

    print("\n🤖 ایجنت در حال بارگذاری...")
    agent = SRMAgent()
    
    print("\n" + "=" * 60)
    print("✅ سیستم آماده است. می‌توانید سوال بپرسید.")
    print("برای خروج: exit یا quit یا خروج")
    print("برای مشاهده داشبورد گرافیکی:")
    print("   streamlit run app/dashboard/main_dashboard.py")
    print("=" * 60 + "\n")

    while True:
        try:
            user_input = input("👤 شما: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nخداحافظ! 👋")
            break

        if not user_input:
            continue
        if user_input.lower() in ["exit", "quit", "خروج", "q"]:
            print("خداحافظ! 👋")
            break

        print("\n🤖 دستیار: ", end="", flush=True)
        try:
            response = agent.chat(user_input)
            print(response)
        except Exception as e:
            print(f"\n❌ خطا: {e}")
            print("لطفاً کلید API را در فایل .env بررسی کنید.")
        print()


if __name__ == "__main__":
    main()
