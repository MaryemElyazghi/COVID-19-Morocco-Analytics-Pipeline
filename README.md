# 🦠 COVID-19 Morocco Analytics Platform

[![CI/CD Pipeline](https://github.com/YOUR_USERNAME/covid19-morocco-pipeline/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/YOUR_USERNAME/covid19-morocco-pipeline/actions)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-009688.svg)](https://fastapi.tiangolo.com/)
[![PySpark](https://img.shields.io/badge/PySpark-3.5-orange.svg)](https://spark.apache.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> Full-stack cloud data platform with RESTful APIs, processing COVID-19 Morocco data — from API ingestion through PySpark transformation to FastAPI + Power BI dashboards with 15 KPIs.

---

## 📋 Table of Contents

- [Architecture](#-architecture)
- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Quick Start](#-quick-start)
- [REST API](#-rest-api)
- [Project Structure](#-project-structure)
- [Pipeline Stages](#-pipeline-stages)
- [Data Quality](#-data-quality)
- [Dashboards & KPIs](#-dashboards--kpis)
- [Airflow Orchestration](#-airflow-orchestration)
- [CI/CD](#-cicd)
- [Configuration](#-configuration)
- [Testing](#-testing)

---

## 🏗 Architecture

```
┌──────────────┐    ┌──────────────────┐    ┌─────────────────┐    ┌────────────┐    ┌─────────────┐
│  COVID-19    │───▶│  Azure Data      │───▶│  Databricks /   │───▶│ PostgreSQL │───▶│  Power BI   │
│  API Source  │    │  Factory (ADF)   │    │  PySpark Local  │    │  Database  │    │  Dashboards │
└──────────────┘    └──────────────────┘    └─────────────────┘    └─────┬──────┘    └─────────────┘
                           │                        │                    │
                           │                   Delta Lake                │
                           │                   Storage             ┌─────┴──────┐
                           │                        │              │  FastAPI   │
                    ┌──────────────┐         ┌──────────────┐      │  REST API  │──▶ React / Power BI
                    │   Airflow    │         │ Data Quality │      │  /api/v1/* │
                    │ Orchestrator │         │  Framework   │      └────────────┘
                    └──────────────┘         └──────────────┘
```

**Local Mode:** The pipeline runs entirely on your machine. PySpark simulates Databricks, SQLite replaces PostgreSQL, and FastAPI serves data to dashboards.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **API Ingestion** | Automated data extraction from COVID-19 APIs with retry logic & rate limiting |
| **RESTful API** | FastAPI backend with 20+ endpoints serving KPIs, trends, and regional data |
| **PySpark Processing** | Scalable transformations with Delta Lake for ACID transactions |
| **15 KPIs Dashboard** | Mortality rates, regional trends, vaccination progress, 7-day rolling averages |
| **Data Quality** | Schema validation, anomaly detection, null checks, automated alerting |
| **Airflow DAGs** | Full orchestration with dependency management, SLAs, and failure callbacks |
| **CI/CD** | GitHub Actions with automated testing, linting, and deployment |
| **Incremental Loading** | CDC patterns reducing processing time by 80% |
| **Docker Support** | One-command setup with Docker Compose (API + DB + Pipeline) |

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend API** | FastAPI, Pydantic, Uvicorn |
| **Ingestion** | Python `requests`, Azure Data Factory (simulated locally) |
| **Processing** | Apache Spark (PySpark 3.5), Delta Lake |
| **Storage** | Delta Lake (Bronze/Silver/Gold), PostgreSQL 15, SQLite |
| **Orchestration** | Apache Airflow 2.8 |
| **Visualization** | Power BI, Plotly / Chart.js (local dashboards) |
| **CI/CD** | GitHub Actions |
| **Containerization** | Docker, Docker Compose |
| **Testing** | pytest, httpx (API tests) |
| **Language** | Python 3.10+ |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Docker & Docker Compose
- Java 11+ (for PySpark)
- Git

### Option 1: Docker Compose (Recommended)

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/covid19-morocco-pipeline.git
cd covid19-morocco-pipeline

# Copy environment file
cp config/.env.example config/.env

# Start all services (PostgreSQL, Airflow, Pipeline)
docker-compose up -d

# Run the pipeline
docker exec -it pipeline python -m src.main --mode full

# Access Airflow UI
# http://localhost:8080 (admin/admin)
```

### Option 2: Local Setup

```bash
# Clone and setup
git clone https://github.com/YOUR_USERNAME/covid19-morocco-pipeline.git
cd covid19-morocco-pipeline

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Setup PostgreSQL (ensure Docker is running)
docker run -d --name postgres-covid \
  -e POSTGRES_USER=covid_user \
  -e POSTGRES_PASSWORD=covid_pass \
  -e POSTGRES_DB=covid_morocco \
  -p 5432:5432 postgres:15

# Initialize database
python scripts/init_db.py

# Run the full pipeline
python -m src.main --mode full

# Generate visualizations
python -m src.visualization.dashboard_generator
```

### Option 3: Quick Demo (No Docker)

```bash
# Uses SQLite fallback instead of PostgreSQL
python -m src.main --mode demo

# Start the FastAPI server
uvicorn src.api.app:app --reload --port 8000

# Open http://localhost:8000/docs for Swagger UI
```

---

## 🔌 REST API

The platform includes a **FastAPI REST API** serving all processed data to dashboards and external consumers.

### Start the API

```bash
# 1. Run the pipeline to populate data
python -m src.main --mode demo

# 2. Launch the API server
make api
# or: uvicorn src.api.app:app --reload --port 8000
```

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/kpis` | All 15 KPIs in a single snapshot |
| `GET` | `/api/v1/kpis/summary` | Compact summary for dashboard cards |
| `GET` | `/api/v1/kpis/{1-15}` | Individual KPI by number |
| `GET` | `/api/v1/daily` | Daily time-series (paginated, filterable) |
| `GET` | `/api/v1/daily/latest` | Most recent day's statistics |
| `GET` | `/api/v1/daily/trend?days=90` | Trend data for line charts |
| `GET` | `/api/v1/daily/peaks` | Detected peak dates |
| `GET` | `/api/v1/regional` | All 12 regions ranked by hotspot index |
| `GET` | `/api/v1/regional/hotspots?top_n=5` | Top N hotspot regions |
| `GET` | `/api/v1/vaccines` | Monthly vaccination rollout |
| `GET` | `/api/v1/waves` | Detected COVID-19 waves |
| `GET` | `/api/v1/waves/{n}` | Details of a specific wave |
| `GET` | `/api/v1/monthly` | Monthly aggregations with MoM changes |
| `GET` | `/api/v1/monthly?year=2024` | Filter by year |
| `GET` | `/api/v1/quality` | Data quality check results |
| `GET` | `/api/v1/pipeline/runs` | Pipeline run history |
| `GET` | `/api/v1/pipeline/status` | Pipeline health & data freshness |
| `POST` | `/api/v1/pipeline/trigger` | Trigger a new pipeline run |
| `GET` | `/health` | Health check (Docker/K8s) |

### Interactive Documentation

- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

### Example Requests

```bash
# Get all 15 KPIs
curl http://localhost:8000/api/v1/kpis

# Get daily stats for a date range
curl "http://localhost:8000/api/v1/daily?start_date=2024-01-01&end_date=2024-06-30&limit=100"

# Get top 3 hotspot regions
curl "http://localhost:8000/api/v1/regional/hotspots?top_n=3"

# Trigger a new pipeline run
curl -X POST http://localhost:8000/api/v1/pipeline/trigger \
  -H "Content-Type: application/json" \
  -d '{"mode": "demo"}'
```

---

## 📁 Project Structure

```
covid19-morocco-pipeline/
│
├── .github/workflows/        # CI/CD GitHub Actions
│   └── ci-cd.yml
│
├── config/                   # Configuration files
│   ├── .env.example
│   ├── pipeline_config.yaml
│   └── logging_config.yaml
│
├── dags/                     # Airflow DAG definitions
│   └── covid_morocco_dag.py
│
├── dashboards/               # Power BI templates & local dashboards
│   └── covid_morocco.pbix
│
├── data/                     # Data layers (gitignored)
│   ├── raw/                  # Bronze layer
│   ├── processed/            # Silver layer
│   └── delta/                # Gold layer (Delta tables)
│
├── docker/                   # Docker configurations
│   └── Dockerfile
│
├── docs/                     # Documentation
│   └── architecture.png
│
├── notebooks/                # Jupyter/Databricks notebooks
│   └── exploration.ipynb
│
├── scripts/                  # Utility scripts
│   ├── init_db.py
│   └── generate_sample_data.py
│
├── src/                      # Source code
│   ├── __init__.py
│   ├── main.py               # Pipeline entry point
│   ├── api/                  # FastAPI REST API
│   │   ├── __init__.py
│   │   ├── app.py            # FastAPI application
│   │   ├── schemas.py        # Pydantic request/response models
│   │   ├── dependencies.py   # DB injection & helpers
│   │   └── routes/           # API route modules
│   │       ├── kpis.py       # /api/v1/kpis (15 KPIs)
│   │       ├── daily.py      # /api/v1/daily (time-series)
│   │       ├── regional.py   # /api/v1/regional (hotspots)
│   │       ├── vaccines.py   # /api/v1/vaccines
│   │       ├── waves.py      # /api/v1/waves
│   │       ├── monthly.py    # /api/v1/monthly
│   │       └── pipeline.py   # /api/v1/pipeline + /quality
│   ├── ingestion/            # Data ingestion layer
│   │   ├── __init__.py
│   │   ├── api_client.py
│   │   └── data_fetcher.py
│   ├── processing/           # PySpark transformations
│   │   ├── __init__.py
│   │   ├── spark_session.py
│   │   ├── bronze_layer.py
│   │   ├── silver_layer.py
│   │   └── gold_layer.py
│   ├── quality/              # Data quality framework
│   │   ├── __init__.py
│   │   ├── schema_validator.py
│   │   ├── anomaly_detector.py
│   │   └── quality_checks.py
│   ├── database/             # PostgreSQL operations
│   │   ├── __init__.py
│   │   ├── connection.py
│   │   ├── models.py
│   │   └── loader.py
│   ├── visualization/        # Dashboard generation
│   │   ├── __init__.py
│   │   └── dashboard_generator.py
│   └── utils/                # Shared utilities
│       ├── __init__.py
│       ├── logger.py
│       └── helpers.py
│
├── tests/                    # Test suite
│   ├── unit/
│   │   ├── test_ingestion.py
│   │   ├── test_processing.py
│   │   ├── test_quality.py
│   │   └── test_database.py
│   └── integration/
│       └── test_pipeline.py
│
├── docker-compose.yml
├── requirements.txt
├── setup.py
├── Makefile
├── .gitignore
├── .pre-commit-config.yaml
└── LICENSE
```

---

## 🔄 Pipeline Stages

### 1. Ingestion (Bronze Layer)
- Fetches COVID-19 data from public APIs (disease.sh, Our World in Data)
- Implements retry logic with exponential backoff
- Stores raw JSON/CSV in `data/raw/`
- Simulates Azure Data Factory linked services

### 2. Processing (Silver Layer)
- PySpark transformations: cleaning, deduplication, type casting
- Handles missing values with interpolation strategies
- Computes derived metrics (7-day rolling averages, growth rates)
- Writes to Delta Lake with schema evolution support

### 3. Aggregation (Gold Layer)
- Business-level aggregations by region, date, demographic
- Pre-computed KPIs for dashboard consumption
- Optimized for Power BI DirectQuery performance

### 4. Loading (PostgreSQL)
- Upsert strategy for incremental loading
- Partitioned tables by date range
- Materialized views for complex KPIs
- Automated index management

### 5. Visualization (Power BI / Local)
- 15 interactive KPIs with drill-down capability
- Auto-generated Plotly dashboards for local development

---

## 🛡 Data Quality

| Check | Description | Action |
|-------|-------------|--------|
| Schema Validation | Enforces column types and constraints | Reject + Alert |
| Null Detection | Flags records with critical null fields | Quarantine |
| Anomaly Detection | Z-score based outlier identification | Flag + Log |
| Freshness Check | Ensures data is updated within SLA | Alert |
| Completeness | Validates expected record counts | Warn |
| Cross-field Validation | Logical consistency between fields | Reject |

---

## 📊 Dashboards & KPIs

| # | KPI | Description |
|---|-----|-------------|
| 1 | Total Confirmed Cases | Cumulative cases nationwide |
| 2 | Daily New Cases | Day-over-day new infections |
| 3 | 7-Day Rolling Average | Smoothed daily case trend |
| 4 | Total Deaths | Cumulative mortality count |
| 5 | Mortality Rate (%) | Deaths / Confirmed × 100 |
| 6 | Recovery Rate (%) | Recovered / Confirmed × 100 |
| 7 | Active Cases | Confirmed - Recovered - Deaths |
| 8 | Daily Growth Rate (%) | New cases / Previous day total |
| 9 | Doubling Time (days) | Estimated case doubling period |
| 10 | Cases per 100K Population | Normalized incidence rate |
| 11 | Deaths per 100K Population | Normalized mortality rate |
| 12 | Regional Hotspot Index | Composite severity score by region |
| 13 | Testing Positivity Rate | Positive tests / Total tests |
| 14 | Weekly Trend Direction | ↑↓→ trend indicator |
| 15 | Peak Detection | Identifies wave peaks and troughs |

---

## ⏰ Airflow Orchestration

The DAG runs daily at 06:00 UTC with the following task graph:

```
check_api_health → fetch_data → validate_schema → process_bronze
    → process_silver → process_gold → load_postgresql
    → refresh_materialized_views → generate_alerts → notify_success
```

---

## 🔧 Configuration

Edit `config/pipeline_config.yaml`:

```yaml
pipeline:
  name: covid19-morocco
  schedule: "0 6 * * *"
  
api:
  base_url: "https://disease.sh/v3/covid-19"
  country: "morocco"
  timeout: 30
  retries: 3

database:
  host: localhost
  port: 5432
  name: covid_morocco
  user: covid_user
```

---

## 🧪 Testing

```bash
# Run all tests
make test

# Run with coverage
make test-coverage

# Run specific test suite
pytest tests/unit/test_processing.py -v

# Run linting
make lint
```

---

## 📄 License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

**Built with ❤️ for data engineering education and portfolio demonstration.**
