# Business performance data pipeline — design

Part 1 of 3 for Nexova. This document is the design. It does not add orchestration code, a Prefect deployment, or a migration. `services/telemetry/analysis.py` and `GET /telemetry/report` stay as they are. `telemetry_events` stays the read source.

The business source is the Nexova data-pipelines briefing (`content/contexts/06-telemetry-data-pipelines/data-pipelines/nexova-BRIEFING.md` in `4GeeksAcademy/ai-engineering-syllabus` at `fd2da034894ba93ba738559280ccde074ab1d953`). The telemetry facts below are the code and schema on `feature/telemetry-report` (`ffa52c4`).

## Current State

Nexova already captures a fixed catalogue and stores it as append-only rows.

The envelope in `docs/telemetry/event-schemas.json` (`$id` `event-envelope-1.1.0`) requires `eventId`, `timestamp`, `sessionId`, `userId`, `event_type`, `schemaVersion`, `requestId`, and `properties`. `schemaVersion` is `1.0.0` for the catalogue from activity 025, and `1.1.0` when the event is `web_vital_recorded`. Business events in this design stay on `1.0.0`.

`uis/backoffice/lib/telemetry.ts` is the only sender. `track()` seals the envelope and pushes the event onto an in-memory queue. The queue flushes every 10 seconds or at 20 events, and `deliver()` retries a batch up to 3 times on a network error or a 5xx. A 4xx discards the batch. `sessionStorage` holds `sessionId` and `userId` only. The queue itself is not written to `localStorage`.

`POST /telemetry/events` (`services/api/app/telemetry/router.py`) accepts `{ "events": [...] }`, validates each item with `parse_event`, and stores the accepted items with one `INSERT` in `services/api/app/telemetry/store.py` (`insert_events`). The response is `{ "received", "stored", "rejected" }`. The insert copies the five envelope fields and every allowlisted property into `tags` (`tags_of`). `value` is a single number chosen by event type: for `inbound_order_created` and `outbound_order_created` that number is `quantity`, for `stock_threshold_triggered` it is `current_stock`, and for `kit_cost_variance_detected` it is `variance_ratio`.

The table is `telemetry_events`, created by `services/api/app/telemetry/sql/001_telemetry_events.sql`:

| Column | Type | Role |
| --- | --- | --- |
| `id` | `uuid` | Surrogate key. Not the envelope `eventId`. |
| `timestamp` | `timestamptz` | Event time from the envelope. |
| `service` | `text` | `api`, `backoffice`, or `portal`. |
| `event_type` | `text` | Catalogue name. |
| `level` | `text` | `info`, `warn`, or `error`. |
| `value` | `numeric` | One numeric property, or null. |
| `message` | `text` | Short operator text. |
| `tags` | `jsonb` | Envelope plus `properties`. |

Indexes: `timestamp`, `event_type`, and a GIN index on `tags`. Triggers reject `UPDATE`, `DELETE`, and `TRUNCATE`. There is no unique constraint on `tags->>'eventId'`. A retried batch can insert a second row with the same `eventId`.

The technical report is a separate path. `services/telemetry/analysis.py` exposes `events_per_day`, `error_rate_by_type`, and `latency_by_day`. Each function loads rows in SQL (`timestamp` inclusive start, exclusive end, and `event_type IN (...)`) and aggregates in Pandas. `GET /telemetry/report` (`services/api/app/telemetry/report.py`) resolves a window, defaulting to the last 7 days, and caches the body for 60 seconds. The body is `{ "period", "metrics" }` with:

- `events_per_day`: count by UTC date and `event_type`, across the whole catalogue.
- `error_rate_by_type`: share of `level = error` by UTC date and `event_type`.
- `latency_by_day`: mean `value` of `api_latency_recorded` by UTC date and `tags.route_template`.

That report answers engineering questions about volume, errors, and latency. It groups by date and event type, or by route. It does not group by `office` or `programme_id`, and it does not read a money field.

