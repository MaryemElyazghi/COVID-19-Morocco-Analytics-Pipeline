"""
Monthly Summary Routes
========================
Month-over-month aggregations with trend analysis.
"""

import sqlite3
from typing import Optional
from fastapi import APIRouter, Depends, Query
from src.api.dependencies import get_db, query_db
from src.api.schemas import MonthlyStat, MonthlyResponse

router = APIRouter(prefix="/monthly", tags=["Monthly Summary"])


@router.get("", response_model=MonthlyResponse, summary="Get monthly summaries")
def get_monthly(
    year: Optional[int] = Query(None, description="Filter by year"),
    db: sqlite3.Connection = Depends(get_db),
):
    """Monthly aggregations: total cases, MoM changes, mortality trends."""
    if year:
        rows = query_db(
            db,
            "SELECT * FROM monthly_summary WHERE year_month LIKE ? ORDER BY year_month",
            (f"{year}%",),
        )
    else:
        rows = query_db(db, "SELECT * FROM monthly_summary ORDER BY year_month")

    data = [MonthlyStat(**{k: v for k, v in r.items() if k != "id"}) for r in rows]
    return MonthlyResponse(data=data, total_months=len(data))
