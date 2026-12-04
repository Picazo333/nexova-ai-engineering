"""Prefect flow for the weekly office and programme performance report.

Schedule: cron 0 6 * * 1, timezone UTC. There is no Prefect Cloud deployment.
Run: python data/pipelines/pipeline.py
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

from data.pipelines.fastapi_compat import allow_legacy_body_constraints

allow_legacy_body_constraints()

from prefect import flow, task
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from data.pipelines.db import (
    PIPELINE_NAME,
    ReportingDatabaseError,
    get_engine,
    public_error,
)
from data.process.weekly_office_program import (
    BUSINESS_EVENT_TYPES,
    cost_variance_events_count as compute_cost_variance_events_count,
    kits_delivered_count as compute_kits_delivered_count,
    parse_now,
    parse_week_start,
    resolve_window,
    shortage_events_count as compute_shortage_events_count,
    total_material_cost as compute_total_material_cost,
    transform_weekly_office_program as transform_records,
)

logger = logging.getLogger("nexova.reporting")

# Three retries match the three attempts in the backoffice deliver() batch.
# One second is enough for Postgres to accept a new session after a reset
# connection, and short enough that the Monday run does not sit open for minutes.
_DB_RETRIES = 3
_DB_RETRY_DELAY_SECONDS = 1
_CACHE_FOR = timedelta(hours=1)
_EVENT_SQL = ", ".join(f"'{name}'" for name in BUSINESS_EVENT_TYPES)
_EVAL_PATH = Path(__file__).resolve().parents[2] / "data" / "eval" / "weekly-office-program-latest.json"


def transform_cache_key(_context: Any, parameters: dict[str, Any]) -> str | None:
    """Cache key is the window plus the extract identity.

    Identity is the row id, timestamp, value, and a digest of tags. The key is
    valid for one hour: a second trigger in that hour does not regroup an
    extract that has not changed. A new telemetry row changes the identity.
    """
    extracted = parameters.get("extracted")
    if not isinstance(extracted, dict):
        return None
    raw = json.dumps(
        {
            "window_start": extracted.get("window_start"),
            "window_end": extracted.get("window_end"),
            "identity": extracted.get("identity"),
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


@task(name="extract_business_events", retries=_DB_RETRIES, retry_delay_seconds=_DB_RETRY_DELAY_SECONDS)
def extract_business_events(window_start: str, window_end: str) -> dict[str, Any]:
    """Read telemetry_events for the four business event types. Read only."""
    start = _parse_bound(window_start)
    end = _parse_bound(window_end)
    records = _read_business_events(start, end)
    other = _read_other_event_rows(start, end)
    return {
        "window_start": window_start,
        "window_end": window_end,
        "records": records,
        "identity": _identity(records),
        "other_event_rows": other,
    }


@task(
    name="transform_weekly_office_program",
    cache_key_fn=transform_cache_key,
    cache_expiration=_CACHE_FOR,
    persist_result=True,
)
def transform_weekly_office_program(extracted: dict[str, Any]) -> dict[str, Any]:
    """Dedup and aggregate. The cache key and the one-hour TTL are on the task."""
    return transform_records(list(extracted.get("records") or []))


@task(name="total_material_cost")
def total_material_cost(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Material Cost per Office/Programme from in-memory telemetry rows."""
    return compute_total_material_cost(records)


