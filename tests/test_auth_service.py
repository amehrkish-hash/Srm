from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Base, User, AuditLog
from app.auth.service import create_user, set_user_active


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_create_user_stores_hash_and_role():
    db = make_session()
    user = create_user(db, "Buyer01", "Correct-Horse-Battery-42!", "purchasing")
    assert user.username == "buyer01"
    assert user.role == "purchasing"
    assert user.password_hash != "Correct-Horse-Battery-42!"
    assert db.query(AuditLog).filter_by(action="user_created").count() == 1
    db.close()


def test_duplicate_user_is_rejected():
    db = make_session()
    create_user(db, "admin", "Correct-Horse-Battery-42!", "admin")
    try:
        create_user(db, "admin", "Another-Correct-Password-43!", "viewer")
    except ValueError as exc:
        assert "already exists" in str(exc)
    else:
        raise AssertionError("duplicate username was accepted")
    db.close()


def test_last_active_admin_cannot_be_disabled():
    db = make_session()
    create_user(db, "admin", "Correct-Horse-Battery-42!", "admin")
    try:
        set_user_active(db, "admin", False)
    except ValueError as exc:
        assert "last active administrator" in str(exc)
    else:
        raise AssertionError("last active admin was disabled")
    db.close()


def test_admin_can_be_disabled_when_another_admin_exists():
    db = make_session()
    create_user(db, "admin1", "Correct-Horse-Battery-42!", "admin")
    create_user(db, "admin2", "Another-Correct-Password-43!", "admin")
    set_user_active(db, "admin1", False)
    user = db.query(User).filter_by(username="admin1").one()
    assert user.is_active is False
    db.close()
