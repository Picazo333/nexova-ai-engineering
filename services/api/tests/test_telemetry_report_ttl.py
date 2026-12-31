"""Deterministic 60s TTL cache verification with variable wall + monotonic clocks (N47)."""

from __future__ import annotations

import importlib
import sys
import types
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException


def _load_modules():
    """Import report & router without forcing pandas/sqlalchemy in minimal sandboxes."""
    stubbed: list[str] = []
    if "app.telemetry.analysis" not in sys.modules:
        try:
            importlib.import_module("app.telemetry.analysis")
        except ImportError:
            stub = types.ModuleType("app.telemetry.analysis")
            stub.TelemetryReportError = RuntimeError
            stub.events_per_day = lambda s, e: [{"date": "2026-11-06", "event_type": "login_succeeded", "count": 1}]
            stub.error_rate_by_type = lambda s, e: []
            stub.latency_by_day = lambda s, e: []
            sys.modules["app.telemetry.analysis"] = stub
            stubbed.append("app.telemetry.analysis")
    if "app.telemetry.store" not in sys.modules:
        try:
            importlib.import_module("app.telemetry.store")
        except ImportError:
            store_stub = types.ModuleType("app.telemetry.store")
            store_stub.TelemetryStoreError = RuntimeError
            store_stub.insert_events = lambda events: len(events)
            store_stub.timestamp_of = lambda ts: ts
            sys.modules["app.telemetry.store"] = store_stub
            stubbed.append("app.telemetry.store")
    report = importlib.import_module("app.telemetry.report")
    router = importlib.import_module("app.telemetry.router")
    return report, router, stubbed


def test_report_cache_ttl_60s_with_variable_clock(monkeypatch):
    report, _router, stubbed = _load_modules()
    try:
        report.clear_report_cache()
        clock = [1000.0]
        calls = {"n": 0}

        def fake_build(start_date, end_date):
            calls["n"] += 1
            return {
                "period": {"from": report.iso_utc(start_date), "to": report.iso_utc(end_date)},
                "metrics": {"events_per_day": [{"call": calls["n"]}], "error_rate_by_type": [], "latency_by_day": []},
            }

        monkeypatch.setattr(report, "monotonic", lambda: clock[0])
        monkeypatch.setattr(report, "build_report", fake_build)

        start = datetime(2026, 11, 5, 0, 0, 0, tzinfo=timezone.utc)
        end = datetime(2026, 11, 12, 0, 0, 0, tzinfo=timezone.utc)

        r1 = report.cached_report(start, end)
        assert calls["n"] == 1
        clock[0] = 1059.9
        assert report.cached_report(start, end) == r1 and calls["n"] == 1
        clock[0] = 1060.0
        r3 = report.cached_report(start, end)
        assert calls["n"] == 2 and r3 != r1
    finally:
        report.clear_report_cache()
        for mod in stubbed:
            sys.modules.pop(mod, None)


def test_default_report_query_reuses_cache_across_utcnow_seconds(monkeypatch):
    """Regression A3: GET /telemetry/report without params must reuse rolling window for 60s."""
    report, router, stubbed = _load_modules()
    try:
        report.clear_report_cache()
        wall = [datetime(2026, 12, 24, 10, 0, 0, tzinfo=timezone.utc)]
        mono = [1000.0]
        calls = {"n": 0}

        def fake_build(start_date, end_date):
            calls["n"] += 1
            return {
                "period": {"from": report.iso_utc(start_date), "to": report.iso_utc(end_date)},
                "metrics": {"events_per_day": [{"call": calls["n"]}], "error_rate_by_type": [], "latency_by_day": []},
            }

        monkeypatch.setattr(report, "utcnow", lambda: wall[0])
        monkeypatch.setattr(report, "monotonic", lambda: mono[0])
        monkeypatch.setattr(report, "build_report", fake_build)

        r0 = router.read_report(start_date=None, end_date=None)
        assert calls["n"] == 1

        # +1 second: rolling window MUST remain cached (no recomputation)
        wall[0] = datetime(2026, 12, 24, 10, 0, 1, tzinfo=timezone.utc)
        mono[0] = 1001.0
        r1 = router.read_report(start_date=None, end_date=None)
        assert calls["n"] == 1
        assert r1 == r0

        # +59.9 seconds: still within 60s TTL
        wall[0] = datetime(2026, 12, 24, 10, 0, 59, 900000, tzinfo=timezone.utc)
        mono[0] = 1059.9
        r2 = router.read_report(start_date=None, end_date=None)
        assert calls["n"] == 1
        assert r2 == r0

        # Explicit dates remain isolated from the default rolling cache entry
        s_exp = datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc)
        e_exp = datetime(2026, 12, 8, 0, 0, 0, tzinfo=timezone.utc)
        r_exp = router.read_report(start_date=s_exp, end_date=e_exp)
        assert calls["n"] == 2
        assert r_exp["period"] == {"from": "2026-12-01T00:00:00Z", "to": "2026-12-08T00:00:00Z"}
        # Equivalent timezone offset shares the explicit cache entry
        r_exp2 = router.read_report(
            start_date=datetime.fromisoformat("2026-12-01T01:00:00+01:00"),
            end_date=datetime.fromisoformat("2026-12-08T01:00:00+01:00"),
        )
        assert calls["n"] == 2 and r_exp2 == r_exp

        # Invalid period still raises 422 even when cache is populated
        with pytest.raises(HTTPException) as exc:
            router.read_report(start_date=e_exp, end_date=s_exp)
        assert exc.value.status_code == 422

        # +60.0 seconds: default entry expires and refreshes with the new rolling window
        wall[0] = datetime(2026, 12, 24, 10, 1, 0, tzinfo=timezone.utc)
        mono[0] = 1060.0
        r3 = router.read_report(start_date=None, end_date=None)
        assert calls["n"] == 3
        assert r3["period"]["to"] == "2026-12-24T10:01:00Z"
        assert r3 != r0
    finally:
        report.clear_report_cache()
        for mod in stubbed:
            sys.modules.pop(mod, None)
