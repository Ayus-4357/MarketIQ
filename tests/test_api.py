"""Integration and validation tests for Marketing Pulse FastAPI analytics endpoints."""

from pathlib import Path
from typing import Iterator
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from marketing_pulse.api.auth_security import login_rate_limiter
from marketing_pulse.api.main import create_app
from marketing_pulse.config import DbConfig, load_db_config, load_server_config
from marketing_pulse.db import get_connection


@pytest.fixture(scope="module")
def auth_client() -> Iterator[TestClient]:
    """Authenticated TestClient backed by a temporary analyst user cleaned up after tests."""
    login_rate_limiter.clear_all()
    client = TestClient(create_app())
    email = f"api_suite_{uuid4().hex[:8]}@example.com"
    signup = client.post(
        "/api/v1/auth/signup",
        json={"full_name": "API Suite Analyst", "email": email, "password": "ApiSuitePass123"},
    )
    assert signup.status_code == 201
    try:
        yield client
    finally:
        login_rate_limiter.clear_all()
        with get_connection(load_db_config()) as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM users WHERE email = %s", (email,))
            conn.commit()
            cur.close()


def test_health_is_public_and_filters_require_auth(auth_client: TestClient) -> None:
    public_client = TestClient(create_app())
    health = public_client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["latestRun"]["rowsLoaded"] == 61

    # Filters require authentication
    assert public_client.get("/api/v1/filters").status_code == 401

    filters = auth_client.get("/api/v1/filters")
    assert filters.status_code == 200
    f_body = filters.json()
    assert "LinkedIn Ads" in f_body["channels"]
    assert f_body["leadStages"] == ["Lead", "MQL", "SQL", "Opportunity", "Closed-Won"]
    assert set(f_body["dqSources"]) == {"campaigns", "web_events", "crm_leads"}

    openapi = public_client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/api/v1/overview" in paths
    assert "/api/v1/auth/login" in paths


