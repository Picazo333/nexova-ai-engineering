# N46 — Company's Telemetry – Storage

## Evidence of completion

The screenshot below is the original supplied by the project owner. It shows five persisted rows in Supabase's telemetry_events. The associated retention/readback evidence matches the visible service, event type, timestamp and level for each row (20/20 visible fields). The screenshot is cropped: database project name, tag values and query count are not visible. The prior targeted readback separately established five rows, successful comparison of all seven fields including tags (35/35), and catalog consistency. This was an isolated synthetic test, not a production dataset.

![Persisted telemetry_events](telemetry_events.png)

- Technical events: login_failed, page_load_recorded, section_viewed.
- Business events: inbound_order_created, outbound_order_created.
- Exact mixed-batch response: [JSON](mixed-batch-response.json), HTTP 200, received 5, stored 3, rejected 2.
- Five-row [sanitized readback](readback-summary.json) contains the visible fields, tag key names, field comparisons and catalog counts without disclosing private values.

## Code and scope

The storage implementation from PR #31 was incorporated by the consolidation PR #34. This corrective evidence PR targets main, not the older feature/telemetry-capture branch. Eight relevant backend, schema and evidence paths in the historical tested pin 1124b36e11f197f8225e22fbb001e0876139d561 are blob-identical to base main 029ebf3c2fae43c1b4cdfe26532647462fcb425a. The storage transition left the frontend unchanged relative to its capture phase; this PR changes no frontend, backend, schema, workflow, or configuration files. It supplies only the evidence missing from the earlier documented transition.

The historical Stage A used a real browser and local PostgreSQL. Stage B sent the exact approved event bytes through the actual ASGI storage router to a real Supabase database. This is not a claim that the browser directly contacted Supabase. The readback is historical; no new INSERT, replay, network test or production action was performed for this evidence PR.

Sources: [PR #31](https://github.com/Picazo333/nexova-ai-engineering/pull/31), [PR #34](https://github.com/Picazo333/nexova-ai-engineering/pull/34), [assignment README](https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/97e860a0bce239087ad26d065eaf3696c2d5bded/content/projects/ai-eng-telemetry-storage/README.es.md#L150-L162).
