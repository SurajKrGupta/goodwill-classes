import hashlib
import hmac
import re
import secrets
from datetime import timedelta

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .clock import utcnow
from .config import settings
from .db import get_db
from .models import User

bearer = HTTPBearer(auto_error=False)
_R, _P = 8, 1


# ---------- phone (contact form only) ----------
def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError("Enter a valid 10-digit Indian mobile number.")
    return digits


# ---------- passwords ----------
def check_password_policy(pw: str) -> str:
    if len(pw) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if len(pw) > 128:
        raise ValueError("Password must be at most 128 characters.")
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise ValueError("Password must contain at least one letter and one number.")
    return pw


def hash_password(pw: str) -> str:
    n = 2 ** settings.password_cost
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pw.encode(), salt=salt, n=n, r=_R, p=_P, maxmem=128 * 1024 * 1024)
    return f"scrypt${n}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        calc = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), maxmem=128 * 1024 * 1024)
        return hmac.compare_digest(calc, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


_DUMMY_HASH: str | None = None


def burn_password_check(pw: str) -> None:
    """Spend the same time as a real check, so unknown emails are not distinguishable by speed."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("dummy-password-1")
    verify_password(pw, _DUMMY_HASH)


# ---------- tokens ----------
def create_token(user: User) -> str:
    exp = utcnow() + timedelta(days=settings.jwt_days)
    return jwt.encode({"sub": str(user.id), "tv": user.token_version, "exp": exp}, settings.jwt_secret, algorithm="HS256")


EXPIRED = "Your session has expired. Please sign in again."


def _user_from(creds: HTTPAuthorizationCredentials | None, db: Session) -> User | None:
    if creds is None:
        return None
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
        version = int(payload["tv"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(401, EXPIRED)
    # Role, active flag and token version always come from the database, never from the token.
    if user is None or not user.is_active or user.token_version != version:
        raise HTTPException(401, EXPIRED)
    return user


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    user = _user_from(creds, db)
    if user is None:
        raise HTTPException(401, "Sign in to continue.")
    return user


def optional_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User | None:
    return _user_from(creds, db)


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admin access only.")
    return user
