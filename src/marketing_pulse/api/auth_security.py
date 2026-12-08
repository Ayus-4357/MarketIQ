"""Password hashing (Argon2id), JWT cookies, reset token hashing, and login rate limiting."""

from collections import deque
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import threading
from typing import Any
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Response
import jwt

from marketing_pulse.config import AuthConfig

AUTH_COOKIE_NAME = "mp_access_token"
_PASSWORD_HASHER = PasswordHasher()
# Precomputed dummy Argon2id hash to equalize timing when email does not exist.
_DUMMY_HASH = _PASSWORD_HASHER.hash("DummyTimingEqualizer#2026")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def equalize_missing_user_timing(plain_password: str) -> None:
    """Perform a dummy Argon2 verification on unknown emails to reduce timing side-channels."""
    verify_password(plain_password, _DUMMY_HASH)


def validate_password_strength(password: str) -> str:
    """Enforce baseline password complexity rules."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must be 128 characters or fewer.")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one digit.")
    return password


def create_access_token(
    *,
    user_id: int,
    token_version: int,
    auth_cfg: AuthConfig,
) -> tuple[str, str, datetime]:
    """Create a signed HS256 JWT with unique jti and token_version claim."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=auth_cfg.jwt_expire_minutes)
    jti = uuid4().hex
    payload = {
        "sub": str(user_id),
        "jti": jti,
        "ver": int(token_version),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, auth_cfg.jwt_secret, algorithm=auth_cfg.jwt_algorithm)
    return token, jti, expires_at


def decode_access_token(token: str, auth_cfg: AuthConfig) -> dict[str, Any]:
    """Decode and validate a signed HS256 JWT."""
    return jwt.decode(
        token,
        auth_cfg.jwt_secret,
        algorithms=[auth_cfg.jwt_algorithm],
        options={"require": ["sub", "jti", "ver", "exp", "iat"]},
    )


def set_auth_cookie(response: Response, token: str, auth_cfg: AuthConfig) -> None:
    """Store JWT in an HttpOnly, SameSite cookie (Secure flag configurable for prod HTTPS)."""
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=auth_cfg.cookie_secure,
        samesite=auth_cfg.cookie_samesite,
        max_age=auth_cfg.jwt_expire_minutes * 60,
        path="/",
    )


def clear_auth_cookie(response: Response, auth_cfg: AuthConfig) -> None:
    """Remove the authentication cookie on logout or password reset."""
    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        httponly=True,
        secure=auth_cfg.cookie_secure,
        samesite=auth_cfg.cookie_samesite,
        path="/",
    )


def generate_reset_token() -> tuple[str, str]:
    """Return (raw_url_safe_token, sha256_hex_digest). Only the digest is stored in DB."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_reset_token(raw)


def hash_reset_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a raw password-reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class LoginRateLimiter:
    """Thread-safe sliding-window login throttle keyed by client IP and email."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 900) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[datetime]] = {}
        self._lock = threading.Lock()

    def _prune(self, dq: deque[datetime], now: datetime) -> None:
        cutoff = now - timedelta(seconds=self.window_seconds)
        while dq and dq[0] < cutoff:
            dq.popleft()

    def check_allowed(self, key: str, max_attempts: int | None = None) -> tuple[bool, int]:
        """Return (is_allowed, retry_after_seconds)."""
        limit = max_attempts if max_attempts is not None else self.max_attempts
        now = datetime.now(timezone.utc)
        with self._lock:
            dq = self._failures.get(key)
            if not dq:
                return True, 0
            self._prune(dq, now)
            if len(dq) >= limit:
                retry_after = max(
                    1,
                    int((dq[0] + timedelta(seconds=self.window_seconds) - now).total_seconds()),
                )
                return False, retry_after
            return True, 0

    def record_failure(self, key: str) -> None:
        now = datetime.now(timezone.utc)
        with self._lock:
            dq = self._failures.setdefault(key, deque())
            self._prune(dq, now)
            dq.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear_all(self) -> None:
        with self._lock:
            self._failures.clear()


login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=900)
