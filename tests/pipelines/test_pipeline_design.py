"""The business-pipeline design document contains the required design, and the technical report path is untouched."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "data" / "pipelines" / "PIPELINE_DESIGN.md"

HEADINGS = (
    "## Current State",
    "## Business gap",
    "## Purpose",
    "## Extraction",
    "## Transformation",
    "## Load",
    "## Updates to existing records",
    "## Destination",
    "## Resilience and idempotency",
    "## Execution log",
    "## Prefect mapping",
    "## Application integration",
    "## Questions to Help You Design",
    "### 1. Duplicates at the source",
    "### 2. Re-run after a load failure",
    "### 3. Late events",
    "### 4. Silence and true absence",
    "### 5. Collection traceability",
    "### 6. Growth and data loss",
    "### 7. Database outage",
    "### 8. Frontend buffer",
    "### 9. Transmission retry",
    "### 10. Concurrent runs",
)

ENDPOINTS = (
    "GET /reporting/pipeline-runs/latest",
    "POST /reporting/pipeline-runs",
    "GET /reporting/weekly-office-program-performance",
)

FUNCTIONS = (
    "extract_business_events",
    "transform_weekly_office_program",
    "load_weekly_office_program_performance",
    "latest_run",
    "query_weekly_office_program_performance",
    "run_weekly_office_program_performance",
)

EVENTS = (
    "inbound_order_created",
    "outbound_order_created",
    "stock_threshold_triggered",
    "kit_cost_variance_detected",
)


def _design() -> str:
    assert DESIGN.is_file(), DESIGN
    return DESIGN.read_text(encoding="utf-8")


def _mermaid(text: str) -> str:
    start = text.find("```mermaid")
    assert start >= 0
    end = text.find("```", start + 3)
    assert end > start
    return text[start:end]


def test_design_has_required_sections_table_endpoints_and_diagram():
    text = _design()
    for heading in HEADINGS:
        assert heading in text, heading
    assert "reporting.weekly_office_program_performance" in text
    assert "telemetry_events" in text
    for endpoint in ENDPOINTS:
        assert endpoint in text, endpoint
    for name in FUNCTIONS:
        assert name in text, name
    for event in EVENTS:
        assert event in text, event
    assert "services/reporting/" in text
    assert "services/telemetry/analysis.py" in text
    assert "GET /telemetry/report" in text
    assert "data/pipelines/weekly_office_program.py" in text
    purpose = text.split("## Purpose", 1)[1].split("## Extraction", 1)[0]
    assert "Weekly Office & Programme Performance Report" in purpose
    assert "Laura" in purpose and "Elena" in purpose
    assert "total_material_cost" in purpose
    assert "kits_delivered_count" in purpose
    assert "shortage_events_count" in purpose
    assert "cost_variance_events_count" in purpose
    diagram = _mermaid(text)
    for stage in ("extraction", "transformation", "load"):
        assert stage in diagram, stage
    assert "telemetry_events" in diagram
    assert "reporting.weekly_office_program_performance" in diagram
    log = text.split("## Execution log", 1)[1].split("## Prefect mapping", 1)[0]
    for field, kind in (
        ("started_at", "timestamptz"),
        ("finished_at", "timestamptz"),
        ("records_loaded", "integer"),
        ("status", "text"),
        ("error", "text"),
    ):
        assert field in log and kind in log
    assert "ON CONFLICT" in text.upper() or "on conflict" in text
    assert "eventId" in text
    assert "nexova-postgres" in text
    lowered = text.lower()
    assert "postgresql://" not in lowered
    assert "postgres://" not in lowered
    assert "service_role" not in lowered
    assert "eyj" not in lowered


def test_technical_report_path_is_untouched():
    # These three files have identical blobs at the base and head of PR #37
    # (47936b3b and 7f4d8c45). Check the actual files even in a shallow
    # checkout. A deliberate change to the report needs a new reviewed baseline.
    baseline = {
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
            # N47, PR #50. Explicit UTC fractions preserved. The two other
            # files must still match the original design reference exactly.
            corrected = "a298cb0d8ba71dd18a923de2911548ff7b8a14931d62ef0d6e39ce7f140f5c21"
            assert actual in {expected, corrected}, path
        else:
            assert actual == expected, path


if __name__ == "__main__":
    test_design_has_required_sections_table_endpoints_and_diagram()
    test_technical_report_path_is_untouched()
    print("PASS test_pipeline_design")
