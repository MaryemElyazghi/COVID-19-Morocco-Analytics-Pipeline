"""
Unit tests for the database layer.
"""

import pytest
import pandas as pd
from datetime import datetime
from unittest.mock import MagicMock, patch
import os
import tempfile


@pytest.fixture
def sample_config():
    return {
        "database": {
            "host": "localhost",
            "port": 5432,
            "name": "covid_morocco_test",
            "user": "test_user",
            "password": "test_pass",
            "pool_size": 2,
            "sqlite_fallback": {
                "path": os.path.join(tempfile.gettempdir(), "test_covid.db"),
            },
        },
        "morocco": {"population": 37076584},
    }


@pytest.fixture
def sample_gold_data():
    """Sample Gold layer DataFrames for loading."""
    dates = pd.date_range("2024-01-01", periods=10, freq="D")
    return {
        "daily_summary": pd.DataFrame({
            "date": dates.strftime("%Y-%m-%d"),
            "confirmed": range(100, 110),
            "deaths": range(2, 12),
            "recovered": range(80, 90),
            "new_cases": [10] * 10,
            "new_deaths": [1] * 10,
            "mortality_rate": [2.0] * 10,
            "recovery_rate": [80.0] * 10,
            "rolling_avg_7d": [10.0] * 10,
            "active": [18] * 10,
            "daily_growth_rate": [1.5] * 10,
            "cases_per_100k": [0.027] * 10,
            "deaths_per_100k": [0.003] * 10,
        }),
        "kpi_snapshot": pd.DataFrame({
            "snapshot_date": [datetime.now().strftime("%Y-%m-%d")],
            "total_confirmed": [110],
            "total_deaths": [12],
            "total_recovered": [90],
            "mortality_rate": [2.0],
            "recovery_rate": [80.0],
        }),
    }


# ==========================================
# Database Connection Tests
# ==========================================

class TestDatabaseConnection:
    def test_sqlite_fallback(self, sample_config):
        """Test that SQLite fallback works when PostgreSQL is unavailable."""
        from src.database.connection import DatabaseConnection
        
        db = DatabaseConnection(sample_config, use_sqlite=True)
        assert db.use_sqlite is True
        assert db.engine is not None
        db.close()

    def test_sqlite_connection_test(self, sample_config):
        from src.database.connection import DatabaseConnection
        
        db = DatabaseConnection(sample_config, use_sqlite=True)
        assert db.test_connection() is True
        db.close()

    def test_execute_query(self, sample_config):
        from src.database.connection import DatabaseConnection
        
        db = DatabaseConnection(sample_config, use_sqlite=True)
        result = db.execute("SELECT 1 as test")
        rows = list(result)
        assert len(rows) == 1
        assert rows[0][0] == 1
        db.close()

    def test_context_manager(self, sample_config):
        from src.database.connection import DatabaseConnection
        
        db = DatabaseConnection(sample_config, use_sqlite=True)
        with db.get_connection() as conn:
            assert conn is not None
        db.close()


# ==========================================
# Database Models Tests
# ==========================================

class TestDatabaseModels:
    def test_create_tables(self, sample_config):
        from src.database.connection import DatabaseConnection
        from src.database.models import create_tables
        
        db = DatabaseConnection(sample_config, use_sqlite=True)
        create_tables(db)
        
        # Verify tables exist
        result = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
        tables = {row[0] for row in result}
        
        expected_tables = {
            "daily_covid_stats", "regional_stats", "vaccine_stats",
            "monthly_summary", "kpi_snapshot", "wave_analysis",
            "quality_log", "pipeline_runs",
        }
        
        for t in expected_tables:
            assert t in tables, f"Table '{t}' not created"
        
        db.close()


# ==========================================
# Database Loader Tests
# ==========================================

class TestDatabaseLoader:
    def test_loader_initialization(self, sample_config):
        from src.database.loader import DatabaseLoader
        
        loader = DatabaseLoader(sample_config, use_sqlite=True)
        assert loader is not None
        loader.close()

    def test_load_all(self, sample_config, sample_gold_data):
        from src.database.loader import DatabaseLoader
        
        loader = DatabaseLoader(sample_config, use_sqlite=True)
        results = loader.load_all(sample_gold_data)
        
        assert isinstance(results, dict)
        assert results.get("daily_covid_stats", 0) > 0
        assert results.get("kpi_snapshot", 0) > 0
        loader.close()

    def test_load_empty_data(self, sample_config):
        from src.database.loader import DatabaseLoader
        
        loader = DatabaseLoader(sample_config, use_sqlite=True)
        results = loader.load_all({"daily_summary": pd.DataFrame()})
        
        # Empty DataFrames should be skipped
        assert isinstance(results, dict)
        loader.close()

    def test_log_pipeline_run(self, sample_config):
        from src.database.loader import DatabaseLoader
        
        loader = DatabaseLoader(sample_config, use_sqlite=True)
        loader.log_pipeline_run(
            run_id="test_run_001",
            status="success",
            mode="demo",
            started_at=datetime.now(),
            records=100,
            duration=5.0,
        )
        
        # Verify the run was logged
        result = loader.db.execute(
            "SELECT * FROM pipeline_runs WHERE run_id = 'test_run_001'"
        )
        rows = list(result)
        assert len(rows) == 1
        loader.close()

    def test_log_quality_check(self, sample_config):
        from src.database.loader import DatabaseLoader
        
        loader = DatabaseLoader(sample_config, use_sqlite=True)
        loader.log_quality_check(
            check_name="schema_validation",
            dataset="historical",
            passed=True,
            details="All checks passed",
            severity="info",
        )
        
        result = loader.db.execute("SELECT * FROM quality_log")
        rows = list(result)
        assert len(rows) >= 1
        loader.close()

    def test_refresh_materialized_views_sqlite(self, sample_config):
        """In SQLite mode, refresh should be a no-op."""
        from src.database.loader import DatabaseLoader
        
        loader = DatabaseLoader(sample_config, use_sqlite=True)
        # Should not raise any errors
        loader.refresh_materialized_views()
        loader.close()


# ==========================================
# Cleanup
# ==========================================

@pytest.fixture(autouse=True)
def cleanup_test_db():
    """Remove test database after each test."""
    yield
    test_db = os.path.join(tempfile.gettempdir(), "test_covid.db")
    if os.path.exists(test_db):
        try:
            os.remove(test_db)
        except OSError:
            pass