The four events this pipeline will read already exist in the catalogue. Their `properties` already carry `office` (`valencia` or `miami`), `programme_id`, and `currency` (`EUR` for Valencia, `USD` for Miami). `inbound_order_created` and `outbound_order_created` carry `order_id` (`AssetEntry.id` or `AssetExit.id`). `kit_cost_variance_detected` carries `unit_cost_minor`, `historical_unit_cost_minor`, and `variance_ratio`. `stock_threshold_triggered` fires only when stock falls below the configured minimum (`direction = fell_below`).

`inbound_order_created` does not yet carry a cost. Its required properties are `office`, `product_id`, `product_category`, `programme_id`, `quantity`, `currency`, `order_id`, `product_sku`, and `category_map_version`. `value` stores `quantity`. The data-pipelines briefing needs a cost on this event to compute material spend. The additive property, specified here and applied with the capture change in a later part, is `total_cost_minor`: an integer count of minor units (cents) for the whole inbound line, in the office currency. It matches `unit_cost_minor` on `kit_cost_variance_detected`. It stays out of `value`, so the technical report's quantity reading does not change. Until that property is accepted by `docs/telemetry/event-schemas.json`, every inbound row is skipped for the sum and counted in the run log.

`direct_stock_edit_rejected` remains a mandatory telemetry event. The data-pipelines briefing does not feed it into this v1.

## Business gap

Laura (CEO) and Elena (L&D Manager) need the Weekly Office & Programme Performance Report: one weekly row per office and programme for material spend, kits delivered, shortage crossings, and abnormal supplier-cost spikes, fresh on Monday morning. The technical report does not answer that. It has no office, no programme, no weekly grain, and no material cost. The inventory screens still require someone to assemble the comparison between Valencia and Miami by hand. This pipeline exists to close that gap, and only that gap.

## Purpose

This pipeline produces the Weekly Office & Programme Performance Report for Laura (CEO) and Elena (L&D Manager) at a weekly Monday-morning cadence, computing Material Cost per Office/Programme (`total_material_cost`), Kits Delivered (`kits_delivered_count`), Shortage Frequency (`shortage_events_count`), and Cost Variance Frequency (`cost_variance_events_count`) for each `office` and `programme_id` from the mandatory telemetry events `inbound_order_created`, `outbound_order_created`, `stock_threshold_triggered`, and `kit_cost_variance_detected`.

## Extraction

Source table: `telemetry_events` (the table in `001_telemetry_events.sql`). The pipeline reads it and does not write to it.

Filter, in SQL:

- `event_type` in `inbound_order_created`, `outbound_order_created`, `stock_threshold_triggered`, `kit_cost_variance_detected`.
- `timestamp >= window_start` and `timestamp < window_end`, both UTC. The end is exclusive, the same bound style as `load_events` in the technical report.

Columns read: `id`, `timestamp`, `event_type`, `value`, `tags`.

Payload shape after `tags_of`: `tags.eventId`, `tags.sessionId`, `tags.userId`, `tags.schemaVersion`, `tags.requestId`, plus the allowlisted properties. The dimensions the transform needs are `tags.office`, `tags.programme_id`, `tags.currency`, and, when the event has them, `tags.order_id` and `tags.total_cost_minor`.

How often the source changes: the backoffice posts batches continuously (10 seconds or 20 events). Rows are inserts. The table rejects updates. The pipeline does not run on each insert. The scheduled read is Mondays at 06:00 UTC, which is Monday morning in Valencia and early Monday morning in Miami. A manual trigger reads the same table for an explicit week.

No other domain table is required for v1. Office and programme already travel inside `tags`.

## Transformation

`transform_weekly_office_program` takes the extracted frame and returns one row per grain.

