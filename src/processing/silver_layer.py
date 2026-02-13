"""
Silver Layer (Cleaned & Transformed Data)
==========================================
Applies data cleaning, deduplication, type casting,
missing value handling, and derived metric computation.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from src.utils.logger import PipelineLogger
from src.utils.helpers import (
    ensure_directory, calculate_growth_rate, calculate_doubling_time, safe_divide
)


class SilverLayer:
    """
    Silver layer processor - clean, validated, enriched data.
    """
    
    def __init__(self, config: Dict[str, Any], spark=None):
        self.config = config
        self.spark = spark
        self.logger = PipelineLogger("processing.silver", stage="SILVER")
        
        data_config = config.get("data_layers", {}).get("silver", {})
        self.output_path = data_config.get("path", "data/processed")
        self.population = config.get("morocco", {}).get("population", 37076584)
        ensure_directory(self.output_path)
    
    def process(self, bronze_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process Bronze data into Silver layer.
        
        Args:
            bronze_data: Dictionary of Bronze layer DataFrames.
        
        Returns:
            Dictionary of Silver layer DataFrames.
        """
        self.logger.info("Processing Silver layer...")
        results = {}
        
        # Process historical data
        if "historical" in bronze_data:
            results["historical"] = self._process_historical(bronze_data["historical"])
        
        # Process regional data
        if "regional" in bronze_data:
            results["regional"] = self._process_regional(bronze_data["regional"])
        
        # Process vaccine data
        if "vaccines" in bronze_data:
            results["vaccines"] = self._process_vaccines(bronze_data["vaccines"])
        
        self.logger.success("Silver layer processing complete")
        return results
    
    def _process_historical(self, df) -> pd.DataFrame:
        """Clean and enrich historical data."""
        self.logger.info("Cleaning historical data...")
        
        # Convert to Pandas if Spark DataFrame
        if self.spark and hasattr(df, "toPandas"):
            df = df.toPandas()
        
        df = df.copy()
        
        # 1. Data type casting
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        numeric_cols = [
            "confirmed", "deaths", "recovered", "active",
            "new_cases", "new_deaths", "new_recovered"
        ]
        numeric_cols = [c for c in numeric_cols if c in df.columns]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
        
        # 2. Remove duplicates
        initial_len = len(df)
        df = df.drop_duplicates(subset=["date"], keep="last")
        duplicates_removed = initial_len - len(df)
        if duplicates_removed > 0:
            self.logger.warning(f"Removed {duplicates_removed} duplicate records")
        
        # 3. Sort by date
        df = df.sort_values("date").reset_index(drop=True)
        
        # 4. Handle negative values (data corrections from source)
        for col in ["new_cases", "new_deaths", "new_recovered"]:
            if col in df.columns:
                negative_count = (df[col] < 0).sum()
                if negative_count > 0:
                    self.logger.warning(f"Corrected {negative_count} negative values in {col}")
                    df[col] = df[col].clip(lower=0)
        
        # 5. Interpolate missing dates
        if len(df) > 0:
            full_range = pd.date_range(start=df["date"].min(), end=df["date"].max(), freq="D")
            df = df.set_index("date").reindex(full_range).reset_index()
            df = df.rename(columns={"index": "date"})
            df[numeric_cols] = df[numeric_cols].interpolate(method="linear").fillna(0)
            df["country"] = df["country"].fillna("Morocco")
            if "country_code" in df.columns:
                df["country_code"] = df["country_code"].fillna("MA")
        
        # 6. Compute derived metrics
        df = self._compute_kpis(df)
        
        # 7. Add processing metadata
        df["_processed_at"] = datetime.now().isoformat()
        df["_layer"] = "silver"
        
        # Save
        output_file = Path(self.output_path) / "historical_clean.parquet"
        try:
            df.to_parquet(output_file, index=False)
        except ImportError:
            pass  # pyarrow not available
        
        csv_file = Path(self.output_path) / "historical_clean.csv"
        df.to_csv(csv_file, index=False)
        
        self.logger.success(f"Historical Silver: {len(df)} records, {len(df.columns)} columns")
        self.logger.metric("silver_historical_records", len(df))
        
        return df
    
    def _compute_kpis(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute all 15 KPIs."""
        self.logger.info("Computing KPIs...")
        
        # KPI 1: Total Confirmed (already in data)
        
        # KPI 2: Daily New Cases (already in data)
        
        # KPI 3: 7-Day Rolling Average
        df["seven_day_avg_cases"] = (
            df["new_cases"].rolling(window=7, min_periods=1).mean().round(2)
        )
        df["seven_day_avg_deaths"] = (
            df["new_deaths"].rolling(window=7, min_periods=1).mean().round(2)
        )
        
        # KPI 4: Total Deaths (already in data)
        
        # KPI 5: Mortality Rate (%)
        df["mortality_rate"] = (
            df.apply(
                lambda r: safe_divide(r["deaths"], r["confirmed"]) * 100, axis=1
            ).round(4)
        )
        
        # KPI 6: Recovery Rate (%)
        df["recovery_rate"] = (
            df.apply(
                lambda r: safe_divide(r["recovered"], r["confirmed"]) * 100, axis=1
            ).round(4)
        )
        
        # KPI 7: Active Cases (already in data)
        
        # KPI 8: Daily Growth Rate (%)
        df["daily_growth_rate"] = (
            df["confirmed"].pct_change().fillna(0) * 100
        ).round(4)
        
        # KPI 9: Doubling Time (days) - using 7-day average growth
        df["growth_rate_7d"] = (
            df["daily_growth_rate"].rolling(window=7, min_periods=1).mean()
        )
        df["doubling_time"] = df["growth_rate_7d"].apply(
            lambda x: calculate_doubling_time(x) if x > 0 else None
        )
        
        # KPI 10: Cases per 100K Population
        df["cases_per_100k"] = (
            (df["confirmed"] / self.population * 100_000).round(2)
        )
        
        # KPI 11: Deaths per 100K Population
        df["deaths_per_100k"] = (
            (df["deaths"] / self.population * 100_000).round(2)
        )
        
        # KPI 12: Regional Hotspot Index (computed in regional processing)
        
        # KPI 13: Testing Positivity Rate (if tests data available)
        if "tests" in df.columns:
            df["new_tests"] = df["tests"].diff().fillna(0).clip(lower=0)
            df["positivity_rate"] = (
                df.apply(
                    lambda r: safe_divide(r["new_cases"], r["new_tests"]) * 100
                    if r["new_tests"] > 0 else 0,
                    axis=1,
                ).round(4)
            )
        else:
            df["positivity_rate"] = 0.0
        
        # KPI 14: Weekly Trend Direction
        df["weekly_change"] = df["seven_day_avg_cases"].diff(periods=7)
        df["weekly_trend"] = df["weekly_change"].apply(
            lambda x: "increasing" if x > 10
            else ("decreasing" if x < -10 else "stable")
        )
        
        # KPI 15: Peak Detection
        df["is_peak"] = False
        if len(df) > 14:
            rolling_max = df["seven_day_avg_cases"].rolling(
                window=14, center=True, min_periods=7
            ).max()
            df["is_peak"] = (
                (df["seven_day_avg_cases"] == rolling_max) &
                (df["seven_day_avg_cases"] > df["seven_day_avg_cases"].quantile(0.75))
            )
        
        return df
    
    def _process_regional(self, df) -> pd.DataFrame:
        """Clean and enrich regional data."""
        self.logger.info("Cleaning regional data...")
        
        if self.spark and hasattr(df, "toPandas"):
            df = df.toPandas()
        
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        
        # Compute regional hotspot index (KPI 12)
        # Composite score: new_cases_per_100k * 0.6 + growth_rate * 0.4
        df["cases_per_100k_regional"] = (
            df.apply(
                lambda r: safe_divide(r["new_cases"], r.get("region_population", 1)) * 100_000,
                axis=1,
            ).round(2)
        )
        
        # Growth rate by region
        df = df.sort_values(["region", "date"])
        df["regional_growth_rate"] = df.groupby("region")["confirmed"].pct_change().fillna(0) * 100
        
        # Hotspot index
        df["hotspot_index"] = (
            df["cases_per_100k_regional"] * 0.6 +
            df["regional_growth_rate"].clip(0, 100) * 0.4
        ).round(2)
        
        df["_processed_at"] = datetime.now().isoformat()
        df["_layer"] = "silver"
        
        # Save
        output_file = Path(self.output_path) / "regional_clean.parquet"
        try:
            df.to_parquet(output_file, index=False)
        except ImportError:
            pass  # pyarrow not available
        
        self.logger.success(f"Regional Silver: {len(df)} records")
        return df
    
    def _process_vaccines(self, df) -> pd.DataFrame:
        """Clean and enrich vaccine data."""
        self.logger.info("Cleaning vaccine data...")
        
        if self.spark and hasattr(df, "toPandas"):
            df = df.toPandas()
        
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        
        # Compute vaccination rate
        df["vaccination_rate"] = (
            (df["total_vaccinations"] / self.population * 100).round(2)
        )
        
        # 7-day average daily vaccinations
        df = df.sort_values("date")
        df["daily_vax_7d_avg"] = (
            df["daily_vaccinations"].rolling(window=7, min_periods=1).mean().round(0)
        )
        
        df["_processed_at"] = datetime.now().isoformat()
        df["_layer"] = "silver"
        
        # Save
        output_file = Path(self.output_path) / "vaccines_clean.parquet"
        try:
            df.to_parquet(output_file, index=False)
        except ImportError:
            pass  # pyarrow not available
        
        self.logger.success(f"Vaccine Silver: {len(df)} records")
        return df
