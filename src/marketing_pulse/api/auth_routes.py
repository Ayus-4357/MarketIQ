"""Authentication routes: signup, login, logout, profile, change-password, and password reset."""

from datetime import datetime, timedelta, timezone
import smtplib
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
import mysql.connector

from marketing_pulse.api.auth_schemas import (
    AuthSessionResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    ResetPasswordRequest,
    SignupRequest,
    UserProfile,
)
from marketing_pulse.api.auth_security import (
    clear_auth_cookie,
    create_access_token,
    equalize_missing_user_timing,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    login_rate_limiter,
    set_auth_cookie,
    verify_password,
)
from marketing_pulse.api.dependencies import AuthenticatedUser, get_current_user
from marketing_pulse.api.email_service import (
    EmailNotConfiguredError,
    send_password_reset_email,
)
from marketing_pulse.config import load_auth_config, load_db_config, load_smtp_config
from marketing_pulse.db import fetch_all_dicts, get_connection

auth_router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _client_rate_keys(request: Request, email: str) -> tuple[str, str]:
    client_ip = request.client.host if request.client and request.client.host else "unknown"
    return f"ip:{client_ip}", f"ip_email:{client_ip}:{email}"


@auth_router.post(
    "/signup",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(payload: SignupRequest, response: Response) -> dict:
    """Register a new analyst account (public signup never assigns admin role)."""
    auth_cfg = load_auth_config()
    db_cfg = load_db_config()
    pw_hash = hash_password(payload.password)

    try:
        with get_connection(db_cfg, use_database=True) as conn:
            existing = fetch_all_dicts(
                conn,
                "SELECT user_id FROM users WHERE email = %s LIMIT 1",
                (payload.email,),
            )
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists.",
                )

            cursor = conn.cursor()
            try:
                cursor.execute(
                    """
                    INSERT INTO users (full_name, email, password_hash, role, is_active, token_version)
                    VALUES (%s, %s, %s, 'analyst', TRUE, 1)
                    """,
                    (payload.full_name, payload.email, pw_hash),
                )
                user_id = int(cursor.lastrowid)
                conn.commit()
            except mysql.connector.IntegrityError as exc:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists.",
                ) from exc
            finally:
                cursor.close()

            user_row = fetch_all_dicts(
                conn,
                "SELECT user_id, full_name, email, role, created_at FROM users WHERE user_id = %s",
                (user_id,),
            )[0]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        ) from exc

    token, _, _ = create_access_token(
        user_id=int(user_row["user_id"]),
        token_version=1,
        auth_cfg=auth_cfg,
    )
    set_auth_cookie(response, token, auth_cfg)

    return {
        "message": "Account registered successfully.",
        "expires_in": auth_cfg.jwt_expire_minutes * 60,
        "user": UserProfile(**user_row),
    }


@auth_router.post("/login", response_model=AuthSessionResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> dict:
    """Authenticate user with rate-limiting and issue an HttpOnly JWT cookie."""
    ip_key, combo_key = _client_rate_keys(request, payload.email)
    for key, limit in ((combo_key, 5), (ip_key, 20)):
        allowed, retry_after = login_rate_limiter.check_allowed(key, max_attempts=limit)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )

    auth_cfg = load_auth_config()
    db_cfg = load_db_config()

    try:
        with get_connection(db_cfg, use_database=True) as conn:
            rows = fetch_all_dicts(
                conn,
                """
                SELECT user_id, full_name, email, password_hash, role, is_active, token_version, created_at
                FROM users
                WHERE email = %s
                LIMIT 1
                """,
                (payload.email,),
            )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        ) from exc

    if not rows:
        equalize_missing_user_timing(payload.password)
        login_rate_limiter.record_failure(combo_key)
        login_rate_limiter.record_failure(ip_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user_row = rows[0]
    if not bool(user_row["is_active"]) or not verify_password(payload.password, user_row["password_hash"]):
        login_rate_limiter.record_failure(combo_key)
        login_rate_limiter.record_failure(ip_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    login_rate_limiter.reset(combo_key)
    login_rate_limiter.reset(ip_key)

    token, _, _ = create_access_token(
        user_id=int(user_row["user_id"]),
        token_version=int(user_row["token_version"]),
        auth_cfg=auth_cfg,
    )
    set_auth_cookie(response, token, auth_cfg)

    return {
        "message": "Login successful.",
        "expires_in": auth_cfg.jwt_expire_minutes * 60,
        "user": UserProfile(
            user_id=int(user_row["user_id"]),
            full_name=str(user_row["full_name"]),
            email=str(user_row["email"]),
            role=str(user_row["role"]),
            created_at=user_row["created_at"],
        ),
    }


@auth_router.post("/logout", response_model=MessageResponse)
def logout(
    response: Response,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Revoke current JWT jti and clear the HttpOnly session cookie."""
    auth_cfg = load_auth_config()
    db_cfg = load_db_config()

    try:
        with get_connection(db_cfg, use_database=True) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT IGNORE INTO revoked_tokens (jti, user_id, expires_at)
                VALUES (%s, %s, %s)
                """,
                (current_user.jti, current_user.user_id, current_user.expires_at),
            )
            conn.commit()
            cursor.close()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        ) from exc

    clear_auth_cookie(response, auth_cfg)
    return {"message": "Logged out successfully."}


@auth_router.get("/me", response_model=UserProfile)
def me(current_user: AuthenticatedUser = Depends(get_current_user)) -> UserProfile:
    """Return the authenticated user's profile."""
    return UserProfile(
        user_id=current_user.user_id,
        full_name=current_user.full_name,
        email=current_user.email,
        role=current_user.role,
        created_at=current_user.created_at,
    )


@auth_router.post("/change-password", response_model=AuthSessionResponse)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Verify current password, rotate password hash, invalidate all prior JWTs, and refresh cookie."""
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from current password.",
        )

    auth_cfg = load_auth_config()
    db_cfg = load_db_config()
    new_hash = hash_password(payload.new_password)

    try:
        with get_connection(db_cfg, use_database=True) as conn:
            user_row = fetch_all_dicts(
                conn,
                "SELECT password_hash, token_version FROM users WHERE user_id = %s LIMIT 1",
                (current_user.user_id,),
            )[0]

            if not verify_password(payload.current_password, user_row["password_hash"]):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Current password is incorrect.",
                )

            new_version = int(user_row["token_version"]) + 1
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE users
                SET password_hash = %s, token_version = %s
                WHERE user_id = %s
                """,
                (new_hash, new_version, current_user.user_id),
            )
            cursor.execute(
                """
                INSERT IGNORE INTO revoked_tokens (jti, user_id, expires_at)
                VALUES (%s, %s, %s)
                """,
                (current_user.jti, current_user.user_id, current_user.expires_at),
            )
            conn.commit()
            cursor.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        ) from exc

    new_token, _, _ = create_access_token(
        user_id=current_user.user_id,
        token_version=new_version,
        auth_cfg=auth_cfg,
    )
    set_auth_cookie(response, new_token, auth_cfg)

    return {
        "message": "Password changed successfully. Previous sessions have been invalidated.",
        "expires_in": auth_cfg.jwt_expire_minutes * 60,
        "user": UserProfile(
            user_id=current_user.user_id,
            full_name=current_user.full_name,
            email=current_user.email,
            role=current_user.role,
            created_at=current_user.created_at,
        ),
    }