1. Parse `timestamp` as a UTC datetime before any time grouping.
2. Deduplicate. The envelope key is `tags.eventId`: keep the earliest `timestamp`, then the smallest `id`. For `inbound_order_created`, `outbound_order_created`, and `kit_cost_variance_detected`, also keep one row per (`event_type`, `tags.order_id`) when `order_id` is present, because `order_id` is `AssetEntry.id` or `AssetExit.id`. `stock_threshold_triggered` stays deduped by `eventId` only, so a shortage crossing is not collapsed into the outbound order that caused it.
3. Derive `week_start` as the Monday (UTC) of `timestamp`. The ISO week starts on Monday. `date_trunc('week', timestamp AT TIME ZONE 'UTC')` is that Monday.
4. Drop an inbound row whose `tags.total_cost_minor` is missing or not an integer. Count it as `missing_total_cost_minor`. Do not treat the missing cost as zero spend inside the event; the grain sum simply omits it, and the run log carries the skip count.
5. Convert cost: `line_cost = total_cost_minor / 100` in the office currency. Do not convert EUR to USD.
6. Drop a row whose `currency` disagrees with `office` (`valencia`/`EUR`, `miami`/`USD`). Count it as `currency_conflict`.
7. Group by `office`, `programme_id`, `week_start`, `currency`.
8. Aggregate:
   - `total_material_cost` = sum of `line_cost` for `inbound_order_created`.
   - `kits_delivered_count` = count of `outbound_order_created`. One delivery event counts as one kit delivery. `quantity` is not summed into this KPI.
   - `shortage_events_count` = count of `stock_threshold_triggered`.
   - `cost_variance_events_count` = count of `kit_cost_variance_detected`. `unit_cost_minor` on that event is not added into `total_material_cost`.
9. Emit a grain only when at least one of the four events survived dedup. `programme_id = unassigned` is a real catalogue value and remains a grain.

`currency` is part of the group so two currencies never land in one sum. A second currency for the same `office`, `programme_id`, and `week_start` is a conflict: the load skips that grain and records `currency_conflict` rather than violating `unique (office, programme_id, week_start)`.

## Load

`load_weekly_office_program_performance` writes the grain into `reporting.weekly_office_program_performance` and then updates the matching row in `reporting.pipeline_runs`.

The fact write is one transaction per run window. The statement is an upsert on the briefing's unique key:

```sql
insert into reporting.weekly_office_program_performance (
  office, programme_id, week_start,
  total_material_cost, kits_delivered_count,
  shortage_events_count, cost_variance_events_count,
  currency, computed_at
) values (
  :office, :programme_id, :week_start,
  :total_material_cost, :kits_delivered_count,
  :shortage_events_count, :cost_variance_events_count,
  :currency, :computed_at
)
on conflict (office, programme_id, week_start) do update set
  total_material_cost = excluded.total_material_cost,
  kits_delivered_count = excluded.kits_delivered_count,
  shortage_events_count = excluded.shortage_events_count,
  cost_variance_events_count = excluded.cost_variance_events_count,
  currency = excluded.currency,
  computed_at = excluded.computed_at;
```

A recompute replaces the four KPI columns for that grain. It does not add them to the previous numbers. `id` stays the row created on the first insert.

The run log is committed separately from the fact transaction, so a rolled-back load still leaves a `failed` row. See Resilience and idempotency.

## Updates to existing records

`telemetry_events` does not update rows. The triggers in `001_telemetry_events.sql` reject `UPDATE`. A corrected business fact arrives as a new insert: a new `eventId`, or the same `eventId` sent again.

Two mechanisms cover that:

- Same `eventId` inserted twice: the transform keeps one row. The planned ingest rule, specified under question 1, skips the second insert.
- A new event whose `timestamp` falls in a week that is already published: the next run for that `week_start` rebuilds the grain from every surviving event in the window and upserts on `(office, programme_id, week_start)`. The previous KPI numbers are copied into `reporting.pipeline_runs.detail` before the upsert, so the audit trail survives the replacement.

The mutable record is the reporting grain. The source fact is not rewritten.

## Destination

KPI table, name and columns taken from the Nexova data-pipelines briefing:

```sql
create table reporting.weekly_office_program_performance (
  id uuid primary key default gen_random_uuid(),
  office text not null,
  programme_id text not null,
  week_start date not null,
  total_material_cost numeric not null default 0,
  kits_delivered_count integer not null default 0,
  shortage_events_count integer not null default 0,
  cost_variance_events_count integer not null default 0,
  currency text not null,
  computed_at timestamptz not null default now(),
  unique (office, programme_id, week_start)
);
```

Run log, used by the status endpoint and by recovery. It is not a KPI destination:

