"""
Integration tests for the full COVID-19 Morocco pipeline.
Tests end-to-end execution in demo mode.
"""

import pytest
import os
import tempfile
import shutil
from pathlib import Path


@pytest.fixture
def temp_project_dir():
    """Create a temporary project directory for testing."""
    temp_dir = tempfile.mkdtemp(prefix="covid_test_")
    for subdir in ["data/raw", "data/processed", "data/delta",
                    "logs", "dashboards/generated"]:
        os.makedirs(os.path.join(temp_dir, subdir), exist_ok=True)
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def test_config():
    """Full pipeline config for integration testing."""
    return {
        "api": {
            "base_url": "https://disease.sh/v3/covid-19",
            "timeout": 10,
            "retry": {"max_retries": 1, "backoff_factor": 1},
            "rate_limit": {"requests_per_minute": 60},
        },
        "database": {
            "host": "localhost",
            "port": 5432,
            "name": "covid_test",
            "user": "test",
            "password": "test",
            "pool_size": 2,
            "sqlite_fallback": {
                "path": os.path.join(tempfile.gettempdir(), "integration_test.db"),
            },
        },
        "data_layers": {
            "bronze": {"path": os.path.join(tempfile.gettempdir(), "test_bronze"), "format": "json", "retention_days": 90},
            "silver": {"path": os.path.join(tempfile.gettempdir(), "test_silver"), "format": "parquet", "retention_days": 365},
            "gold": {"path": os.path.join(tempfile.gettempdir(), "test_gold"), "format": "parquet"},
        },
        "quality": {
            "anomaly_detection": {
                "z_score_threshold": 3.0,
                "iqr_multiplier": 1.5,
                "spike_multiplier": 5.0,
            },
            "min_records": 10,
            "max_null_percentage": 5.0,
            "freshness_hours": 999999,  # Relaxed for testing
        },
        "morocco": {
            "population": 37076584,
            "regions": [
                {"name": "Casablanca-Settat", "population": 7210000},
                {"name": "Rabat-Salé-Kénitra", "population": 4580000},
                {"name": "Tanger-Tétouan-Al Hoceïma", "population": 3828000},
                {"name": "Fès-Meknès", "population": 4236000},
                {"name": "Marrakech-Safi", "population": 4745000},
            ],
        },
        "dashboards": {
            "output_path": os.path.join(tempfile.gettempdir(), "test_dashboards"),
            "theme": "plotly_white",
        },
    }


class TestPipelineEndToEnd:
    """End-to-end pipeline tests in demo mode."""

    def test_full_demo_pipeline(self, test_config):
        """Test complete pipeline execution in demo mode."""
        from src.main import run_pipeline
        
        # Monkey-patch the config loading to use our test config
        import src.main as main_module
        original_load = main_module.load_config
        main_module.load_config = lambda *args, **kwargs: test_config
        
        try:
            report = run_pipeline(mode="demo", config_path=None)
            
            assert report["status"] == "success", f"Pipeline failed: {report.get('error')}"
            assert report["total_duration"] > 0
            assert "stages" in report
            
            # Verify all stages completed
            expected_stages = [
                "ingestion", "bronze", "quality", "silver", "gold", "database",
            ]
            for stage in expected_stages:
                assert stage in report["stages"], f"Stage '{stage}' missing"
                assert report["stages"][stage]["status"] in ("success", "warning")
        finally:
            main_module.load_config = original_load

    def test_ingestion_stage(self, test_config):
        """Test data ingestion produces valid output."""
        from src.ingestion.data_fetcher import DataFetcher
        
        fetcher = DataFetcher(test_config)
        datasets = fetcher.fetch_all(mode="demo")
        
        assert "historical" in datasets
        assert len(datasets["historical"]) > 100  # Should generate substantial data
        assert "current" in datasets
        assert "vaccines" in datasets

    def test_bronze_silver_gold_chain(self, test_config):
        """Test the full Bronze → Silver → Gold processing chain."""
        from src.ingestion.data_fetcher import DataFetcher
        from src.processing.bronze_layer import BronzeLayer
        from src.processing.silver_layer import SilverLayer
        from src.processing.gold_layer import GoldLayer
        
        # Ingest
        fetcher = DataFetcher(test_config)
        datasets = fetcher.fetch_all(mode="demo")
        
        # Bronze
        bronze = BronzeLayer(test_config, spark=None)
        bronze_data = bronze.process(datasets)
        assert "historical" in bronze_data
        
        # Silver
        silver = SilverLayer(test_config, spark=None)
        silver_data = silver.process(bronze_data)
        assert "historical" in silver_data
        
        # Gold
        gold = GoldLayer(test_config, spark=None)
        gold_data = gold.process(silver_data)
        
        expected_tables = ["daily_summary", "monthly_summary", "kpi_snapshot"]
        for table in expected_tables:
            assert table in gold_data, f"Gold table '{table}' missing"
            assert len(gold_data[table]) > 0

    def test_quality_checks_pass(self, test_config):
        """Test quality framework runs without critical failures."""
        from src.ingestion.data_fetcher import DataFetcher
        from src.processing.bronze_layer import BronzeLayer
        from src.quality.quality_checks import DataQualityFramework
        
        fetcher = DataFetcher(test_config)
        datasets = fetcher.fetch_all(mode="demo")
        
        bronze = BronzeLayer(test_config, spark=None)
        bronze_data = bronze.process(datasets)
        
        quality = DataQualityFramework(test_config)
        report = quality.run_all_checks(bronze_data, layer="bronze")
        
        assert "summary" in report
        assert report["overall_passed"] is True

    def test_database_load(self, test_config):
        """Test loading Gold data into SQLite."""
        from src.ingestion.data_fetcher import DataFetcher
        from src.processing.bronze_layer import BronzeLayer
        from src.processing.silver_layer import SilverLayer
        from src.processing.gold_layer import GoldLayer
        from src.database.loader import DatabaseLoader
        
        fetcher = DataFetcher(test_config)
        datasets = fetcher.fetch_all(mode="demo")
        
        bronze = BronzeLayer(test_config, spark=None)
        silver = SilverLayer(test_config, spark=None)
        gold = GoldLayer(test_config, spark=None)
        
        bronze_data = bronze.process(datasets)
        silver_data = silver.process(bronze_data)
        gold_data = gold.process(silver_data)
        
        loader = DatabaseLoader(test_config, use_sqlite=True)
        results = loader.load_all(gold_data)
        
        total_rows = sum(results.values())
        assert total_rows > 0
        loader.close()


@pytest.fixture(autouse=True)
def cleanup():
    """Cleanup test artifacts."""
    yield
    for f in ["integration_test.db"]:
        path = os.path.join(tempfile.gettempdir(), f)
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
    for d in ["test_bronze", "test_silver", "test_gold", "test_dashboards"]:
        path = os.path.join(tempfile.gettempdir(), d)
        if os.path.exists(path):
            shutil.rmtree(path, ignore_errors=True)
