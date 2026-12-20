from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import bcrypt
import jwt

from app.core.config import settings
from app.core.exceptions import AetherError

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    encoded = password.encode("utf-8")
    if len(encoded) > 72:
        raise AetherError("PASSWORD_TOO_LONG", "Passwords can contain up to 72 UTF-8 bytes.", 422)
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    encoded = plain_password.encode("utf-8")
    return len(encoded) <= 72 and bcrypt.checkpw(encoded, hashed_password.encode("utf-8"))


def create_access_token(
    subject: str,
    role: str,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT access token. Returns (token, jti, expires_at)."""
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=settings.AETHER_ACCESS_TOKEN_EXPIRE_MINUTES))
    jti = str(uuid4())
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "jti": jti,
        "iat": now,
        "exp": expire,
    }
    if extra_claims:
        payload.update(extra_claims)
    token = jwt.encode(payload, settings.AETHER_SECRET_KEY, algorithm=ALGORITHM)
    return token, jti, expire


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    return jwt.decode(token, settings.AETHER_SECRET_KEY, algorithms=[ALGORITHM])