```sql
create table reporting.pipeline_runs (
  run_id uuid primary key,
  pipeline_name text not null,
  trigger text not null,
  window_start timestamptz not null,
  window_end timestamptz not null,
  phase text not null,
  started_at timestamptz not null,
  finished_at timestamptz null,
  status text not null,
  records_read integer not null default 0,
  records_after_dedup integer not null default 0,
  records_loaded integer not null default 0,
  records_skipped integer not null default 0,
  error text null,
  detail jsonb not null default '{}'::jsonb
);

create unique index pipeline_runs_one_running
  on reporting.pipeline_runs (pipeline_name)
  where status = 'running';
```

`pipeline_name` for this flow is `weekly_office_program_performance`.

The module that will expose the table is `services/reporting/`, separate from `services/telemetry/`. The three endpoints are specified under Application integration. `GET /telemetry/report` is unchanged.

### Worked grain

The briefing's sample body is the shape Laura's report reads. The figures below are that sample, not a week measured in this repository.

`GET /reporting/weekly-office-program-performance?week_start=2026-07-13` returns one entry for `office = valencia`, `programme_id = b2b-sales`, `currency = EUR`:

| Column | Sample | Built from |
| --- | --- | --- |
| `total_material_cost` | 1240.50 | Sum of `total_cost_minor / 100` on deduped `inbound_order_created` for Valencia, `b2b-sales`, week of 2026-07-13. |
| `kits_delivered_count` | 18 | Count of deduped `outbound_order_created` in that grain. |
| `shortage_events_count` | 1 | Count of deduped `stock_threshold_triggered` in that grain. |
| `cost_variance_events_count` | 0 | Count of deduped `kit_cost_variance_detected` in that grain. |

A Miami row for the same programme, if any events exist, is a second entry with `currency = USD`. The two amounts are not added together.

```mermaid
flowchart LR
  subgraph extraction [extraction]
    telemetry_events["telemetry_events"]
    extract_business_events["extract_business_events"]
    telemetry_events --> extract_business_events
  end
  subgraph transformation [transformation]
    transform_weekly_office_program["transform_weekly_office_program"]
  end
  subgraph load [load]
    load_task["load_weekly_office_program_performance"]
    kpi_table["reporting.weekly_office_program_performance"]
    run_log["reporting.pipeline_runs"]
    load_task --> kpi_table
    load_task --> run_log
  end
  extract_business_events --> transform_weekly_office_program
  transform_weekly_office_program --> load_task
```

## Resilience and idempotency

Three transactions, in order:

1. Insert `reporting.pipeline_runs` with `status = running`, `phase = started`, and commit. The partial unique index allows one running row per `pipeline_name`.
2. Extract and transform in memory. Update the log to `phase = transformed` and commit that checkpoint, including `window_start`, `window_end`, and `records_read`.
3. Upsert every grain inside one fact transaction. On commit, set `phase = loaded`, `status = completed`, `finished_at`, and `records_loaded`. On any database error, roll the fact transaction back and, in its own transaction, set `status = failed`, `phase = failed`, `finished_at`, and `error`.

Second run after a load failure. Suppose the Monday 06:00 UTC run has already grouped the week and the fact transaction dies on a timeout after the server started applying upserts. The fact transaction rolls back, so `reporting.weekly_office_program_performance` still holds the previous committed grains and nothing from the partial batch. The log row for that `run_id` says `failed`. The next run, scheduled or manual, builds the same grains from the same events when no new rows have arrived, and upserts the same `(office, programme_id, week_start)` keys. A key that already existed is updated to those values. A key that did not exist is inserted once. A second successful run does not add a second row for the same office, programme, and week. `computed_at` moves forward. The KPI numbers stay the same unless the extract sees new events.

The log row of the failed attempt remains. The successful attempt is a new `run_id`.

## Execution log

Every run writes one row in `reporting.pipeline_runs`. The five fields the audit needs are listed first. The rest support dedup review, late recompute, and the lock.

