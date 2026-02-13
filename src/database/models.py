"""
Database Models
================
Table definitions and DDL for PostgreSQL/SQLite.
Includes materialized view definitions for complex KPIs.
"""

from typing import Any, Dict

from src.utils.logger import PipelineLogger

logger = PipelineLogger("database.models", stage="DATABASE")


# Table DDL statements - aligned with Gold layer DataFrame output
TABLES = {
    "daily_covid_stats": """
        CREATE TABLE IF NOT EXISTS daily_covid_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            confirmed INTEGER DEFAULT 0,
            deaths INTEGER DEFAULT 0,
            recovered INTEGER DEFAULT 0,
            active INTEGER DEFAULT 0,
            new_cases INTEGER DEFAULT 0,
            new_deaths INTEGER DEFAULT 0,
            new_recovered INTEGER DEFAULT 0,
            seven_day_avg_cases REAL DEFAULT 0,
            seven_day_avg_deaths REAL DEFAULT 0,
            mortality_rate REAL DEFAULT 0,
            recovery_rate REAL DEFAULT 0,
            daily_growth_rate REAL DEFAULT 0,
            doubling_time REAL,
            cases_per_100k REAL DEFAULT 0,
            deaths_per_100k REAL DEFAULT 0,
            positivity_rate REAL DEFAULT 0,
            weekly_trend TEXT DEFAULT 'stable',
            is_peak INTEGER DEFAULT 0
        )
    """,
    
    "regional_stats": """
        CREATE TABLE IF NOT EXISTS regional_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT,
            total_cases INTEGER DEFAULT 0,
            total_deaths INTEGER DEFAULT 0,
            avg_daily_cases REAL DEFAULT 0,
            max_daily_cases INTEGER DEFAULT 0,
            avg_hotspot_index REAL DEFAULT 0,
            max_hotspot_index REAL DEFAULT 0,
            population INTEGER DEFAULT 0,
            cases_per_100k REAL DEFAULT 0,
            deaths_per_100k REAL DEFAULT 0
        )
    """,
    
    "vaccine_stats": """
        CREATE TABLE IF NOT EXISTS vaccine_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year_month TEXT,
            total_vaccinated INTEGER DEFAULT 0,
            avg_daily_vaccinations REAL DEFAULT 0,
            max_daily_vaccinations INTEGER DEFAULT 0,
            vaccination_rate REAL DEFAULT 0
        )
    """,
    
    "monthly_summary": """
        CREATE TABLE IF NOT EXISTS monthly_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year_month TEXT,
            total_new_cases INTEGER DEFAULT 0,
            total_new_deaths INTEGER DEFAULT 0,
            total_new_recovered INTEGER DEFAULT 0,
            avg_daily_cases REAL DEFAULT 0,
            max_daily_cases INTEGER DEFAULT 0,
            avg_mortality_rate REAL DEFAULT 0,
            avg_recovery_rate REAL DEFAULT 0,
            avg_growth_rate REAL DEFAULT 0,
            peak_count INTEGER DEFAULT 0,
            end_confirmed INTEGER DEFAULT 0,
            end_deaths INTEGER DEFAULT 0,
            end_recovered INTEGER DEFAULT 0,
            mom_cases_change REAL DEFAULT 0,
            mom_deaths_change REAL DEFAULT 0
        )
    """,
    
    "kpi_snapshot": """
        CREATE TABLE IF NOT EXISTS kpi_snapshot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT,
            kpi_01_total_confirmed INTEGER DEFAULT 0,
            kpi_02_daily_new_cases INTEGER DEFAULT 0,
            kpi_03_seven_day_avg REAL DEFAULT 0,
            kpi_04_total_deaths INTEGER DEFAULT 0,
            kpi_05_mortality_rate REAL DEFAULT 0,
            kpi_06_recovery_rate REAL DEFAULT 0,
            kpi_07_active_cases INTEGER DEFAULT 0,
            kpi_08_growth_rate REAL DEFAULT 0,
            kpi_09_doubling_time REAL DEFAULT 0,
            kpi_10_cases_per_100k REAL DEFAULT 0,
            kpi_11_deaths_per_100k REAL DEFAULT 0,
            kpi_12_hotspot_index REAL DEFAULT 0,
            kpi_13_positivity_rate REAL DEFAULT 0,
            kpi_14_weekly_trend TEXT DEFAULT 'stable',
            kpi_15_is_peak INTEGER DEFAULT 0,
            population INTEGER DEFAULT 0,
            generated_at TEXT
        )
    """,
    
    "wave_analysis": """
        CREATE TABLE IF NOT EXISTS wave_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            wave_number INTEGER NOT NULL,
            start_date TEXT,
            end_date TEXT,
            duration_days INTEGER DEFAULT 0,
            total_cases INTEGER DEFAULT 0,
            total_deaths INTEGER DEFAULT 0,
            peak_daily_cases INTEGER DEFAULT 0,
            peak_7d_avg REAL DEFAULT 0
        )
    """,
    
    "quality_log": """
        CREATE TABLE IF NOT EXISTS quality_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            check_name TEXT NOT NULL,
            dataset TEXT NOT NULL,
            passed INTEGER NOT NULL,
            details TEXT,
            severity TEXT DEFAULT 'info',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """,
    
    "pipeline_runs": """
        CREATE TABLE IF NOT EXISTS pipeline_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'running',
            mode TEXT DEFAULT 'full',
            started_at TEXT NOT NULL,
            completed_at TEXT,
            records_processed INTEGER DEFAULT 0,
            duration_seconds REAL DEFAULT 0,
            error_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """,
}

# Indexes
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_daily_stats_date ON daily_covid_stats(date)",
    "CREATE INDEX IF NOT EXISTS idx_monthly_ym ON monthly_summary(year_month)",
]

# Materialized views (PostgreSQL only)
MATERIALIZED_VIEWS = {
    "mv_weekly_trend": """
        CREATE MATERIALIZED VIEW IF NOT EXISTS mv_weekly_trend AS
        SELECT 
            date_trunc('week', date::date) AS week_start,
            SUM(new_cases) AS weekly_cases,
            SUM(new_deaths) AS weekly_deaths,
            AVG(seven_day_avg_cases) AS avg_7d,
            MAX(new_cases) AS peak_daily
        FROM daily_covid_stats
        GROUP BY date_trunc('week', date::date)
        ORDER BY week_start
    """,
    "mv_latest_kpis": """
        CREATE MATERIALIZED VIEW IF NOT EXISTS mv_latest_kpis AS
        SELECT * FROM kpi_snapshot
        ORDER BY generated_at DESC
        LIMIT 1
    """,
}


def create_tables(db_connection) -> bool:
    """Create all required database tables."""
    logger.info("Creating database tables...")
    
    try:
        for table_name, ddl in TABLES.items():
            db_connection.execute(ddl)
            logger.info(f"  Table '{table_name}' ready")
        
        for index_sql in INDEXES:
            try:
                db_connection.execute(index_sql)
            except Exception:
                pass
        
        if not db_connection.use_sqlite:
            for mv_name, mv_sql in MATERIALIZED_VIEWS.items():
                try:
                    db_connection.execute(mv_sql)
                    logger.info(f"  Materialized view '{mv_name}' ready")
                except Exception as e:
                    logger.warning(f"  Could not create MV '{mv_name}': {e}")
        
        logger.success(f"All {len(TABLES)} tables created successfully")
        return True
        
    except Exception as e:
        logger.error(f"Failed to create tables: {e}")
        return False
