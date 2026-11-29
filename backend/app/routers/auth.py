from datetime import timedelta
from math import ceil

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..clock import utcnow
from ..config import settings
from ..db import get_db
from ..models import User
from ..schemas import ChangePasswordIn, LoginIn, RegisterIn, TokenOut, UserOut
from ..security import burn_password_check, create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

BAD_LOGIN = "Incorrect email or password."


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    """Public sign-up always creates a student. Admins are created by an admin or the create_admin command."""
    if db.scalar(select(User.id).where(User.email == body.email)) is not None:
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    user = User(name=body.name, email=body.email, password_hash=hash_password(body.password), role="student")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    return TokenOut(token=create_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    if user is None:
        burn_password_check(body.password)
        raise HTTPException(401, BAD_LOGIN)

    now = utcnow()
    if user.locked_until and user.locked_until > now:
        minutes = max(1, ceil((user.locked_until - now).total_seconds() / 60))
        raise HTTPException(429, f"Too many failed attempts. Try again in {minutes} minute{'s' if minutes != 1 else ''}.")

    if not verify_password(body.password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= settings.max_failed_logins:
            user.failed_logins = 0
            user.locked_until = now + timedelta(minutes=settings.lock_minutes)
        db.commit()
        raise HTTPException(401, BAD_LOGIN)

    if not user.is_active:
        raise HTTPException(403, "This account has been deactivated. Contact support.")
    user.failed_logins = 0
    user.locked_until = None
    db.commit()
    return TokenOut(token=create_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.post("/change-password", response_model=TokenOut)
def change_password(body: ChangePasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    if body.current_password == body.new_password:
        raise HTTPException(400, "Choose a new password that is different from the current one.")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1  # signs out every other device
    db.commit()
    return TokenOut(token=create_token(user), user=UserOut.model_validate(user))
