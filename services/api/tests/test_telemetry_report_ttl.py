"""Deterministic 60s TTL cache verification with a controllable clock (N47)."""

from __future__ import annotations

import importlib
import sys
import types
from datetime import datetime, timezone


def _load_report_module():
    """Import app.telemetry.report without forcing pandas/sqlalchemy in minimal sandboxes."""
    stubbed = False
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
            stubbed = True
    report = importlib.import_module("app.telemetry.report")
    return report, stubbed


def test_report_cache_ttl_60s_with_variable_clock(monkeypatch):
    report, stubbed = _load_report_module()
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
        r2 = report.cached_report(start, end)
        assert calls["n"] == 1
        assert r2 == r1

        clock[0] = 1060.0
        r3 = report.cached_report(start, end)
        assert calls["n"] == 2
        assert r3 != r1

        clock[0] = 1090.0
        r4 = report.cached_report(start, end)
        assert calls["n"] == 2
        assert r4 == r3
    finally:
        report.clear_report_cache()
        if stubbed:
            sys.modules.pop("app.telemetry.analysis", None)
