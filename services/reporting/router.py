"""Reporting endpoints. Pipeline logic stays in data/pipelines.

These routes follow GET /telemetry/report: no bearer token, JSON body, and
503 when the database URL is missing.
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, ConfigDict

from data.pipelines.db import ReportingDatabaseError
from data.pipelines.weekly_office_program import (
    latest_run,
    query_weekly_office_program_performance,
    run_weekly_office_program_performance,
    running_run,
)
from data.process.weekly_office_program import parse_week_start

router = APIRouter(prefix="/reporting", tags=["reporting"])

_NO_DATABASE = "El reporting no tiene base de datos."
_WEEK = "week_start tiene que ser un lunes en formato YYYY-MM-DD."


class ManualRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    week_start: str | None = None


class TriggeredRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    status: str


@router.get("/pipeline-runs/latest")
def read_latest_run() -> dict:
    try:
        row = latest_run()
    except ReportingDatabaseError as exc:
        raise HTTPException(status_code=503, detail=_NO_DATABASE) from exc
    if row is None:
        raise HTTPException(status_code=404, detail="No hay corridas de este pipeline.")
    return row


@router.post("/pipeline-runs", status_code=202, response_model=TriggeredRun)
def trigger_run(background: BackgroundTasks, body: ManualRun | None = None) -> TriggeredRun:
    week_start = None if body is None else body.week_start
    try:
        chosen = parse_week_start(week_start)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=_WEEK) from exc
    try:
        active = running_run()
    except ReportingDatabaseError as exc:
        raise HTTPException(status_code=503, detail=_NO_DATABASE) from exc
    if active is not None:
        raise HTTPException(
            status_code=409,
            detail={
                "run_id": active["run_id"],
                "status": "running",
                "message": "Hay una corrida en curso.",
            },
        )
    from uuid import uuid4

    run_id = str(uuid4())
    week = None if chosen is None else chosen.isoformat()
    background.add_task(_execute, week, run_id)
    return TriggeredRun(run_id=run_id, status="running")


def _execute(week_start: str | None, run_id: str) -> None:
    """Call the pipeline function. The router does not reimplement the flow."""
    run_weekly_office_program_performance(week_start=week_start, run_id=run_id)


@router.get("/weekly-office-program-performance")
def read_weekly_performance(week_start: str | None = None) -> dict:
    try:
        parse_week_start(week_start)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=_WEEK) from exc
    try:
        return query_weekly_office_program_performance(week_start)
    except ReportingDatabaseError as exc:
        raise HTTPException(status_code=503, detail=_NO_DATABASE) from exc
