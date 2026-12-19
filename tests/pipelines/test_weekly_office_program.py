"""Weekly office programme pipeline. Postgres is local. No Supabase and no Prefect Cloud."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from data.pipelines.local_seed import seed_events
from data.process.weekly_office_program import resolve_window, transform_weekly_office_program

ROOT = Path(__file__).resolve().parents[2]
WEEK = "2026-11-09"


def test_window_is_the_closed_week_and_the_open_week():
    start, end = resolve_window(datetime(2026, 11, 13, 12, tzinfo=timezone.utc), None)
    assert start == datetime(2026, 11, 2, tzinfo=timezone.utc)
    assert end == datetime(2026, 11, 16, tzinfo=timezone.utc)
    start, end = resolve_window(datetime(2026, 11, 13, 12, tzinfo=timezone.utc), datetime(2026, 11, 9).date())
    assert start == datetime(2026, 11, 9, tzinfo=timezone.utc)
    assert end == datetime(2026, 11, 16, tzinfo=timezone.utc)


def test_transform_kpis_match_the_briefing_definitions():
    records = [
        _row("a", "2026-11-10T10:00:00Z", "inbound_order_created", order_id=101, cost=100050),
        _row("a", "2026-11-10T11:00:00Z", "inbound_order_created", order_id=101, cost=999999),
        _row("b", "2026-11-10T12:00:00Z", "inbound_order_created", order_id=102, cost=24000),
        _row("c", "2026-11-10T13:00:00Z", "inbound_order_created", order_id=102, cost=1),
        _row("d", "2026-11-10T14:00:00Z", "inbound_order_created", order_id=103, cost=None),
        _row("e", "2026-11-10T15:00:00Z", "inbound_order_created", order_id=104, cost=8000, currency="USD"),
        _row("f", "2026-11-10T16:00:00Z", "outbound_order_created", order_id=201, quantity=5),
        _row("g", "2026-11-10T17:00:00Z", "outbound_order_created", order_id=201, quantity=9),
        _row("h", "2026-11-10T18:00:00Z", "stock_threshold_triggered", order_id=201),
        _row("i", "2026-11-10T18:30:00Z", "stock_threshold_triggered", order_id=202),
        _row("h", "2026-11-10T19:00:00Z", "stock_threshold_triggered", order_id=201),
        _row("j", "2026-11-10T19:30:00Z", "kit_cost_variance_detected", order_id=301, extra={"unit_cost_minor": 1250}),
        _row("k", "2026-11-11T09:00:00Z", "inbound_order_created", office="miami", programme="b2b-sales", currency="USD", order_id=401, cost=5000, session="s2"),
        _row("m", "2026-11-10T20:00:00Z", "outbound_order_created", programme="unassigned", order_id=501, quantity=4),
    ]
    result = transform_weekly_office_program(records)
    by_key = {(item["office"], item["programme_id"]): item for item in result["grains"]}
    valencia = by_key[("valencia", "b2b-sales")]
    assert valencia["total_material_cost"] == "1240.50"
    assert valencia["kits_delivered_count"] == 1
    assert valencia["shortage_events_count"] == 2
    assert valencia["cost_variance_events_count"] == 1
    assert valencia["currency"] == "EUR"
    assert by_key[("miami", "b2b-sales")]["total_material_cost"] == "50.00"
    assert by_key[("valencia", "unassigned")]["kits_delivered_count"] == 1
    assert by_key[("valencia", "unassigned")]["total_material_cost"] == "0.00"
    assert result["missing_total_cost_minor"] == 1
    assert result["currency_conflict"] == 1
    assert result["records_read"] == 14
    assert result["records_after_dedup"] == 10


def test_task_retry_and_cache_are_configured():
    from datetime import timedelta

    from data.pipelines.weekly_office_program import (
        claim_pipeline_run,
        extract_business_events,
        load_weekly_office_program_performance,
        transform_weekly_office_program,
    )

    source = (ROOT / "data" / "pipelines" / "weekly_office_program.py").read_text(encoding="utf-8")
    assert "deliver()" in source
    for task in (extract_business_events, load_weekly_office_program_performance, claim_pipeline_run):
        assert task.retries == 3
        assert task.retry_delay_seconds == 1
    assert transform_weekly_office_program.cache_key_fn is not None
    assert transform_weekly_office_program.cache_expiration == timedelta(hours=1)


def test_technical_report_files_are_untouched():
    # PR #38 base 13ff8100 and head 7f3eda08 have identical report blobs.
    # bc6c902 is missing in this fork. Check the actual content so a
    # shallow checkout can enforce all four invariants.
    baseline = {
        "services/api/app/telemetry/analysis.py": (
            "44275b159058cdafdd0b3ccff1c215f4bb7611d655b78a10049411112d1ba295"
        ),
        "services/telemetry/analysis.py": (
            "9f21bdda444950e099ff8ad983d70c42fe04d0278121f22521a298f169af463b"
        ),
        "services/api/app/telemetry/router.py": (
            "21df3d8122d8a7d52708c177b1b53c4766c3ef9479350b39a09e0320179102b0"
        ),
        "services/api/app/telemetry/report.py": (
            "9b34de2eaf27fa03999669616cf3aeec0adeaa23a447ee49e14dde22968cb158"
        ),
    }
    for path, expected in baseline.items():
        content = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
        actual = hashlib.sha256(content).hexdigest()
        if path == "services/api/app/telemetry/report.py":
            # N47, PR #50. Explicit UTC fractions preserved. The three other
            # files must still match the original design reference exactly.
            corrected = "a298cb0d8ba71dd18a923de2911548ff7b8a14931d62ef0d6e39ce7f140f5c21"
            assert actual in {expected, corrected}, path
        else:
            assert actual == expected, path


@pytest.fixture()
def pipeline_db(database_url, prefect_harness, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database_url)
    from data.pipelines.db import reset_engine

    reset_engine()
    seed_events()
    yield database_url
    reset_engine()


@pytest.fixture(scope="session")
def database_url():
    url = os.environ.get("NEXOVA_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("NEXOVA_TEST_DATABASE_URL no está definido")
    return url


def test_second_run_does_not_duplicate_grains(pipeline_db):
    from data.pipelines.db import count_telemetry_events, get_engine
    from data.pipelines.weekly_office_program import run_weekly_office_program_performance

    before_source = count_telemetry_events()
    first = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    assert first["status"] == "completed"
    assert first["trigger"] == "manual"
    assert first["records_read"] == 15
    assert first["records_after_dedup"] == 11
    assert first["records_loaded"] == 3
    assert first["records_skipped"] == 2
    assert first["error"] is None
    assert first["started_at"]
    assert first["finished_at"]
    _assert_week(get_engine(), WEEK)
    first_rows = _stored_grains(get_engine(), WEEK)
    second = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    assert second["status"] == "completed"
    assert second["trigger"] == "late_recompute"
    second_rows = _stored_grains(get_engine(), WEEK)
    assert [row["id"] for row in first_rows] == [row["id"] for row in second_rows]
    assert [_kpi(row) for row in first_rows] == [_kpi(row) for row in second_rows]
    assert count_telemetry_events() == before_source
    detail = _detail(get_engine(), second["run_id"])
    assert detail["missing_total_cost_minor"] == 1
    assert detail["currency_conflict"] == 1
    assert detail["other_event_rows"] == 1
    assert detail["distinct_session_id"] == 2
    assert detail["offices_present"] == ["miami", "valencia"]
    assert detail["replaced"]


def test_extract_retries_a_transient_database_error(pipeline_db, monkeypatch):
    from data.pipelines import weekly_office_program as weekly
    from data.pipelines.weekly_office_program import run_weekly_office_program_performance

    calls = {"n": 0}
    real = weekly._read_business_events

    def flaky(start, end):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("connection reset")
        return real(start, end)

    monkeypatch.setattr(weekly, "_read_business_events", flaky)
    result = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    assert result["status"] == "completed"
    assert calls["n"] == 3
    assert result["records_loaded"] == 3


def test_transform_cache_skips_a_repeat_within_the_hour(pipeline_db, monkeypatch):
    from data.pipelines import weekly_office_program as weekly
    from data.pipelines.weekly_office_program import run_weekly_office_program_performance

    calls = {"n": 0}
    real = weekly.transform_records

    def counting(records):
        calls["n"] += 1
        return real(records)

    monkeypatch.setattr(weekly, "transform_records", counting)
    first = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    second = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    assert first["status"] == "completed"
    assert second["status"] == "completed"
    assert calls["n"] == 1


def test_optional_eval_failure_does_not_stop_the_load(pipeline_db, monkeypatch):
    from data.pipelines import weekly_office_program as weekly
    from data.pipelines.db import get_engine
    from data.pipelines.weekly_office_program import run_weekly_office_program_performance

    def boom(_payload):
        raise RuntimeError("eval disk")

    monkeypatch.setattr(weekly, "_write_eval_file", boom)
    result = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    assert result["status"] == "completed"
    assert result["optional_eval"] == "failed"
    assert result["records_loaded"] == 3
    _assert_week(get_engine(), WEEK)
    assert _detail(get_engine(), result["run_id"])["optional_eval"] == "failed"


def test_stale_lock_is_released_and_the_next_run_loads(pipeline_db):
    from data.pipelines.db import get_engine
    from data.pipelines.weekly_office_program import run_weekly_office_program_performance

    old = str(uuid4())
    _insert_running(get_engine(), old, hours_ago=3)
    result = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    assert result["status"] == "completed"
    assert result["run_id"] != old
    assert _error_of(get_engine(), old) == "stale_lock"
    _assert_week(get_engine(), WEEK)


def test_held_lock_skips_without_a_second_grain_write(pipeline_db):
    from data.pipelines.db import get_engine
    from data.pipelines.weekly_office_program import run_weekly_office_program_performance

    active = str(uuid4())
    _insert_running(get_engine(), active, hours_ago=0)
    result = run_weekly_office_program_performance(week_start=WEEK, now="2026-11-13T12:00:00Z")
    assert result["status"] == "skipped_locked"
    assert result["run_id"] == active
    assert _stored_grains(get_engine(), WEEK) == []


def test_secret_block_supplies_the_database_url(pipeline_db, monkeypatch):
    from prefect.blocks.system import Secret

    from data.pipelines.db import reset_engine, resolve_database_url

    Secret(value=pipeline_db).save("nexova-postgres", overwrite=True)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    reset_engine()
    resolved = resolve_database_url()
    assert hashlib.sha256(resolved.encode()).hexdigest() == hashlib.sha256(_normalize(pipeline_db).encode()).hexdigest()


def test_cli_runs_the_flow(pipeline_db, tmp_path):
    env = os.environ.copy()
    env["DATABASE_URL"] = pipeline_db
    env["PREFECT_HOME"] = str(tmp_path / "prefect")
    env.pop("PREFECT_API_URL", None)
    completed = subprocess.run(
        [sys.executable, "data/pipelines/pipeline.py", "--week-start", WEEK],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=180,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert "status: completed" in completed.stdout
    assert "1240.50" in completed.stdout
    assert "postgres://" not in completed.stdout
    assert "postgresql://" not in completed.stdout


def _row(event_id, when, event_type, office="valencia", programme="b2b-sales", currency="EUR", order_id=None, cost=None, quantity=1, session="s1", extra=None):
    tags = {
        "eventId": event_id,
        "sessionId": session,
        "office": office,
        "programme_id": programme,
        "currency": currency,
        "quantity": quantity,
    }
    if order_id is not None:
        tags["order_id"] = order_id
    if cost is not None:
        tags["total_cost_minor"] = cost
    if extra:
        tags.update(extra)
    return {"id": event_id, "timestamp": when, "event_type": event_type, "value": quantity, "tags": tags}


def _assert_week(engine, week_start: str) -> None:
    rows = _stored_grains(engine, week_start)
    by_key = {(row["office"], row["programme_id"]): row for row in rows}
    valencia = by_key[("valencia", "b2b-sales")]
    assert Decimal(valencia["total_material_cost"]) == Decimal("1240.50")
    assert valencia["kits_delivered_count"] == 1
    assert valencia["shortage_events_count"] == 2
    assert valencia["cost_variance_events_count"] == 1
    assert valencia["currency"] == "EUR"
    miami = by_key[("miami", "b2b-sales")]
    assert Decimal(miami["total_material_cost"]) == Decimal("50.00")
    assert miami["kits_delivered_count"] == 1
    assert miami["currency"] == "USD"
    assert by_key[("valencia", "unassigned")]["kits_delivered_count"] == 1
    assert "2026-11-02" not in {row["week_start"] for row in rows}


def _stored_grains(engine, week_start: str) -> list[dict]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """
                SELECT id::text AS id, office, programme_id, week_start::text AS week_start,
                       total_material_cost, kits_delivered_count, shortage_events_count,
                       cost_variance_events_count, currency, computed_at
                FROM reporting.weekly_office_program_performance
                WHERE week_start = :week_start
                ORDER BY office, programme_id
                """
            ),
            {"week_start": week_start},
        ).mappings().all()
    return [dict(row) for row in rows]


def _kpi(row: dict) -> tuple:
    return (
        row["office"],
        row["programme_id"],
        str(Decimal(row["total_material_cost"]).quantize(Decimal("0.01"))),
        row["kits_delivered_count"],
        row["shortage_events_count"],
        row["cost_variance_events_count"],
        row["currency"],
    )


def _detail(engine, run_id: str) -> dict:
    with engine.connect() as connection:
        value = connection.execute(
            text("SELECT detail FROM reporting.pipeline_runs WHERE run_id = CAST(:run_id AS uuid)"),
            {"run_id": run_id},
        ).scalar_one()
    return dict(value)


def _error_of(engine, run_id: str) -> str | None:
    with engine.connect() as connection:
        return connection.execute(
            text("SELECT error FROM reporting.pipeline_runs WHERE run_id = CAST(:run_id AS uuid)"),
            {"run_id": run_id},
        ).scalar_one()


def _insert_running(engine, run_id: str, hours_ago: int) -> None:
    started = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO reporting.pipeline_runs (
                    run_id, pipeline_name, trigger, window_start, window_end,
                    phase, started_at, status, records_read, records_after_dedup,
                    records_loaded, records_skipped, detail
                ) VALUES (
                    CAST(:run_id AS uuid), 'weekly_office_program_performance', 'manual',
                    :window_start, :window_end, 'started', :started_at, 'running',
                    0, 0, 0, 0, '{}'::jsonb
                )
                """
            ),
            {
                "run_id": run_id,
                "window_start": datetime(2026, 11, 9, tzinfo=timezone.utc),
                "window_end": datetime(2026, 11, 16, tzinfo=timezone.utc),
                "started_at": started,
            },
        )


def _normalize(url: str) -> str:
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url
