"""Load services/telemetry/analysis.py, the path the syllabus names."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_PATH = Path(__file__).resolve().parents[3] / "telemetry" / "analysis.py"
_SPEC = importlib.util.spec_from_file_location("nexova_telemetry_report_analysis", _PATH)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(_PATH)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)

IMPLEMENTATION = _MODULE
CATALOGUE_EVENT_TYPES = _MODULE.CATALOGUE_EVENT_TYPES
TelemetryReportError = _MODULE.TelemetryReportError
load_events = _MODULE.load_events
events_per_day = _MODULE.events_per_day
error_rate_by_type = _MODULE.error_rate_by_type
latency_by_day = _MODULE.latency_by_day
_events_per_day = _MODULE._events_per_day
_error_rate_by_type = _MODULE._error_rate_by_type
_latency_by_day = _MODULE._latency_by_day
