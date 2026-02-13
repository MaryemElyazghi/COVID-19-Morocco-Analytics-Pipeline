"""
API Integration Tests
=======================
Tests for FastAPI REST endpoints using httpx TestClient.

Run:
    pytest tests/unit/test_api.py -v
"""

import os
import sys
import sqlite3
import pytest

# Ensure the pipeline has been run before testing API
# (The conftest.py fixtures handle sample data)


# ─── Fixtures ────────────────────────────────────────────────

@pytest.fixture(scope="module")
def populated_db(tmp_path_factory):
    """Create and populate a test SQLite database."""
    db_path = str(tmp_path_factory.mktemp("data") / "test_covid.db")
    conn = sqlite3.connect(db_path)

    # Create tables
    conn.execute("""
        CREATE TABLE daily_covid_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT, confirmed INTEGER, deaths INTEGER, recovered INTEGER,
            active INTEGER, new_cases INTEGER, new_deaths INTEGER,
            new_recovered INTEGER, seven_day_avg_cases REAL,
            seven_day_avg_deaths REAL, mortality_rate REAL,
            recovery_rate REAL, daily_growth_rate REAL,
            doubling_time REAL, cases_per_100k REAL,
            deaths_per_100k REAL, positivity_rate REAL,
            weekly_trend TEXT, is_peak INTEGER
        )
    """)
    conn.execute("""
        CREATE TABLE kpi_snapshot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT,
            kpi_01_total_confirmed INTEGER, kpi_02_daily_new_cases INTEGER,
            kpi_03_seven_day_avg REAL, kpi_04_total_deaths INTEGER,
            kpi_05_mortality_rate REAL, kpi_06_recovery_rate REAL,
            kpi_07_active_cases INTEGER, kpi_08_growth_rate REAL,
            kpi_09_doubling_time REAL, kpi_10_cases_per_100k REAL,
            kpi_11_deaths_per_100k REAL, kpi_12_hotspot_index REAL,
            kpi_13_positivity_rate REAL, kpi_14_weekly_trend TEXT,
            kpi_15_is_peak INTEGER, population INTEGER,
            generated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE regional_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT, total_cases INTEGER, total_deaths INTEGER,
            avg_daily_cases REAL, max_daily_cases INTEGER,
            avg_hotspot_index REAL, max_hotspot_index REAL,
            population INTEGER, cases_per_100k REAL, deaths_per_100k REAL
        )
    """)
    conn.execute("""
        CREATE TABLE vaccine_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year_month TEXT, total_vaccinated INTEGER,
            avg_daily_vaccinations REAL, max_daily_vaccinations INTEGER,
            vaccination_rate REAL
        )
    """)
    conn.execute("""
        CREATE TABLE wave_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            wave_number INTEGER, start_date TEXT, end_date TEXT,
            duration_days INTEGER, total_cases INTEGER,
            total_deaths INTEGER, peak_daily_cases INTEGER,
            peak_7d_avg REAL
        )
    """)
    conn.execute("""
        CREATE TABLE monthly_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year_month TEXT, total_new_cases INTEGER, total_new_deaths INTEGER,
            avg_daily_cases REAL, max_daily_cases INTEGER,
            avg_mortality_rate REAL, avg_recovery_rate REAL,
            mom_cases_change REAL, end_confirmed INTEGER, end_deaths INTEGER
        )
    """)
    conn.execute("""
        CREATE TABLE quality_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            check_name TEXT, dataset TEXT, passed INTEGER,
            details TEXT, severity TEXT, created_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE pipeline_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT, status TEXT, mode TEXT, started_at TEXT,
            completed_at TEXT, records_processed INTEGER,
            duration_seconds REAL, error_message TEXT, created_at TEXT
        )
    """)

    # Insert sample data
    for i in range(30):
        conn.execute(
            "INSERT INTO daily_covid_stats (date, confirmed, deaths, recovered, active, "
            "new_cases, new_deaths, new_recovered, seven_day_avg_cases, seven_day_avg_deaths, "
            "mortality_rate, recovery_rate, daily_growth_rate, cases_per_100k, deaths_per_100k, "
            "positivity_rate, weekly_trend, is_peak) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                f"2024-01-{i + 1:02d}", 100000 + i * 500, 2000 + i * 10,
                90000 + i * 400, 8000, 500, 10, 400, 480.0, 9.5,
                2.0, 90.0, 0.5, 270.0, 5.4, 3.2, "stable", 0,
            ),
        )

    conn.execute(
        "INSERT INTO kpi_snapshot (snapshot_date, kpi_01_total_confirmed, kpi_02_daily_new_cases, "
        "kpi_03_seven_day_avg, kpi_04_total_deaths, kpi_05_mortality_rate, kpi_06_recovery_rate, "
        "kpi_07_active_cases, kpi_08_growth_rate, kpi_09_doubling_time, kpi_10_cases_per_100k, "
        "kpi_11_deaths_per_100k, kpi_12_hotspot_index, kpi_13_positivity_rate, "
        "kpi_14_weekly_trend, kpi_15_is_peak, population, generated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("2024-01-30", 115000, 500, 480.0, 2300, 2.0, 90.0, 8000, 0.5,
         140.0, 310.0, 6.2, 45.0, 3.2, "stable", 0, 37076584,
         "2024-01-30T12:00:00"),
    )

    conn.execute(
        "INSERT INTO regional_stats (region, total_cases, total_deaths, avg_daily_cases, "
        "max_daily_cases, avg_hotspot_index, max_hotspot_index, population, cases_per_100k, "
        "deaths_per_100k) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("Casablanca-Settat", 50000, 1000, 200, 800, 75.0, 120.0, 7210000, 693.5, 13.9),
    )

    conn.execute(
        "INSERT INTO vaccine_stats (year_month, total_vaccinated, avg_daily_vaccinations, "
        "max_daily_vaccinations, vaccination_rate) VALUES (?, ?, ?, ?, ?)",
        ("2024-01", 25000000, 50000, 150000, 67.4),
    )

    conn.execute(
        "INSERT INTO wave_analysis (wave_number, start_date, end_date, duration_days, "
        "total_cases, total_deaths, peak_daily_cases, peak_7d_avg) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (1, "2020-03-15", "2020-06-30", 107, 12000, 300, 500, 420.0),
    )

    conn.execute(
        "INSERT INTO monthly_summary (year_month, total_new_cases, total_new_deaths, "
        "avg_daily_cases, max_daily_cases, avg_mortality_rate, avg_recovery_rate, "
        "mom_cases_change, end_confirmed, end_deaths) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("2024-01", 15000, 300, 484, 800, 2.0, 90.0, 5.2, 115000, 2300),
    )

    conn.execute(
        "INSERT INTO pipeline_runs (run_id, status, mode, started_at, completed_at, "
        "records_processed, duration_seconds) VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("test_run_001", "success", "demo", "2024-01-30T10:00:00",
         "2024-01-30T10:00:02", 2000, 1.5),
    )

    conn.commit()
    conn.close()
    return db_path