@task(name="kits_delivered_count")
def kits_delivered_count(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kits Delivered from in-memory telemetry rows."""
    return compute_kits_delivered_count(records)


@task(name="shortage_events_count")
def shortage_events_count(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Shortage Frequency from in-memory telemetry rows."""
    return compute_shortage_events_count(records)


@task(name="cost_variance_events_count")
def cost_variance_events_count(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cost Variance Frequency from in-memory telemetry rows."""
    return compute_cost_variance_events_count(records)


@task(
    name="load_weekly_office_program_performance",
    retries=_DB_RETRIES,
    retry_delay_seconds=_DB_RETRY_DELAY_SECONDS,
)
def load_weekly_office_program_performance(
    run_id: str,
    transformed: dict[str, Any],
    other_event_rows: int,
) -> dict[str, Any]:
    """Upsert the grains in one transaction, then mark the run completed."""
    grains = list(transformed.get("grains") or [])
    detail = _detail(transformed, other_event_rows, replaced=[])
    engine = get_engine()
    with engine.begin() as connection:
        detail["replaced"] = _previous_grains(connection, grains)
        detail["previous_run_id"] = _previous_run_id(connection)
        _upsert(connection, grains)
    _finish_run(
        run_id,
        status="completed",
        phase="loaded",
        error=None,
        records_read=int(transformed.get("records_read") or 0),
        records_after_dedup=int(transformed.get("records_after_dedup") or 0),
        records_loaded=len(grains),
        records_skipped=int(transformed.get("records_skipped") or 0),
        detail=detail,
    )
    row = latest_run()
    if row is None or row["run_id"] != run_id:
        row = _run_row(run_id)
    row["grains"] = grains
    return row


@task(name="claim_pipeline_run", retries=_DB_RETRIES, retry_delay_seconds=_DB_RETRY_DELAY_SECONDS)
def claim_pipeline_run(
    window_start: str,
    window_end: str,
    week_start: str | None,
    explicit_trigger: str | None,
    run_id: str,
) -> dict[str, Any]:
    """Insert the running row. A held lock returns skipped_locked."""
    trigger = _decide_trigger(week_start, explicit_trigger)
    _expire_stale_locks()
    engine = get_engine()
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO reporting.pipeline_runs (
                        run_id, pipeline_name, trigger, window_start, window_end,
                        phase, started_at, finished_at, status,
                        records_read, records_after_dedup, records_loaded, records_skipped,
                        error, detail
                    ) VALUES (
                        CAST(:run_id AS uuid), :pipeline_name, :trigger,
                        :window_start, :window_end,
                        'started', now(), NULL, 'running',
                        0, 0, 0, 0,
                        NULL, '{}'::jsonb
                    )
                    """
                ),
                {
                    "run_id": run_id,
                    "pipeline_name": PIPELINE_NAME,
                    "trigger": trigger,
                    "window_start": _parse_bound(window_start),
                    "window_end": _parse_bound(window_end),
                },
            )
    except IntegrityError as exc:
        if not _is_running_lock(exc):
            raise
        active = running_run()
        attempt = _insert_skipped(window_start, window_end, trigger)
        return {
            "status": "skipped_locked",
            "run_id": active["run_id"] if active else run_id,
            "attempt_id": attempt,
            "trigger": trigger,
            "window_start": window_start,
            "window_end": window_end,
        }
    return {
        "status": "running",
        "run_id": run_id,
        "trigger": trigger,
        "window_start": window_start,
        "window_end": window_end,
    }


@task(name="mark_transformed", retries=_DB_RETRIES, retry_delay_seconds=_DB_RETRY_DELAY_SECONDS)
def mark_transformed(run_id: str, transformed: dict[str, Any], other_event_rows: int) -> None:
    """Commit the checkpoint after extract and transform, before the fact write."""
    detail = _detail(transformed, other_event_rows, replaced=[])
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE reporting.pipeline_runs
                SET phase = 'transformed',
                    records_read = :records_read,
                    records_after_dedup = :records_after_dedup,
                    records_skipped = :records_skipped,
                    detail = CAST(:detail AS jsonb)
                WHERE run_id = CAST(:run_id AS uuid)
                """
            ),
            {
                "run_id": run_id,
                "records_read": int(transformed.get("records_read") or 0),
                "records_after_dedup": int(transformed.get("records_after_dedup") or 0),
                "records_skipped": int(transformed.get("records_skipped") or 0),
                "detail": json.dumps(detail, default=str),
            },
        )


@task(name="mark_pipeline_failed", retries=_DB_RETRIES, retry_delay_seconds=_DB_RETRY_DELAY_SECONDS)
def mark_pipeline_failed(run_id: str, error: str) -> None:
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE reporting.pipeline_runs
                SET status = 'failed', phase = 'failed', finished_at = now(), error = :error
                WHERE run_id = CAST(:run_id AS uuid)
                  AND status = 'running'
                """
            ),
            {"run_id": run_id, "error": error[:400]},
        )


