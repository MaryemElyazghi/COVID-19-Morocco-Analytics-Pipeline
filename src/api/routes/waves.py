"""
Wave Analysis Routes
======================
COVID-19 wave detection and characterization.
"""

import sqlite3
from fastapi import APIRouter, Depends, HTTPException
from src.api.dependencies import get_db, query_db
from src.api.schemas import WaveInfo, WaveResponse

router = APIRouter(prefix="/waves", tags=["Wave Analysis"])


@router.get("", response_model=WaveResponse, summary="Get all detected COVID-19 waves")
def get_waves(db: sqlite3.Connection = Depends(get_db)):
    """
    Returns all detected pandemic waves with duration, peak, and total impact.
    Waves are identified when the 7-day average exceeds the 50th percentile.
    """
    rows = query_db(db, "SELECT * FROM wave_analysis ORDER BY wave_number")
    waves = [WaveInfo(**{k: v for k, v in r.items() if k != "id"}) for r in rows]
    worst = max(waves, key=lambda w: w.total_cases).wave_number if waves else None
    return WaveResponse(waves=waves, total_waves=len(waves), worst_wave=worst)


@router.get("/{wave_number}", summary="Get details of a specific wave")
def get_wave(wave_number: int, db: sqlite3.Connection = Depends(get_db)):
    """Returns details for a specific wave by number."""
    rows = query_db(db, "SELECT * FROM wave_analysis WHERE wave_number = ?", (wave_number,))
    if not rows:
        raise HTTPException(status_code=404, detail=f"Wave {wave_number} not found.")
    return WaveInfo(**{k: v for k, v in rows[0].items() if k != "id"})
