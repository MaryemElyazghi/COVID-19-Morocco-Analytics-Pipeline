# Architecture Documentation

## Pipeline Architecture

```
                    COVID-19 Morocco Analytics Pipeline
                    ===================================

    ┌─────────────┐     ┌─────────────┐     ┌──────────────┐
    │  disease.sh  │     │   OWID API  │     │  Sample Data │
    │     API      │     │  (fallback) │     │  (demo mode) │
    └──────┬──────┘     └──────┬──────┘     └──────┬───────┘
           │                    │                    │
           └────────────┬───────┘────────────────────┘
                        ▼
              ┌──────────────────┐
              │  DATA INGESTION  │  ← api_client.py / data_fetcher.py
              │  (API Fetching)  │
              └────────┬─────────┘
                       ▼
              ┌──────────────────┐
              │   BRONZE LAYER   │  ← bronze_layer.py
              │  (Raw Landing)   │    Format: JSON → Parquet
              │  + Metadata      │    Adds: _ingested_at, _batch_id
              └────────┬─────────┘
                       ▼
              ┌──────────────────┐
              │  QUALITY CHECKS  │  ← quality_checks.py
              │  Schema, Anomaly │    schema_validator.py
              │  Freshness, Null │    anomaly_detector.py
              └────────┬─────────┘
                       ▼
              ┌──────────────────┐
              │   SILVER LAYER   │  ← silver_layer.py
              │  (Clean+Enrich)  │    15 KPIs computed
              │  Dedup, Impute   │    Type casting, sorting
              └────────┬─────────┘
                       ▼
              ┌──────────────────┐
              │    GOLD LAYER    │  ← gold_layer.py
              │  (Aggregations)  │    daily/monthly/weekly summary
              │  Business Tables │    KPI snapshot, wave analysis
              └────────┬─────────┘
                       ▼
           ┌───────────┴───────────┐
           ▼                       ▼
   ┌───────────────┐      ┌────────────────┐
   │  PostgreSQL /  │      │   Dashboards   │
   │    SQLite     │      │  (Plotly HTML)  │
   │   Database    │      │  + Power BI CSV │
   └───────────────┘      └────────────────┘
```

## Technology Mapping

| Component      | Production (Azure)           | Local Simulation              |
|----------------|------------------------------|-------------------------------|
| Orchestration  | Azure Data Factory           | Apache Airflow + Python CLI   |
| Processing     | Azure Databricks             | PySpark (local) / Pandas      |
| Storage        | Azure Data Lake (Delta Lake) | Local filesystem (Parquet)    |
| Database       | Azure PostgreSQL             | PostgreSQL (Docker) / SQLite  |
| Visualization  | Power BI Service             | Plotly HTML + CSV exports     |
| CI/CD          | Azure DevOps                 | GitHub Actions                |

## Data Flow

### Ingestion Layer
- **Source**: disease.sh REST API (historical, current, vaccines)
- **Fallback**: OWID API or sample data generation
- **Rate Limiting**: 60 requests/minute (configurable)
- **Retry Logic**: Exponential backoff (3 retries, 2x factor)

### Bronze Layer (Raw)
- Raw data landing with minimal transformation
- Metadata added: `_ingested_at`, `_source_system`, `_batch_id`
- Format: JSON → Parquet/Delta
- Retention: 90 days

### Silver Layer (Clean)
- Data type casting and validation
- Deduplication by date
- Null handling with interpolation
- **15 KPIs computed** (see README for full list)
- Retention: 365 days

### Gold Layer (Business)
- Pre-aggregated tables optimized for dashboards:
  - `daily_summary`: Fact table with all KPIs
  - `monthly_summary`: Month-over-month trends
  - `weekly_summary`: Week-over-week analysis
  - `kpi_snapshot`: Latest values for dashboard cards
  - `wave_analysis`: COVID wave detection
  - `regional_summary`: Hotspot rankings
  - `vaccine_summary`: Vaccination progress

### Database Schema
```sql
-- Core fact table
daily_covid_stats (date PK, confirmed, deaths, recovered, 
                   new_cases, mortality_rate, recovery_rate, ...)

-- Regional breakdown
regional_stats (date, region, new_cases, hotspot_index, ...)

-- Vaccination tracking
vaccine_stats (date, total_vaccinations, daily_vaccinations, ...)

-- Aggregations
monthly_summary (month, total_cases, avg_daily_cases, ...)
kpi_snapshot (snapshot_date, total_confirmed, mortality_rate, ...)
wave_analysis (wave_number, start_date, end_date, peak_cases, ...)

-- Operational
quality_log (id, check_name, passed, severity, ...)
pipeline_runs (run_id, status, mode, duration_seconds, ...)
```

## Quality Framework

| Check Type        | Method                          | Action on Failure |
|-------------------|---------------------------------|-------------------|
| Schema Validation | Column presence, types, nulls   | FAIL pipeline     |
| Anomaly Detection | Z-score, IQR, spike detection   | WARNING + log     |
| Freshness         | Latest record < 48h             | WARNING           |
| Completeness      | Min 100 records                 | FAIL pipeline     |
| Null Analysis     | Critical cols < 5% nulls        | WARNING           |
| Cross-field       | deaths ≤ confirmed              | WARNING           |

## Deployment

### Local Development
```bash
make demo          # Run with sample data
make full          # Run with API + PostgreSQL
make test          # Run unit tests
```

### Docker
```bash
docker-compose up -d          # Start all services
docker-compose run pipeline   # Execute pipeline
```

### CI/CD (GitHub Actions)
- **On push/PR**: Lint → Test → Build
- **On main merge**: Deploy to staging