@task(name="note_optional_eval", retries=_DB_RETRIES, retry_delay_seconds=_DB_RETRY_DELAY_SECONDS)
def note_optional_eval(run_id: str, status: str, error: str | None) -> None:
    patch: dict[str, Any] = {"optional_eval": status}
    if error:
        patch["optional_eval_error"] = error[:400]
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE reporting.pipeline_runs
                SET detail = COALESCE(detail, '{}'::jsonb) || CAST(:patch AS jsonb)
                WHERE run_id = CAST(:run_id AS uuid)
                """
            ),
            {"run_id": run_id, "patch": json.dumps(patch)},
        )


@task(name="write_eval_snapshot")
def write_eval_snapshot(payload: dict[str, Any]) -> str:
    """Optional eval file. A failure here must not roll back the load."""
    return _write_eval_file(payload)


@flow(name="extract_weekly_office_program_events")
def extract_weekly_office_program_events(window_start: str, window_end: str) -> dict[str, Any]:
    """Read telemetry_events for the window. The bounds are the only input."""
    return extract_business_events(window_start, window_end)


@flow(name="transform_weekly_office_program_kpis")
def transform_weekly_office_program_kpis(extracted: dict[str, Any]) -> dict[str, Any]:
    """Compute the four briefing KPIs. The extract payload is the only input."""
    if not isinstance(extracted, dict):
        extracted = {"records": []}
    records = list(extracted.get("records") or [])
    costs = total_material_cost(records)
    kits = kits_delivered_count(records)
    shortages = shortage_events_count(records)
    variances = cost_variance_events_count(records)
    transformed = transform_weekly_office_program(extracted)
    _require_kpi_agreement(list(transformed.get("grains") or []), costs, kits, shortages, variances)
    return transformed


@flow(name="load_weekly_office_program_performance_report")
def load_weekly_office_program_performance_report(
    run_id: str,
    transformed: dict[str, Any],
    other_event_rows: int,
) -> dict[str, Any]:
    """Upsert the grains. The run id, the grains, and the other-event count are the inputs."""
    return load_weekly_office_program_performance(run_id, transformed, other_event_rows)


@flow(name="write_weekly_office_program_eval")
def write_weekly_office_program_eval(payload: dict[str, Any]) -> str:
    """Optional eval file. The caller invokes this subflow with return_state=True."""
    return write_eval_snapshot(payload)


def _require_kpi_agreement(
    grains: list[dict[str, Any]],
    costs: list[dict[str, Any]],
    kits: list[dict[str, Any]],
    shortages: list[dict[str, Any]],
    variances: list[dict[str, Any]],
) -> None:
    """The load uses the cached transform. The KPI tasks must describe the same grains."""
    cost_map = _kpi_map(costs, "total_material_cost")
    kit_map = _kpi_map(kits, "kits_delivered_count")
    shortage_map = _kpi_map(shortages, "shortage_events_count")
    variance_map = _kpi_map(variances, "cost_variance_events_count")
    seen: set[tuple[str, str, str, str]] = set()
    for grain in grains:
        key = (grain["office"], grain["programme_id"], grain["week_start"], grain["currency"])
        seen.add(key)
        if cost_map.get(key, "0.00") != grain["total_material_cost"]:
            raise ValueError("total_material_cost")
        if int(kit_map.get(key, 0)) != int(grain["kits_delivered_count"]):
            raise ValueError("kits_delivered_count")
        if int(shortage_map.get(key, 0)) != int(grain["shortage_events_count"]):
            raise ValueError("shortage_events_count")
        if int(variance_map.get(key, 0)) != int(grain["cost_variance_events_count"]):
            raise ValueError("cost_variance_events_count")
    for key, value in cost_map.items():
        if key not in seen and value not in ("0.00", "0"):
            raise ValueError("total_material_cost")
    for mapping in (kit_map, shortage_map, variance_map):
        for key, value in mapping.items():
            if key not in seen and int(value) != 0:
                raise ValueError("kpi_grain")


def _kpi_map(rows: list[dict[str, Any]], field: str) -> dict[tuple[str, str, str, str], Any]:
    mapped: dict[tuple[str, str, str, str], Any] = {}
    for row in rows:
        key = (row["office"], row["programme_id"], row["week_start"], row["currency"])
        mapped[key] = row[field]
    return mapped


@flow(name="weekly_office_program_performance")
def run_weekly_office_program_performance(
    week_start: str | date | None = None,
    trigger: str | None = None,
    now: str | datetime | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Extract, transform, and load one reporting window.

    `week_start` set: that Monday through the next Monday, trigger manual, or
    late_recompute when the week already has a computed_at. Omitted: the closed
    ISO week plus the open ISO week, trigger schedule.
    """
    chosen_week = parse_week_start(week_start)
    window_start_dt, window_end_dt = resolve_window(parse_now(now), chosen_week)
    window_start = _iso(window_start_dt)
    window_end = _iso(window_end_dt)
    claimed_id = run_id or str(uuid4())
    claimed = claim_pipeline_run(
        window_start,
        window_end,
        None if chosen_week is None else chosen_week.isoformat(),
        trigger,
        claimed_id,
    )
    if claimed["status"] == "skipped_locked":
        return claimed
    active_id = claimed["run_id"]
    try:
        extracted = extract_weekly_office_program_events(window_start, window_end)
        transformed = transform_weekly_office_program_kpis(extracted)
        mark_transformed(active_id, transformed, int(extracted["other_event_rows"]))
        loaded = load_weekly_office_program_performance_report(
            active_id,
            transformed,
            int(extracted["other_event_rows"]),
        )
    except Exception as exc:
        failed = mark_pipeline_failed(active_id, public_error(exc), return_state=True)
        if failed.is_failed():
            logger.error("pipeline mark_failed %s", public_error(exc))
        raise
    snapshot = {
        "run_id": active_id,
        "pipeline_name": PIPELINE_NAME,
        "window_start": window_start,
        "window_end": window_end,
        "records_loaded": loaded.get("records_loaded"),
        "grains": loaded.get("grains") or [],
    }
    state = write_weekly_office_program_eval(snapshot, return_state=True)
    if state.is_failed():
        note = note_optional_eval(active_id, "failed", _state_message(state), return_state=True)
        if note.is_failed():
            logger.error("pipeline optional note failed")
        loaded["optional_eval"] = "failed"
        return loaded
    noted = note_optional_eval(active_id, "written", None, return_state=True)
    if noted.is_failed():
        logger.error("pipeline optional note failed")
    loaded["optional_eval"] = "written"
    return loaded


