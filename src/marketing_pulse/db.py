"""MySQL 8.0 connection and parameterized batch-upsert helpers."""

from contextlib import contextmanager
from typing import Any, Iterator, Sequence
import mysql.connector
from mysql.connector.connection import MySQLConnection

from marketing_pulse.config import DbConfig


def _sanitize_db_error(exc: mysql.connector.Error, user: str) -> str:
    """Mask database username if present in connector error messages."""
    msg = str(getattr(exc, "msg", exc))
    if user:
        msg = msg.replace(user, "<MYSQL_USER>")
    return f"MySQL error {getattr(exc, 'errno', 'unknown')}: {msg}"


@contextmanager
def get_connection(config: DbConfig, use_database: bool = True) -> Iterator[MySQLConnection]:
    """Open a MySQL connection and ensure clean close on exit."""
    connect_kwargs: dict[str, Any] = {
        "host": config.host,
        "port": config.port,
        "user": config.user,
        "password": config.password,
    }
    if use_database:
        connect_kwargs["database"] = config.database
    if config.ssl_ca:
        if not config.ssl_verify_cert or not config.ssl_verify_identity:
            raise ValueError(
                "TLS certificate and identity verification must remain enabled when ssl_ca is configured."
            )
        connect_kwargs["ssl_ca"] = config.ssl_ca
        connect_kwargs["ssl_verify_cert"] = True
        connect_kwargs["ssl_verify_identity"] = True

    try:
        conn = mysql.connector.connect(**connect_kwargs)
    except mysql.connector.Error as exc:
        raise RuntimeError(_sanitize_db_error(exc, config.user)) from exc

    try:
        yield conn
    finally:
        conn.close()


def execute_many_upsert(
    conn: MySQLConnection,
    sql: str,
    rows: Sequence[tuple[Any, ...]],
) -> int:
    """Execute a parameterized batch INSERT/UPSERT and return affected row count."""
    if not rows:
        return 0
    cursor = conn.cursor()
    try:
        cursor.executemany(sql, list(rows))
        return cursor.rowcount
    finally:
        cursor.close()


def fetch_all_dicts(
    conn: MySQLConnection,
    sql: str,
    params: Sequence[Any] | None = None,
) -> list[dict[str, Any]]:
    """Run a parameterized SELECT query and return rows as dictionaries."""
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, tuple(params) if params else ())
        return list(cursor.fetchall())
    finally:
        cursor.close()
