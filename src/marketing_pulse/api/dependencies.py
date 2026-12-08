"""FastAPI authentication dependencies enforcing HttpOnly cookie / JWT session checks."""

from dataclasses import dataclass
from datetime import datetime, timezone
from fastapi import HTTPException, Request, status
import jwt

from marketing_pulse.api.auth_security import AUTH_COOKIE_NAME, decode_access_token
from marketing_pulse.config import load_auth_config, load_db_config
from marketing_pulse.db import fetch_all_dicts, get_connection


@dataclass(frozen=True)
class AuthenticatedUser:
    """Validated authenticated user context attached to protected requests."""

    user_id: int
    full_name: str
    email: str
    role: str
    token_version: int
    created_at: datetime
    jti: str
    expires_at: datetime


def _extract_token_from_request(request: Request) -> str | None:
    cookie_token = request.cookies.get(AUTH_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()

    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None


def get_current_user(request: Request) -> AuthenticatedUser:
    """Verify JWT signature, expiry, revocation status, and active user record."""
    token = _extract_token_from_request(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        auth_cfg = load_auth_config()
        payload = decode_access_token(token, auth_cfg)
        user_id = int(payload["sub"])
        jti = str(payload["jti"])
        token_ver = int(payload["ver"])
        exp_ts = int(payload["exp"])
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        ) from exc

    try:
        db_cfg = load_db_config()
        with get_connection(db_cfg, use_database=True) as conn:
            revoked = fetch_all_dicts(
                conn,
                "SELECT jti FROM revoked_tokens WHERE jti = %s LIMIT 1",
                (jti,),
            )
            if revoked:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session has been revoked.",
                )

            users = fetch_all_dicts(
                conn,
                """
                SELECT user_id, full_name, email, role, is_active, token_version, created_at
                FROM users
                WHERE user_id = %s
                LIMIT 1
                """,
                (user_id,),
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        ) from exc

    if not users:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        )

    user_row = users[0]
    if not bool(user_row["is_active"]) or int(user_row["token_version"]) != token_ver:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer valid.",
        )

    return AuthenticatedUser(
        user_id=int(user_row["user_id"]),
        full_name=str(user_row["full_name"]),
        email=str(user_row["email"]),
        role=str(user_row["role"]),
        token_version=int(user_row["token_version"]),
        created_at=user_row["created_at"],
        jti=jti,
        expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc).replace(tzinfo=None),
    )
