"""Pure transform for the weekly office and programme grain.

The metric maths is Pandas groupby. This module does not open a database and
does not import Prefect. data/pipelines/weekly_office_program.py is the task
boundary.
"""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any

import pandas as pd

BUSINESS_EVENT_TYPES = (
    "inbound_order_created",
    "outbound_order_created",
    "stock_threshold_triggered",
    "kit_cost_variance_detected",
)
ORDER_DEDUP_TYPES = (
    "inbound_order_created",
    "outbound_order_created",
    "kit_cost_variance_detected",
)
OFFICE_CURRENCY = {"valencia": "EUR", "miami": "USD"}
_MONEY = Decimal("0.01")


def parse_now(value: str | datetime | None) -> datetime:
    """UTC timestamp used to place the Monday schedule window."""
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        parsed = value
    else:
        text = value[:-1] + "+00:00" if value.endswith("Z") else value
        parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError("now")
    return parsed.astimezone(timezone.utc)


def parse_week_start(value: str | date | None) -> date | None:
    """A Monday date, or None when the caller wants the scheduled two-week window."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        day = value.date()
    elif isinstance(value, date):
        day = value
    else:
        try:
            day = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("week_start") from exc
    if day.weekday() != 0:
        raise ValueError("week_start")
    return day


def resolve_window(now: datetime, week_start: date | None) -> tuple[datetime, datetime]:
    """Inclusive start and exclusive end.

    With no week, the window is the closed ISO week plus the ISO week that
    contains `now` (the Monday 06:00 UTC schedule). With a Monday, the window
    is that date through the next Monday.
    """
    if now.tzinfo is None:
        raise ValueError("now")
    now = now.astimezone(timezone.utc)
    if week_start is None:
        this_monday = now.date() - timedelta(days=now.date().weekday())
        start_day = this_monday - timedelta(days=7)
        end_day = this_monday + timedelta(days=7)
    else:
        if week_start.weekday() != 0:
            raise ValueError("week_start")
        start_day = week_start
        end_day = week_start + timedelta(days=7)
    start = datetime.combine(start_day, time.min, tzinfo=timezone.utc)
    end = datetime.combine(end_day, time.min, tzinfo=timezone.utc)
    return start, end


def money_from_minor(minor: int) -> str:
    """Minor units to a two-decimal major-unit string. 100050 -> '1240.50'."""
    quantized = (Decimal(int(minor)) / Decimal(100)).quantize(_MONEY)
    return format(quantized, "f")


def transform_weekly_office_program(records: list[dict[str, Any]]) -> dict[str, Any]:
    """One grain per office, programme, and Monday.

    Dedup keeps the earliest timestamp, then the smallest id, for each
    eventId. inbound, outbound, and kit-cost events also keep one row per
    (event_type, order_id). stock_threshold_triggered stays on eventId only.
    """
    usable, stats = _prepare(records)
    stats["grains"] = _aggregate(usable)
    return stats


def total_material_cost(records: Any) -> list[dict[str, Any]]:
    """Material Cost per Office/Programme.

    Sum of total_cost_minor / 100 on deduped inbound_order_created. A null,
    bool, float, or string cost is not a number and is left out of the sum.
    """
    usable, _stats = _prepare(records)
    return _measure_rows(measure_total_material_cost(usable), "total_material_cost", money=True)


def kits_delivered_count(records: Any) -> list[dict[str, Any]]:
    """Kits Delivered. One deduped outbound_order_created counts as one kit.

    quantity is not added into the count.
    """
    usable, _stats = _prepare(records)
    return _measure_rows(
        measure_event_count(usable, "outbound_order_created"),
        "kits_delivered_count",
        money=False,
    )


def shortage_events_count(records: Any) -> list[dict[str, Any]]:
    """Shortage Frequency. Count of deduped stock_threshold_triggered.

    A shared order_id does not collapse two shortage crossings.
    """
    usable, _stats = _prepare(records)
    return _measure_rows(
        measure_event_count(usable, "stock_threshold_triggered"),
        "shortage_events_count",
        money=False,
    )


def cost_variance_events_count(records: Any) -> list[dict[str, Any]]:
    """Cost Variance Frequency. Count of deduped kit_cost_variance_detected.

    unit_cost_minor on that event is not added into total_material_cost.
    """
    usable, _stats = _prepare(records)
    return _measure_rows(
        measure_event_count(usable, "kit_cost_variance_detected"),
        "cost_variance_events_count",
        money=False,
    )


def _empty_stats() -> dict[str, Any]:
    return {
        "records_read": 0,
        "records_after_dedup": 0,
        "records_skipped": 0,
        "missing_total_cost_minor": 0,
        "currency_conflict": 0,
        "missing_dimension": 0,
        "event_type_counts": {name: 0 for name in BUSINESS_EVENT_TYPES},
        "distinct_session_id": 0,
        "offices_present": [],
    }


def _prepare(records: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Usable rows plus the skip counts. A non-list or a non-dict row is ignored."""
    if not isinstance(records, list):
        return pd.DataFrame(), _empty_stats()
    dicts = [item for item in records if isinstance(item, dict)]
    if not dicts:
        return pd.DataFrame(), _empty_stats()

    frame = _frame(dicts)
    counts = {name: 0 for name in BUSINESS_EVENT_TYPES}
    distinct_session_id = int(frame["session_id"].dropna().nunique())
    offices_present = sorted(
        {office for office in frame["office"].dropna().unique() if office in OFFICE_CURRENCY}
    )
    ordered = frame.sort_values(["timestamp", "id"], kind="mergesort")
    deduped = ordered.drop_duplicates(subset=["event_id"], keep="first")
    has_order = deduped["event_type"].isin(ORDER_DEDUP_TYPES) & deduped["order_key"].notna()
    by_order = deduped.loc[has_order].drop_duplicates(["event_type", "order_key"], keep="first")
    kept = pd.concat([by_order, deduped.loc[~has_order]], ignore_index=True)
    for name in BUSINESS_EVENT_TYPES:
        counts[name] = int((kept["event_type"] == name).sum())

    missing_dimension = _missing_dimension(kept)
    currency_conflict = _currency_conflict(kept, missing_dimension)
    inbound = kept["event_type"].eq("inbound_order_created")
    missing_cost = inbound & ~missing_dimension & ~currency_conflict & kept["cost_minor"].isna()
    dropped = missing_dimension | currency_conflict | missing_cost
    usable = kept.loc[~dropped].copy()
    removed_grains = 0
    if not usable.empty:
        usable["week_start"] = _week_start(usable["timestamp"])
        usable, removed_grains = _drop_grain_currency_conflicts(usable)

    currency_conflict_count = int(currency_conflict.sum()) + removed_grains
    missing_cost_count = int(missing_cost.sum())
    missing_dimension_count = int(missing_dimension.sum())
    stats = {
        "records_read": int(len(frame)),
        "records_after_dedup": int(len(kept)),
        "records_skipped": missing_cost_count + currency_conflict_count + missing_dimension_count,
        "missing_total_cost_minor": missing_cost_count,
        "currency_conflict": currency_conflict_count,
        "missing_dimension": missing_dimension_count,
        "event_type_counts": counts,
        "distinct_session_id": distinct_session_id,
        "offices_present": offices_present,
    }
    return usable, stats


