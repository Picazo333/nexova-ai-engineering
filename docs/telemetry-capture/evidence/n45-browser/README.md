# N45 — Company's Telemetry: frontend capture

## Evidence from a real browser execution

The existing Next.js backoffice, revision [`1124b36e`](https://github.com/Picazo333/nexova-ai-engineering/commit/1124b36e), ran in Chrome for Testing 159.0.8154.112 with the original non-persistent receiver from [PR #30](https://github.com/Picazo333/nexova-ai-engineering/pull/30), exact revision [`1560d7123b22f3e5be037ea45d96182b7e83fb52`](https://github.com/Picazo333/nexova-ai-engineering/commit/1560d7123b22f3e5be037ea45d96182b7e83fb52). The capture implementation was subsequently consolidated in [PR #34](https://github.com/Picazo333/nexova-ai-engineering/pull/34).

On 30 Dec 2026 UTC, navigation from the backoffice home through **Entrar** to `/login` produced an actual frontend telemetry batch. DevTools Network records:

- Request: `POST http://127.0.0.1:8000/telemetry/events` from the backoffice `http://127.0.0.1:3001`.
- Status: HTTP `200 OK`.
- Request payload: four events — `page_load_recorded`, `section_viewed`, `web_vital_recorded` (FCP), `web_vital_recorded` (TTFB).
- Response: `{"received":4}`. The number matches the four submitted events.
- Receiver was the historical capture stub, validating and counting without saving data in a database. This demonstrates capture, not persistence; the current main's storage/report implementation is unchanged.

## Evidence files

- [Headers and HTTP status](devtools-network-headers.png)
- [Request payload](devtools-network-payload.png)
- [Response body](devtools-network-response.png)
- [Sanitized HAR of loopback browser activity](n45-sanitized.har) — 29 entries; authorization/session headers and cookies removed; synthetic anonymous activity only.

Each PNG is from the browser's actual DevTools Network panel (1600 × 1000). The test used loopback only, did not transmit production data, and its processes were stopped after collection. The evidence change adds no application code, configuration, dependencies, database writes, or generated source bundles.

| File | SHA-256 |
|---|---|
| devtools-network-headers.png | ec5ed09b3cc31680e18b73b716d645e063039f7ba036d1e0af6584ba26a89114 |
| devtools-network-payload.png | e013a6b1d75059115a7b7baeff40cedd753da3e739701d890ca7baadcbcecc97 |
| devtools-network-response.png | bb59c7a2e45ab5b56413e0b3446b6b7294ff12dc17d7362b00c865aded182177 |
| n45-sanitized.har | a063e9079e7503dca2ea62c9cd65c5f99262ab84dc22766e44ce92174a6e8b9c |
