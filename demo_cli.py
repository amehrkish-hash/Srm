"""Offline data-backed demo CLI; requires SQLAlchemy and pandas only."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("LLM_PROVIDER", "demo")
os.environ.setdefault("SRM_DEMO_MODE", "true")

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from app.database.connection import init_db, get_db
from app.database.models import Part
from app.database.seed_data import seed_all
from app.agent.srm_agent import SRMAgent


def main():
    init_db()
    with get_db() as db:
        empty = db.query(Part).count() == 0
    if empty:
        seed_all()
    agent = SRMAgent()
    print("\nدموی آفلاین SRM آماده است. داده‌ها نمونه هستند؛ برای خروج exit را وارد کنید.\n")
    while True:
        try:
            query = input("شما: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nپایان دمو.")
            break
        if query.lower() in {"exit", "quit", "q", "خروج"}:
            print("پایان دمو.")
            break
        if not query:
            continue
        try:
            print("\nدستیار:", agent.chat(query), "\n")
        except Exception as exc:
            print(f"خطا در اجرای دمو: {exc}")


if __name__ == "__main__":
    main()
