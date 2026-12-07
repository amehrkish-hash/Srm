from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Base, Part, CriticalityLevel
import app.tools.srm_tools as srm_tools


def make_memory_db(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    @contextmanager
    def get_test_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(srm_tools, "get_db", get_test_db)
    return factory


def test_inventory_filter_runs_before_limit(monkeypatch):
    factory = make_memory_db(monkeypatch)
    with factory() as db:
        for idx in range(60):
            db.add(Part(code=f"OK-{idx:03}", name=f"Healthy {idx}", current_stock=10, reorder_point=1, production_impact_score=10))
        db.add(Part(code="RISK-1", name="Risk part", current_stock=0, reorder_point=3, production_impact_score=1))
        db.commit()
    output = srm_tools.get_inventory_status(only_below_reorder=True, limit=50)
    assert "RISK-1" in output
    assert "Healthy" not in output


def test_zero_consumption_is_reported_without_fake_days(monkeypatch):
    factory = make_memory_db(monkeypatch)
    with factory() as db:
        db.add(Part(code="CRIT-1", name="Critical item", current_stock=0, reorder_point=2,
                    criticality=CriticalityLevel.CRITICAL, avg_daily_consumption=0,
                    production_impact_score=10))
        db.commit()
    output = srm_tools.get_critical_parts_at_risk()
    assert "مصرف روزانه ثبت نشده" in output
    assert "999" not in output


def test_management_summary_does_not_mix_currencies(monkeypatch):
    factory = make_memory_db(monkeypatch)
    with factory() as db:
        db.add_all([
            Part(code="IRR-1", name="Rial item", current_stock=2, unit_price=10, currency="IRR"),
            Part(code="USD-1", name="Dollar item", current_stock=3, unit_price=5, currency="USD"),
        ])
        db.commit()
    output = srm_tools.get_management_summary()
    assert "IRR: 20" in output
    assert "USD: 15" in output