def latest_run() -> dict[str, Any] | None:
    """Latest run. A row still running is preferred over a newer skipped attempt."""
    engine = get_engine()
    with engine.connect() as connection:
        row = (
            connection.execute(
                text(
                    """
                    SELECT run_id::text AS run_id, pipeline_name, trigger,
                           window_start, window_end, phase, started_at, finished_at,
                           status, records_read, records_after_dedup, records_loaded,
                           records_skipped, error
                    FROM reporting.pipeline_runs
                    WHERE pipeline_name = :pipeline_name
                    ORDER BY CASE WHEN status = 'running' THEN 0 ELSE 1 END,
                             started_at DESC
                    LIMIT 1
                    """
                ),
                {"pipeline_name": PIPELINE_NAME},
            )
            .mappings()
            .first()
        )
    if row is None:
        return None
    return _public_row(row)


def running_run() -> dict[str, Any] | None:
    engine = get_engine()
    with engine.connect() as connection:
        row = (
            connection.execute(
                text(
                    """
                    SELECT run_id::text AS run_id, status, started_at
                    FROM reporting.pipeline_runs
                    WHERE pipeline_name = :pipeline_name
                      AND status = 'running'
                    ORDER BY started_at DESC
                    LIMIT 1
                    """
                ),
                {"pipeline_name": PIPELINE_NAME},
            )
            .mappings()
            .first()
        )
    if row is None:
        return None
    return {"run_id": row["run_id"], "status": row["status"], "started_at": _iso(row["started_at"])}