| Field | Type | Why it is required to audit a run |
| --- | --- | --- |
| `started_at` | `timestamptz` | When the attempt began. A Monday with no row at this time means the flow did not start. |
| `finished_at` | `timestamptz`, null while running | When the attempt ended. Null plus `status = running` means the run is in flight, which is different from a week with zero events. |
| `records_loaded` | `integer` | How many grains were upserted into `reporting.weekly_office_program_performance`. Zero with `status = completed` is an empty window that finished. |
| `status` | `text` | `running`, `completed`, `failed`, or `skipped_locked`. This is the outcome a Monday review reads before it reads the KPIs. |
| `error` | `text`, null on success | The database or validation failure. Empty on success, so a failed load is distinguishable from a short week. |
| `run_id` | `uuid` | Identity of this attempt. The status endpoint, the lock conflict, and `detail` all point at it. |
| `pipeline_name` | `text` | Which flow wrote the row when a later pipeline shares this log. |
| `trigger` | `text` | `schedule`, `manual`, or `late_recompute`. |
| `window_start` | `timestamptz` | Inclusive UTC extract bound. |
| `window_end` | `timestamptz` | Exclusive UTC extract bound. |
| `phase` | `text` | `started`, `extracted`, `transformed`, `loaded`, or `failed`. The resume checkpoint. |
| `records_read` | `integer` | Rows returned by the extract before dedup. |
| `records_after_dedup` | `integer` | Rows left after the `eventId` and `order_id` rules. The gap against `records_read` is duplicate measurement. |
| `records_skipped` | `integer` | Rows dropped for `missing_total_cost_minor` or `currency_conflict`. |
| `detail` | `jsonb` | Per-`event_type` counts, skip reasons, and the grain values replaced by this upsert. |

## Prefect mapping

Main flow: `weekly_office_program_performance`, implemented by `run_weekly_office_program_performance` in `data/pipelines/weekly_office_program.py`.

Deployment schedule: cron `0 6 * * 1`, timezone `UTC`. Each Monday run passes the closed ISO week (the Monday of the week that ended on Sunday at 24:00 UTC) and the open ISO week that starts that Monday, so events posted before 06:00 UTC are included.

Tasks, in order:

| Task | Stage | Does |
| --- | --- | --- |
| `extract_business_events` | extraction | Read `telemetry_events` for the window and the four `event_type` values. |
| `transform_weekly_office_program` | transformation | Dedup, derive `week_start`, aggregate the four KPIs. |
| `load_weekly_office_program_performance` | load | Upsert `reporting.weekly_office_program_performance` and finish the log row. |

States that matter:

- `Running` while any of the three tasks is executing, matching `pipeline_runs.status = running`.
- `Completed` when the fact transaction has committed and the log says `completed`, and also when the flow exits because the lock is already held (`skipped_locked`). A lock collision is not a failure of the data.
- `Failed` when extract, transform, or load raises. The fact transaction is rolled back and the log says `failed`.

Optional second flow, not part of the Part 1 bar: `backfill_weekly_office_program_performance`. It would call the same three tasks once per requested `week_start`. It is not built.

Part 3 splits the three stages into subflows. `run_weekly_office_program_performance` coordinates them and does not contain their logic. Each subflow takes explicit arguments and returns its result. Nothing is passed through a module global.

| Subflow | Inputs | Output |
| --- | --- | --- |
| `extract_weekly_office_program_events` | `window_start`, `window_end` | The extract payload (`records`, `identity`, `other_event_rows`). |
| `transform_weekly_office_program_kpis` | the extract payload | Grains and skip counts. |
| `load_weekly_office_program_performance_report` | `run_id`, transformed payload, `other_event_rows` | The finished run row. |
| `write_weekly_office_program_eval` | the snapshot payload | Optional eval path. The main flow calls it with `return_state=True`, so a disk failure does not roll back the load. |

Inside `transform_weekly_office_program_kpis`, four tasks compute the briefing KPIs from the in-memory events: `total_material_cost` (Material Cost per Office/Programme), `kits_delivered_count` (Kits Delivered), `shortage_events_count` (Shortage Frequency), and `cost_variance_events_count` (Cost Variance Frequency). The cached task `transform_weekly_office_program` still produces the payload the load writes. The subflow refuses to return that payload when the four tasks disagree with it.

