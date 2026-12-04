"""GET /telemetry/report. The period is resolved once. The pipeline is cached."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from time import monotonic
from typing import Any

from app.telemetry.analysis import (
    TelemetryReportError,
    error_rate_by_type,
    events_per_day,
    latency_by_day,
)

REPORT_TTL_SECONDS = 60.0
_CACHE: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}


def clear_report_cache() -> None:
    _CACHE.clear()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.replace(microsecond=0)


def iso_utc(value: datetime) -> str:
    text = _as_utc(value).isoformat(timespec="seconds")
    if text.endswith("+00:00"):
        return text[:-6] + "Z"
    return text


def resolve_period(
    start_date: datetime | None,
    end_date: datetime | None,
) -> tuple[datetime, datetime]:
    """Default window is the last 7 days. Start is inclusive, end is exclusive."""
    end = _as_utc(end_date) if end_date is not None else _as_utc(utcnow())
    start = _as_utc(start_date) if start_date is not None else end - timedelta(days=7)
    if start >= end:
        raise ValueError("periodo")
    return start, end


def build_report(start_date: datetime, end_date: datetime) -> dict[str, Any]:
    return {
        "period": {"from": iso_utc(start_date), "to": iso_utc(end_date)},
        "metrics": {
            "events_per_day": events_per_day(start_date, end_date),
            "error_rate_by_type": error_rate_by_type(start_date, end_date),
            "latency_by_day": latency_by_day(start_date, end_date),
        },
    }


def cached_report(start_date: datetime, end_date: datetime) -> dict[str, Any]:
    key = (iso_utc(start_date), iso_utc(end_date))
    now = monotonic()
    found = _CACHE.get(key)
    if found is not None and now - found[0] < REPORT_TTL_SECONDS:
        return found[1]
    report = build_report(start_date, end_date)
    _CACHE[key] = (now, report)
    return report
