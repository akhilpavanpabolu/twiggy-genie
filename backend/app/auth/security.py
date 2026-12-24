"""Authentication, password hashing, and bearer token utilities."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models.user import AuthToken, User

_ph = PasswordHasher()
_bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def generate_bearer_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_auth_token(db: Session, user: User) -> str:
    settings = get_settings()
    raw_token = generate_bearer_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.TOKEN_EXPIRY_MINUTES
    )
    token_row = AuthToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=expires_at,
    )
    db.add(token_row)
    db.commit()
    return raw_token


def authenticate_bearer_token(db: Session, raw_token: str) -> Optional[User]:
    if not raw_token:
        return None
    token_hash = hash_token(raw_token.strip())
    token_row = db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash))
    if not token_row:
        return None

    expires_at = token_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        return None

    return db.get(User, token_row.user_id)


def revoke_token(db: Session, raw_token: str) -> bool:
    token_hash = hash_token(raw_token.strip())
    token_row = db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash))
    if not token_row:
        return False
    db.delete(token_row)
    db.commit()
    return True


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = authenticate_bearer_token(db, credentials.credentials)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
