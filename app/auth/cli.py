"""Local account administration: python -m app.auth.cli --help"""

import argparse
from getpass import getpass
from pathlib import Path

from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

from app.database.connection import init_db, get_db
from app.database.models import User
from .service import VALID_ROLES, create_user, set_user_active, set_user_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage local SRM dashboard accounts.")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-user", help="Create a dashboard user")
    create.add_argument("username")
    create.add_argument("--role", choices=sorted(VALID_ROLES), default="viewer")
    password = sub.add_parser("set-password", help="Set a user's password")
    password.add_argument("username")
    disable = sub.add_parser("disable-user", help="Disable an account")
    disable.add_argument("username")
    enable = sub.add_parser("enable-user", help="Enable an account")
    enable.add_argument("username")
    sub.add_parser("list-users", help="List accounts and roles")
    args = parser.parse_args()

    init_db()
    with get_db() as db:
        if args.command == "create-user":
            first = getpass("Password (12+ characters): ")
            second = getpass("Confirm password: ")
            if first != second:
                parser.error("Passwords do not match.")
            user = create_user(db, args.username, first, args.role)
            print(f"Created {user.username} ({user.role}).")
        elif args.command == "set-password":
            first = getpass("New password (12+ characters): ")
            second = getpass("Confirm password: ")
            if first != second:
                parser.error("Passwords do not match.")
            set_user_password(db, args.username, first)
            print("Password updated.")
        elif args.command == "disable-user":
            set_user_active(db, args.username, False)
            print("User disabled.")
        elif args.command == "enable-user":
            set_user_active(db, args.username, True)
            print("User enabled.")
        else:
            for user in db.query(User).order_by(User.username).all():
                print(f"{user.username:24} {user.role:12} {'active' if user.is_active else 'disabled'}")


if __name__ == "__main__":
    main()