_GRAIN = ["office", "programme_id", "week_start", "currency"]


def measure_total_material_cost(frame: pd.DataFrame) -> pd.Series:
    """Minor units of inbound cost per grain. Empty when the frame has no inbound rows."""
    if frame.empty or "event_type" not in frame.columns:
        return pd.Series(dtype="int64")
    inbound = frame.loc[frame["event_type"].eq("inbound_order_created")]
    if inbound.empty:
        return pd.Series(dtype="int64")
    summed = inbound.groupby(_GRAIN, dropna=False)["cost_minor"].sum()
    return summed.fillna(0).astype("int64")


def measure_event_count(frame: pd.DataFrame, event_type: str) -> pd.Series:
    """Row count of one event type per grain."""
    if frame.empty or "event_type" not in frame.columns:
        return pd.Series(dtype="int64")
    subset = frame.loc[frame["event_type"].eq(event_type)]
    if subset.empty:
        return pd.Series(dtype="int64")
    return subset.groupby(_GRAIN, dropna=False).size().astype("int64")


def _measure_rows(series: pd.Series, field: str, money: bool) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if series.empty:
        return rows
    for key, value in series.items():
        office, programme_id, week_start, currency = key
        week = week_start.isoformat() if isinstance(week_start, date) else str(week_start)
        amount = money_from_minor(int(value)) if money else int(value)
        rows.append(
            {
                "office": office,
                "programme_id": programme_id,
                "week_start": week,
                "currency": currency,
                field: amount,
            }
        )
    rows.sort(key=lambda item: (item["week_start"], item["office"], item["programme_id"], item["currency"]))
    return rows


