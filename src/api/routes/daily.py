"""
Daily Stats Routes
====================
Time-series data for daily COVID-19 statistics.
Supports date filtering, pagination, and trend queries.
"""

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_db, query_db, query_one
from src.api.schemas import DailyStat, DailyStatsResponse

router = APIRouter(prefix="/daily", tags=["Daily Statistics"])


@router.get("", response_model=DailyStatsResponse, summary="Get daily COVID-19 stats")
def get_daily_stats(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    limit: int = Query(365, ge=1, le=5000, description="Max records to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: sqlite3.Connection = Depends(get_db),
):
    """
    Returns daily time-series data with all computed metrics.

    Supports date-range filtering and pagination. Default: last 365 days.
    Used by overview charts, trend lines, and time-series Power BI visuals.
    """
    conditions = []
    params = []

    if start_date:
        conditions.append("date >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("date <= ?")
        params.append(end_date)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    # Total count
    total = query_one(db, f"SELECT COUNT(*) as cnt FROM daily_covid_stats {where}", tuple(params))
    total_count = total.get("cnt", 0)

    # Data
    rows = query_db(
        db,
        f"SELECT * FROM daily_covid_stats {where} ORDER BY date DESC LIMIT ? OFFSET ?",
        tuple(params + [limit, offset]),
    )

    data = [DailyStat(**{k: v for k, v in r.items() if k != "id"}) for r in rows]

    # Date range
    range_row = query_one(
        db,
        f"SELECT MIN(date) as min_date, MAX(date) as max_date FROM daily_covid_stats {where}",
        tuple(params),
    )

    return DailyStatsResponse(
        data=data,
        total=total_count,
        date_range={
            "start": range_row.get("min_date", ""),
            "end": range_row.get("max_date", ""),
        },
    )


@router.get("/latest", summary="Get the most recent daily stats")
def get_latest_daily(db: sqlite3.Connection = Depends(get_db)):
    """Returns the single most recent day's statistics."""
    row = query_one(db, "SELECT * FROM daily_covid_stats ORDER BY date DESC LIMIT 1")
    if not row:
        raise HTTPException(status_code=404, detail="No daily stats available.")
    return DailyStat(**{k: v for k, v in row.items() if k != "id"})


@router.get("/trend", summary="Get 7-day average trend data")
def get_trend(
    days: int = Query(90, ge=7, le=2000, description="Number of days"),
    db: sqlite3.Connection = Depends(get_db),
):
    """
    Returns trend data optimized for line charts:
    date, 7-day average, growth rate, doubling time.
    """
    rows = query_db(
        db,
        """
        SELECT date, seven_day_avg_cases, seven_day_avg_deaths,
               daily_growth_rate, doubling_time, weekly_trend, is_peak
        FROM daily_covid_stats
        ORDER BY date DESC LIMIT ?
        """,
        (days,),
    )
    return {"data": rows, "total": len(rows)}


@router.get("/peaks", summary="Get detected peak dates")
def get_peaks(db: sqlite3.Connection = Depends(get_db)):
    """Returns all dates flagged as peaks in the 7-day average."""
    rows = query_db(
        db,
        """
        SELECT date, new_cases, seven_day_avg_cases, daily_growth_rate
        FROM daily_covid_stats WHERE is_peak = 1
        ORDER BY date
        """,
    )
    return {"peaks": rows, "total": len(rows)}
