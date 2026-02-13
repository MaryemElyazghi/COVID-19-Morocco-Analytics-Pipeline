"""
Data Fetcher
=============
Orchestrates data fetching from multiple sources with fallback logic.
Includes sample data generation for offline/demo mode.
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.ingestion.api_client import CovidAPIClient
from src.utils.logger import PipelineLogger
from src.utils.helpers import ensure_directory


class DataFetcher:
    """
    Orchestrates data fetching with source prioritization and fallback.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.api_config = config.get("api", {})
        self.logger = PipelineLogger("ingestion.fetcher", stage="INGESTION")
        self.api_client = CovidAPIClient(self.api_config)
    
    def fetch_all(self, mode: str = "full") -> Dict[str, Any]:
        """
        Fetch all required data for the pipeline.
        
        Args:
            mode: 'full' for API fetch, 'demo' for sample data.
        
        Returns:
            Dictionary containing all fetched datasets.
        """
        self.logger.info(f"Starting data fetch (mode={mode})...")
        
        if mode == "demo":
            return self._generate_sample_data()
        
        datasets = {}
        
        # 1. Fetch current data
        try:
            datasets["current"] = self.api_client.fetch_current_data()
            self.logger.success("Current data fetched")
        except Exception as e:
            self.logger.warning(f"Current data fetch failed: {e}")
            datasets["current"] = None
        
        # 2. Fetch historical data
        try:
            datasets["historical"] = self.api_client.fetch_historical_data(days=0)
            self.logger.success(f"Historical data: {len(datasets['historical'])} records")
        except Exception as e:
            self.logger.warning(f"Historical data fetch failed: {e}, using fallback")
            datasets["historical"] = self._generate_sample_data()["historical"]
        
        # 3. Fetch vaccine data
        try:
            datasets["vaccines"] = self.api_client.fetch_vaccine_data()
            self.logger.success(f"Vaccine data: {len(datasets['vaccines'])} records")
        except Exception as e:
            self.logger.warning(f"Vaccine data not available: {e}")
            datasets["vaccines"] = []
        
        # 4. Generate regional breakdown (simulated - API doesn't provide this)
        datasets["regional"] = self._generate_regional_data(datasets.get("historical", []))
        
        # Save raw data
        self._save_all_raw(datasets)
        
        self.logger.success("All data fetched successfully")
        self.logger.metric("total_records", sum(
            len(v) if isinstance(v, list) else 1
            for v in datasets.values() if v
        ))
        
        return datasets
    
    def _generate_sample_data(self) -> Dict[str, Any]:
        """
        Generate realistic sample data for demo/offline mode.
        Based on actual Morocco COVID-19 patterns.
        """
        self.logger.info("Generating sample data for demo mode...")
        
        morocco_config = self.config.get("morocco", {})
        population = morocco_config.get("population", 37076584)
        regions = morocco_config.get("regions", [])
        
        # Generate historical data (Jan 2020 - Dec 2025)
        start_date = datetime(2020, 3, 2)  # First case in Morocco
        end_date = datetime(2025, 12, 31)
        
        records = []
        cumulative_cases = 0
        cumulative_deaths = 0
        cumulative_recovered = 0
        
        # Simulate wave patterns
        current_date = start_date
        day_num = 0
        
        while current_date <= end_date:
            # Simulate waves with sine pattern
            import math
            wave_factor = (
                max(0, math.sin(day_num / 60) * 500) +
                max(0, math.sin(day_num / 90 + 1) * 800) +
                max(0, math.sin(day_num / 120 + 2) * 300)
            )
            
            # Add randomness
            new_cases = max(0, int(wave_factor + random.gauss(0, wave_factor * 0.2 + 10)))
            
            # Gradually decrease after vaccination
            if day_num > 365:
                new_cases = int(new_cases * max(0.1, 1 - (day_num - 365) / 2000))
            
            new_deaths = max(0, int(new_cases * random.uniform(0.01, 0.03)))
            new_recovered = max(0, int(
                cumulative_cases * 0.02 + random.gauss(new_cases * 0.8, 20)
            ))
            
            cumulative_cases += new_cases
            cumulative_deaths += new_deaths
            cumulative_recovered = min(
                cumulative_cases - cumulative_deaths,
                cumulative_recovered + new_recovered
            )
            
            records.append({
                "date": current_date.strftime("%Y-%m-%d"),
                "country": "Morocco",
                "country_code": "MA",
                "confirmed": cumulative_cases,
                "deaths": cumulative_deaths,
                "recovered": cumulative_recovered,
                "active": cumulative_cases - cumulative_deaths - cumulative_recovered,
                "new_cases": new_cases,
                "new_deaths": new_deaths,
                "new_recovered": new_recovered,
                "tests": int(cumulative_cases * random.uniform(8, 12)),
                "source": "sample_data",
                "fetched_at": datetime.now().isoformat(),
            })
            
            current_date += timedelta(days=1)
            day_num += 1
        
        # Generate regional data
        regional = self._generate_regional_data(records)
        
        # Generate vaccine data
        vaccines = self._generate_vaccine_data(start_date, end_date, population)
        
        # Current summary
        last_record = records[-1]
        current = {
            **last_record,
            "cases_per_million": round(last_record["confirmed"] / population * 1_000_000, 2),
            "deaths_per_million": round(last_record["deaths"] / population * 1_000_000, 2),
            "tests_per_million": round(last_record.get("tests", 0) / population * 1_000_000, 2),
            "population": population,
            "continent": "Africa",
        }
        
        self.logger.success(f"Generated {len(records)} sample records")
        
        return {
            "current": current,
            "historical": records,
            "vaccines": vaccines,
            "regional": regional,
        }
    
    def _generate_regional_data(self, historical: List[Dict]) -> List[Dict]:
        """Generate simulated regional breakdown based on population distribution."""
        morocco_config = self.config.get("morocco", {})
        regions = morocco_config.get("regions", [])
        population = morocco_config.get("population", 37076584)
        
        if not regions or not historical:
            return []
        
        regional_records = []
        
        for record in historical[-30:]:  # Last 30 days only for regional
            for region in regions:
                region_pop = region.get("population", 1000000)
                pop_ratio = region_pop / population
                
                # Add some regional variation
                variation = random.uniform(0.7, 1.4)
                
                regional_records.append({
                    "date": record["date"],
                    "region": region["name"],
                    "region_population": region_pop,
                    "new_cases": max(0, int(record.get("new_cases", 0) * pop_ratio * variation)),
                    "new_deaths": max(0, int(record.get("new_deaths", 0) * pop_ratio * variation)),
                    "confirmed": int(record.get("confirmed", 0) * pop_ratio * variation),
                    "deaths": int(record.get("deaths", 0) * pop_ratio * variation),
                    "source": "simulated_regional",
                })
        
        return regional_records
    
    def _generate_vaccine_data(self, start: datetime, end: datetime,
                                population: int) -> List[Dict]:
        """Generate simulated vaccination data."""
        records = []
        vax_start = datetime(2021, 1, 28)  # Morocco started early
        current = vax_start
        total_vaccinated = 0
        
        while current <= end:
            # Ramp up then plateau
            days_since_start = (current - vax_start).days
            daily = int(min(
                200000,
                days_since_start * 500 * random.uniform(0.8, 1.2)
            ))
            
            if total_vaccinated > population * 0.7:
                daily = int(daily * 0.1)  # Slow down at high coverage
            
            total_vaccinated += daily
            total_vaccinated = min(total_vaccinated, int(population * 0.75))
            
            records.append({
                "date": current.strftime("%Y-%m-%d"),
                "country": "Morocco",
                "total_vaccinations": total_vaccinated,
                "daily_vaccinations": daily,
                "source": "sample_data",
                "fetched_at": datetime.now().isoformat(),
            })
            
            current += timedelta(days=1)
        
        return records
    
    def _save_all_raw(self, datasets: Dict[str, Any]):
        """Save all raw datasets to Bronze layer."""
        for name, data in datasets.items():
            if data:
                self.api_client.save_raw_data(data, f"morocco_{name}")
