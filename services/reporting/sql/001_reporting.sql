-- Weekly office and programme performance.
-- Column names and the unique key are the destination from the data-pipelines
-- briefing, as specified in data/pipelines/PIPELINE_DESIGN.md.
-- telemetry_events is not altered here.

CREATE SCHEMA IF NOT EXISTS reporting;

CREATE TABLE IF NOT EXISTS reporting.weekly_office_program_performance (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    office text NOT NULL,
    programme_id text NOT NULL,
    week_start date NOT NULL,
    total_material_cost numeric NOT NULL DEFAULT 0,
    kits_delivered_count integer NOT NULL DEFAULT 0,
    shortage_events_count integer NOT NULL DEFAULT 0,
    cost_variance_events_count integer NOT NULL DEFAULT 0,
    currency text NOT NULL,
    computed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (office, programme_id, week_start)
);

CREATE TABLE IF NOT EXISTS reporting.pipeline_runs (
    run_id uuid PRIMARY KEY,
    pipeline_name text NOT NULL,
    trigger text NOT NULL,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    phase text NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz NULL,
    status text NOT NULL,
    records_read integer NOT NULL DEFAULT 0,
    records_after_dedup integer NOT NULL DEFAULT 0,
    records_loaded integer NOT NULL DEFAULT 0,
    records_skipped integer NOT NULL DEFAULT 0,
    error text NULL,
    detail jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE UNIQUE INDEX IF NOT EXISTS pipeline_runs_one_running
    ON reporting.pipeline_runs (pipeline_name)
    WHERE status = 'running';