def query_weekly_office_program_performance(week_start: str | date | None = None) -> dict[str, Any]:
    """Read the reporting table. This does not recompute."""
    chosen = parse_week_start(week_start)
    engine = get_engine()
    with engine.connect() as connection:
        if chosen is None:
            found = connection.execute(
                text("SELECT max(week_start) AS week_start FROM reporting.weekly_office_program_performance")
            ).scalar_one_or_none()
            if found is None:
                return {"week_start": None, "entries": []}
            chosen = found if isinstance(found, date) else date.fromisoformat(str(found))
        rows = (
            connection.execute(
                text(
                    """
                    SELECT office, programme_id, total_material_cost, kits_delivered_count,
                           shortage_events_count, cost_variance_events_count, currency
                    FROM reporting.weekly_office_program_performance
                    WHERE week_start = :week_start
                    ORDER BY office, programme_id
                    """
                ),
                {"week_start": chosen},
            )
            .mappings()
            .all()
        )
    entries = [
        {
            "office": row["office"],
            "programme_id": row["programme_id"],
            "total_material_cost": float(row["total_material_cost"]),
            "kits_delivered_count": int(row["kits_delivered_count"]),
            "shortage_events_count": int(row["shortage_events_count"]),
            "cost_variance_events_count": int(row["cost_variance_events_count"]),
            "currency": row["currency"],
        }
        for row in rows
    ]
    return {"week_start": chosen.isoformat(), "entries": entries}


def _read_business_events(start: datetime, end: datetime) -> list[dict[str, Any]]:
    statement = text(
        f"""
        SELECT id::text AS id, timestamp, event_type, value, tags
        FROM telemetry_events
        WHERE event_type IN ({_EVENT_SQL})
          AND timestamp >= :window_start
          AND timestamp < :window_end
        ORDER BY timestamp ASC, id ASC
        """
    )
    engine = get_engine()
    with engine.connect() as connection:
        rows = connection.execute(statement, {"window_start": start, "window_end": end}).mappings().all()
    records: list[dict[str, Any]] = []
    for row in rows:
        value = row["value"]
        records.append(
            {
                "id": row["id"],
                "timestamp": _iso(row["timestamp"]),
                "event_type": row["event_type"],
                "value": None if value is None else str(value),
                "tags": dict(row["tags"] or {}),
            }
        )
    return records


def _read_other_event_rows(start: datetime, end: datetime) -> int:
    statement = text(
        f"""
        SELECT count(*)
        FROM telemetry_events
        WHERE timestamp >= :window_start
          AND timestamp < :window_end
          AND event_type NOT IN ({_EVENT_SQL})
        """
    )
    engine = get_engine()
    with engine.connect() as connection:
        value = connection.execute(statement, {"window_start": start, "window_end": end}).scalar_one()
    return int(value)


def _identity(records: list[dict[str, Any]]) -> list[str]:
    rows: list[str] = []
    for record in records:
        tags = json.dumps(record.get("tags") or {}, sort_keys=True, default=str, separators=(",", ":"))
        digest = hashlib.sha256(tags.encode()).hexdigest()
        rows.append(f"{record.get('id')}|{record.get('timestamp')}|{record.get('value')}|{digest}")
    rows.sort()
    return rows


def _decide_trigger(week_start: str | None, explicit: str | None) -> str:
    if week_start and _week_has_row(week_start) and explicit in (None, "manual"):
        return "late_recompute"
    if explicit:
        return explicit
    if week_start is None:
        return "schedule"
    return "manual"


def _week_has_row(week_start: str) -> bool:
    engine = get_engine()
    with engine.connect() as connection:
        found = connection.execute(
            text(
                """
                SELECT 1
                FROM reporting.weekly_office_program_performance
                WHERE week_start = :week_start
                  AND computed_at IS NOT NULL
                LIMIT 1
                """
            ),
            {"week_start": date.fromisoformat(week_start)},
        ).first()
    return found is not None


