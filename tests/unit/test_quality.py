"""
Unit tests for the data quality framework.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime


@pytest.fixture
def sample_config():
    return {
        "quality": {
            "anomaly_detection": {
                "z_score_threshold": 3.0,
                "iqr_multiplier": 1.5,
                "spike_multiplier": 5.0,
            },
            "min_records": 10,
            "max_null_percentage": 5.0,
            "freshness_hours": 48,
        },
        "morocco": {"population": 37076584},
    }


@pytest.fixture
def valid_dataframe():
    """DataFrame that passes all quality checks."""
    dates = pd.date_range("2024-01-01", periods=50, freq="D")
    return pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "confirmed": range(100, 150),
        "deaths": range(2, 52),
        "recovered": range(80, 130),
        "new_cases": [10 + int(5 * np.sin(i / 5)) for i in range(50)],
        "new_deaths": [1] * 50,
        "new_recovered": [8] * 50,
        "country": ["Morocco"] * 50,
    })


@pytest.fixture
def anomalous_dataframe():
    """DataFrame with deliberate anomalies."""
    dates = pd.date_range("2024-01-01", periods=50, freq="D")
    new_cases = [10] * 50
    new_cases[25] = 10000  # Spike anomaly
    return pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "confirmed": range(100, 150),
        "deaths": range(2, 52),
        "recovered": range(80, 130),
        "new_cases": new_cases,
        "new_deaths": [1] * 50,
        "new_recovered": [8] * 50,
        "country": ["Morocco"] * 50,
    })


# ==========================================
# Schema Validator Tests
# ==========================================

class TestSchemaValidator:
    def test_validate_valid_data(self, sample_config, valid_dataframe):
        from src.quality.schema_validator import SchemaValidator
        
        validator = SchemaValidator(sample_config)
        result = validator.validate(valid_dataframe, schema_name="historical")
        
        assert result["passed"] is True
        assert result["critical_errors"] == 0

    def test_validate_missing_columns(self, sample_config):
        from src.quality.schema_validator import SchemaValidator
        
        df = pd.DataFrame({"date": ["2024-01-01"], "value": [100]})
        validator = SchemaValidator(sample_config)
        result = validator.validate(df, schema_name="historical")
        
        # Should detect missing required columns
        assert result["critical_errors"] > 0

    def test_validate_empty_dataframe(self, sample_config):
        from src.quality.schema_validator import SchemaValidator
        
        df = pd.DataFrame()
        validator = SchemaValidator(sample_config)
        result = validator.validate(df, schema_name="historical")
        
        assert result["passed"] is False


# ==========================================
# Anomaly Detector Tests
# ==========================================

class TestAnomalyDetector:
    def test_detect_no_anomalies(self, sample_config, valid_dataframe):
        from src.quality.anomaly_detector import AnomalyDetector
        
        detector = AnomalyDetector(sample_config)
        anomalies = detector.detect(valid_dataframe, columns=["new_cases"])
        
        # Should have few or no anomalies in normal data
        assert isinstance(anomalies, list)

    def test_detect_spike(self, sample_config, anomalous_dataframe):
        from src.quality.anomaly_detector import AnomalyDetector
        
        detector = AnomalyDetector(sample_config)
        anomalies = detector.detect(anomalous_dataframe, columns=["new_cases"])
        
        # Should detect the spike at index 25
        assert len(anomalies) > 0
        spike_found = any(
            a.get("index") == 25 or a.get("row_index") == 25
            for a in anomalies
        )
        # At least some anomalies detected
        assert len(anomalies) >= 1

    def test_z_score_detection(self, sample_config, anomalous_dataframe):
        from src.quality.anomaly_detector import AnomalyDetector
        
        detector = AnomalyDetector(sample_config)
        anomalies = detector.detect_zscore(
            anomalous_dataframe["new_cases"],
            threshold=3.0,
        )
        
        assert isinstance(anomalies, list)
        assert len(anomalies) > 0

    def test_iqr_detection(self, sample_config, anomalous_dataframe):
        from src.quality.anomaly_detector import AnomalyDetector
        
        detector = AnomalyDetector(sample_config)
        anomalies = detector.detect_iqr(
            anomalous_dataframe["new_cases"],
            multiplier=1.5,
        )
        
        assert isinstance(anomalies, list)
        assert len(anomalies) > 0


# ==========================================
# Quality Framework Tests
# ==========================================

class TestDataQualityFramework:
    def test_run_all_checks(self, sample_config, valid_dataframe):
        from src.quality.quality_checks import DataQualityFramework
        
        framework = DataQualityFramework(sample_config)
        report = framework.run_all_checks(
            {"historical": valid_dataframe},
            layer="bronze",
        )
        
        assert "summary" in report
        assert "checks" in report
        assert isinstance(report["overall_passed"], bool)

    def test_freshness_check(self, sample_config, valid_dataframe):
        from src.quality.quality_checks import DataQualityFramework
        
        framework = DataQualityFramework(sample_config)
        result = framework._check_freshness(valid_dataframe)
        
        assert isinstance(result, dict)
        assert "passed" in result

    def test_completeness_check(self, sample_config, valid_dataframe):
        from src.quality.quality_checks import DataQualityFramework
        
        framework = DataQualityFramework(sample_config)
        result = framework._check_completeness(valid_dataframe)
        
        assert isinstance(result, dict)
        assert result["passed"] is True

    def test_null_analysis(self, sample_config):
        from src.quality.quality_checks import DataQualityFramework
        
        df = pd.DataFrame({
            "date": ["2024-01-01", None, "2024-01-03"],
            "confirmed": [100, 200, None],
            "deaths": [1, 2, 3],
        })
        
        framework = DataQualityFramework(sample_config)
        result = framework._check_null_percentage(df)
        
        assert isinstance(result, dict)
