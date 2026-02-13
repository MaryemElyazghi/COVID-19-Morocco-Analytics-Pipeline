"""Shared test fixtures for COVID-19 Morocco Pipeline."""
import os
import sys
import json
import tempfile
import pytest
import pandas as pd
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def sample_historical_data():
    """Generate sample historical COVID data."""
    dates = pd.date_range("2024-01-01", periods=90, freq="D")
    records = []
    confirmed = 0
    deaths = 0
    recovered = 0

    for i, date in enumerate(dates):
        new_cases = max(0, int(100 + 50 * (i % 30 - 15) / 15 + (i * 2)))
        new_deaths = max(0, int(new_cases * 0.02))
        new_recovered = max(0, int(new_cases * 0.85))
        confirmed += new_cases
        deaths += new_deaths
        recovered += new_recovered

        records.append({
            "date": date.strftime("%Y-%m-%d"),
            "confirmed": confirmed,
            "deaths": deaths,
            "recovered": recovered,
            "new_cases": new_cases,
            "new_deaths": new_deaths,
            "new_recovered": new_recovered,
            "active": confirmed - deaths - recovered,
        })

    return pd.DataFrame(records)


@pytest.fixture
def sample_regional_data():
    """Generate sample regional data."""
    regions = [
        "Casablanca-Settat", "Rabat-Salé-Kénitra", "Marrakech-Safi",
        "Fès-Meknès", "Tanger-Tétouan-Al Hoceïma", "Souss-Massa",
    ]
    records = []
    for region in regions:
        records.append({
            "region": region,
            "confirmed": int(50000 + hash(region) % 20000),
            "deaths": int(1000 + hash(region) % 500),
            "recovered": int(45000 + hash(region) % 18000),
            "active": int(2000 + hash(region) % 1000),
            "population": int(3000000 + hash(region) % 4000000),
            "cases_per_100k": round(1500 + hash(region) % 500, 2),
        })
    return pd.DataFrame(records)


@pytest.fixture
def sample_raw_json(sample_historical_data, tmp_path):
    """Save sample data as raw JSON (Bronze input)."""
    data = {
        "historical": sample_historical_data.to_dict(orient="records"),
        "metadata": {
            "source": "test",
            "fetched_at": datetime.now().isoformat(),
            "country": "Morocco",
        },
    }
    path = tmp_path / "raw_data.json"
    with open(path, "w") as f:
        json.dump(data, f, default=str)
    return str(path)


@pytest.fixture
def tmp_data_dirs(tmp_path):
    """Create temporary data directories."""
    dirs = {}
    for layer in ["bronze", "silver", "gold"]:
        d = tmp_path / "data" / layer
        d.mkdir(parents=True, exist_ok=True)
        dirs[layer] = str(d)
    logs_dir = tmp_path / "logs" / "quality_reports"
    logs_dir.mkdir(parents=True, exist_ok=True)
    dirs["logs"] = str(tmp_path / "logs")
    return dirs


@pytest.fixture
def sample_config(tmp_data_dirs):
    """Generate test pipeline config."""
    return {
        "pipeline": {
            "name": "covid-morocco-test",
            "mode": "demo",
        },
        "api": {
            "primary": {"base_url": "https://disease.sh/v3/covid-19"},
            "rate_limit": {"requests_per_minute": 60},
        },
        "data": {
            "bronze": {"path": tmp_data_dirs["bronze"], "format": "json"},
            "silver": {"path": tmp_data_dirs["silver"], "format": "parquet"},
            "gold": {"path": tmp_data_dirs["gold"], "format": "parquet"},
        },
        "quality": {
            "anomaly_detection": {"z_score_threshold": 3.0},
            "max_null_percentage": 5,
            "freshness_hours": 48,
        },
        "morocco": {
            "population": 37076584,
            "regions": {
                "Casablanca-Settat": 7210000,
                "Rabat-Salé-Kénitra": 4770000,
            },
        },
    }