def _expire_stale_locks() -> None:
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE reporting.pipeline_runs
                SET status = 'failed', phase = 'failed', finished_at = now(), error = 'stale_lock'
                WHERE pipeline_name = :pipeline_name
                  AND status = 'running'
                  AND started_at < now() - interval '2 hours'
                """
            ),
            {"pipeline_name": PIPELINE_NAME},
        )


def _insert_skipped(window_start: str, window_end: str, trigger: str) -> str:
    attempt = str(uuid4())
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO reporting.pipeline_runs (
                    run_id, pipeline_name, trigger, window_start, window_end,
                    phase, started_at, finished_at, status,
                    records_read, records_after_dedup, records_loaded, records_skipped,
                    error, detail
                ) VALUES (
                    CAST(:run_id AS uuid), :pipeline_name, :trigger,
                    :window_start, :window_end,
                    'started', now(), now(), 'skipped_locked',
                    0, 0, 0, 0,
                    NULL, '{}'::jsonb
                )
                """
            ),
            {
                "run_id": attempt,
                "pipeline_name": PIPELINE_NAME,
                "trigger": trigger,
                "window_start": _parse_bound(window_start),
                "window_end": _parse_bound(window_end),
            },
        )
    return attempt


def _is_running_lock(exc: IntegrityError) -> bool:
    origin = getattr(exc, "orig", None)
    text_value = str(origin if origin is not None else exc)
    return "pipeline_runs_one_running" in text_value