The questions in the next section were already answered by the Part 2 run: eventId and order_id dedup, the fact-transaction rollback, the late recompute, the Monday heartbeat fields, the three database retries, and the single-running lock. Part 3 does not add another resilience mechanism on top of those.

Prefect block: a Secret block named `nexova-postgres`. It holds the database URL the API already uses for `telemetry_events`. The flow loads that block for both the read of `telemetry_events` and the write to `reporting`. The URL is not written in this document, in source, or in tests. Local Postgres and Supabase are the same schema behind that block; the block is the only place the connection is configured.

## Application integration

`services/reporting/router.py` will own the HTTP surface. It imports functions from `data/pipelines/weekly_office_program.py` and does not contain extract, transform, or load logic. `services/api/app/main.py` will include that router in the implementation part. This design does not change `services/api`.

```python
from data.pipelines.weekly_office_program import (
    latest_run,
    query_weekly_office_program_performance,
    run_weekly_office_program_performance,
)
```

| Endpoint | Calls | Behaviour |
| --- | --- | --- |
| `GET /reporting/pipeline-runs/latest` | `latest_run` | Status of the latest `reporting.pipeline_runs` row for `pipeline_name = weekly_office_program_performance`: `run_id`, `status`, `phase`, `trigger`, `started_at`, `finished_at`, `records_read`, `records_after_dedup`, `records_loaded`, `records_skipped`, `error`, `window_start`, `window_end`. |
| `POST /reporting/pipeline-runs` | `run_weekly_office_program_performance` | Manual trigger. Optional JSON body `{ "week_start": "2026-07-13" }`. With `week_start`, the window is that Monday inclusive through the next Monday exclusive, and `trigger` is `manual` (or `late_recompute` when that week already has a `computed_at`). Without it, the flow uses the same two weeks as the Monday schedule. Response `202` with `{ "run_id", "status": "running" }`. Response `409` with the active `run_id` when the lock is held. |
| `GET /reporting/weekly-office-program-performance` | `query_weekly_office_program_performance` | KPI query. Optional `week_start`. When omitted, the latest `week_start` present in `reporting.weekly_office_program_performance`. Body: `{ "week_start", "entries" }`, each entry carrying `office`, `programme_id`, `total_material_cost`, `kits_delivered_count`, `shortage_events_count`, `cost_variance_events_count`, and `currency`. |

`query_weekly_office_program_performance` only reads the reporting table. It does not recompute. Recomputation goes through the flow.

The backoffice page `/reporting` (`uis/backoffice/`) reads `GET /reporting/weekly-office-program-performance`. It labels each column with the briefing name: Material Cost per Office/Programme, Kits Delivered, Shortage Frequency, and Cost Variance Frequency, and it shows the Monday `week_start` the rows cover. Laura (CEO) and Elena (L&D Manager) are the readers. EUR and USD stay on separate rows.

## Questions to Help You Design

### 1. Duplicates at the source

An operator confirms `outbound_order_created` twice within 300 ms. Two rows can arrive with the same `eventId` and different receive moments. The envelope dedup key is `eventId`.

Layer 1, transform, always: `transform_weekly_office_program` keeps one row per `tags.eventId`. For events that carry `order_id`, it also keeps one row per (`event_type`, `order_id`), so two different `eventId` values for the same `AssetExit.id` do not increment `kits_delivered_count` twice.

Layer 2, ingest, specified for the implementation part and not built here: `insert_events` skips an event whose `tags.eventId` is already stored, and `POST /telemetry/events` still returns 200. `stored` counts only new rows. `telemetry_events` cannot be upserted, because `UPDATE` is rejected, so the ingest rule is "insert if absent", not an update. The business aggregate stays correct even before that ingest rule exists, because layer 1 still runs.

### 2. Re-run after a load failure

The Monday run builds 1,412 grains, starts the fact transaction, and loses the connection after 847 upserts have been sent. Those statements sit in an open transaction that rolls back. The reporting table does not keep the 847. The log row is then marked `failed` with the timeout text.

The re-run calls the same three tasks for the same `window_start` and `window_end`. The upsert key is `(office, programme_id, week_start)`. Keys already published by an older successful week are overwritten with the newly computed values. Keys from the failed attempt were never committed. The result matches a run that succeeded on the first try, provided the source rows are unchanged. `computed_at` is the time of the successful commit.

