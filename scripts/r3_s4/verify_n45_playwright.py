"""Drive original Next.js backoffice UI -> original FastAPI /telemetry/events with Playwright HAR + PNG."""

from __future__ import annotations

import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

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

def main() -> None:
    out_dir = Path("docs/evidence/r3-s4")
    out_dir.mkdir(parents=True, exist_ok=True)
    har_path = out_dir / "A2_N45_sanitized.har"
    png_path = out_dir / "A2_N45_ui_network.png"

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
        page.wait_for_timeout(1200)
        # Trigger real UI navigation/login failure action to emit telemetry batch
        email_input = page.locator('input[type="email"]').first
        pwd_input = page.locator('input[type="password"]').first
        if email_input.count() > 0 and pwd_input.count() > 0:
            email_input.fill("ui.test@nexova.example")
            pwd_input.fill("WrongPass123!")
            submit = page.locator('button[type="submit"]').first
            if submit.count() > 0:
                submit.click()
        page.wait_for_timeout(2000)
        # Trigger pagehide/flush via visibility/navigation inside the same origin
        page.goto("http://127.0.0.1:3001/reporting", wait_until="networkidle")
        page.wait_for_timeout(1500)
        page.screenshot(path=str(png_path), full_page=False)
        # Wait for 10s batch timer flush if still queued
        if not captured:
            page.wait_for_timeout(11000)
        ctx.close()
        browser.close()

    # Sanitize HAR (remove any Authorization/Cookie headers)
    if har_path.exists():
        har = json.loads(har_path.read_text(encoding="utf-8"))
        for entry in har.get("log", {}).get("entries", []):
            for side in ("request", "response"):
                hdrs = entry.get(side, {}).get("headers", [])
                for h in hdrs:
                    if h.get("name", "").lower() in ("authorization", "cookie", "set-cookie"):
                        h["value"] = "[REDACTED]"
        har_path.write_text(json.dumps(har, indent=2), encoding="utf-8")

    # Verify nested forbidden-key rejection directly against the real FastAPI router
    import urllib.request, urllib.error, uuid
    from datetime import datetime, timezone
    bad_payload = json.dumps({
        "events": [{
            "eventId": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "sessionId": str(uuid.uuid4()),
            "userId": "anonymous",
            "event_type": "section_viewed",
            "schemaVersion": "1.0.0",
            "requestId": str(uuid.uuid4()),
            "properties": {"app": "backoffice", "section": "login", "nested": {"email": "leak@nexova.example"}},
        }]
    }).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8000/telemetry/events",
        data=bad_payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        nested_check = {"status": r.status, "body": json.loads(r.read().decode("utf-8"))}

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

    summary = {
        "block": "A2_N45",
        "ui_origin": "http://127.0.0.1:3001",
        "api_origin": "http://127.0.0.1:8000",
        "captured_posts_count": len(captured),
        "captured_statuses": [c["status"] for c in captured],
        "captured_responses": [c["response_body"] for c in captured],
        "envelope_checks": envelope_checks,
        "nested_forbidden_key_test": nested_check,
        "screenshot": str(png_path),
        "har_file": str(har_path),
    }
    (out_dir / "A2_N45_telemetry_e2e.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("N45_PLAYWRIGHT_SUMMARY=" + json.dumps(summary, ensure_ascii=False))

if __name__ == "__main__":
    main()
