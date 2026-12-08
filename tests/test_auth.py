"""Comprehensive authentication, authorization, revocation, rate-limit, and reset tests."""

from datetime import datetime, timedelta, timezone
import re
from typing import Iterator
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from marketing_pulse.api.auth_security import AUTH_COOKIE_NAME, hash_reset_token, login_rate_limiter
from marketing_pulse.api.main import create_app
from marketing_pulse.config import load_db_config
from marketing_pulse.db import fetch_all_dicts, get_connection


@pytest.fixture()
def test_email() -> Iterator[str]:
    email = f"analyst_{uuid4().hex[:8]}@example.com"
    login_rate_limiter.clear_all()
    yield email
    login_rate_limiter.clear_all()
    with get_connection(load_db_config()) as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM users WHERE email = %s", (email,))
        conn.commit()
        cur.close()


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/filters",
        "/api/v1/overview",
        "/api/v1/campaigns",
        "/api/v1/accounts/intelligence",
        "/api/v1/leads",
        "/api/v1/channels",
        "/api/v1/funnel",
        "/api/v1/pipeline/runs",
        "/api/v1/data-quality/issues",
        "/api/v1/auth/me",
    ],
)
def test_protected_endpoints_reject_unauthenticated_401(path: str) -> None:
    client = TestClient(create_app())
    resp = client.get(path)
    assert resp.status_code == 401


def test_signup_argon2_hash_no_admin_and_duplicate_409(test_email: str) -> None:
    client = TestClient(create_app())
    password = "StrongPass123"

    resp = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Test Analyst",
            "email": test_email,
            "password": password,
            "role": "admin",  # must be ignored; public signup always creates analyst
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["user"]["email"] == test_email
    assert body["user"]["role"] == "analyst"
    assert "access_token" not in body

    set_cookie = resp.headers.get("set-cookie", "").lower()
    assert AUTH_COOKIE_NAME in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    # Verify Argon2id hash stored in MySQL (never plaintext)
    with get_connection(load_db_config()) as conn:
        row = fetch_all_dicts(
            conn,
            "SELECT password_hash, role FROM users WHERE email = %s",
            (test_email,),
        )[0]
    assert row["password_hash"].startswith("$argon2id$")
    assert password not in row["password_hash"]
    assert row["role"] == "analyst"

    # Duplicate email registration blocked with 409
    dup = client.post(
        "/api/v1/auth/signup",
        json={"full_name": "Another User", "email": test_email, "password": password},
    )
    assert dup.status_code == 409


def test_login_rate_limiting_and_generic_401(test_email: str) -> None:
    client = TestClient(create_app())
    client.post(
        "/api/v1/auth/signup",
        json={"full_name": "Rate Limit User", "email": test_email, "password": "ValidPass123"},
    )
    client.post("/api/v1/auth/logout")

    # Unknown email vs wrong password return identical generic message
    unknown_resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"missing_{uuid4().hex[:6]}@example.com", "password": "Wrong123"},
    )
    assert unknown_resp.status_code == 401
    assert unknown_resp.json()["detail"] == "Invalid email or password."

    for _ in range(5):
        bad_resp = client.post(
            "/api/v1/auth/login",
            json={"email": test_email, "password": "WrongPassword99"},
        )
        assert bad_resp.status_code == 401
        assert bad_resp.json()["detail"] == "Invalid email or password."

    # 6th attempt must be throttled with 429
    throttled = client.post(
        "/api/v1/auth/login",
        json={"email": test_email, "password": "ValidPass123"},
    )
    assert throttled.status_code == 429
    assert "retry-after" in throttled.headers


def test_logout_revokes_token_and_blocks_reuse(test_email: str) -> None:
    client = TestClient(create_app())
    signup = client.post(
        "/api/v1/auth/signup",
        json={"full_name": "Session User", "email": test_email, "password": "SessionPass123"},
    )
    assert signup.status_code == 201
    captured_token = client.cookies.get(AUTH_COOKIE_NAME)
    assert captured_token

    # Protected analytics works while authenticated
    assert client.get("/api/v1/overview").status_code == 200

    # Logout revokes jti and clears cookie
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200
    assert client.get("/api/v1/overview").status_code == 401

    # Replaying captured token via Bearer or Cookie must still be rejected (401)
    replay = TestClient(create_app()).get(
        "/api/v1/overview",
        headers={"Authorization": f"Bearer {captured_token}"},
    )
    assert replay.status_code == 401


