"""
Pydantic Schemas
=================
Request/Response models for the FastAPI REST API.
Ensures type safety and auto-generates OpenAPI documentation.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ─── Health & Pipeline ───────────────────────────────────────

class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    database: str = "connected"
    timestamp: datetime

class PipelineRun(BaseModel):
    run_id: str
    status: str
    mode: str
    started_at: str
    completed_at: Optional[str] = None
    records_processed: int = 0
    duration_seconds: float = 0

class PipelineRunResponse(BaseModel):
    runs: List[PipelineRun]
    total: int


# ─── KPI Models ──────────────────────────────────────────────

class KPISnapshot(BaseModel):
    """All 15 KPIs in a single snapshot."""
    snapshot_date: Optional[str] = None
    kpi_01_total_confirmed: int = Field(0, description="Total confirmed cases")
    kpi_02_daily_new_cases: int = Field(0, description="New cases today")
    kpi_03_seven_day_avg: float = Field(0, description="7-day rolling average of new cases")
    kpi_04_total_deaths: int = Field(0, description="Total deaths")
    kpi_05_mortality_rate: float = Field(0, description="Mortality rate (%)")
    kpi_06_recovery_rate: float = Field(0, description="Recovery rate (%)")
    kpi_07_active_cases: int = Field(0, description="Currently active cases")
    kpi_08_growth_rate: float = Field(0, description="Daily growth rate (%)")
    kpi_09_doubling_time: float = Field(0, description="Case doubling time (days)")
    kpi_10_cases_per_100k: float = Field(0, description="Cases per 100K population")
    kpi_11_deaths_per_100k: float = Field(0, description="Deaths per 100K population")
    kpi_12_hotspot_index: float = Field(0, description="Regional hotspot composite index")
    kpi_13_positivity_rate: float = Field(0, description="Testing positivity rate (%)")
    kpi_14_weekly_trend: str = Field("stable", description="Weekly trend direction")
    kpi_15_is_peak: bool = Field(False, description="Whether current period is a peak")
    population: int = Field(0, description="Total population used for calculations")
    generated_at: Optional[str] = None

class KPIResponse(BaseModel):
    snapshot: KPISnapshot
    last_updated: str


# ─── Daily Stats ─────────────────────────────────────────────

class DailyStat(BaseModel):
    date: str
    confirmed: int = 0
    deaths: int = 0
    recovered: int = 0
    active: int = 0
    new_cases: int = 0
    new_deaths: int = 0
    new_recovered: int = 0
    seven_day_avg_cases: float = 0
    seven_day_avg_deaths: float = 0
    mortality_rate: float = 0
    recovery_rate: float = 0
    daily_growth_rate: float = 0
    doubling_time: Optional[float] = None
    cases_per_100k: float = 0
    deaths_per_100k: float = 0
    positivity_rate: float = 0
    weekly_trend: str = "stable"
    is_peak: bool = False

class DailyStatsResponse(BaseModel):
    data: List[DailyStat]
    total: int
    date_range: Dict[str, str]


# ─── Regional ────────────────────────────────────────────────

class RegionalStat(BaseModel):
    region: str
    total_cases: int = 0
    total_deaths: int = 0
    avg_daily_cases: float = 0
    max_daily_cases: int = 0
    avg_hotspot_index: float = 0
    max_hotspot_index: float = 0
    population: int = 0
    cases_per_100k: float = 0
    deaths_per_100k: float = 0

class RegionalResponse(BaseModel):
    data: List[RegionalStat]
    total_regions: int
    top_hotspot: Optional[str] = None


# ─── Vaccines ────────────────────────────────────────────────

class VaccineStat(BaseModel):
    year_month: str
    total_vaccinated: int = 0
    avg_daily_vaccinations: float = 0
    max_daily_vaccinations: int = 0
    vaccination_rate: float = 0

class VaccineResponse(BaseModel):
    data: List[VaccineStat]
    total_months: int
    latest_rate: float = 0


# ─── Monthly ─────────────────────────────────────────────────

class MonthlyStat(BaseModel):
    year_month: str
    total_new_cases: int = 0
    total_new_deaths: int = 0
    avg_daily_cases: float = 0
    max_daily_cases: int = 0
    avg_mortality_rate: float = 0
    avg_recovery_rate: float = 0
    mom_cases_change: Optional[float] = None
    end_confirmed: int = 0
    end_deaths: int = 0

class MonthlyResponse(BaseModel):
    data: List[MonthlyStat]
    total_months: int


# ─── Wave Analysis ───────────────────────────────────────────

class WaveInfo(BaseModel):
    wave_number: int
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    duration_days: int = 0
    total_cases: int = 0
    total_deaths: int = 0
    peak_daily_cases: int = 0
    peak_7d_avg: float = 0

class WaveResponse(BaseModel):
    waves: List[WaveInfo]
    total_waves: int
    worst_wave: Optional[int] = None


# ─── Quality ─────────────────────────────────────────────────

class QualityCheck(BaseModel):
    check_name: str
    dataset: str
    passed: bool
    details: Optional[str] = None
    severity: str = "info"
    created_at: Optional[str] = None

class QualityResponse(BaseModel):
    checks: List[QualityCheck]
    total: int
    pass_rate: float = 0


# ─── Trigger Pipeline ────────────────────────────────────────

class PipelineTriggerRequest(BaseModel):
    mode: str = Field("demo", description="Pipeline mode: full, demo, or refresh")

class PipelineTriggerResponse(BaseModel):
    status: str
    run_id: str
    message: str
