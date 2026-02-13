"""
Unit tests for the processing layers (Bronze, Silver, Gold).
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch


# ==========================================
# Fixtures
# ==========================================

@pytest.fixture
def sample_config():
    return {
        "morocco": {
            "population": 37076584,
            "regions": [
                {"name": "Casablanca-Settat", "population": 7210000},
                {"name": "Rabat-Salé-Kénitra", "population": 4580000},
            ],
        },
        "data_layers": {
            "bronze": {"path": "/tmp/test_bronze", "format": "json"},
            "silver": {"path": "/tmp/test_silver", "format": "parquet"},
            "gold": {"path": "/tmp/test_gold", "format": "parquet"},
        },
        "quality": {"anomaly_detection": {"z_score_threshold": 3.0}},
    }


@pytest.fixture
def sample_datasets():
    """Create sample ingested datasets."""
    dates = pd.date_range("2024-01-01", periods=30, freq="D")
    records = []
    cumulative = 0
    for i, date in enumerate(dates):
        new_cases = max(0, int(100 + 50 * np.sin(i / 5) + np.random.normal(0, 10)))
        cumulative += new_cases
        records.append({
            "date": date.strftime("%Y-%m-%d"),
            "country": "Morocco",
            "confirmed": cumulative,
            "deaths": int(cumulative * 0.02),
            "recovered": int(cumulative * 0.85),
            "active": int(cumulative * 0.13),
            "new_cases": new_cases,
            "new_deaths": max(0, int(new_cases * 0.02)),
            "new_recovered": max(0, int(new_cases * 0.85)),
            "tests": int(cumulative * 10),
            "source": "test",
            "fetched_at": datetime.now().isoformat(),
        })
    return {
        "current": records[-1],
        "historical": records,
        "vaccines": [],
        "regional": [],
    }


# ==========================================
# Bronze Layer Tests
# ==========================================

class TestBronzeLayer:
    def test_bronze_process_creates_dataframe(self, sample_config, sample_datasets):
        from src.processing.bronze_layer import BronzeLayer
        
        bronze = BronzeLayer(sample_config, spark=None)
        result = bronze.process(sample_datasets)
        
        assert "historical" in result
        assert isinstance(result["historical"], pd.DataFrame)
        assert len(result["historical"]) > 0

    def test_bronze_adds_metadata_columns(self, sample_config, sample_datasets):
        from src.processing.bronze_layer import BronzeLayer
        
        bronze = BronzeLayer(sample_config, spark=None)
        result = bronze.process(sample_datasets)
        
        df = result["historical"]
        assert "_ingested_at" in df.columns
        assert "_source_system" in df.columns
        assert "_batch_id" in df.columns

    def test_bronze_preserves_raw_data(self, sample_config, sample_datasets):
        from src.processing.bronze_layer import BronzeLayer
        
        bronze = BronzeLayer(sample_config, spark=None)
        result = bronze.process(sample_datasets)
        
        df = result["historical"]
        assert "date" in df.columns
        assert "confirmed" in df.columns
        assert "deaths" in df.columns
        assert len(df) == len(sample_datasets["historical"])

    def test_bronze_handles_empty_datasets(self, sample_config):
        from src.processing.bronze_layer import BronzeLayer
        
        bronze = BronzeLayer(sample_config, spark=None)
        result = bronze.process({"historical": [], "vaccines": [], "regional": []})
        
        assert isinstance(result, dict)


# ==========================================
# Silver Layer Tests
# ==========================================

class TestSilverLayer:
    def _get_bronze_data(self, sample_config, sample_datasets):
        from src.processing.bronze_layer import BronzeLayer
        bronze = BronzeLayer(sample_config, spark=None)
        return bronze.process(sample_datasets)

    def test_silver_computes_kpis(self, sample_config, sample_datasets):
        from src.processing.silver_layer import SilverLayer
        
        bronze_data = self._get_bronze_data(sample_config, sample_datasets)
        silver = SilverLayer(sample_config, spark=None)
        result = silver.process(bronze_data)
        
        df = result["historical"]
        # Check core KPIs exist
        kpi_columns = [
            "mortality_rate", "recovery_rate", "daily_growth_rate",
            "rolling_avg_7d", "cases_per_100k",
        ]
        for col in kpi_columns:
            assert col in df.columns, f"Missing KPI: {col}"

    def test_silver_handles_null_values(self, sample_config, sample_datasets):
        from src.processing.silver_layer import SilverLayer
        
        # Inject some nulls
        sample_datasets["historical"][5]["new_cases"] = None
        sample_datasets["historical"][10]["confirmed"] = None
        
        bronze_data = self._get_bronze_data(sample_config, sample_datasets)
        silver = SilverLayer(sample_config, spark=None)
        result = silver.process(bronze_data)
        
        # Should handle nulls without crashing
        assert "historical" in result
        assert len(result["historical"]) > 0

    def test_silver_date_sorting(self, sample_config, sample_datasets):
        from src.processing.silver_layer import SilverLayer
        
        bronze_data = self._get_bronze_data(sample_config, sample_datasets)
        silver = SilverLayer(sample_config, spark=None)
        result = silver.process(bronze_data)
        
        df = result["historical"]
        dates = pd.to_datetime(df["date"])
        assert dates.is_monotonic_increasing


# ==========================================
# Gold Layer Tests
# ==========================================

class TestGoldLayer:
    def _get_silver_data(self, sample_config, sample_datasets):
        from src.processing.bronze_layer import BronzeLayer
        from src.processing.silver_layer import SilverLayer
        
        bronze = BronzeLayer(sample_config, spark=None)
        bronze_data = bronze.process(sample_datasets)
        silver = SilverLayer(sample_config, spark=None)
        return silver.process(bronze_data)

    def test_gold_produces_daily_summary(self, sample_config, sample_datasets):
        from src.processing.gold_layer import GoldLayer
        
        silver_data = self._get_silver_data(sample_config, sample_datasets)
        gold = GoldLayer(sample_config, spark=None)
        result = gold.process(silver_data)
        
        assert "daily_summary" in result
        assert isinstance(result["daily_summary"], pd.DataFrame)
        assert len(result["daily_summary"]) > 0

    def test_gold_produces_monthly_summary(self, sample_config, sample_datasets):
        from src.processing.gold_layer import GoldLayer
        
        silver_data = self._get_silver_data(sample_config, sample_datasets)
        gold = GoldLayer(sample_config, spark=None)
        result = gold.process(silver_data)
        
        assert "monthly_summary" in result

    def test_gold_produces_kpi_snapshot(self, sample_config, sample_datasets):
        from src.processing.gold_layer import GoldLayer
        
        silver_data = self._get_silver_data(sample_config, sample_datasets)
        gold = GoldLayer(sample_config, spark=None)
        result = gold.process(silver_data)
        
        assert "kpi_snapshot" in result
        kpi = result["kpi_snapshot"]
        assert len(kpi) >= 1  # At least one snapshot row

    def test_gold_wave_analysis(self, sample_config, sample_datasets):
        from src.processing.gold_layer import GoldLayer
        
        silver_data = self._get_silver_data(sample_config, sample_datasets)
        gold = GoldLayer(sample_config, spark=None)
        result = gold.process(silver_data)
        
        assert "wave_analysis" in result
