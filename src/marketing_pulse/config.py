"""Environment and path configuration for Marketing Pulse ETL."""

from dataclasses import dataclass, field
import os
from pathlib import Path
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class DbConfig:
    """MySQL connection settings loaded from environment variables."""

    host: str
    port: int
    user: str
    password: str = field(repr=False)
    database: str
    ssl_ca: str | None = None
    ssl_verify_cert: bool = True
    ssl_verify_identity: bool = True


@dataclass(frozen=True)
class PathConfig:
    """Filesystem locations for sample inputs and quarantine outputs."""

    root_dir: Path
    sample_data_dir: Path
    quarantine_dir: Path
    schema_file: Path


def load_db_config(env_path: Path | None = None) -> DbConfig:
    """Load MySQL connection configuration from `.env` without exposing secrets."""
    target_env = env_path or (PROJECT_ROOT / ".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env)

    host = os.getenv("MYSQL_HOST", "localhost").strip()
    port_raw = os.getenv("MYSQL_PORT", "3306").strip()
    user = os.getenv("MYSQL_USER", "").strip()
    password = os.getenv("MYSQL_PASSWORD", "")
    database = os.getenv("MYSQL_DATABASE", "marketing_pulse").strip()

    if not user:
        raise ValueError("MYSQL_USER is required in environment or .env")
    if password is None or password == "":
        raise ValueError("MYSQL_PASSWORD is required in environment or .env")

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid MYSQL_PORT value: {port_raw!r}") from exc

    if not (1 <= port <= 65535):
        raise ValueError(f"MYSQL_PORT must be between 1 and 65535, got {port}")

    ssl_ca_raw = os.getenv("MYSQL_SSL_CA", "").strip()
    ssl_verify_cert = _parse_strict_bool(
        os.getenv("MYSQL_SSL_VERIFY_CERT", "true"),
        "MYSQL_SSL_VERIFY_CERT",
    )
    ssl_verify_identity = _parse_strict_bool(
        os.getenv("MYSQL_SSL_VERIFY_IDENTITY", "true"),
        "MYSQL_SSL_VERIFY_IDENTITY",
    )

    ssl_ca: str | None = None
    if ssl_ca_raw:
        if not ssl_verify_cert or not ssl_verify_identity:
            raise ValueError(
                "MYSQL_SSL_VERIFY_CERT and MYSQL_SSL_VERIFY_IDENTITY must be true when MYSQL_SSL_CA is configured."
            )
        ca_path = Path(ssl_ca_raw)
        if not ca_path.is_absolute():
            ca_path = PROJECT_ROOT / ca_path
        resolved_ca = ca_path.resolve()
        if not resolved_ca.is_file():
            raise ValueError(f"MYSQL_SSL_CA file not found: {ssl_ca_raw!r}")
        ssl_ca = str(resolved_ca)

    return DbConfig(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        ssl_ca=ssl_ca,
        ssl_verify_cert=ssl_verify_cert,
        ssl_verify_identity=ssl_verify_identity,
    )


def get_path_config(base_dir: Path | None = None) -> PathConfig:
    """Return project directory paths for inputs, quarantine outputs, and SQL."""
    root = base_dir or PROJECT_ROOT
    return PathConfig(
        root_dir=root,
        sample_data_dir=root / "data" / "sample",
        quarantine_dir=root / "data" / "quarantine",
        schema_file=root / "sql" / "schema.sql",
    )


@dataclass(frozen=True)
class AuthConfig:
    """JWT and cookie settings loaded from environment variables."""

    jwt_secret: str = field(repr=False)
    jwt_algorithm: str
    jwt_expire_minutes: int
    reset_expire_minutes: int
    cookie_secure: bool
    cookie_samesite: str
    frontend_url: str


@dataclass(frozen=True)
class SmtpConfig:
    """SMTP delivery settings for real password-reset emails."""

    host: str
    port: int
    use_tls: bool
    user: str
    password: str = field(repr=False)
    from_email: str


@dataclass(frozen=True)
class ServerConfig:
    """FastAPI server bind host and port loaded from environment variables."""

    host: str
    port: int


def load_server_config(env_path: Path | None = None) -> ServerConfig:
    """Load FastAPI bind host and port with local development defaults."""
    target_env = env_path or (PROJECT_ROOT / ".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env)

    host = os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1"
    port_raw = os.getenv("PORT", "8000").strip() or "8000"

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid PORT value: {port_raw!r}") from exc

    if not (1 <= port <= 65535):
        raise ValueError(f"PORT must be between 1 and 65535, got {port}")

    return ServerConfig(host=host, port=port)


def _parse_bool(raw: str, default: bool = False) -> bool:
    val = raw.strip().lower()
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    return default


def _parse_strict_bool(raw: str, setting_name: str) -> bool:
    val = raw.strip().lower()
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    raise ValueError(f"Invalid boolean value for {setting_name}: {raw!r}")


def load_auth_config(env_path: Path | None = None) -> AuthConfig:
    """Load JWT and cookie settings strictly from environment variables."""
    target_env = env_path or (PROJECT_ROOT / ".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env)

    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if len(secret) < 32 or secret == "replace_with_at_least_32_char_random_secret":
        raise ValueError("JWT_SECRET_KEY must be set in environment/.env and be at least 32 characters.")

    jwt_exp = int(os.getenv("JWT_EXPIRE_MINUTES", "60").strip())
    reset_exp = int(os.getenv("PASSWORD_RESET_EXPIRE_MINUTES", "15").strip())
    cookie_secure = _parse_bool(os.getenv("COOKIE_SECURE", "false"), default=False)
    samesite = os.getenv("COOKIE_SAMESITE", "lax").strip().lower()
    if samesite not in ("lax", "strict", "none"):
        samesite = "lax"
    frontend_url = os.getenv("APP_FRONTEND_URL", "http://127.0.0.1:5173").strip().rstrip("/")

    return AuthConfig(
        jwt_secret=secret,
        jwt_algorithm="HS256",
        jwt_expire_minutes=jwt_exp,
        reset_expire_minutes=reset_exp,
        cookie_secure=cookie_secure,
        cookie_samesite=samesite,
        frontend_url=frontend_url,
    )


def load_smtp_config(env_path: Path | None = None) -> SmtpConfig | None:
    """Load SMTP settings from environment variables; returns None if unconfigured."""
    target_env = env_path or (PROJECT_ROOT / ".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env)

    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    from_email = os.getenv("SMTP_FROM_EMAIL", "").strip()
    port_raw = os.getenv("SMTP_PORT", "587").strip()
    use_tls = _parse_bool(os.getenv("SMTP_USE_TLS", "true"), default=True)

    placeholders = {"", "smtp.example.com", "your_smtp_username", "your_smtp_app_password"}
    if host in placeholders or user in placeholders or password in placeholders or not from_email:
        return None

    try:
        port = int(port_raw)
    except ValueError:
        return None

    return SmtpConfig(
        host=host,
        port=port,
        use_tls=use_tls,
        user=user,
        password=password,
        from_email=from_email,
    )
