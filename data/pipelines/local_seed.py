"""Insert data/raw/weekly_office_program_events.json into a local telemetry_events.

The flow does not call this module. It is the loader for a local run of
`python data/pipelines/pipeline.py` and for the pipeline tests.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
SEED_PATH = ROOT / "data" / "raw" / "weekly_office_program_events.json"


def seed_events() -> int:
    from data.pipelines.db import get_engine, reset_engine

    payload = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    events = payload["events"]
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS telemetry_events CASCADE"))
        connection.execute(text("TRUNCATE reporting.weekly_office_program_performance"))
        connection.execute(text("TRUNCATE reporting.pipeline_runs"))
    reset_engine()
    engine = get_engine()
    statement = text(
        """
        INSERT INTO telemetry_events (timestamp, service, event_type, level, value, message, tags)
        VALUES (:timestamp, 'backoffice', :event_type, :level, :value, :message, CAST(:tags AS jsonb))
        """
    )
    with engine.begin() as connection:
        for event in events:
            connection.execute(
                statement,
                {
                    "timestamp": _timestamp(event["timestamp"]),
                    "event_type": event["event_type"],
                    "level": event["level"],
                    "value": event["value"],
                    "message": event["message"],
                    "tags": json.dumps(event["tags"], separators=(",", ":")),
                },
            )
    return len(events)


def _timestamp(value: str) -> datetime:
    text_value = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text_value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed
