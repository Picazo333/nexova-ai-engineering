"""HTTP surface for the reporting pipeline. The handlers call data/pipelines."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from data.pipelines.local_seed import seed_events

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def database_url():
    url = os.environ.get("NEXOVA_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("NEXOVA_TEST_DATABASE_URL no está definido")
    return url


@pytest.fixture()
def api(database_url, prefect_harness, monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-local-only")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("SUPPLIERS_AUTOSEED", "0")
    monkeypatch.setenv("INVENTORY_AUTOSEED", "0")
    monkeypatch.setenv("AUTH_DATA_DIR", str(tmp_path / "auth"))
    monkeypatch.setenv("SUPPLIERS_DATA_DIR", str(tmp_path / "suppliers"))
    monkeypatch.setenv("INCIDENTS_DATA_DIR", str(tmp_path / "incidents"))
    monkeypatch.setenv("EMAIL_TRANSPORT", "mock")
    from data.pipelines.db import reset_engine

    reset_engine()
    seed_events()
    from app.main import create_app

    with TestClient(create_app()) as client:
        yield client
    reset_engine()


def test_trigger_status_and_kpi_query(api):
    triggered = api.post("/reporting/pipeline-runs", json={"week_start": "2026-11-09"})
    assert triggered.status_code == 202, triggered.text
    body = triggered.json()
    assert body["status"] == "running"
    assert body["run_id"]
    latest = _wait_latest(api)
    assert latest["run_id"] == body["run_id"]
    assert latest["status"] == "completed"
    assert latest["started_at"]
    assert latest["finished_at"]
    assert latest["records_loaded"] == 3
    assert latest["error"] is None
    report = api.get("/reporting/weekly-office-program-performance", params={"week_start": "2026-11-09"})
    assert report.status_code == 200, report.text
    payload = report.json()
    assert payload["week_start"] == "2026-11-09"
    by_key = {(item["office"], item["programme_id"]): item for item in payload["entries"]}
    valencia = by_key[("valencia", "b2b-sales")]
    assert valencia["total_material_cost"] == 1240.5
    assert valencia["kits_delivered_count"] == 1
    assert valencia["shortage_events_count"] == 2
    assert valencia["cost_variance_events_count"] == 1
    assert valencia["currency"] == "EUR"
    assert by_key[("miami", "b2b-sales")]["currency"] == "USD"
    assert set(valencia) == {
        "office",
        "programme_id",
        "total_material_cost",
        "kits_delivered_count",
        "shortage_events_count",
        "cost_variance_events_count",
        "currency",
    }


def test_manual_trigger_while_running_is_409(api):
    from datetime import datetime, timezone

    from data.pipelines.db import get_engine

    active = "00000000-0000-4000-8000-000000000901"
    started = datetime.now(timezone.utc)
    engine = get_engine()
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
                "run_id": active,
                "window_start": datetime(2026, 11, 9, tzinfo=timezone.utc),
                "window_end": datetime(2026, 11, 16, tzinfo=timezone.utc),
                "started_at": started,
            },
        )
    response = api.post("/reporting/pipeline-runs", json={"week_start": "2026-11-09"})
    assert response.status_code == 409, response.text
    assert response.json()["run_id"] == active
    assert response.json()["status"] == "running"


def test_week_start_must_be_a_monday(api):
    response = api.post("/reporting/pipeline-runs", json={"week_start": "2026-11-10"})
    assert response.status_code == 422
    reading = api.get("/reporting/weekly-office-program-performance", params={"week_start": "2026-11-10"})
    assert reading.status_code == 422


def test_router_imports_the_pipeline_functions():
    source = (ROOT / "services" / "reporting" / "router.py").read_text(encoding="utf-8")
    assert "from data.pipelines.weekly_office_program import" in source
    assert "run_weekly_office_program_performance" in source
    assert "latest_run" in source
    assert "query_weekly_office_program_performance" in source
    assert "SELECT" not in source
    assert "INSERT" not in source


def test_missing_database_returns_503(prefect_harness, monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("PREFECT_API_URL", "")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-local-only")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("SUPPLIERS_AUTOSEED", "0")
    monkeypatch.setenv("INVENTORY_AUTOSEED", "0")
    monkeypatch.setenv("AUTH_DATA_DIR", str(tmp_path / "auth"))
    monkeypatch.setenv("SUPPLIERS_DATA_DIR", str(tmp_path / "suppliers"))
    monkeypatch.setenv("INCIDENTS_DATA_DIR", str(tmp_path / "incidents"))
    monkeypatch.setenv("EMAIL_TRANSPORT", "mock")
    from data.pipelines.db import reset_engine

    reset_engine()
    from app.main import create_app

    with TestClient(create_app()) as client:
        status = client.get("/reporting/pipeline-runs/latest")
        assert status.status_code == 503
        report = client.get("/reporting/weekly-office-program-performance")
        assert report.status_code == 503
        assert "postgresql://" not in status.text


def _wait_latest(client: TestClient) -> dict:
    last = ""
    for _ in range(80):
        response = client.get("/reporting/pipeline-runs/latest")
        last = response.text
        if response.status_code == 200:
            body = response.json()
            if body["status"] in {"completed", "failed"}:
                return body
        time.sleep(0.25)
    raise AssertionError(last)
