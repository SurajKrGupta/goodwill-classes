"""Create an admin account (or promote and reset an existing one).

    python -m app.create_admin --email owner@yourdomain.in --name "Owner"
    GW_ADMIN_PASSWORD=... python -m app.create_admin --email ... --name ...   # non-interactive
"""
import argparse
import getpass
import os
import sys

from pydantic import ValidationError
from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import User
from .schemas import UserCreateIn
from .security import hash_password


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", required=True)
    ap.add_argument("--name", required=True)
    args = ap.parse_args(argv)

    password = os.environ.get("GW_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1
    try:
        data = UserCreateIn(name=args.name, email=args.email, password=password, role="admin")
    except ValidationError as e:
        print("; ".join(err["msg"].replace("Value error, ", "") for err in e.errors()), file=sys.stderr)
        return 1

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == data.email))
        if user is None:
            db.add(User(name=data.name, email=data.email, password_hash=hash_password(data.password), role="admin"))
            action = "created"
        else:
            user.name, user.role, user.is_active = data.name, "admin", True
            user.password_hash = hash_password(data.password)
            user.token_version += 1
            action = "updated (promoted to admin, password reset)"
        db.commit()
    print(f"Admin {data.email} {action}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
