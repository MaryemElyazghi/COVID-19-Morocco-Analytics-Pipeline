"""
Quality & Pipeline Routes
===========================
Data quality reports and pipeline run management.
"""

import sqlite3
import threading
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import get_db, query_db, query_one
from src.api.schemas import (
    PipelineRun, PipelineRunResponse,
    PipelineTriggerRequest, PipelineTriggerResponse,
    QualityCheck, QualityResponse,
)

quality_router = APIRouter(prefix="/quality", tags=["Data Quality"])
pipeline_router = APIRouter(prefix="/pipeline", tags=["Pipeline Management"])


# ─── Quality Routes ──────────────────────────────────────────

@quality_router.get("", response_model=QualityResponse, summary="Get quality check results")
def get_quality_checks(db: sqlite3.Connection = Depends(get_db)):
    """Returns all data quality check results from the latest pipeline run."""
    rows = query_db(
        db,
        "SELECT * FROM quality_log ORDER BY created_at DESC LIMIT 100",
    )
    checks = [QualityCheck(**{k: v for k, v in r.items() if k != "id"}) for r in rows]
    total = len(checks)
    passed = sum(1 for c in checks if c.passed)
    return QualityResponse(
        checks=checks,
        total=total,
        pass_rate=round(passed / max(total, 1) * 100, 1),
    )


# ─── Pipeline Routes ─────────────────────────────────────────

@pipeline_router.get("/runs", response_model=PipelineRunResponse, summary="List pipeline runs")
def get_pipeline_runs(db: sqlite3.Connection = Depends(get_db)):
    """Returns history of pipeline executions with status and duration."""
    rows = query_db(
        db,
        "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 50",
    )
    runs = [PipelineRun(**{k: v for k, v in r.items() if k != "id" and k != "created_at"}) for r in rows]
    return PipelineRunResponse(runs=runs, total=len(runs))


@pipeline_router.get("/runs/latest", summary="Get latest pipeline run")
def get_latest_run(db: sqlite3.Connection = Depends(get_db)):
    """Returns the most recent pipeline run details."""
    row = query_one(db, "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 1")
    if not row:
        raise HTTPException(status_code=404, detail="No pipeline runs found.")
    return PipelineRun(**{k: v for k, v in row.items() if k != "id" and k != "created_at"})


@pipeline_router.post(
    "/trigger",
    response_model=PipelineTriggerResponse,
    summary="Trigger a new pipeline run",
)
def trigger_pipeline(request: PipelineTriggerRequest):
    """
    Triggers a new pipeline execution in the background.

    - **demo**: Uses generated sample data (no external dependencies)
    - **full**: Fetches live data from disease.sh API
    - **refresh**: Reprocesses existing Bronze data
    """
    if request.mode not in ("demo", "full", "refresh"):
        raise HTTPException(status_code=400, detail="Mode must be: demo, full, or refresh")

    run_id = f"api_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    # Run pipeline in background thread
    def _run():
        try:
            from src.main import run_pipeline
            run_pipeline(mode=request.mode)
        except Exception as e:
            print(f"Pipeline run failed: {e}")

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    return PipelineTriggerResponse(
        status="started",
        run_id=run_id,
        message=f"Pipeline triggered in '{request.mode}' mode. Check /pipeline/runs for status.",
    )


@pipeline_router.get("/status", summary="Get pipeline health status")
def get_pipeline_status(db: sqlite3.Connection = Depends(get_db)):
    """Overall pipeline health: last run status, record counts, data freshness."""
    last_run = query_one(db, "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 1")
    record_count = query_one(db, "SELECT COUNT(*) as cnt FROM daily_covid_stats")
    latest_date = query_one(db, "SELECT MAX(date) as latest FROM daily_covid_stats")

    return {
        "pipeline_healthy": last_run.get("status") == "success" if last_run else False,
        "last_run": {
            "run_id": last_run.get("run_id", ""),
            "status": last_run.get("status", "unknown"),
            "duration": last_run.get("duration_seconds", 0),
            "at": last_run.get("completed_at", ""),
        } if last_run else None,
        "data": {
            "total_records": record_count.get("cnt", 0),
            "latest_date": latest_date.get("latest", ""),
        },
    }
