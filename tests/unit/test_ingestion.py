"""Unit tests for data ingestion module."""
import os
import json
import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from datetime import datetime


class TestDataFetcher:
    """Tests for DataFetcher class."""

    def test_generate_sample_data_structure(self):
        """Sample data should have required keys and valid structure."""
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher()
        data = fetcher.generate_sample_data()

        assert "historical" in data
        assert isinstance(data["historical"], list)
        assert len(data["historical"]) > 100

    def test_generate_sample_data_fields(self):
        """Each record should have required fields."""
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher()
        data = fetcher.generate_sample_data()
        record = data["historical"][50]

        required_fields = ["date", "confirmed", "deaths", "recovered", "new_cases", "new_deaths"]
        for field in required_fields:
            assert field in record, f"Missing field: {field}"

    def test_sample_data_monotonic_confirmed(self):
        """Cumulative confirmed cases should be non-decreasing."""
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher()
        data = fetcher.generate_sample_data()
        confirmed_values = [r["confirmed"] for r in data["historical"]]

        for i in range(1, len(confirmed_values)):
            assert confirmed_values[i] >= confirmed_values[i - 1]

    def test_sample_data_non_negative(self):
        """All numeric values should be non-negative."""
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher()
        data = fetcher.generate_sample_data()

        for record in data["historical"]:
            for key in ["confirmed", "deaths", "recovered", "new_cases", "new_deaths"]:
                assert record[key] >= 0

    def test_sample_data_deaths_less_than_confirmed(self):
        """Deaths should never exceed confirmed cases."""
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher()
        data = fetcher.generate_sample_data()

        for record in data["historical"]:
            assert record["deaths"] <= record["confirmed"]

    def test_save_raw_data(self, tmp_path):
        """Raw data should be saved as valid JSON."""
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher()
        data = fetcher.generate_sample_data()
        save_path = str(tmp_path / "raw_data.json")
        fetcher.save_raw_data(data, save_path)

        assert os.path.exists(save_path)
        with open(save_path, "r") as f:
            loaded = json.load(f)
        assert "historical" in loaded


class TestAPIClient:
    """Tests for CovidAPIClient class."""

    def test_client_initialization(self):
        """Client should initialize with default settings."""
        from src.ingestion.api_client import CovidAPIClient

        client = CovidAPIClient()
        assert client.base_url is not None
        assert client.rate_limit > 0

    def test_normalize_response(self):
        """API responses should be normalized to standard schema."""
        from src.ingestion.api_client import CovidAPIClient

        client = CovidAPIClient()
        raw_response = {
            "country": "Morocco",
            "timeline": {
                "cases": {"1/1/24": 1000, "1/2/24": 1050},
                "deaths": {"1/1/24": 50, "1/2/24": 52},
                "recovered": {"1/1/24": 900, "1/2/24": 940},
            },
        }
        normalized = client.normalize_historical(raw_response)

        assert isinstance(normalized, list)
        assert len(normalized) == 2
        assert "date" in normalized[0]
        assert "confirmed" in normalized[0]