### 3. Late events

A `stock_threshold_triggered` event is stored at 23:50 UTC with a `timestamp` of noon UTC on a day whose week is already in `reporting.weekly_office_program_performance`. The noon timestamp decides `week_start`, not the receive time.

The next manual trigger for that `week_start`, or the next scheduled run if the week is still inside the two weeks it recomputes, reads every matching event again, including the late one, and upserts the grain. Counts are replaced, not incremented, so the late event cannot be added on top of a total that already contained it. The run's `trigger` is `late_recompute`. `detail` stores the previous `shortage_events_count`, `computed_at`, and `run_id` of the grain it replaces. The old log rows stay in `reporting.pipeline_runs`.

### 4. Silence and true absence

Between 14:00 and 15:00 UTC the four business events can be absent while the office is working.

Signals, all written on every scheduled attempt:

- A `reporting.pipeline_runs` row with `trigger = schedule` and `status = completed`. Its absence by 07:00 UTC on Monday means the flow did not run. That is the heartbeat. The alert is `weekly_office_program_performance_missing_monday_run`.
- `records_read = 0` with `status = completed` means the extract ran and the four event types were absent in the window.
- `records_read > 0` and `records_loaded = 0` means events existed and every one was skipped (`missing_total_cost_minor` or `currency_conflict`). That is not a quiet office.
- A comparison count, stored in `detail.other_event_rows`: rows in the same window whose `event_type` is outside the four, for example `login_succeeded` or `section_viewed`. Other events present and business events absent means capture is alive and the business path was quiet. Other events also absent means capture or the office produced nothing.

The technical report's 60-second cache is not a signal for this pipeline. This flow does not read `GET /telemetry/report`.

### 5. Collection traceability

Each path from event to report can be reconstructed:

- `tags.eventId` identifies the envelope.
- `tags.requestId` ties the event to the HTTP request that created the inventory action (`X-Request-Id` in the backoffice).
- `telemetry_events.id` identifies the stored row when a duplicate `eventId` exists.
- `reporting.pipeline_runs.run_id` identifies the attempt that published the week.
- `computed_at` on the grain matches the successful load.
- `detail.event_type_counts` stores how many rows of each of the four types survived dedup.

A spike at 09:00 UTC and a flat line at 09:15 is checked by comparing those counts with the `requestId` values and the `run_id`. One `run_id` whose window covers both quarters, with `records_read` equal to the sum of both quarters, is one batch publishing two intervals together. Two `run_id` values, each with its own window and its own `requestId` set, are two intervals of activity. Interval drift shows up as `window_start` not equal to the Monday 00:00 UTC the schedule was supposed to pass.

### 6. Growth and data loss

Mondays can show about 12,000 events and Sundays about 800 because the Valencia and Miami offices are quiet on Sunday. The volume swing by itself is not growth and not loss.

Each run stores `records_read`, `records_after_dedup`, and `detail.distinct_session_id` (distinct `tags.sessionId` in the extract) plus `detail.offices_present` (`valencia`, `miami`, or both).

- `records_read` much larger than `records_after_dedup` means duplicate measurement. The KPI uses the deduped count.
- Event counts falling while `distinct_session_id` and `offices_present` stay in their usual Monday range means missing business events, not a smaller office.
- Event counts and session counts falling together, with both offices still present, fits a real slow Sunday or Monday.
- One office missing from `offices_present` on a weekday, while the other office is present, means that office stopped reporting.

The comparison is in the run log. It is not a fifth KPI in `reporting.weekly_office_program_performance`.

### 7. Database outage

The checkpoint is the `reporting.pipeline_runs` row: `phase`, `window_start`, `window_end`, and `run_id`.

If the connection drops after Pandas has grouped the grains and during the `INSERT` into `reporting.weekly_office_program_performance`, the fact transaction rolls back. `phase` was already committed as `transformed` before that transaction opened. Recovery does not resume at grain 848. The next attempt for that same window runs extract, transform, and the full upsert again. The upsert key makes the second load equal to a single clean load. A row left at `status = running` with `started_at` older than two hours is marked `failed` with `error = stale_lock` by the next attempt, which then takes the lock.

