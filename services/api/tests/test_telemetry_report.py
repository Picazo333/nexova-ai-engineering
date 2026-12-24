"""GET /telemetry/report and the Pandas pipeline.

Rows are inserted through POST /telemetry/events. Nothing here uses SQLite
or a hand-written INSERT.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parents[3]
VALID = ROOT / "docs" / "telemetry" / "examples" / "valid"
ANALYSIS = ROOT / "services" / "telemetry" / "analysis.py"
SCHEMA_FILE = ROOT / "docs" / "telemetry" / "event-schemas.json"
WINDOW_START = "2026-11-05T00:00:00Z"
WINDOW_END = "2026-11-12T00:00:00Z"

needs_postgres = pytest.mark.skipif(
    not os.environ.get("NEXOVA_TEST_DATABASE_URL", "").strip(),
    reason="NEXOVA_TEST_DATABASE_URL no está definido; no se simula PostgreSQL.",
)


def _read(name: str) -> dict:
    return json.loads((VALID / name).read_text(encoding="utf-8"))


def _event(template: dict, when: str, **props: object) -> dict:
    event = json.loads(json.dumps(template))
    event["eventId"] = str(uuid.uuid4())
    event["requestId"] = str(uuid.uuid4())
    event["timestamp"] = when
    event["properties"].update(props)
    return event


def build_sample_batch() -> list[dict]:
    """Twenty-six catalogue events. Two fall outside the report window."""
    login_failed = _read("login_failed.json")
    login_ok = _read("login_succeeded.json")
    latency = _read("api_latency_recorded.json")
    failed = _read("api_response_failed.json")
    crash = _read("frontend_exception_recorded.json")
    inbound = _read("inbound_order_created.json")
    outbound = _read("outbound_order_created.json")
    page = _read("page_load_recorded.json")
    credential = _read("credential_rejected.json")
    section = _read("section_viewed.json")
    orders = {"route_template": "/inventory/orders"}
    products = {"route_template": "/inventory/products"}
    return [
        _event(login_failed, "2026-11-06T08:00:00Z"),
        _event(login_ok, "2026-11-06T08:05:00Z"),
        _event(login_ok, "2026-11-06T09:00:00Z"),
        _event(latency, "2026-11-06T10:00:00Z", duration_ms=1000.0, **orders),
        _event(latency, "2026-11-06T10:05:00Z", duration_ms=3000.0, **orders),
        _event(latency, "2026-11-06T11:00:00Z", duration_ms=1500.0, **products),
        _event(failed, "2026-11-06T12:00:00Z", status_code=503, **products),
        _event(inbound, "2026-11-06T13:00:00Z"),
        _event(login_failed, "2026-11-08T08:00:00Z"),
        _event(login_failed, "2026-11-08T08:01:00Z"),
        _event(login_ok, "2026-11-08T08:02:00Z"),
        _event(crash, "2026-11-08T09:00:00Z"),
        _event(latency, "2026-11-08T10:00:00Z", duration_ms=1800.0, **orders),
        _event(page, "2026-11-08T11:00:00Z"),
        _event(credential, "2026-11-08T12:00:00Z"),
        _event(login_ok, "2026-11-10T08:00:00Z"),
        _event(failed, "2026-11-10T09:00:00Z", status_code=500, **products),
        _event(failed, "2026-11-10T09:30:00Z", status_code=502, **orders),
        _event(outbound, "2026-11-10T10:00:00Z"),
        _event(section, "2026-11-10T11:00:00Z"),
        _event(login_failed, "2026-11-11T08:00:00Z"),
        _event(latency, "2026-11-11T09:00:00Z", duration_ms=2500.0, **products),
        _event(crash, "2026-11-11T10:00:00Z", path_template="/login"),
        _event(page, "2026-11-11T11:00:00Z", path_template="/login", duration_ms=400.0),
        _event(login_failed, "2026-10-01T08:00:00Z"),
        _event(latency, "2026-10-01T09:00:00Z", duration_ms=4000.0, **orders),
    ]


@pytest.fixture(autouse=True)
def _clear_report_cache():
    from app.telemetry.report import clear_report_cache

    clear_report_cache()
    yield
    clear_report_cache()


@pytest.fixture()
def report_client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    url = os.environ.get("NEXOVA_TEST_DATABASE_URL", "").strip()
    if url.startswith("sqlite"):
        pytest.fail("SQLite no cuenta como PostgreSQL.")
    schema = "tel_" + uuid.uuid4().hex[:16]
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("INVENTORY_SCHEMA", schema)
    monkeypatch.setenv("INVENTORY_AUTOSEED", "0")
    monkeypatch.setenv("SUPPLIERS_DATA_DIR", str(tmp_path / "suppliers"))
    monkeypatch.setenv("SUPPLIERS_AUTOSEED", "0")
    monkeypatch.setenv("INCIDENTS_DATA_DIR", str(tmp_path / "incidents"))
    from app.auth.store import reset_auth_db
    from app.infrastructure.analysis_store import reset_store
    from app.inventory.database import normalize_database_url, reset_engine
    from app.main import create_app
    from database import reset_db
    from incident_store import reset_incidents_db

    reset_engine()
    reset_db()
    reset_auth_db()
    reset_incidents_db()
    reset_store(tmp_path / "incidents")
    try:
        with TestClient(create_app()) as test_client:
            yield test_client
    finally:
        reset_engine()
        reset_db()
        reset_auth_db()
        reset_incidents_db()
        admin = create_engine(normalize_database_url(url), poolclass=NullPool)
        try:
            with admin.begin() as connection:
                connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        finally:
            admin.dispose()


def test_analysis_file_uses_sql_then_pandas_without_loops() -> None:
    source = ANALYSIS.read_text(encoding="utf-8")
    assert "timestamp >= :start_date AND timestamp < :end_date" in source
    assert "event_type IN :event_types" in source
    assert "pd.to_datetime" in source and "utc=True" in source
    assert "groupby" in source
    assert "timedelta" not in source
    assert not re.search(r"^\s*(for|while)\b", source, re.M)
    catalogue = set(json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))["properties"]["event_type"]["enum"])
    from app.telemetry.analysis import CATALOGUE_EVENT_TYPES

    assert set(CATALOGUE_EVENT_TYPES) == catalogue


def test_timestamps_are_grouped_as_utc_dates() -> None:
    from app.telemetry.analysis import _error_rate_by_type, _events_per_day, _latency_by_day

    volume = _events_per_day(
        pd.DataFrame(
            {
                "timestamp": ["2026-11-10T23:30:00-05:00", "2026-11-10T23:30:00Z"],
                "event_type": ["login_failed", "login_failed"],
            }
        )
    )
    assert volume == [
        {"date": "2026-11-10", "event_type": "login_failed", "count": 1},
        {"date": "2026-11-11", "event_type": "login_failed", "count": 1},
    ]
    rates = _error_rate_by_type(
        pd.DataFrame(
            {
                "timestamp": ["2026-11-10T12:00:00Z", "2026-11-10T13:00:00Z"],
                "event_type": ["login_failed", "api_response_failed"],
                "level": ["warn", "error"],
            }
        )
    )
    by_type = {row["event_type"]: row for row in rates}
    assert by_type["login_failed"]["error_rate"] == 0
    assert by_type["api_response_failed"]["errors"] == 1
    assert by_type["api_response_failed"]["error_rate"] == 1
    latency = _latency_by_day(
        pd.DataFrame(
            {
                "timestamp": ["2026-11-06T10:00:00Z", "2026-11-06T10:05:00Z", "2026-11-06T11:00:00Z"],
                "value": [1000, 3000, None],
                "tags": [
                    {"route_template": "/inventory/orders"},
                    {"route_template": "/inventory/orders"},
                    {},
                ],
            }
        )
    )
    assert latency == [
        {
            "date": "2026-11-06",
            "route_template": "/inventory/orders",
            "samples": 2,
            "latency_ms_mean": 2000.0,
        }
    ]
    json.dumps({"volume": volume, "rates": rates, "latency": latency})


def test_report_defaults_to_seven_days_and_caches_for_sixty_seconds(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.telemetry import report as report_module

    fixed = datetime(2026, 11, 12, 15, 4, 5, tzinfo=timezone.utc)
    calls: list[tuple[datetime, datetime]] = []

    def fake(start_date: datetime, end_date: datetime) -> dict:
        calls.append((start_date, end_date))
        return {
            "period": {"from": report_module.iso_utc(start_date), "to": report_module.iso_utc(end_date)},
            "metrics": {"events_per_day": [], "error_rate_by_type": [], "latency_by_day": []},
        }

    clock = {"now": 1_000.0}
    monkeypatch.setattr(report_module, "utcnow", lambda: fixed)
    monkeypatch.setattr(report_module, "build_report", fake)
    monkeypatch.setattr(report_module, "monotonic", lambda: clock["now"])

    first = client.get("/telemetry/report")
    second = client.get("/telemetry/report")
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["period"] == {"from": "2026-11-05T15:04:05Z", "to": "2026-11-12T15:04:05Z"}
    assert second.json() == first.json()
    assert len(calls) == 1

    clock["now"] = 1_059.0
    assert client.get("/telemetry/report").status_code == 200
    assert len(calls) == 1
    clock["now"] = 1_060.0
    assert client.get("/telemetry/report").status_code == 200
    assert len(calls) == 2

    other = client.get(
        "/telemetry/report",
        params={"start_date": "2026-11-01T00:00:00Z", "end_date": "2026-11-02T00:00:00Z"},
    )
    assert other.status_code == 200
    assert other.json()["period"] == {"from": "2026-11-01T00:00:00Z", "to": "2026-11-02T00:00:00Z"}
    assert len(calls) == 3
    assert client.get("/telemetry/report", params={"start_date": "2026-11-10T00:00:00Z", "end_date": "2026-11-10T00:00:00Z"}).status_code == 422
    assert client.get("/telemetry/report", params={"start_date": "ayer"}).status_code == 422


def test_report_without_database_is_503(client: TestClient) -> None:
    response = client.get("/telemetry/report", params={"start_date": WINDOW_START, "end_date": WINDOW_END})
    assert response.status_code == 503
    assert response.json()["message"] == "No se pudo completar la operación. Inténtalo de nuevo."
    assert "stored" not in response.text
    assert "postgres://" not in response.text
    assert "postgresql://" not in response.text


@needs_postgres
def test_report_reads_rows_posted_through_the_events_endpoint(report_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.telemetry.analysis import IMPLEMENTATION

    batch = build_sample_batch()
    stored = report_client.post("/telemetry/events", json={"events": batch})
    assert stored.status_code == 200
    assert stored.json() == {"received": 26, "stored": 26, "rejected": 0}

    calls = {"n": 0}
    real = IMPLEMENTATION.load_events

    def wrapped(*args, **kwargs):
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(IMPLEMENTATION, "load_events", wrapped)
    params = {"start_date": WINDOW_START, "end_date": WINDOW_END}
    first = report_client.get("/telemetry/report", params=params)
    second = report_client.get("/telemetry/report", params=params)
    assert first.status_code == 200
    assert second.json() == first.json()
    assert calls["n"] == 3

    body = first.json()
    assert set(body["metrics"]) == {"events_per_day", "error_rate_by_type", "latency_by_day"}
    assert body["period"] == {"from": WINDOW_START, "to": WINDOW_END}
    volume = body["metrics"]["events_per_day"]
    assert sum(row["count"] for row in volume) == 24
    assert all(row["date"] != "2026-10-01" for row in volume)
    assert {"date": "2026-11-06", "event_type": "login_succeeded", "count": 2} in volume
    rates = {(row["date"], row["event_type"]): row for row in body["metrics"]["error_rate_by_type"]}
    assert rates[("2026-11-06", "login_failed")]["error_rate"] == 0
    assert rates[("2026-11-06", "api_response_failed")]["error_rate"] == 1
    assert rates[("2026-11-10", "api_response_failed")]["events"] == 2
    latency = {
        (row["date"], row["route_template"]): row for row in body["metrics"]["latency_by_day"]
    }
    assert latency[("2026-11-06", "/inventory/orders")]["samples"] == 2
    assert latency[("2026-11-06", "/inventory/orders")]["latency_ms_mean"] == 2000
    assert latency[("2026-11-11", "/inventory/products")]["latency_ms_mean"] == 2500
    assert ("2026-10-01", "/inventory/orders") not in latency
    json.dumps(body)


@needs_postgres
def test_report_distinguishes_subsecond_windows(report_client: TestClient) -> None:
    """Preserve inclusive start, exclusive end and distinct keys within a single second."""
    prefix = "2026-11-06T08:00:00."
    inbound = _read("inbound_order_created.json")
    latency = _read("api_latency_recorded.json")
    batch = [
        _event(inbound if ms == 200 else latency, f"{prefix}{ms}Z")
        for ms in (200, 250, 300, 500, 800, 900)
    ]
    response = report_client.post("/telemetry/events", json={"events": [*batch, {}]})
    assert response.status_code == 200
    assert response.json() == {"received": 7, "stored": 6, "rejected": 1}

    def read(start: str, end: str) -> dict:
        res = report_client.get("/telemetry/report", params={"start_date": start, "end_date": end})
        assert res.status_code == 200
        return res.json()

    first = read(prefix + "200Z", prefix + "800Z")
    assert first["period"] == {"from": prefix + "200000Z", "to": prefix + "800000Z"}
    assert sum(r["count"] for r in first["metrics"]["events_per_day"]) == 4
    second = read(prefix + "300Z", prefix + "900Z")
    assert second["period"] == {"from": prefix + "300000Z", "to": prefix + "900000Z"}
    assert sum(r["count"] for r in second["metrics"]["events_per_day"]) == 3
    assert read("2026-11-06T09:00:00.200+01:00", prefix + "800Z") == first


def test_report_cache_expires_after_60_seconds_with_monotonic_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.telemetry import report

    report.clear_report_cache()
    clock = [1000.0]
    calls = {"n": 0}

    def fake_build(start_date: datetime, end_date: datetime) -> dict:
        calls["n"] += 1
        return {"period": {"from": report.iso_utc(start_date), "to": report.iso_utc(end_date)}, "metrics": {"call": calls["n"]}}

    monkeypatch.setattr(report, "monotonic", lambda: clock[0])
    monkeypatch.setattr(report, "build_report", fake_build)
    start = datetime(2026, 11, 5, 0, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 11, 12, 0, 0, 0, tzinfo=timezone.utc)
    try:
        assert report.cached_report(start, end)["metrics"]["call"] == 1
        clock[0] = 1059.9
        assert report.cached_report(start, end)["metrics"]["call"] == 1
        clock[0] = 1060.0
        assert report.cached_report(start, end)["metrics"]["call"] == 2
        clock[0] = 1090.0
        assert report.cached_report(start, end)["metrics"]["call"] == 2
    finally:
        report.clear_report_cache()