def test_overview_and_cors_headers(auth_client: TestClient) -> None:
    resp = auth_client.get(
        "/api/v1/overview",
        headers={"Origin": "http://127.0.0.1:5173"},
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    assert resp.headers.get("access-control-allow-credentials") == "true"
    data = resp.json()
    assert data["kpis"]["totalSpend"] == 119500.0
    assert data["kpis"]["attributedRevenue"] == 183400.0
    assert data["kpis"]["unattributedRevenue"] == 16500.0
    assert len(data["topCampaigns"]) == 5
    assert "spend" in data["topCampaigns"][0]
    assert len(data["topAccounts"]) == 5


def test_campaigns_filtering_and_zero_spend_roi(auth_client: TestClient) -> None:
    resp = auth_client.get("/api/v1/campaigns")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kpis"]["totalCount"] == 8
    by_id = {r["campaign_id"]: r for r in data["rows"]}
    assert by_id["CMP-106"]["spend"] == 0.0
    assert by_id["CMP-106"]["roi_pct"] is None

    filtered = auth_client.get(
        "/api/v1/campaigns", params={"channel": "LinkedIn Ads", "search": "ABM"}
    )
    assert filtered.status_code == 200
    f_data = filtered.json()
    assert f_data["kpis"]["totalCount"] == 1
    assert f_data["rows"][0]["campaign_id"] == "CMP-101"

    date_filtered = auth_client.get(
        "/api/v1/campaigns",
        params={"start_date": "2026-11-01", "end_date": "2026-12-31"},
    )
    assert date_filtered.status_code == 200
    assert date_filtered.json()["kpis"]["totalSpend"] < 119500.0


def test_accounts_intelligence_and_tier_filter(auth_client: TestClient) -> None:
    resp = auth_client.get("/api/v1/accounts/intelligence")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kpis"]["totalAccounts"] == 10
    assert "Not AI" in data["formulaNote"]
    assert data["rows"][0]["account_id"] == "ACC-201"
    assert data["rows"][0]["pulse_score"] == 95

    high_only = auth_client.get("/api/v1/accounts/intelligence", params={"tier": "High"})
    assert high_only.status_code == 200
    assert all(r["engagement_tier"] == "High" for r in high_only.json()["rows"])


def test_leads_pagination_and_attribution_reconciliation(auth_client: TestClient) -> None:
    resp = auth_client.get("/api/v1/leads", params={"page": 2, "page_size": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert data["kpis"]["totalLeads"] == 15
    assert data["kpis"]["attributedRevenue"] == 183400.0
    assert data["kpis"]["unattributedRevenue"] == 16500.0
    assert data["kpis"]["totalRevenue"] == 199900.0
    assert data["pagination"] == {
        "page": 2,
        "pageSize": 5,
        "totalItems": 15,
        "totalPages": 3,
    }
    assert len(data["rows"]) == 5


def test_channels_and_funnel_endpoints(auth_client: TestClient) -> None:
    ch = auth_client.get("/api/v1/channels")
    assert ch.status_code == 200
    ch_rows = {r["channel"]: r for r in ch.json()["rows"]}
    assert ch_rows["LinkedIn Ads"]["roi_pct"] == -9.48
    assert ch_rows["Organic Content"]["roi_pct"] is None

    ch_obj = auth_client.get("/api/v1/channels", params={"objective": "Demo Requests"})
    assert ch_obj.status_code == 200
    assert {r["channel"] for r in ch_obj.json()["rows"]} == {"Google Search", "LinkedIn Ads"}

    fn = auth_client.get("/api/v1/funnel")
    assert fn.status_code == 200
    fn_data = fn.json()
    assert [s["count"] for s in fn_data["stages"]] == [14, 13, 11, 9, 7]
    assert fn_data["kpis"]["disqualifiedLeadsTotal"] == 1

    fn_filtered = auth_client.get("/api/v1/funnel", params={"channel": "Display Ads"})
    assert fn_filtered.status_code == 200
    assert fn_filtered.json()["kpis"]["disqualifiedLeadsTotal"] == 1
    assert fn_filtered.json()["kpis"]["topOfFunnelLeads"] == 0


def test_pipeline_runs_and_data_quality_pagination(auth_client: TestClient) -> None:
    runs = auth_client.get("/api/v1/pipeline/runs", params={"status": "PARTIAL_SUCCESS"})
    assert runs.status_code == 200
    assert runs.json()["kpis"]["totalRuns"] >= 2

    dq = auth_client.get(
        "/api/v1/data-quality/issues",
        params={"source_name": "campaigns", "severity": "ERROR", "page": 1, "page_size": 3},
    )
    assert dq.status_code == 200
    dq_data = dq.json()
    assert len(dq_data["rows"]) == 3
    assert dq_data["pagination"]["pageSize"] == 3
    assert all(
        r["source_name"] == "campaigns" and r["severity"] == "ERROR" for r in dq_data["rows"]
    )


def test_empty_results_and_read_only_enforcement(auth_client: TestClient) -> None:
    empty_resp = auth_client.get("/api/v1/campaigns", params={"channel": "NonExistentChannel"})
    assert empty_resp.status_code == 200
    assert empty_resp.json()["rows"] == []
    assert empty_resp.json()["kpis"]["totalCount"] == 0
    assert empty_resp.json()["kpis"]["blendedRoiPct"] is None

    post_resp = auth_client.post("/api/v1/campaigns")
    assert post_resp.status_code == 405


@pytest.mark.parametrize(
    "path,params",
    [
        ("/api/v1/campaigns", {"status": "invalid_status"}),
        ("/api/v1/accounts/intelligence", {"tier": "SuperHigh"}),
        ("/api/v1/overview", {"start_date": "2026-12-10", "end_date": "2026-10-01"}),
        ("/api/v1/leads", {"page": 0}),
        ("/api/v1/leads", {"page_size": 500}),
        ("/api/v1/data-quality/issues", {"severity": "CRITICAL"}),
    ],
)
def test_invalid_query_params_return_422(
    auth_client: TestClient, path: str, params: dict
) -> None:
    resp = auth_client.get(path, params=params)
    assert resp.status_code == 422


def test_database_failure_returns_safe_503(
    auth_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _broken_conn(*args, **kwargs):
        raise RuntimeError("MySQL error 2003: synthetic_secret_should_not_leak")

    monkeypatch.setattr("marketing_pulse.api.routes.get_connection", _broken_conn)
    resp = auth_client.get("/api/v1/overview")
    assert resp.status_code == 503
    assert resp.json() == {"detail": "Database service unavailable."}
    assert "synthetic_secret_should_not_leak" not in resp.text


def test_load_server_config_defaults_and_overrides(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    missing_env = tmp_path / ".env"
    monkeypatch.delenv("HOST", raising=False)
    monkeypatch.delenv("PORT", raising=False)

    default_cfg = load_server_config(env_path=missing_env)
    assert default_cfg.host == "127.0.0.1"
    assert default_cfg.port == 8000

    monkeypatch.setenv("HOST", "0.0.0.0")
    monkeypatch.setenv("PORT", "9090")
    prod_cfg = load_server_config(env_path=missing_env)
    assert prod_cfg.host == "0.0.0.0"
    assert prod_cfg.port == 9090


@pytest.mark.parametrize("bad_port", ["abc", "0", "65536"])
def test_load_server_config_rejects_invalid_port(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, bad_port: str
) -> None:
    monkeypatch.setenv("PORT", bad_port)
    with pytest.raises(ValueError):
        load_server_config(env_path=tmp_path / ".env")


def test_load_db_config_local_without_tls_preserves_connect_kwargs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    missing_env = tmp_path / ".env"
    monkeypatch.setenv("MYSQL_HOST", "localhost")
    monkeypatch.setenv("MYSQL_PORT", "3306")
    monkeypatch.setenv("MYSQL_USER", "local_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "local_pass")
    monkeypatch.setenv("MYSQL_DATABASE", "marketing_pulse")
    monkeypatch.delenv("MYSQL_SSL_CA", raising=False)
    monkeypatch.delenv("MYSQL_SSL_VERIFY_CERT", raising=False)
    monkeypatch.delenv("MYSQL_SSL_VERIFY_IDENTITY", raising=False)

    cfg = load_db_config(env_path=missing_env)
    assert cfg.ssl_ca is None
    assert cfg.ssl_verify_cert is True
    assert cfg.ssl_verify_identity is True

    captured: dict = {}

    class _DummyConn:
        def close(self) -> None:
            captured["closed"] = True

    def _fake_connect(**kwargs):
        captured["kwargs"] = kwargs
        return _DummyConn()

    monkeypatch.setattr("marketing_pulse.db.mysql.connector.connect", _fake_connect)
    with get_connection(cfg):
        pass

    assert captured["kwargs"] == {
        "host": "localhost",
        "port": 3306,
        "user": "local_user",
        "password": "local_pass",
        "database": "marketing_pulse",
    }
    assert captured["closed"] is True


def test_load_db_config_tidb_tls_passes_ssl_kwargs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    missing_env = tmp_path / ".env"
    ca_file = tmp_path / "isrgrootx1.pem"
    ca_file.write_text("-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----\n", encoding="utf-8")

    monkeypatch.setenv("MYSQL_HOST", "gateway01.ap-southeast-1.prod.aws.tidbcloud.com")
    monkeypatch.setenv("MYSQL_PORT", "4000")
    monkeypatch.setenv("MYSQL_USER", "cluster123.app")
    monkeypatch.setenv("MYSQL_PASSWORD", "tidb_test_pass")
    monkeypatch.setenv("MYSQL_DATABASE", "marketing_pulse")
    monkeypatch.setenv("MYSQL_SSL_CA", str(ca_file))
    monkeypatch.setenv("MYSQL_SSL_VERIFY_CERT", "true")
    monkeypatch.setenv("MYSQL_SSL_VERIFY_IDENTITY", "true")

    cfg = load_db_config(env_path=missing_env)
    assert cfg.host == "gateway01.ap-southeast-1.prod.aws.tidbcloud.com"
    assert cfg.port == 4000
    assert cfg.ssl_ca == str(ca_file.resolve())
    assert cfg.ssl_verify_cert is True
    assert cfg.ssl_verify_identity is True

    captured: dict = {}

    class _DummyConn:
        def close(self) -> None:
            captured["closed"] = True

    def _fake_connect(**kwargs):
        captured["kwargs"] = kwargs
        return _DummyConn()

    monkeypatch.setattr("marketing_pulse.db.mysql.connector.connect", _fake_connect)
    with get_connection(cfg):
        pass

    assert captured["kwargs"]["ssl_ca"] == str(ca_file.resolve())
    assert captured["kwargs"]["ssl_verify_cert"] is True
    assert captured["kwargs"]["ssl_verify_identity"] is True
    assert captured["closed"] is True


def test_load_db_config_rejects_invalid_tls_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    missing_env = tmp_path / ".env"
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----\n", encoding="utf-8")

    monkeypatch.setenv("MYSQL_USER", "tidb_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "tidb_pass")
    monkeypatch.setenv("MYSQL_PORT", "4000")

    # Missing CA file
    monkeypatch.setenv("MYSQL_SSL_CA", str(tmp_path / "missing-ca.pem"))
    monkeypatch.delenv("MYSQL_SSL_VERIFY_CERT", raising=False)
    monkeypatch.delenv("MYSQL_SSL_VERIFY_IDENTITY", raising=False)
    with pytest.raises(ValueError, match="MYSQL_SSL_CA file not found"):
        load_db_config(env_path=missing_env)

    # Disabling verification with CA configured is rejected
    monkeypatch.setenv("MYSQL_SSL_CA", str(ca_file))
    monkeypatch.setenv("MYSQL_SSL_VERIFY_CERT", "false")
    with pytest.raises(ValueError, match="must be true"):
        load_db_config(env_path=missing_env)

    monkeypatch.setenv("MYSQL_SSL_VERIFY_CERT", "true")
    monkeypatch.setenv("MYSQL_SSL_VERIFY_IDENTITY", "false")
    with pytest.raises(ValueError, match="must be true"):
        load_db_config(env_path=missing_env)

    # Invalid boolean is rejected
    monkeypatch.setenv("MYSQL_SSL_VERIFY_IDENTITY", "maybe")
    with pytest.raises(ValueError, match="Invalid boolean"):
        load_db_config(env_path=missing_env)

    # Direct get_connection guard against disabled verification
    unsafe_cfg = DbConfig(
        host="gateway01.example.com",
        port=4000,
        user="u",
        password="p",
        database="marketing_pulse",
        ssl_ca=str(ca_file),
        ssl_verify_cert=False,
        ssl_verify_identity=True,
    )
    with pytest.raises(ValueError, match="verification must remain enabled"):
        with get_connection(unsafe_cfg):
            pass