def _previous_grains(connection: Any, grains: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not grains:
        return []
    weeks = sorted({grain["week_start"] for grain in grains})
    rows = (
        connection.execute(
            text(
                """
                SELECT office, programme_id, week_start::text AS week_start,
                       total_material_cost, kits_delivered_count, shortage_events_count,
                       cost_variance_events_count, currency, computed_at
                FROM reporting.weekly_office_program_performance
                WHERE week_start >= :week_from
                  AND week_start <= :week_to
                """
            ),
            {"week_from": date.fromisoformat(weeks[0]), "week_to": date.fromisoformat(weeks[-1])},
        )
        .mappings()
        .all()
    )
    wanted = {(grain["office"], grain["programme_id"], grain["week_start"]) for grain in grains}
    replaced: list[dict[str, Any]] = []
    for row in rows:
        key = (row["office"], row["programme_id"], row["week_start"])
        if key not in wanted:
            continue
        replaced.append(
            {
                "office": row["office"],
                "programme_id": row["programme_id"],
                "week_start": row["week_start"],
                "total_material_cost": format(Decimal(row["total_material_cost"]).quantize(Decimal("0.01")), "f"),
                "kits_delivered_count": int(row["kits_delivered_count"]),
                "shortage_events_count": int(row["shortage_events_count"]),
                "cost_variance_events_count": int(row["cost_variance_events_count"]),
                "currency": row["currency"],
                "computed_at": _iso(row["computed_at"]),
            }
        )
    replaced.sort(key=lambda item: (item["week_start"], item["office"], item["programme_id"]))
    return replaced


def _previous_run_id(connection: Any) -> str | None:
    value = connection.execute(
        text(
            """
            SELECT run_id::text
            FROM reporting.pipeline_runs
            WHERE pipeline_name = :pipeline_name
              AND status = 'completed'
            ORDER BY finished_at DESC NULLS LAST
            LIMIT 1
            """
        ),
        {"pipeline_name": PIPELINE_NAME},
    ).scalar_one_or_none()
    return None if value is None else str(value)


def _upsert(connection: Any, grains: list[dict[str, Any]]) -> None:
    if not grains:
        return
    values: list[str] = []
    params: dict[str, Any] = {"computed_at": datetime.now(timezone.utc)}
    for index, grain in enumerate(grains):
        values.append(
            f"(:office_{index}, :programme_id_{index}, :week_start_{index}, "
            f":total_material_cost_{index}, :kits_delivered_count_{index}, "
            f":shortage_events_count_{index}, :cost_variance_events_count_{index}, "
            f":currency_{index}, :computed_at)"
        )
        params[f"office_{index}"] = grain["office"]
        params[f"programme_id_{index}"] = grain["programme_id"]
        params[f"week_start_{index}"] = date.fromisoformat(grain["week_start"])
        params[f"total_material_cost_{index}"] = Decimal(grain["total_material_cost"])
        params[f"kits_delivered_count_{index}"] = int(grain["kits_delivered_count"])
        params[f"shortage_events_count_{index}"] = int(grain["shortage_events_count"])
        params[f"cost_variance_events_count_{index}"] = int(grain["cost_variance_events_count"])
        params[f"currency_{index}"] = grain["currency"]
    connection.execute(
        text(
            f"""
            INSERT INTO reporting.weekly_office_program_performance (
                office, programme_id, week_start,
                total_material_cost, kits_delivered_count,
                shortage_events_count, cost_variance_events_count,
                currency, computed_at
            ) VALUES {", ".join(values)}
            ON CONFLICT (office, programme_id, week_start) DO UPDATE SET
                total_material_cost = EXCLUDED.total_material_cost,
                kits_delivered_count = EXCLUDED.kits_delivered_count,
                shortage_events_count = EXCLUDED.shortage_events_count,
                cost_variance_events_count = EXCLUDED.cost_variance_events_count,
                currency = EXCLUDED.currency,
                computed_at = EXCLUDED.computed_at
            """
        ),
        params,
    )


def _finish_run(
    run_id: str,
    *,
    status: str,
    phase: str,
    error: str | None,
    records_read: int,
    records_after_dedup: int,
    records_loaded: int,
    records_skipped: int,
    detail: dict[str, Any],
) -> None:
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                UPDATE reporting.pipeline_runs
                SET status = :status,
                    phase = :phase,
                    finished_at = now(),
                    error = :error,
                    records_read = :records_read,
                    records_after_dedup = :records_after_dedup,
                    records_loaded = :records_loaded,
                    records_skipped = :records_skipped,
                    detail = CAST(:detail AS jsonb)
                WHERE run_id = CAST(:run_id AS uuid)
                """
            ),
            {
                "run_id": run_id,
                "status": status,
                "phase": phase,
                "error": error,
                "records_read": records_read,
                "records_after_dedup": records_after_dedup,
                "records_loaded": records_loaded,
                "records_skipped": records_skipped,
                "detail": json.dumps(detail, default=str),
            },
        )


def _detail(transformed: dict[str, Any], other_event_rows: int, replaced: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "event_type_counts": transformed.get("event_type_counts") or {},
        "missing_total_cost_minor": int(transformed.get("missing_total_cost_minor") or 0),
        "currency_conflict": int(transformed.get("currency_conflict") or 0),
        "missing_dimension": int(transformed.get("missing_dimension") or 0),
        "other_event_rows": int(other_event_rows),
        "distinct_session_id": int(transformed.get("distinct_session_id") or 0),
        "offices_present": list(transformed.get("offices_present") or []),
        "replaced": replaced,
        "optional_eval": "pending",
    }


def _run_row(run_id: str) -> dict[str, Any]:
    engine = get_engine()
    with engine.connect() as connection:
        row = (
            connection.execute(
                text(
                    """
                    SELECT run_id::text AS run_id, pipeline_name, trigger,
                           window_start, window_end, phase, started_at, finished_at,
                           status, records_read, records_after_dedup, records_loaded,
                           records_skipped, error
                    FROM reporting.pipeline_runs
                    WHERE run_id = CAST(:run_id AS uuid)
                    """
                ),
                {"run_id": run_id},
            )
            .mappings()
            .one()
        )
    return _public_row(row)


def _public_row(row: Any) -> dict[str, Any]:
    return {
        "run_id": row["run_id"],
        "pipeline_name": row["pipeline_name"],
        "status": row["status"],
        "phase": row["phase"],
        "trigger": row["trigger"],
        "started_at": _iso(row["started_at"]),
        "finished_at": _iso(row["finished_at"]),
        "records_read": int(row["records_read"]),
        "records_after_dedup": int(row["records_after_dedup"]),
        "records_loaded": int(row["records_loaded"]),
        "records_skipped": int(row["records_skipped"]),
        "error": row["error"],
        "window_start": _iso(row["window_start"]),
        "window_end": _iso(row["window_end"]),
    }


def _write_eval_file(payload: dict[str, Any]) -> str:
    _EVAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    _EVAL_PATH.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    return str(_EVAL_PATH)


def _state_message(state: Any) -> str:
    message = getattr(state, "message", None) or ""
    return public_error(RuntimeError(str(message))) if message else "eval_snapshot_failed"


def _parse_bound(value: str) -> datetime:
    text_value = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text_value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        text_value = value.astimezone(timezone.utc).isoformat(timespec="seconds")
        if text_value.endswith("+00:00"):
            return text_value[:-6] + "Z"
        return text_value
    return str(value)