def _frame(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Project tags without changing integer minor units into floats."""
    rows: list[dict[str, Any]] = []
    for record in records:
        tags = _tags(record.get("tags"))
        rows.append(
            {
                "id": str(record.get("id")),
                "timestamp": record.get("timestamp"),
                "event_type": record.get("event_type"),
                "event_id": _text(tags.get("eventId")) or str(record.get("id")),
                "session_id": _text(tags.get("sessionId")),
                "office": _text(tags.get("office")),
                "programme_id": _text(tags.get("programme_id")),
                "currency": _text(tags.get("currency")),
                "order_key": _order_key(tags.get("order_id")),
                "cost_minor": _minor(tags.get("total_cost_minor")),
            }
        )
    frame = pd.DataFrame(rows)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], format="ISO8601", utc=True)
    frame["cost_minor"] = frame["cost_minor"].astype("Int64")
    return frame


def _tags(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {}


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _minor(value: Any) -> int | None:
    """Accept a JSON integer. Bools and fractional numbers are not a cost."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _order_key(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float):
        if math.isnan(value) or not value.is_integer():
            return None
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _missing_dimension(frame: pd.DataFrame) -> pd.Series:
    known = frame["office"].isin(list(OFFICE_CURRENCY))
    return ~known | frame["programme_id"].isna() | frame["currency"].isna()


def _currency_conflict(frame: pd.DataFrame, missing_dimension: pd.Series) -> pd.Series:
    expected = frame["office"].map(OFFICE_CURRENCY)
    return ~missing_dimension & expected.notna() & frame["currency"].ne(expected)


def _week_start(timestamps: pd.Series) -> pd.Series:
    """Monday (UTC) of each timestamp. Pandas dayofweek is Monday=0."""
    utc = timestamps.dt.tz_convert("UTC")
    monday = utc.dt.normalize() - pd.to_timedelta(utc.dt.dayofweek, unit="D")
    return monday.dt.date


def _drop_grain_currency_conflicts(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """A second currency for one office, programme, and week is not loaded."""
    diversity = frame.groupby(["office", "programme_id", "week_start"], dropna=False)["currency"].nunique()
    bad = diversity[diversity > 1]
    if bad.empty:
        return frame, 0
    indexed = frame.reset_index(drop=True)
    keys = indexed.set_index(["office", "programme_id", "week_start"]).index
    mask = keys.isin(bad.index)
    removed = int(mask.sum())
    return indexed.iloc[~mask].reset_index(drop=True), removed


def _aggregate(frame: pd.DataFrame) -> list[dict[str, Any]]:
    if frame.empty:
        return []
    cost = measure_total_material_cost(frame)
    kits = measure_event_count(frame, "outbound_order_created")
    shortages = measure_event_count(frame, "stock_threshold_triggered")
    variances = measure_event_count(frame, "kit_cost_variance_detected")
    keys: set[tuple[Any, ...]] = set()
    for series in (cost, kits, shortages, variances):
        keys.update(series.index.tolist())
    grains: list[dict[str, Any]] = []
    for key in keys:
        office, programme_id, week_start, currency = key
        week = week_start.isoformat() if isinstance(week_start, date) else str(week_start)
        cost_minor = int(cost[key]) if key in cost.index else 0
        grains.append(
            {
                "office": office,
                "programme_id": programme_id,
                "week_start": week,
                "currency": currency,
                "total_material_cost": money_from_minor(cost_minor),
                "kits_delivered_count": int(kits[key]) if key in kits.index else 0,
                "shortage_events_count": int(shortages[key]) if key in shortages.index else 0,
                "cost_variance_events_count": int(variances[key]) if key in variances.index else 0,
            }
        )
    grains.sort(key=lambda item: (item["week_start"], item["office"], item["programme_id"], item["currency"]))
    return grains
