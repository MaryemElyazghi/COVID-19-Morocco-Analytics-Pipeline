"""
Regional Routes
=================
Regional hotspot analysis across Morocco's 12 regions.
"""

import sqlite3
from fastapi import APIRouter, Depends, HTTPException
from src.api.dependencies import get_db, query_db, query_one
from src.api.schemas import RegionalStat, RegionalResponse

router = APIRouter(prefix="/regional", tags=["Regional Analysis"])


@router.get("", response_model=RegionalResponse, summary="Get regional breakdown")
def get_regional(db: sqlite3.Connection = Depends(get_db)):
    """
    Returns aggregated stats for all 12 Morocco regions,
    ranked by hotspot index. Used by the regional heatmap dashboard.
    """
    rows = query_db(
        db,
        "SELECT * FROM regional_stats ORDER BY avg_hotspot_index DESC",
    )
    data = [RegionalStat(**{k: v for k, v in r.items() if k != "id"}) for r in rows]
    top = data[0].region if data else None
    return RegionalResponse(data=data, total_regions=len(data), top_hotspot=top)


@router.get("/hotspots", summary="Get top N hotspot regions")
def get_hotspots(top_n: int = 5, db: sqlite3.Connection = Depends(get_db)):
    """Returns the top N regions by hotspot index."""
    rows = query_db(
        db,
        "SELECT region, avg_hotspot_index, cases_per_100k FROM regional_stats ORDER BY avg_hotspot_index DESC LIMIT ?",
        (top_n,),
    )
    return {"hotspots": rows, "total": len(rows)}
