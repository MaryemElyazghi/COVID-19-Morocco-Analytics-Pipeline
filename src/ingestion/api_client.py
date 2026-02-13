"""
COVID-19 API Client
====================
Handles data fetching from multiple COVID-19 data sources
with retry logic, rate limiting, and error handling.
Simulates Azure Data Factory linked service behavior.
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.utils.logger import PipelineLogger
from src.utils.helpers import retry_with_backoff, ensure_directory


class CovidAPIClient:
    """
    Client for fetching COVID-19 data from public APIs.
    Simulates Azure Data Factory's Copy Activity behavior.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the API client.
        
        Args:
            config: API configuration dictionary from pipeline_config.yaml
        """
        self.config = config
        self.logger = PipelineLogger("ingestion.api_client", stage="INGESTION")
        
        # Primary API config
        primary = config.get("primary", {})
        self.base_url = primary.get("base_url", "https://disease.sh/v3/covid-19")
        self.country = primary.get("country", "morocco")
        self.timeout = primary.get("timeout", 30)
        self.max_retries = primary.get("retries", 3)
        self.backoff_factor = primary.get("backoff_factor", 2)
        self.rate_limit = primary.get("rate_limit_per_minute", 60)
        
        # Setup session with retry strategy
        self.session = self._create_session()
        
        # Rate limiting
        self._last_request_time = 0
        self._min_interval = 60.0 / self.rate_limit
        
        # Request metrics
        self._request_count = 0
        self._error_count = 0

    def _create_session(self) -> requests.Session:
        """Create a requests session with retry configuration."""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=self.backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        session.headers.update({
            "User-Agent": "COVID19-Morocco-Pipeline/1.0",
            "Accept": "application/json",
        })
        
        return session

    def _rate_limit_wait(self):
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.time()

    def check_health(self) -> bool:
        """
        Check if the API is accessible.
        
        Returns:
            True if API is healthy, False otherwise.
        """
        try:
            self.logger.info("Checking API health...")
            response = self.session.get(
                f"{self.base_url}/all",
                timeout=10
            )
            is_healthy = response.status_code == 200
            if is_healthy:
                self.logger.success("API health check passed")
            else:
                self.logger.warning(f"API returned status {response.status_code}")
            return is_healthy
        except Exception as e:
            self.logger.error(f"API health check failed: {e}")
            return False

    @retry_with_backoff(max_retries=3, backoff_factor=2, exceptions=(requests.RequestException,))
    def fetch_current_data(self) -> Dict[str, Any]:
        """
        Fetch current COVID-19 data for Morocco.
        
        Returns:
            Dictionary with current COVID-19 statistics.
        """
        self._rate_limit_wait()
        self.logger.info(f"Fetching current data for {self.country}...")
        
        url = f"{self.base_url}/countries/{self.country}"
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        
        data = response.json()
        self._request_count += 1
        
        self.logger.success(
            f"Fetched current data: {data.get('cases', 0):,} total cases"
        )
        
        return self._normalize_current_data(data)

    @retry_with_backoff(max_retries=3, backoff_factor=2, exceptions=(requests.RequestException,))
    def fetch_historical_data(self, days: int = 0) -> List[Dict[str, Any]]:
        """
        Fetch historical COVID-19 data for Morocco.
        
        Args:
            days: Number of days of history. 0 = all available data.
        
        Returns:
            List of daily records.
        """
        self._rate_limit_wait()
        
        last_days = "all" if days == 0 else str(days)
        self.logger.info(f"Fetching historical data (last {last_days} days)...")
        
        url = f"{self.base_url}/historical/{self.country}?lastdays={last_days}"
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        
        data = response.json()
        self._request_count += 1
        
        records = self._normalize_historical_data(data)
        self.logger.success(f"Fetched {len(records)} historical records")
        
        return records

    @retry_with_backoff(max_retries=3, backoff_factor=2, exceptions=(requests.RequestException,))
    def fetch_vaccine_data(self) -> List[Dict[str, Any]]:
        """
        Fetch vaccination data for Morocco.
        
        Returns:
            List of vaccination records.
        """
        self._rate_limit_wait()
        self.logger.info("Fetching vaccination data...")
        
        url = f"{self.base_url}/vaccine/coverage/countries/{self.country}?lastdays=all&fullData=true"
        
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            self._request_count += 1
            
            records = self._normalize_vaccine_data(data)
            self.logger.success(f"Fetched {len(records)} vaccination records")
            return records
        except Exception as e:
            self.logger.warning(f"Vaccine data not available: {e}")
            return []

    def _normalize_current_data(self, raw: Dict) -> Dict[str, Any]:
        """Normalize current data into standard schema."""
        return {
            "date": datetime.fromtimestamp(raw.get("updated", 0) / 1000).strftime("%Y-%m-%d"),
            "country": raw.get("country", "Morocco"),
            "country_code": raw.get("countryInfo", {}).get("iso2", "MA"),
            "confirmed": raw.get("cases", 0),
            "deaths": raw.get("deaths", 0),
            "recovered": raw.get("recovered", 0),
            "active": raw.get("active", 0),
            "critical": raw.get("critical", 0),
            "new_cases": raw.get("todayCases", 0),
            "new_deaths": raw.get("todayDeaths", 0),
            "new_recovered": raw.get("todayRecovered", 0),
            "cases_per_million": raw.get("casesPerOneMillion", 0),
            "deaths_per_million": raw.get("deathsPerOneMillion", 0),
            "tests": raw.get("tests", 0),
            "tests_per_million": raw.get("testsPerOneMillion", 0),
            "population": raw.get("population", 0),
            "continent": raw.get("continent", "Africa"),
            "fetched_at": datetime.now().isoformat(),
            "source": "disease.sh",
        }

    def _normalize_historical_data(self, raw: Dict) -> List[Dict[str, Any]]:
        """Normalize historical timeline data into list of daily records."""
        records = []
        
        timeline = raw.get("timeline", {})
        cases = timeline.get("cases", {})
        deaths = timeline.get("deaths", {})
        recovered = timeline.get("recovered", {})
        
        # Sort dates chronologically
        all_dates = sorted(set(list(cases.keys()) + list(deaths.keys())))
        
        prev_cases = 0
        prev_deaths = 0
        prev_recovered = 0
        
        for date_str in all_dates:
            total_cases = cases.get(date_str, prev_cases)
            total_deaths = deaths.get(date_str, prev_deaths)
            total_recovered = recovered.get(date_str, prev_recovered)
            
            # Parse date (format from API: M/D/YY)
            try:
                parsed_date = datetime.strptime(date_str, "%m/%d/%y")
                formatted_date = parsed_date.strftime("%Y-%m-%d")
            except ValueError:
                formatted_date = date_str
            
            record = {
                "date": formatted_date,
                "country": raw.get("country", "Morocco"),
                "country_code": "MA",
                "confirmed": total_cases,
                "deaths": total_deaths,
                "recovered": total_recovered,
                "active": total_cases - total_deaths - total_recovered,
                "new_cases": max(0, total_cases - prev_cases),
                "new_deaths": max(0, total_deaths - prev_deaths),
                "new_recovered": max(0, total_recovered - prev_recovered),
                "source": "disease.sh",
                "fetched_at": datetime.now().isoformat(),
            }
            
            records.append(record)
            
            prev_cases = total_cases
            prev_deaths = total_deaths
            prev_recovered = total_recovered
        
        return records

    def _normalize_vaccine_data(self, raw: Dict) -> List[Dict[str, Any]]:
        """Normalize vaccination data."""
        records = []
        timeline = raw.get("timeline", [])
        
        for entry in timeline:
            records.append({
                "date": entry.get("date", ""),
                "country": "Morocco",
                "total_vaccinations": entry.get("total", 0),
                "daily_vaccinations": entry.get("daily", 0),
                "source": "disease.sh",
                "fetched_at": datetime.now().isoformat(),
            })
        
        return records

    def save_raw_data(self, data: Any, filename: str,
                      output_dir: str = "data/raw") -> Path:
        """
        Save raw API response to Bronze layer.
        
        Args:
            data: Data to save.
            filename: Output filename.
            output_dir: Output directory path.
        
        Returns:
            Path to saved file.
        """
        output_path = ensure_directory(output_dir)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = output_path / f"{filename}_{timestamp}.json"
        
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2, default=str)
        
        self.logger.info(f"Saved raw data to {filepath}")
        return filepath

    def get_metrics(self) -> Dict[str, Any]:
        """Get API client metrics."""
        return {
            "total_requests": self._request_count,
            "total_errors": self._error_count,
            "success_rate": (
                (self._request_count - self._error_count) / max(self._request_count, 1) * 100
            ),
        }
