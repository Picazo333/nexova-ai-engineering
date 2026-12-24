"""Command line entry for the weekly office and programme pipeline.

Run from the repository root, with DATABASE_URL set or the Prefect Secret
block nexova-postgres available:

    python data/pipelines/pipeline.py
    python data/pipelines/pipeline.py --week-start 2026-11-09

Schedule: cron 0 6 * * 1, timezone UTC. No Prefect Cloud deployment.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
_pythonpath = os.environ.get("PYTHONPATH", "")
if str(_ROOT) not in _pythonpath.split(":"):
    os.environ["PYTHONPATH"] = str(_ROOT) if not _pythonpath else f"{_ROOT}:{_pythonpath}"

from prefect import flow  # noqa: E402

from data.pipelines.weekly_office_program import (  # noqa: E402
    extract_weekly_office_program_events,
    load_weekly_office_program_performance_report,
    run_weekly_office_program_performance,
    transform_weekly_office_program_kpis,
    write_weekly_office_program_eval,
)


@flow(name="weekly_office_program_performance")
def weekly_office_program_performance(
    week_start: str | None = None,
    now: str | None = None,
) -> dict:
    """Literal @flow entrypoint in data/pipelines/pipeline.py delegating to the 3+ subflows."""
    return run_weekly_office_program_performance(week_start=week_start, now=now)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Weekly office and programme performance pipeline")
    parser.add_argument("--week-start", default=None, help="Monday YYYY-MM-DD. Omit for the scheduled two-week window.")
    parser.add_argument("--now", default=None, help="ISO-8601 timestamp that places the scheduled window.")
    args = parser.parse_args(argv)
    try:
        result = run_weekly_office_program_performance(week_start=args.week_start, now=args.now)
    except ValueError as exc:
        if str(exc) == "week_start":
            print("week_start tiene que ser un lunes en formato YYYY-MM-DD.", file=sys.stderr)
            return 2
        raise
    _print_receipt(result)
    if result.get("status") in {"completed", "skipped_locked"}:
        return 0
    return 1


def _print_receipt(result: dict) -> None:
    print("weekly_office_program_performance")
    print(f"status: {result.get('status')}")
    print(f"run_id: {result.get('run_id')}")
    print(f"trigger: {result.get('trigger')}")
    print(f"phase: {result.get('phase')}")
    print(f"window_start: {result.get('window_start')}")
    print(f"window_end: {result.get('window_end')}")
    print(f"started_at: {result.get('started_at')}")
    print(f"finished_at: {result.get('finished_at')}")
    print(f"records_read: {result.get('records_read')}")
    print(f"records_after_dedup: {result.get('records_after_dedup')}")
    print(f"records_loaded: {result.get('records_loaded')}")
    print(f"records_skipped: {result.get('records_skipped')}")
    print(f"error: {result.get('error') or 'none'}")
    grains = result.get("grains") or []
    if not grains:
        print("grains: 0")
        return
    print(
        "office programme_id week_start currency total_material_cost "
        "kits_delivered_count shortage_events_count cost_variance_events_count"
    )
    for grain in grains:
        print(
            f"{grain['office']} {grain['programme_id']} {grain['week_start']} {grain['currency']} "
            f"{grain['total_material_cost']} {grain['kits_delivered_count']} "
            f"{grain['shortage_events_count']} {grain['cost_variance_events_count']}"
        )


if __name__ == "__main__":
    sys.exit(main())
