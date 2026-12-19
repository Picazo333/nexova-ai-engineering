"""Keep mixed ISO 8601 timestamps in their correct UTC week."""

from datetime import datetime

import pytest

from data.process.weekly_office_program import transform_weekly_office_program


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("native", [False, True])
def test_weekly_totals_across_timestamp_formats(reverse, native):
    events = [
        ("2026-11-09T00:00:03Z", "inbound_order_created", 125),
        ("2026-11-08T19:00:01.200-05:00", "inbound_order_created", 75),
        ("2026-11-09T02:00:05+01:00", "outbound_order_created", None),
    ]
    records = []
    for index, (stamp, kind, cost) in enumerate(events, start=1):
        tags = {
            "office": "valencia",
            "programme_id": "b2b-sales",
            "currency": "EUR",
            "order_id": index,
            "eventId": str(index),
            "sessionId": "demo",
            "quantity": 1,
        }
        if cost is not None:
            tags["total_cost_minor"] = cost
        records.append({
            "id": index,
            "timestamp": datetime.fromisoformat(stamp.replace("Z", "+00:00")) if native else stamp,
            "event_type": kind,
            "tags": tags,
        })

    result = transform_weekly_office_program(records[::-1] if reverse else records)
    assert result["records_read"] == 3
    grain, = result["grains"]
    assert str(grain["week_start"]) == "2026-11-09"
    assert str(grain["total_material_cost"]) == "2.00"
    assert grain["kits_delivered_count"] == 1
