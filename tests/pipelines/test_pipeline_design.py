"""The business-pipeline design document contains the required design, and the technical report path is untouched."""

from __future__ import annotations

import subprocess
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
    base = "ffa52c4839dd15c7503068d73e0e2db347f5a334"
    paths = [
        "services/telemetry/analysis.py",
        "services/api/app/telemetry/router.py",
        "services/api/app/telemetry/report.py",
    ]
    diff = subprocess.run(
        ["git", "diff", "--name-only", base, "--", *paths],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert diff.stdout.strip() == ""


if __name__ == "__main__":
    test_design_has_required_sections_table_endpoints_and_diagram()
    test_technical_report_path_is_untouched()
    print("PASS test_pipeline_design")