@pytest.fixture(scope="module")
def client(populated_db):
    """Create a FastAPI TestClient with test database."""
    from fastapi.testclient import TestClient
    from src.api.app import app
    from src.api import dependencies

    # Override the DB dependency to use our test database
    def override_get_db():
        conn = sqlite3.connect(populated_db)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[dependencies.get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


# ─── Tests ───────────────────────────────────────────────────

class TestHealthEndpoints:
    def test_root(self, client):
        r = client.get("/")
        assert r.status_code == 200
        data = r.json()
        assert "endpoints" in data
        assert data["version"] == "1.0.0"

    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] in ("healthy", "degraded")
        assert "database" in data


class TestKPIEndpoints:
    def test_get_all_kpis(self, client):
        r = client.get("/api/v1/kpis")
        assert r.status_code == 200
        data = r.json()
        assert "snapshot" in data
        assert data["snapshot"]["kpi_01_total_confirmed"] == 115000

    def test_kpi_summary(self, client):
        r = client.get("/api/v1/kpis/summary")
        assert r.status_code == 200
        data = r.json()
        assert "total_cases" in data

    def test_single_kpi(self, client):
        r = client.get("/api/v1/kpis/1")
        assert r.status_code == 200
        data = r.json()
        assert data["kpi_number"] == 1
        assert data["name"] == "Total Confirmed Cases"

    def test_invalid_kpi_number(self, client):
        r = client.get("/api/v1/kpis/99")
        assert r.status_code == 400


class TestDailyEndpoints:
    def test_get_daily(self, client):
        r = client.get("/api/v1/daily")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 30
        assert len(data["data"]) > 0

    def test_daily_with_date_filter(self, client):
        r = client.get("/api/v1/daily?start_date=2024-01-10&end_date=2024-01-20")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] <= 11

    def test_daily_latest(self, client):
        r = client.get("/api/v1/daily/latest")
        assert r.status_code == 200

    def test_daily_trend(self, client):
        r = client.get("/api/v1/daily/trend?days=14")
        assert r.status_code == 200
        data = r.json()
        assert len(data["data"]) <= 14

    def test_daily_peaks(self, client):
        r = client.get("/api/v1/daily/peaks")
        assert r.status_code == 200


class TestRegionalEndpoints:
    def test_get_regional(self, client):
        r = client.get("/api/v1/regional")
        assert r.status_code == 200
        data = r.json()
        assert data["total_regions"] >= 1

    def test_hotspots(self, client):
        r = client.get("/api/v1/regional/hotspots?top_n=1")
        assert r.status_code == 200


class TestVaccineEndpoints:
    def test_get_vaccines(self, client):
        r = client.get("/api/v1/vaccines")
        assert r.status_code == 200
        data = r.json()
        assert data["total_months"] >= 1


class TestWaveEndpoints:
    def test_get_waves(self, client):
        r = client.get("/api/v1/waves")
        assert r.status_code == 200
        data = r.json()
        assert data["total_waves"] >= 1

    def test_get_specific_wave(self, client):
        r = client.get("/api/v1/waves/1")
        assert r.status_code == 200
        data = r.json()
        assert data["wave_number"] == 1

    def test_wave_not_found(self, client):
        r = client.get("/api/v1/waves/999")
        assert r.status_code == 404


class TestMonthlyEndpoints:
    def test_get_monthly(self, client):
        r = client.get("/api/v1/monthly")
        assert r.status_code == 200

    def test_monthly_by_year(self, client):
        r = client.get("/api/v1/monthly?year=2024")
        assert r.status_code == 200


class TestPipelineEndpoints:
    def test_pipeline_runs(self, client):
        r = client.get("/api/v1/pipeline/runs")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] >= 1

    def test_pipeline_status(self, client):
        r = client.get("/api/v1/pipeline/status")
        assert r.status_code == 200
        data = r.json()
        assert "pipeline_healthy" in data

    def test_pipeline_trigger(self, client):
        r = client.post(
            "/api/v1/pipeline/trigger",
            json={"mode": "demo"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "started"
