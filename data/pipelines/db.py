"""Postgres for the reporting pipeline.

The flow reads the Prefect Secret block `nexova-postgres` when a Prefect API
is configured. `DATABASE_URL` is the local fallback. Neither value is written
into the repository or into log lines.
"""

from __future__ import annotations

import os
import re
import threading
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parents[2]
REPORTING_SQL = ROOT / "services" / "reporting" / "sql" / "001_reporting.sql"
TELEMETRY_SQL = ROOT / "services" / "api" / "app" / "telemetry" / "sql" / "001_telemetry_events.sql"
PIPELINE_NAME = "weekly_office_program_performance"
_URL_IN_TEXT = re.compile(r"[a-z][a-z0-9+.-]*://\S+", re.IGNORECASE)

_engine: Engine | None = None
_engine_url: str | None = None
_applied: set[str] = set()
_block_value: str | None = None
_block_api: str | None = None
_lock = threading.Lock()


class ReportingDatabaseError(RuntimeError):
    """The reporting database URL is missing or the schema could not be opened."""


def reset_engine() -> None:
    """Drop the cached pool. Tests call this between cases."""
    global _engine, _engine_url, _block_value, _block_api
    with _lock:
        if _engine is not None:
            _engine.dispose()
        _engine = None
        _engine_url = None
        _applied.clear()
        _block_value = None
        _block_api = None


def public_error(exc: BaseException) -> str:
    """Failure text safe to store. Connection URLs are removed."""
    message = _URL_IN_TEXT.sub("[url]", str(exc)).strip()
    text_value = type(exc).__name__ if not message else f"{type(exc).__name__}: {message}"
    return text_value[:400]


def resolve_database_url() -> str:
    """Prefer the nexova-postgres block. Fall back to DATABASE_URL."""
    block = _read_block()
    if block:
        return _normalize(block)
    env = os.environ.get("DATABASE_URL", "").strip()
    if not env:
        raise ReportingDatabaseError("database")
    return _normalize(env)


def get_engine() -> Engine:
    global _engine, _engine_url
    url = resolve_database_url()
    with _lock:
        if _engine is not None and _engine_url == url:
            return _engine
        if _engine is not None:
            _engine.dispose()
        engine = create_engine(url, poolclass=NullPool, pool_pre_ping=True)
        ensure_schema(engine)
        _engine = engine
        _engine_url = url
        return engine


def ensure_schema(engine: Engine) -> None:
    """Create reporting tables and, if needed, the existing telemetry table."""
    key = str(engine.url)
    if key in _applied:
        return
    _apply(engine, TELEMETRY_SQL)
    _apply(engine, REPORTING_SQL)
    _applied.add(key)


def _apply(engine: Engine, path: Path) -> None:
    script = path.read_text(encoding="utf-8")
    with engine.begin() as connection:
        for statement in _statements(script):
            connection.exec_driver_sql(statement)


def _normalize(url: str) -> str:
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    if not url.startswith("postgresql+psycopg2://"):
        raise ReportingDatabaseError("database")
    return url


def _prefect_api_url() -> str:
    """The active Prefect API, from the environment or from Prefect settings."""
    if "PREFECT_API_URL" in os.environ:
        return os.environ.get("PREFECT_API_URL", "").strip()
    try:
        from prefect.settings import PREFECT_API_URL

        value = PREFECT_API_URL.value()
    except Exception:
        return ""
    return str(value).strip() if value else ""


def _read_block() -> str:
    """Load Secret block nexova-postgres. An unset Prefect API skips the call."""
    global _block_value, _block_api
    api = _prefect_api_url()
    if not api:
        return ""
    if _block_api == api and _block_value is not None:
        return _block_value
    value = ""
    try:
        from prefect.blocks.system import Secret

        block = Secret.load("nexova-postgres")
        loaded = block.get()
        if isinstance(loaded, str):
            value = loaded.strip()
    except Exception:
        value = ""
    _block_api = api
    _block_value = value
    return value


def _statements(script: str) -> list[str]:
    """Split SQL. Semicolons inside quotes and dollar quotes stay put."""
    parts: list[str] = []
    buf: list[str] = []
    dollar = False
    single = False
    index = 0
    while index < len(script):
        if not single and script.startswith("$$", index):
            dollar = not dollar
            buf.append("$$")
            index += 2
            continue
        char = script[index]
        if char == "'" and not dollar:
            if single and script.startswith("''", index):
                buf.append("''")
                index += 2
                continue
            single = not single
            buf.append(char)
            index += 1
            continue
        if char == ";" and not dollar and not single:
            statement = "".join(buf).strip()
            if statement:
                parts.append(statement)
            buf = []
            index += 1
            continue
        buf.append(char)
        index += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def count_telemetry_events(engine: Engine | None = None) -> int:
    """Read-only row count. Used to prove the load does not write the source."""
    opened = engine or get_engine()
    with opened.connect() as connection:
        value = connection.execute(text("SELECT count(*) FROM telemetry_events")).scalar_one()
    return int(value)
