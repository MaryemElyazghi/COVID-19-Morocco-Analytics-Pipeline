-- =================================================
-- COVID-19 Morocco Analytics Pipeline
-- PostgreSQL Database Initialization
-- =================================================

-- Main fact table: Daily COVID statistics
CREATE TABLE IF NOT EXISTS daily_covid_stats (
    date DATE PRIMARY KEY,
    confirmed INTEGER,
    deaths INTEGER,
    recovered INTEGER,
    active INTEGER,
    new_cases INTEGER,
    new_deaths INTEGER,
    new_recovered INTEGER,
    mortality_rate NUMERIC(6,3),
    recovery_rate NUMERIC(6,3),
    daily_growth_rate NUMERIC(8,4),
    rolling_avg_7d NUMERIC(10,2),
    doubling_time NUMERIC(8,2),
    cases_per_100k NUMERIC(10,4),
    deaths_per_100k NUMERIC(10,4),
    testing_positivity_rate NUMERIC(6,3),
    weekly_trend VARCHAR(20),
    is_peak BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Regional statistics
CREATE TABLE IF NOT EXISTS regional_stats (
    id SERIAL PRIMARY KEY,
    date DATE,
    region VARCHAR(100),
    new_cases INTEGER,
    new_deaths INTEGER,
    confirmed INTEGER,
    deaths INTEGER,
    region_population INTEGER,
    cases_per_100k NUMERIC(10,4),
    hotspot_index NUMERIC(8,4),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, region)
);

-- Vaccination data
CREATE TABLE IF NOT EXISTS vaccine_stats (
    date DATE PRIMARY KEY,
    total_vaccinations BIGINT,
    daily_vaccinations INTEGER,
    people_vaccinated BIGINT,
    people_fully_vaccinated BIGINT,
    vaccination_rate NUMERIC(6,3),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Monthly aggregation
CREATE TABLE IF NOT EXISTS monthly_summary (
    month VARCHAR(7) PRIMARY KEY,
    total_cases INTEGER,
    total_deaths INTEGER,
    avg_daily_cases NUMERIC(10,2),
    avg_daily_deaths NUMERIC(10,2),
    max_daily_cases INTEGER,
    avg_mortality_rate NUMERIC(6,3),
    avg_recovery_rate NUMERIC(6,3),
    mom_cases_change NUMERIC(8,2),
    mom_deaths_change NUMERIC(8,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- KPI snapshot (latest values)
CREATE TABLE IF NOT EXISTS kpi_snapshot (
    id SERIAL PRIMARY KEY,
    snapshot_date DATE,
    total_confirmed INTEGER,
    total_deaths INTEGER,
    total_recovered INTEGER,
    total_active INTEGER,
    mortality_rate NUMERIC(6,3),
    recovery_rate NUMERIC(6,3),
    latest_daily_cases INTEGER,
    rolling_avg_7d NUMERIC(10,2),
    cases_per_100k NUMERIC(10,4),
    deaths_per_100k NUMERIC(10,4),
    total_vaccinations BIGINT,
    vaccination_rate NUMERIC(6,3),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Wave analysis
CREATE TABLE IF NOT EXISTS wave_analysis (
    id SERIAL PRIMARY KEY,
    wave_number INTEGER,
    start_date DATE,
    end_date DATE,
    duration_days INTEGER,
    peak_date DATE,
    peak_daily_cases INTEGER,
    total_cases_in_wave INTEGER,
    total_deaths_in_wave INTEGER,
    avg_daily_cases NUMERIC(10,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Data quality log
CREATE TABLE IF NOT EXISTS quality_log (
    id SERIAL PRIMARY KEY,
    check_name VARCHAR(100),
    dataset VARCHAR(100),
    passed BOOLEAN,
    details TEXT,
    severity VARCHAR(20) DEFAULT 'info',
    checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Pipeline execution log
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(20),
    mode VARCHAR(20),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    records_processed INTEGER DEFAULT 0,
    duration_seconds NUMERIC(10,2),
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for query optimization
CREATE INDEX IF NOT EXISTS idx_daily_date ON daily_covid_stats(date);
CREATE INDEX IF NOT EXISTS idx_regional_date ON regional_stats(date);
CREATE INDEX IF NOT EXISTS idx_regional_region ON regional_stats(region);
CREATE INDEX IF NOT EXISTS idx_vaccine_date ON vaccine_stats(date);
CREATE INDEX IF NOT EXISTS idx_quality_check ON quality_log(check_name, checked_at);
CREATE INDEX IF NOT EXISTS idx_pipeline_status ON pipeline_runs(status, started_at);

-- Materialized Views (for dashboard queries)
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_weekly_trend AS
SELECT
    date_trunc('week', date) AS week_start,
    SUM(new_cases) AS weekly_cases,
    SUM(new_deaths) AS weekly_deaths,
    AVG(mortality_rate) AS avg_mortality_rate,
    AVG(rolling_avg_7d) AS avg_rolling_avg
FROM daily_covid_stats
GROUP BY date_trunc('week', date)
ORDER BY week_start;

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_latest_kpis AS
SELECT * FROM daily_covid_stats
ORDER BY date DESC
LIMIT 1;

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO covid_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO covid_user;