def test_change_password_invalidates_prior_tokens(test_email: str) -> None:
    client = TestClient(create_app())
    client.post(
        "/api/v1/auth/signup",
        json={"full_name": "Rotate User", "email": test_email, "password": "OldPass123"},
    )
    old_token = client.cookies.get(AUTH_COOKIE_NAME)
    assert old_token

    # Wrong current password rejected
    bad = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "WrongPass123", "new_password": "NewPass456"},
    )
    assert bad.status_code == 400

    # Valid change-password refreshes session and increments token_version
    ok = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "OldPass123", "new_password": "NewPass456"},
    )
    assert ok.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200

    # Old JWT must fail with 401
    old_client = TestClient(create_app())
    assert (
        old_client.get(
            "/api/v1/overview",
            headers={"Authorization": f"Bearer {old_token}"},
        ).status_code
        == 401
    )

    # Old password fails login, new password succeeds
    old_client.post("/api/v1/auth/logout")
    assert (
        old_client.post(
            "/api/v1/auth/login",
            json={"email": test_email, "password": "OldPass123"},
        ).status_code
        == 401
    )
    assert (
        old_client.post(
            "/api/v1/auth/login",
            json={"email": test_email, "password": "NewPass456"},
        ).status_code
        == 200
    )


def test_forgot_password_503_when_smtp_unconfigured(
    test_email: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    client = TestClient(create_app())
    resp = client.post("/api/v1/auth/forgot-password", json={"email": test_email})
    assert resp.status_code == 503


def test_forgot_and_reset_password_single_use_and_expiry(
    test_email: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent_messages: list[str] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: int = 10) -> None:
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def starttls(self) -> None:
            return None

        def login(self, user: str, password: str) -> None:
            return None

        def send_message(self, msg) -> None:
            sent_messages.append(msg.get_content())

    monkeypatch.setenv("SMTP_HOST", "smtp.mailtest.example")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("SMTP_USER", "mailer@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "test_smtp_secret")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "no-reply@example.com")
    monkeypatch.setattr("marketing_pulse.api.email_service.smtplib.SMTP", FakeSMTP)

    client = TestClient(create_app())
    client.post(
        "/api/v1/auth/signup",
        json={"full_name": "Reset User", "email": test_email, "password": "InitPass123"},
    )
    active_jwt = client.cookies.get(AUTH_COOKIE_NAME)

    # Non-existent email returns exact same generic 200 and sends 0 emails
    unknown_forgot = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": f"nobody_{uuid4().hex[:6]}@example.com"},
    )
    assert unknown_forgot.status_code == 200
    assert len(sent_messages) == 0

    # Existing email sends 1 reset email with generic 200 and never leaks raw token in HTTP body
    forgot = client.post("/api/v1/auth/forgot-password", json={"email": test_email})
    assert forgot.status_code == 200
    assert forgot.json()["message"] == unknown_forgot.json()["message"]
    assert len(sent_messages) == 1

    match = re.search(r"token=([A-Za-z0-9_\-]+)", sent_messages[0])
    assert match is not None
    raw_token = match.group(1)
    assert raw_token not in forgot.text

    # Confirm DB stores SHA-256 hash only
    token_hash = hash_reset_token(raw_token)
    with get_connection(load_db_config()) as conn:
        db_tok = fetch_all_dicts(
            conn,
            "SELECT reset_id, token_hash, used_at FROM password_reset_tokens WHERE token_hash = %s",
            (token_hash,),
        )
    assert len(db_tok) == 1
    assert db_tok[0]["token_hash"] == token_hash
    assert db_tok[0]["used_at"] is None

    # Valid reset succeeds, updates password, invalidates prior JWT
    reset_ok = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "ResetPass789"},
    )
    assert reset_ok.status_code == 200

    # Prior JWT must be rejected (token_version incremented)
    assert (
        TestClient(create_app())
        .get("/api/v1/overview", headers={"Authorization": f"Bearer {active_jwt}"})
        .status_code
        == 401
    )

    # Reusing the same single-use token must fail (400)
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "ResetPass999"},
    )
    assert reuse.status_code == 400

    # Issue a second token and backdate expires_at to test expiry enforcement
    client.post("/api/v1/auth/forgot-password", json={"email": test_email})
    match2 = re.search(r"token=([A-Za-z0-9_\-]+)", sent_messages[1])
    assert match2 is not None
    expired_token = match2.group(1)
    expired_hash = hash_reset_token(expired_token)
    with get_connection(load_db_config()) as conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE password_reset_tokens SET expires_at = %s WHERE token_hash = %s",
            (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=5), expired_hash),
        )
        conn.commit()
        cur.close()

    expired_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": expired_token, "new_password": "ExpiredTry123"},
    )
    assert expired_resp.status_code == 400

    # Confirm final login works with ResetPass789
    login_final = client.post(
        "/api/v1/auth/login",
        json={"email": test_email, "password": "ResetPass789"},
    )
    assert login_final.status_code == 200
