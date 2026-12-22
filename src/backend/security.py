from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from .config import Settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: str, settings: Settings) -> str:
    if not settings.jwt_secret.get_secret_value():
        raise RuntimeError("JWT_SECRET is not configured")
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.auth_cookie_max_age_seconds)
    return jwt.encode(
        {"sub": user_id, "iat": datetime.now(timezone.utc), "exp": expires_at},
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str, settings: Settings) -> str | None:
    if not settings.jwt_secret.get_secret_value():
        return None
    try:
        payload = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm])
        subject = payload.get("sub")
        return subject if isinstance(subject, str) and subject else None
    except (jwt.PyJWTError, ValueError):
        return None
