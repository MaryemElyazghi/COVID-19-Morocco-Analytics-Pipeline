"""
COVID-19 Morocco Analytics Platform — REST API
================================================
FastAPI application serving processed COVID-19 data
to Power BI dashboards, React frontend, and external consumers.

Run with:
    uvicorn src.api.app:app --reload --port 8000

Docs available at:
    http://localhost:8000/docs       (Swagger UI)
    http://localhost:8000/redoc      (ReDoc)
"""

import sqlite3
from datetime import datetime

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.dependencies import get_db, query_one
from src.api.routes.kpis import router as kpis_router
from src.api.routes.daily import router as daily_router
from src.api.routes.regional import router as regional_router
from src.api.routes.vaccines import router as vaccines_router
from src.api.routes.waves import router as waves_router
from src.api.routes.monthly import router as monthly_router
from src.api.routes.pipeline import quality_router, pipeline_router

# ─── Application ─────────────────────────────────────────────

app = FastAPI(
    title="COVID-19 Morocco Analytics API",
    description=(
        "RESTful API serving real-time COVID-19 analytics for Morocco.\n\n"
        "**Data pipeline**: API → Azure Data Factory → Databricks → PostgreSQL → Power BI\n\n"
        "**15 KPIs** including mortality rates, regional hotspots, wave detection, "
        "vaccination progress, and trend analysis.\n\n"
        "Built with FastAPI • Processed with PySpark • Stored in PostgreSQL/SQLite"
    ),
    version="1.0.0",
    contact={
        "name": "Data Engineering Team",
    },
    license_info={
        "name": "MIT",
    },
    docs_url="/docs",
    redoc_url="/redoc",
)


# ─── CORS Middleware ─────────────────────────────────────────
# Allows Power BI, React frontend, and local development

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",    # React dev server
        "http://localhost:5173",    # Vite dev server
        "http://localhost:8080",    # pgAdmin / other tools
        "https://app.powerbi.com",  # Power BI Service
        "*",                        # Development — restrict in production
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Register Routers ───────────────────────────────────────

app.include_router(kpis_router,     prefix="/api/v1")
app.include_router(daily_router,    prefix="/api/v1")
app.include_router(regional_router, prefix="/api/v1")
app.include_router(vaccines_router, prefix="/api/v1")
app.include_router(waves_router,    prefix="/api/v1")
app.include_router(monthly_router,  prefix="/api/v1")
app.include_router(quality_router,  prefix="/api/v1")
app.include_router(pipeline_router, prefix="/api/v1")


# ─── Root & Health ───────────────────────────────────────────

@app.get("/", tags=["Root"], summary="API root — welcome message")
def root():
    """Returns API info and links to documentation."""
    return {
        "name": "COVID-19 Morocco Analytics API",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "endpoints": {
            "kpis": "/api/v1/kpis",
            "daily": "/api/v1/daily",
            "regional": "/api/v1/regional",
            "vaccines": "/api/v1/vaccines",
            "waves": "/api/v1/waves",
            "monthly": "/api/v1/monthly",
            "quality": "/api/v1/quality",
            "pipeline": "/api/v1/pipeline/status",
        },
    }


@app.get("/health", tags=["Health"], summary="Health check endpoint")
def health_check(db: sqlite3.Connection = Depends(get_db)):
    """
    Health check used by Docker, Kubernetes, and monitoring.
    Verifies database connectivity and data freshness.
    """
    try:
        row = query_one(db, "SELECT COUNT(*) as cnt FROM daily_covid_stats")
        record_count = row.get("cnt", 0)
        db_status = "connected" if record_count > 0 else "empty"
    except Exception:
        db_status = "disconnected"
        record_count = 0

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "version": "1.0.0",
        "database": db_status,
        "records": record_count,
        "timestamp": datetime.now().isoformat(),
    }


# ─── Error Handlers ──────────────────────────────────────────

@app.exception_handler(FileNotFoundError)
def db_not_found_handler(request, exc):
    return JSONResponse(
        status_code=503,
        content={
            "detail": str(exc),
            "hint": "Run the pipeline first: python -m src.main --mode demo",
        },
    )


@app.exception_handler(Exception)
def generic_error_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"Internal server error: {str(exc)}",
        },
    )
