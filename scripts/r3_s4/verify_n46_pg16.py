"""Verify N46 telemetry_events schema, triggers, bulk INSERT, and SELECT on real postgres:16."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, text

from app.telemetry.schemas import TelemetryEvent
from app.telemetry.store import insert_events

def main() -> None:
    db_url = os.environ["DATABASE_URL"]
    os.environ["INVENTORY_DATABASE_URL"] = db_url
    sql_path = Path("services/api/app/telemetry/sql/001_telemetry_events.sql")
    ddl = sql_path.read_text(encoding="utf-8")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        for stmt in ddl.split(";"):
            pass
        conn.exec_driver_sql(ddl)

        cols = [
            r[0]
            for r in conn.execute(
                text("SELECT column_name FROM information_schema.columns WHERE table_name='telemetry_events' ORDER BY ordinal_position")
            ).fetchall()
        ]
        idx = [
            r[0]
            for r in conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename='telemetry_events' ORDER BY indexname")
            ).fetchall()
        ]
        triggers = [
            r[0]
            for r in conn.execute(
                text("SELECT trigger_name FROM information_schema.triggers WHERE event_object_table='telemetry_events' ORDER BY trigger_name")
            ).fetchall()
        ]
        rls = conn.execute(
            text("SELECT relrowsecurity FROM pg_class WHERE relname='telemetry_events'")
        ).scalar()

    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    events = [
        TelemetryEvent(
            eventId=str(uuid.uuid4()),
            timestamp=now_iso,
            sessionId=str(uuid.uuid4()),
            userId=str(uuid.uuid4()),
            event_type="section_viewed",
            schemaVersion="1.0.0",
            requestId=str(uuid.uuid4()),
            properties={"app": "backoffice", "section": "backoffice_login"},
        )
        for _ in range(3)
    ]
    stored = insert_events(events)

    blocked = {}
    for op, sql in [
        ("UPDATE", "UPDATE telemetry_events SET level='error'"),
        ("DELETE", "DELETE FROM telemetry_events"),
        ("TRUNCATE", "TRUNCATE TABLE telemetry_events"),
    ]:
        try:
            with engine.begin() as conn:
                conn.execute(text(sql))
            blocked[op] = False
        except Exception as exc:
            blocked[op] = True

    with engine.begin() as conn:
        count = conn.execute(text("SELECT count(*) FROM telemetry_events")).scalar()

    out_dir = Path("docs/evidence/r3-s4")
    out_dir.mkdir(parents=True, exist_ok=True)
    receipt = {
        "block": "B_N46",
        "entorno": "postgres:16_aislado_no_supabase_remoto",
        "columns_count": len(cols),
        "columns": cols,
        "indices_count": len(idx),
        "indices": idx,
        "triggers": triggers,
        "rls_enabled": bool(rls),
        "bulk_inserted": stored,
        "select_count": int(count),
        "append_only_blocked": blocked,
    }
    (out_dir / "B_N46_pg16_isolated.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert len(cols) == 8, cols
    assert len(idx) >= 3, idx
    assert all(blocked.values()), blocked
    assert stored == 3 and count == 3
    print("N46_PG16_PASS=" + json.dumps(receipt))

if __name__ == "__main__":
    main()
