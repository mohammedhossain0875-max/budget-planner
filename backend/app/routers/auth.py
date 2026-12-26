import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.config import APP_URL, RESET_COOLDOWN_MINUTES, RESET_EXPIRE_MINUTES
from app.database import get_db
from app.deps import get_mailer
from app.mail import Mailer
from app.models import PasswordReset, User
from app.schemas import ForgotPassword, ResetPassword, Token, UserCreate, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger(__name__)


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        home_currency=user.home_currency,
        local_currency=user.local_currency,
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        home_currency=payload.home_currency,
        local_currency=payload.local_currency,
    )
    db.add(user)
    db.commit()
    return _user_out(user)


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Standard OAuth2 form: put your email in the `username` field."""
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if not verify_password(form.password, user.password_hash if user else None):
        # Same message for wrong email and wrong password, so emails can't be guessed.
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return _user_out(user)


def _hash_token(token: str) -> str:
    # A fast hash is fine here: unlike a password, the token is long and random.
    return hashlib.sha256(token.encode()).hexdigest()


def _send_reset_email(send: Mailer, email: str, token: str) -> None:
    text = (
        "Someone asked to reset the password of your Budget Planner account.\n\n"
        "Choose a new password here:\n"
        # After "#", so the token never reaches the website's server logs.
        f"{APP_URL}/reset-password#token={token}\n\n"
        f"The link works once, for {RESET_EXPIRE_MINUTES} minutes.\n"
        "If this wasn't you, ignore this email. Your password stays the same.\n"
    )
    try:
        send(email, "Reset your password", text)
    except OSError:
        log.exception("Could not send a password reset email")


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    payload: ForgotPassword,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    send: Mailer = Depends(get_mailer),
):
    """Always gives the same answer, so nobody can find out which emails have an account."""
    now = datetime.now(timezone.utc)
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is not None:
        # The cooldown stops someone from flooding another person's inbox.
        recent = db.scalar(
            select(PasswordReset.id)
            .where(
                PasswordReset.user_id == user.id,
                PasswordReset.created_at > now - timedelta(minutes=RESET_COOLDOWN_MINUTES),
            )
            .limit(1)
        )
        if recent is None:
            token = secrets.token_urlsafe(32)
            db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))  # only the newest link works
            db.add(
                PasswordReset(
                    user_id=user.id,
                    token_hash=_hash_token(token),
                    created_at=now,
                    expires_at=now + timedelta(minutes=RESET_EXPIRE_MINUTES),
                )
            )
            db.commit()
            # Sent after the response, so its timing doesn't show that the account exists.
            background.add_task(_send_reset_email, send, user.email, token)
    return {"detail": "If that email has an account, a reset link is on its way."}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(payload: ResetPassword, db: Session = Depends(get_db)):
    # Finding and deleting the link in one step means it can only ever be used once.
    user_id = db.scalar(
        delete(PasswordReset)
        .where(
            PasswordReset.token_hash == _hash_token(payload.token),
            PasswordReset.expires_at > datetime.now(timezone.utc),
        )
        .returning(PasswordReset.user_id)
    )
    if user_id is None:
        raise HTTPException(status_code=400, detail="This link has expired or was already used. Ask for a new one.")
    db.execute(
        update(User)
        .where(User.id == user_id)
        .values(password_hash=hash_password(payload.password), token_version=User.token_version + 1)
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
