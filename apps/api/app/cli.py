"""Administrative CLI commands: secure initial admin creation and idempotent seeding."""

import argparse
import getpass
import os
import sys

from app.auth.service import ensure_default_roles
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.notifications.service import write_audit_log
from app.users.models import User


def cmd_create_admin(args: argparse.Namespace) -> int:
    settings = get_settings()
    email = (args.email or os.getenv("ADMIN_EMAIL") or settings.ADMIN_EMAIL or "").strip().lower()
    password = args.password or os.getenv("ADMIN_PASSWORD") or settings.ADMIN_PASSWORD or ""
    full_name = (
        args.full_name
        or os.getenv("ADMIN_FULL_NAME")
        or settings.ADMIN_FULL_NAME
        or "System Administrator"
    ).strip()

    if not email:
        email = input("Admin email: ").strip().lower()
    if not password:
        password = getpass.getpass("Admin password (min 8 chars): ")

    if not email or "@" not in email or len(password) < 8:
        print("Error: Valid email address (containing @domain) and password (>= 8 chars) are required.", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        roles = ensure_default_roles(db)
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"Administrator account already exists for {email} (status={existing.status}).")
            return 0
        admin = User(
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            role_id=roles["admin"].id,
            status="active",
        )
        db.add(admin)
        db.flush()
        write_audit_log(
            db,
            actor_user_id=admin.id,
            action="admin.cli_created",
            entity_type="user",
            entity_id=str(admin.id),
            details={"email": email},
        )
        db.commit()
        print(f"Created initial administrator account: {email}")
        return 0
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="InterviewPrep Management CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    admin_p = sub.add_parser("create-admin", help="Create the initial administrator from env vars or prompt")
    admin_p.add_argument("--email", default=None)
    admin_p.add_argument("--password", default=None)
    admin_p.add_argument("--full-name", default=None)

    args = parser.parse_args()
    if args.command == "create-admin":
        return cmd_create_admin(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
