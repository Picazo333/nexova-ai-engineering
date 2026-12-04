# `data/pipelines` folder

This folder groups **all data pipelines in the monorepo** related to the company: ingestion, ETL/ELT, cleaning, transformation, and loading into analytical or production systems.

Each subfolder or file under `data/pipelines/` should represent **one pipeline or job set** (for example `sales-etl`, `telemetry-stream`, `customer-segmentation`) and include the required configuration (scripts, orchestration, connectors, schemas, etc.).

- **Main purpose**: consolidate in one place the data movement and transformation logic that powers the company’s applications and analytics.
- **Recommendation**: document pipelines as you add them—their goal, data sources and sinks, dependencies, and how to run them in development, testing, and production.

## Sales forecast

The sales-forecast project keeps its importable code in [`/pipelines`](../../pipelines) and its entry point in [`/scripts/train_sales_forecast.py`](../../scripts/train_sales_forecast.py), because the assignment asks for unit tests in `tests/pipelines/` and a training script in `scripts/`. This folder stays the monorepo slot for other ETL jobs.
## Weekly office and programme performance

`pipeline.py` runs `weekly_office_program_performance`. The schedule is cron `0 6 * * 1` UTC.

```bash
python data/pipelines/pipeline.py
python data/pipelines/pipeline.py --week-start 2026-11-09
```

The connection is the Prefect Secret block `nexova-postgres`, or `DATABASE_URL` when that block is absent. The URL is not stored in this repository. Design: [PIPELINE_DESIGN.md](./PIPELINE_DESIGN.md).

The main flow calls three subflows: `extract_weekly_office_program_events`, `transform_weekly_office_program_kpis`, and `load_weekly_office_program_performance_report`. The KPI page is `/reporting` in `uis/backoffice/`.

> _Spanish version: [README.es.md](./README.es.md)._