### 8. Frontend buffer

A durable browser buffer is a poor fit for this queue. The owner of the queue is `uis/backoffice/lib/telemetry.ts`. The queue is in memory. `sessionStorage` stores the session and user ids. On a 20-minute Wi-Fi loss the current client retries the batch three times and then drops it (`deliver()`). Those events are not replayed on reconnect, because they are gone from the page.

Keeping that ownership avoids a `localStorage` queue shared by two tabs, a replay of a batch the server already stored, and an unbounded store of inventory events on a shared computer. The server-side `eventId` rule in question 1 is what makes a retry safe. A later capture change can retry the same in-memory batch for longer. It should not move the queue to `localStorage` for v1.

### 9. Transmission retry

`deliver()` retries `POST /telemetry/events` up to three times when the call throws or the status is 5xx. The same `eventId` values are sent again. There is no `Idempotency-Key` header today. `eventId` is that key.

Server responses the implementation part should honour:

- `200` with the event already stored: do not insert again. The client treats `response.ok` as success and stops. `stored` does not increase for that `eventId`.
- `503` ("La telemetría no tiene base de datos."): the client retries. Nothing was committed, because `insert_events` uses one transaction.
- `422`: the batch envelope or a validation failure. The client already discards 4xx and does not retry.

A timeout after the server committed is the case the `200`-if-exists rule covers. Until that rule is implemented, question 1's transform dedup keeps the weekly counts free of the duplicate row.

### 10. Concurrent runs

The scheduled flow and `POST /reporting/pipeline-runs` both call `run_weekly_office_program_performance`.

What we observe: `GET /reporting/pipeline-runs/latest` shows one `running` row, with `trigger` equal to whichever caller won (`schedule` or `manual`) and a single `run_id`.

How the overlap is avoided: the partial unique index `pipeline_runs_one_running` on `(pipeline_name) WHERE status = 'running'`. The second caller catches the unique violation, does not open a fact transaction, and returns the active `run_id`. The HTTP trigger responds `409`. The Prefect state of the second flow is `Completed` with result `skipped_locked`, so a Monday page is not raised for a lock that did its job. The cron at 06:00 UTC and a click at 06:05 UTC behave the same way as a 02:00 cron and a 02:05 click.

How we recover: if the winner dies, its row stays `running` until the two-hour stale rule sets `error = stale_lock` and `status = failed`. The next caller can then insert a new `running` row. Two fact transactions for the same pipeline never commit together, so the upsert cannot race.

## Run

The schedule is unchanged: cron `0 6 * * 1`, timezone `UTC`. The Monday run reads the closed ISO week and the ISO week that starts that Monday.

```bash
python data/pipelines/pipeline.py
python data/pipelines/pipeline.py --week-start 2026-11-09
```

`data/pipelines/pipeline.py` calls `run_weekly_office_program_performance`. The database URL is the Prefect Secret block `nexova-postgres`. When that block is not configured, the process reads `DATABASE_URL` from the environment. The URL is not stored in this repository. There is no Prefect Cloud deployment. The migration is `services/reporting/sql/001_reporting.sql`. The transform used by the tasks is `data/process/weekly_office_program.py`.

## Acceptance example for the weekly view

For the 18 synthetic events in `data/raw/weekly_office_program_events.json`, select the UTC week starting on 2026-11-09. The reporting query must return one row per office and programme, ordered independently of the incoming event stream.

| Office | Programme | Material cost | Kits delivered | Shortages | Cost variances |
| --- | --- | ---: | ---: | ---: | ---: |
| Miami | b2b-sales | USD 50.00 | 1 | 0 | 0 |
| Valencia | b2b-sales | EUR 1,240.50 | 1 | 2 | 1 |
| Valencia | unassigned | EUR 0.00 | 1 | 0 | 0 |

The last row keeps a kit visible when the catalogue cannot assign a programme. Keep currencies separate. Reprocessing this same input must leave these three rows unchanged even if writing the optional evaluation fails. Verify the failed optional step in the execution log before retrying it.
