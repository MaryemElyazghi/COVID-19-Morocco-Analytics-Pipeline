"""
KPI Routes
============
Serves the 15 COVID-19 KPIs for dashboard consumption.
"""

import sqlite3
from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import get_db, query_one
from src.api.schemas import KPISnapshot, KPIResponse

router = APIRouter(prefix="/kpis", tags=["KPIs"])


@router.get("", response_model=KPIResponse, summary="Get latest KPI snapshot")
def get_kpis(db: sqlite3.Connection = Depends(get_db)):
    """
    Returns the latest snapshot of all **15 Key Performance Indicators**.

    Used by Power BI dashboards and the React frontend for KPI cards.
    """
    row = query_one(db, "SELECT * FROM kpi_snapshot ORDER BY rowid DESC LIMIT 1")
    if not row:
        raise HTTPException(status_code=404, detail="No KPI data. Run the pipeline first.")

    snapshot = KPISnapshot(**{k: v for k, v in row.items() if k != "id"})
    return KPIResponse(
        snapshot=snapshot,
        last_updated=row.get("generated_at", ""),
    )


@router.get("/summary", summary="Get compact KPI summary")
def get_kpi_summary(db: sqlite3.Connection = Depends(get_db)):
    """Compact summary with the most critical KPIs for quick display."""
    row = query_one(db, "SELECT * FROM kpi_snapshot ORDER BY rowid DESC LIMIT 1")
    if not row:
        raise HTTPException(status_code=404, detail="No KPI data available.")

    return {
        "total_cases": row.get("kpi_01_total_confirmed", 0),
        "total_deaths": row.get("kpi_04_total_deaths", 0),
        "active_cases": row.get("kpi_07_active_cases", 0),
        "mortality_rate": row.get("kpi_05_mortality_rate", 0),
        "recovery_rate": row.get("kpi_06_recovery_rate", 0),
        "seven_day_avg": row.get("kpi_03_seven_day_avg", 0),
        "weekly_trend": row.get("kpi_14_weekly_trend", "stable"),
        "vaccination_rate": row.get("kpi_13_positivity_rate", 0),
    }


@router.get("/{kpi_number}", summary="Get a single KPI by number (1-15)")
def get_single_kpi(kpi_number: int, db: sqlite3.Connection = Depends(get_db)):
    """Retrieve a specific KPI by its number (1–15)."""
    if kpi_number < 1 or kpi_number > 15:
        raise HTTPException(status_code=400, detail="KPI number must be 1-15.")

    kpi_names = {
        1: ("kpi_01_total_confirmed", "Total Confirmed Cases", "cases"),
        2: ("kpi_02_daily_new_cases", "Daily New Cases", "cases"),
        3: ("kpi_03_seven_day_avg", "7-Day Rolling Average", "cases/day"),
        4: ("kpi_04_total_deaths", "Total Deaths", "deaths"),
        5: ("kpi_05_mortality_rate", "Mortality Rate", "%"),
        6: ("kpi_06_recovery_rate", "Recovery Rate", "%"),
        7: ("kpi_07_active_cases", "Active Cases", "cases"),
        8: ("kpi_08_growth_rate", "Daily Growth Rate", "%"),
        9: ("kpi_09_doubling_time", "Doubling Time", "days"),
        10: ("kpi_10_cases_per_100k", "Cases per 100K", "per 100K"),
        11: ("kpi_11_deaths_per_100k", "Deaths per 100K", "per 100K"),
        12: ("kpi_12_hotspot_index", "Regional Hotspot Index", "index"),
        13: ("kpi_13_positivity_rate", "Testing Positivity Rate", "%"),
        14: ("kpi_14_weekly_trend", "Weekly Trend Direction", ""),
        15: ("kpi_15_is_peak", "Peak Detection", "boolean"),
    }

    col, name, unit = kpi_names[kpi_number]
    row = query_one(db, f"SELECT {col} FROM kpi_snapshot ORDER BY rowid DESC LIMIT 1")
    value = row.get(col, 0) if row else 0

    return {
        "kpi_number": kpi_number,
        "name": name,
        "value": value,
        "unit": unit,
    }
