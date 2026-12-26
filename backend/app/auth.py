"""Login: Argon2 password hashing + JWT access tokens.

Flow:
1. Register: we store hash(password), never the password itself.
2. Login: check the password against the hash, then hand back a signed token (JWT).
3. Every other request sends "Authorization: Bearer <token>". We check the
   signature and expiry, and know which user it is without a database session table.
"""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import SECRET_KEY, TOKEN_EXPIRE_MINUTES
from app.database import get_db
from app.models import User

ALGORITHM = "HS256"

password_hasher = PasswordHash.recommended()  # Argon2, the current best-practice algorithm
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# Used when the email doesn't exist, so a wrong email takes as long as a wrong
# password. Otherwise an attacker could time responses to find registered emails.
_DUMMY_HASH = password_hasher.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        password_hasher.verify(password, _DUMMY_HASH)
        return False
    return password_hasher.verify(password, password_hash)


def create_access_token(user: User) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user.id), "ver": user.token_version, "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    """FastAPI dependency: add `user: User = Depends(get_current_user)` to protect a route."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not logged in or session expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized
    user = db.get(User, user_id)
    # An older version means the password was reset after this token was made.
    if user is None or payload.get("ver") != user.token_version:
        raise unauthorized
    return user
