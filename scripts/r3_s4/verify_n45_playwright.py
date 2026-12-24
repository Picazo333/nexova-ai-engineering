"""Drive original Next.js backoffice UI -> original FastAPI /telemetry/events + PG16 with Playwright HAR + PNG."""

from __future__ import annotations

import json
import os
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright
from sqlalchemy import create_engine, text

REQUIRED_KEYS = {"eventId", "timestamp", "sessionId", "userId", "event_type", "schemaVersion", "requestId", "properties"}
FORBIDDEN_KEYS = {"email", "password", "name", "access_token", "token", "authorization", "assigned_to", "message", "detail"}


def has_forbidden_key(obj) -> list[str]:
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in FORBIDDEN_KEYS:
                found.append(str(k))
            found.extend(has_forbidden_key(v))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(has_forbidden_key(item))
    return found


def _post_json(url: str, payload: dict) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def main() -> None:
    out_dir = Path("docs/evidence/r3-s4")
    out_dir.mkdir(parents=True, exist_ok=True)
    har_path = out_dir / "A2_N45_sanitized.har"
    png_path = out_dir / "A2_N45_ui_network.png"

    # Ensure a real user exists for authenticated backoffice navigation
    try:
        _post_json(
            "http://127.0.0.1:8000/users",
            {"email": "n45.ui.test@nexova.example", "password": "ValidUiPassword123!", "name": "N45 UI"},
        )
    except Exception:
        pass

    captured = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            record_har_path=str(har_path),
            record_har_content="omit",
        )
        page = ctx.new_page()

        def on_response(resp):
            if "/telemetry/events" in resp.url and resp.request.method == "POST":
                try:
                    req_json = resp.request.post_data_json
                except Exception:
                    req_json = None
                try:
                    res_json = resp.json()
                except Exception:
                    res_json = None
                captured.append({
                    "url": resp.url,
                    "status": resp.status,
                    "request_body": req_json,
                    "response_body": res_json,
                })

        page.on("response", on_response)
        page.goto("http://127.0.0.1:3001/login", wait_until="networkidle")
        page.wait_for_timeout(800)

        # 1. Trigger failed login on real UI -> emits login_failed
        email_input = page.locator('input[type="email"]').first
        pwd_input = page.locator('input[type="password"]').first
        if email_input.count() > 0 and pwd_input.count() > 0:
            email_input.fill("n45.ui.test@nexova.example")
            pwd_input.fill("WrongPass123!")
            submit = page.locator('button[type="submit"]').first
            if submit.count() > 0:
                submit.click()
        page.wait_for_timeout(1500)

        # 2. Trigger successful login on real UI -> emits login_succeeded + section_viewed
        if email_input.count() > 0 and pwd_input.count() > 0:
            email_input.fill("n45.ui.test@nexova.example")
            pwd_input.fill("ValidUiPassword123!")
            submit = page.locator('button[type="submit"]').first
            if submit.count() > 0:
                submit.click()
        page.wait_for_timeout(1500)

        # Wait up to 12s for the 10s fetch() batch flush timer on /login before navigating
        for _ in range(26):
            if captured:
                break
            page.wait_for_timeout(500)

        # 3. Navigate to /reporting -> emits page_load_recorded + section_viewed
        page.goto("http://127.0.0.1:3001/reporting", wait_until="networkidle")
        page.wait_for_timeout(1200)
        page.screenshot(path=str(png_path), full_page=False)
        for _ in range(24):
            if len(captured) >= 2:
                break
            page.wait_for_timeout(500)

        # Trigger pagehide flush explicitly if needed
        if not captured:
            page.evaluate("window.dispatchEvent(new Event('pagehide'))")
            page.wait_for_timeout(2000)

        ctx.close()
        browser.close()

    # Sanitize HAR (remove Authorization/Cookie headers and any password strings)
    if har_path.exists():
        har = json.loads(har_path.read_text(encoding="utf-8"))
        for entry in har.get("log", {}).get("entries", []):
            for side in ("request", "response"):
                hdrs = entry.get(side, {}).get("headers", [])
                for h in hdrs:
                    if h.get("name", "").lower() in ("authorization", "cookie", "set-cookie"):
                        h["value"] = "[REDACTED]"
            if "/auth/login" in entry.get("request", {}).get("url", "") or "/users" in entry.get("request", {}).get("url", ""):
                if "postData" in entry.get("request", {}):
                    entry["request"]["postData"]["text"] = "[REDACTED_AUTH_BODY]"
        har_path.write_text(json.dumps(har, indent=2), encoding="utf-8")

    # Mixed batch check against real FastAPI + PG16 (3 valid: 2 business + 1 technical; 2 invalid: nested PII + unknown key)
    fixtures_dir = Path("docs/telemetry/examples/valid")
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    valid_names = ["inbound_order_created", "outbound_order_created", "api_latency_recorded"]
    mixed_events = []
    for name in valid_names:
        ev = json.loads((fixtures_dir / f"{name}.json").read_text(encoding="utf-8"))
        ev["eventId"] = str(uuid.uuid4())
        ev["timestamp"] = now_iso
        ev["sessionId"] = str(uuid.uuid4())
        ev["requestId"] = str(uuid.uuid4())
        mixed_events.append(ev)
    mixed_events.append({
        "eventId": str(uuid.uuid4()),
        "timestamp": now_iso,
        "sessionId": str(uuid.uuid4()),
        "userId": "anonymous",
        "event_type": "section_viewed",
        "schemaVersion": "1.0.0",
        "requestId": str(uuid.uuid4()),
        "properties": {"app": "backoffice", "section": "login", "nested": {"email": "qa@example.invalid"}},
    })
    mixed_events.append({
        "eventId": str(uuid.uuid4()),
        "timestamp": now_iso,
        "sessionId": str(uuid.uuid4()),
        "userId": "anonymous",
        "event_type": "login_failed",
        "schemaVersion": "1.0.0",
        "requestId": str(uuid.uuid4()),
        "properties": {"failure_code": "invalid_credentials", "Password": "SYNTHETIC"},
    })
    mixed_status, mixed_body = _post_json("http://127.0.0.1:8000/telemetry/events", {"events": mixed_events})

    envelope_checks = []
    for c in captured:
        evs = (c.get("request_body") or {}).get("events", [])
        for ev in evs:
            envelope_checks.append({
                "event_type": ev.get("event_type"),
                "has_all_8_keys": REQUIRED_KEYS.issubset(set(ev.keys())),
                "missing_keys": sorted(REQUIRED_KEYS - set(ev.keys())),
                "forbidden_nested_found": has_forbidden_key(ev.get("properties")),
            })

    # Verify PG16 rows persisted (>= 5 rows, business + technical)
    db_url = os.environ["DATABASE_URL"]
    engine = create_engine(db_url)
    with engine.begin() as conn:
        total_rows = int(conn.execute(text("SELECT count(*) FROM telemetry_events")).scalar())
        event_types_pg = [
            r[0]
            for r in conn.execute(text("SELECT DISTINCT event_type FROM telemetry_events ORDER BY event_type")).fetchall()
        ]
    engine.dispose()

    summary = {
        "block": "A2_N45_AND_B_N46_LIVE",
        "ui_origin": "http://127.0.0.1:3001",
        "api_origin": "http://127.0.0.1:8000",
        "captured_posts_count": len(captured),
        "captured_statuses": [c["status"] for c in captured],
        "captured_responses": [c["response_body"] for c in captured],
        "envelope_checks": envelope_checks,
        "mixed_batch_check": {"status": mixed_status, "body": mixed_body},
        "pg16_total_rows": total_rows,
        "pg16_distinct_event_types": event_types_pg,
        "screenshot": str(png_path),
        "har_file": str(har_path),
    }
    (out_dir / "A2_N45_telemetry_e2e.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("N45_PLAYWRIGHT_SUMMARY=" + json.dumps(summary, ensure_ascii=False))

    assert len(captured) >= 1, f"No browser POST /telemetry/events captured! {summary}"
    assert all(c["status"] == 200 for c in captured), f"Non-200 telemetry POST: {captured}"
    assert all(ec["has_all_8_keys"] and not ec["forbidden_nested_found"] for ec in envelope_checks), envelope_checks
    assert mixed_status == 200 and mixed_body == {"received": 5, "stored": 3, "rejected": 2}, mixed_body
    assert total_rows >= 5, f"Expected >=5 rows in PG16, got {total_rows}"


if __name__ == "__main__":
    main()
