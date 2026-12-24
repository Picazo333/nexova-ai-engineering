"""Transformation tasks for the weekly office programme KPIs.

These tests call the task body in memory. They do not open Postgres and they
do not call an external API. The figures are the briefing definitions:
Material Cost per Office/Programme is the sum of total_cost_minor / 100 on
deduped inbound_order_created; Kits Delivered counts outbound orders and does
not sum quantity; Shortage Frequency counts stock_threshold_triggered without
collapsing a shared order_id; Cost Variance Frequency counts
kit_cost_variance_detected and does not add unit_cost_minor into material cost.
"""

from __future__ import annotations

from pathlib import Path

from prefect.flows import Flow
from prefect.tasks import Task

from data.pipelines.weekly_office_program import (
    cost_variance_events_count,
    extract_weekly_office_program_events,
    kits_delivered_count,
    load_weekly_office_program_performance_report,
    shortage_events_count,
    total_material_cost,
    transform_weekly_office_program_kpis,
    write_weekly_office_program_eval,
)

ROOT = Path(__file__).resolve().parents[2]


def test_total_material_cost_matches_the_briefing_definition():
    """100050 + 24000 minor units = 1240.50. The later duplicate of order 101 is ignored."""
    records = [
        _row("a", "inbound_order_created", order_id=101, cost=100050),
        _row("a-late", "inbound_order_created", order_id=101, cost=999999, when="2026-11-10T11:00:00Z"),
        _row("b", "inbound_order_created", order_id=102, cost=24000, when="2026-11-10T12:00:00Z"),
        _row("k", "kit_cost_variance_detected", order_id=301, when="2026-11-10T19:30:00Z", extra={"unit_cost_minor": 1250}),
    ]
    result = total_material_cost.fn(records)
    assert result == [
        {
            "office": "valencia",
            "programme_id": "b2b-sales",
            "week_start": "2026-11-09",
            "currency": "EUR",
            "total_material_cost": "1240.50",
        }
    ]
    assert cost_variance_events_count.fn(records)[0]["cost_variance_events_count"] == 1


def test_kits_delivered_count_does_not_sum_quantity():
    records = [
        _row("f", "outbound_order_created", order_id=201, quantity=5),
        _row("g", "outbound_order_created", order_id=201, quantity=9, when="2026-11-10T17:00:00Z"),
        _row("m", "outbound_order_created", order_id=501, programme="unassigned", quantity=4, when="2026-11-10T20:00:00Z"),
    ]
    result = {(row["office"], row["programme_id"]): row for row in kits_delivered_count.fn(records)}
    assert result[("valencia", "b2b-sales")]["kits_delivered_count"] == 1
    assert result[("valencia", "unassigned")]["kits_delivered_count"] == 1


def test_shortage_events_count_keeps_distinct_crossings():
    records = [
        _row("h", "stock_threshold_triggered", order_id=201),
        _row("i", "stock_threshold_triggered", order_id=202, when="2026-11-10T18:30:00Z"),
        _row("h", "stock_threshold_triggered", order_id=201, when="2026-11-10T19:00:00Z"),
    ]
    result = shortage_events_count.fn(records)
    assert len(result) == 1
    assert result[0]["shortage_events_count"] == 2


def test_total_material_cost_ignores_null_and_wrong_types():
    records = [
        _row("ok", "inbound_order_created", order_id=1, cost=5000),
        _row("null-cost", "inbound_order_created", order_id=2, cost=None, when="2026-11-10T11:00:00Z"),
        _row("bool-cost", "inbound_order_created", order_id=3, cost=True, when="2026-11-10T12:00:00Z"),
        _row("float-cost", "inbound_order_created", order_id=4, cost=10.5, when="2026-11-10T13:00:00Z"),
        _row("text-cost", "inbound_order_created", order_id=5, cost="5000", when="2026-11-10T14:00:00Z"),
        None,
        "not-an-event",
        {"id": "bare", "timestamp": "2026-11-10T15:00:00Z", "event_type": "inbound_order_created", "tags": None},
    ]
    assert total_material_cost.fn(records) == [
        {
            "office": "valencia",
            "programme_id": "b2b-sales",
            "week_start": "2026-11-09",
            "currency": "EUR",
            "total_material_cost": "50.00",
        }
    ]
    assert total_material_cost.fn(None) == []
    assert kits_delivered_count.fn("nope") == []


def test_transform_subflow_runs_from_an_explicit_extract():
    extracted = {
        "window_start": "2026-11-09T00:00:00Z",
        "window_end": "2026-11-16T00:00:00Z",
        "records": [
            _row("a", "inbound_order_created", order_id=101, cost=100050),
            _row("b", "inbound_order_created", order_id=102, cost=24000, when="2026-11-10T12:00:00Z"),
            _row("f", "outbound_order_created", order_id=201, quantity=5, when="2026-11-10T16:00:00Z"),
        ],
        "other_event_rows": 0,
    }
    result = transform_weekly_office_program_kpis(extracted)
    grain = result["grains"][0]
    assert grain["total_material_cost"] == "1240.50"
    assert grain["kits_delivered_count"] == 1
    assert grain["shortage_events_count"] == 0
    assert grain["cost_variance_events_count"] == 0
    assert result["records_read"] == 3


def test_main_flow_invokes_three_subflows():
    source = (ROOT / "data" / "pipelines" / "weekly_office_program.py").read_text(encoding="utf-8")
    body = source.split("def run_weekly_office_program_performance", 1)[1].split("\ndef latest_run", 1)[0]
    for name in (
        "extract_weekly_office_program_events",
        "transform_weekly_office_program_kpis",
        "load_weekly_office_program_performance_report",
        "write_weekly_office_program_eval",
    ):
        assert f"{name}(" in body
    flows = (
        extract_weekly_office_program_events,
        transform_weekly_office_program_kpis,
        load_weekly_office_program_performance_report,
        write_weekly_office_program_eval,
    )
    assert all(isinstance(item, Flow) for item in flows)
    tasks = (total_material_cost, kits_delivered_count, shortage_events_count, cost_variance_events_count)
    assert all(isinstance(item, Task) for item in tasks)
    assert [item.name for item in tasks] == [
        "total_material_cost",
        "kits_delivered_count",
        "shortage_events_count",
        "cost_variance_events_count",
    ]


def _row(event_id, event_type, office="valencia", programme="b2b-sales", currency="EUR", order_id=None, cost=None, quantity=1, session="s1", extra=None, when="2026-11-10T10:00:00Z"):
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



def test_literal_pipeline_module_exposes_main_flow_and_subflows():
    import data.pipelines.pipeline as pipeline_mod

    assert isinstance(pipeline_mod.weekly_office_program_performance, Flow)
    for name in (
        "extract_weekly_office_program_events",
        "transform_weekly_office_program_kpis",
        "load_weekly_office_program_performance_report",
        "write_weekly_office_program_eval",
    ):
        assert isinstance(getattr(pipeline_mod, name), Flow), name
