"""
Vaccine Routes
================
Monthly vaccination progress data.
"""

import sqlite3
from fastapi import APIRouter, Depends
from src.api.dependencies import get_db, query_db, query_one
from src.api.schemas import VaccineStat, VaccineResponse

router = APIRouter(prefix="/vaccines", tags=["Vaccines"])


@router.get("", response_model=VaccineResponse, summary="Get monthly vaccination data")
def get_vaccines(db: sqlite3.Connection = Depends(get_db)):
    """Monthly vaccination rollout: total vaccinated, daily rate, coverage %."""
    rows = query_db(db, "SELECT * FROM vaccine_stats ORDER BY year_month")
    data = [VaccineStat(**{k: v for k, v in r.items() if k != "id"}) for r in rows]
    latest_rate = data[-1].vaccination_rate if data else 0
    return VaccineResponse(data=data, total_months=len(data), latest_rate=latest_rate)