@auth_router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest) -> dict:
    """Create a hashed single-use reset token and send email over SMTP (no fake recovery)."""
    smtp_cfg = load_smtp_config()
    if smtp_cfg is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset email service is not configured.",
        )

    auth_cfg = load_auth_config()
    db_cfg = load_db_config()
    generic_msg = "If an account with that email exists, password reset instructions have been sent."

    try:
        with get_connection(db_cfg, use_database=True) as conn:
            users = fetch_all_dicts(
                conn,
                "SELECT user_id, email, is_active FROM users WHERE email = %s LIMIT 1",
                (payload.email,),
            )
            if not users or not bool(users[0]["is_active"]):
                return {"message": generic_msg}

            user_id = int(users[0]["user_id"])
            raw_token, token_hash = generate_reset_token()
            now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
            expires_at = now_utc + timedelta(minutes=auth_cfg.reset_expire_minutes)

            cursor = conn.cursor()
            # Invalidate prior unused tokens for this user before issuing a new one.
            cursor.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = %s
                WHERE user_id = %s AND used_at IS NULL
                """,
                (now_utc, user_id),
            )
            cursor.execute(
                """
                INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
                VALUES (%s, %s, %s)
                """,
                (user_id, token_hash, expires_at),
            )
            conn.commit()
            cursor.close()

            reset_url = f"{auth_cfg.frontend_url}/reset-password?token={quote(raw_token)}"
            try:
                send_password_reset_email(
                    recipient_email=users[0]["email"],
                    reset_url=reset_url,
                    expire_minutes=auth_cfg.reset_expire_minutes,
                    smtp_cfg=smtp_cfg,
                )
            except (EmailNotConfiguredError, smtplib.SMTPException, OSError) as mail_exc:
                # Roll back unused reset token if email delivery failed.
                cleanup = conn.cursor()
                cleanup.execute(
                    "DELETE FROM password_reset_tokens WHERE token_hash = %s",
                    (token_hash,),
                )
                conn.commit()
                cleanup.close()
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Password reset email service is currently unavailable.",
                ) from mail_exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        ) from exc

    return {"message": generic_msg}


@auth_router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, response: Response) -> dict:
    """Validate single-use expiring hashed reset token, update password, and revoke sessions."""
    auth_cfg = load_auth_config()
    db_cfg = load_db_config()
    token_hash = hash_reset_token(payload.token)
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    new_hash = hash_password(payload.new_password)

    try:
        with get_connection(db_cfg, use_database=True) as conn:
            rows = fetch_all_dicts(
                conn,
                """
                SELECT reset_id, user_id, expires_at, used_at
                FROM password_reset_tokens
                WHERE token_hash = %s
                LIMIT 1
                """,
                (token_hash,),
            )
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired password reset token.",
                )

            token_row = rows[0]
            if token_row["used_at"] is not None or token_row["expires_at"] <= now_utc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired password reset token.",
                )

            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = %s
                WHERE reset_id = %s AND used_at IS NULL
                """,
                (now_utc, int(token_row["reset_id"])),
            )
            if cursor.rowcount != 1:
                conn.rollback()
                cursor.close()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired password reset token.",
                )

            cursor.execute(
                """
                UPDATE users
                SET password_hash = %s, token_version = token_version + 1
                WHERE user_id = %s
                """,
                (new_hash, int(token_row["user_id"])),
            )
            conn.commit()
            cursor.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        ) from exc

    clear_auth_cookie(response, auth_cfg)
    return {"message": "Password has been reset successfully. Please sign in with your new password."}
