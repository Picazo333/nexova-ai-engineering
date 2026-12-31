"""Operational metrics over telemetry_events.

Load filters in SQL. Pandas refines, converts timestamps, groups and aggregates.
The endpoint owns the date window and the cache. These functions only read.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

import pandas as pd
from sqlalchemy import bindparam, create_engine, text
from sqlalchemy.pool import NullPool

CATALOGUE_EVENT_TYPES = (
    "inbound_order_created",
    "outbound_order_created",
    "stock_threshold_triggered",
    "direct_stock_edit_rejected",
    "kit_cost_variance_detected",
    "login_failed",
    "login_succeeded",
    "session_expired",
    "credential_rejected",
    "password_reset_requested",
    "api_latency_recorded",
    "page_load_recorded",
    "frontend_exception_recorded",
    "api_response_failed",
    "section_viewed",
    "flow_abandoned",
    "order_validation_failed",
    "asset_created",
    "catalogue_gap_recorded",
    "web_vital_recorded",
)
LATENCY_EVENT_TYPES = ("api_latency_recorded",)
_ALLOWED_COLUMNS = frozenset({"timestamp", "event_type", "level", "value", "tags"})


class TelemetryReportError(RuntimeError):
    """The report could not read telemetry_events."""


def load_events(
    start_date: datetime,
    end_date: datetime,
    event_types: tuple[str, ...],
    columns: tuple[str, ...],
) -> pd.DataFrame:
    """Read the rows of one metric. Timestamp bounds and event_type stay in SQL."""
    if start_date.tzinfo is None or end_date.tzinfo is None:
        raise ValueError("periodo sin zona")
    if start_date >= end_date:
        raise ValueError("periodo")
    if not event_types:
        raise ValueError("event_type")
    selected = tuple(columns)
    if not selected or not set(selected).issubset(_ALLOWED_COLUMNS):
        raise ValueError("columnas")
    # Reporting must never bootstrap inventory/telemetry or create a schema.
    # Resolve the configured PostgreSQL target, not its writing lifecycle.
    from app.inventory.database import (
        database_url, inventory_schema, normalize_database_url,
    )

    try:
        schema = inventory_schema()  # validates the identifier before interpolation
        engine = create_engine(normalize_database_url(database_url()), poolclass=NullPool)
    except Exception as exc:
        raise TelemetryReportError("database") from exc
    statement = text(
        "SELECT "
        + ", ".join(selected)
        + f' FROM "{schema}".telemetry_events'
        + " WHERE timestamp >= :start_date AND timestamp < :end_date"
        + " AND event_type IN :event_types"
    ).bindparams(bindparam("event_types", expanding=True))
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            rows = connection.execute(
                statement,
                {
                    "start_date": start_date,
                    "end_date": end_date,
                    "event_types": list(event_types),
                },
            ).mappings().all()
    except TelemetryReportError:
        raise
    except Exception as exc:
        raise TelemetryReportError(type(exc).__name__) from exc
    finally:
        engine.dispose()
    payload = list(map(dict, rows))
    return pd.DataFrame(payload, columns=list(selected))


def events_per_day(start_date: datetime, end_date: datetime) -> list[dict[str, Any]]:
    """How many events of each catalogue type occur on each UTC day."""
    loaded = load_events(start_date, end_date, CATALOGUE_EVENT_TYPES, ("timestamp", "event_type"))
    return _events_per_day(loaded)


def error_rate_by_type(start_date: datetime, end_date: datetime) -> list[dict[str, Any]]:
    """Share of level=error rows per event type and UTC day."""
    loaded = load_events(
        start_date,
        end_date,
        CATALOGUE_EVENT_TYPES,
        ("timestamp", "event_type", "level"),
    )
    return _error_rate_by_type(loaded)


def latency_by_day(start_date: datetime, end_date: datetime) -> list[dict[str, Any]]:
    """Mean api_latency_recorded duration per route template and UTC day."""
    loaded = load_events(
        start_date,
        end_date,
        LATENCY_EVENT_TYPES,
        ("timestamp", "value", "tags"),
    )
    return _latency_by_day(loaded)


def _events_per_day(loaded: pd.DataFrame) -> list[dict[str, Any]]:
    frame = loaded.dropna(subset=["event_type"])
    frame = _convert_timestamp(frame)
    if frame.empty:
        return []
    grouped = frame.groupby(["date", "event_type"], sort=True).agg(count=("event_type", "count"))
    return _json_records(grouped.reset_index())


def _error_rate_by_type(loaded: pd.DataFrame) -> list[dict[str, Any]]:
    frame = loaded.dropna(subset=["event_type", "level"]).copy()
    frame["is_error"] = frame["level"].eq("error").astype(int)
    frame = _convert_timestamp(frame)
    if frame.empty:
        return []
    grouped = frame.groupby(["date", "event_type"], sort=True).agg(
        events=("is_error", "count"),
        errors=("is_error", "sum"),
    )
    grouped["error_rate"] = grouped["errors"] / grouped["events"]
    return _json_records(grouped.reset_index())


def _latency_by_day(loaded: pd.DataFrame) -> list[dict[str, Any]]:
    if loaded.empty:
        return []
    frame = loaded.copy()
    frame["tags"] = frame["tags"].map(_tag_dict)
    extracted = pd.json_normalize(frame["tags"].tolist())
    if "route_template" not in extracted.columns:
        return []
    frame = frame.reset_index(drop=True)
    frame["route_template"] = extracted["route_template"].to_numpy()
    frame = frame.dropna(subset=["route_template"])
    frame = frame.loc[frame["route_template"].map(_nonempty_text)]
    frame["duration_ms"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["duration_ms"])
    frame = _convert_timestamp(frame)
    if frame.empty:
        return []
    grouped = frame.groupby(["date", "route_template"], sort=True).agg(
        samples=("duration_ms", "count"),
        latency_ms_mean=("duration_ms", "mean"),
    )
    return _json_records(grouped.reset_index())


def _convert_timestamp(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    if frame.empty:
        return frame
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    frame = frame.dropna(subset=["timestamp"])
    if frame.empty:
        return frame
    frame["date"] = frame["timestamp"].dt.date.astype(str)
    return frame


def _tag_dict(value: object) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.startswith("{"):
        loaded = json.loads(value)
        if isinstance(loaded, dict):
            return loaded
    return {}


def _nonempty_text(value: object) -> bool:
    return isinstance(value, str) and len(value) > 0


def _plain(value: object) -> object:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    item = getattr(value, "item", None)
    if callable(item):
        return item()
    raise TypeError(type(value).__name__)


def _json_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    payload = frame.to_dict(orient="records")
    return json.loads(json.dumps(payload, default=_plain))
