"""
Gold Layer (Business Aggregations)
====================================
Produces pre-aggregated, business-ready datasets
optimized for Power BI consumption and dashboard KPIs.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from src.utils.logger import PipelineLogger
from src.utils.helpers import ensure_directory, safe_divide


class GoldLayer:
    """
    Gold layer processor - business-ready aggregations.
    """
    
    def __init__(self, config: Dict[str, Any], spark=None):
        self.config = config
        self.spark = spark
        self.logger = PipelineLogger("processing.gold", stage="GOLD")
        
        data_config = config.get("data_layers", {}).get("gold", {})
        self.output_path = data_config.get("path", "data/delta")
        self.population = config.get("morocco", {}).get("population", 37076584)
        ensure_directory(self.output_path)
    
    def process(self, silver_data: Dict[str, Any]) -> Dict[str, pd.DataFrame]:
        """
        Process Silver data into Gold layer aggregations.
        
        Args:
            silver_data: Dictionary of Silver layer DataFrames.
        
        Returns:
            Dictionary of Gold layer aggregated DataFrames.
        """
        self.logger.info("Processing Gold layer...")
        results = {}
        
        historical = silver_data.get("historical")
        regional = silver_data.get("regional")
        vaccines = silver_data.get("vaccines")
        
        if historical is not None:
            # Daily summary (fact table)
            results["daily_summary"] = self._create_daily_summary(historical)
            
            # Monthly aggregations
            results["monthly_summary"] = self._create_monthly_summary(historical)
            
            # Weekly aggregations
            results["weekly_summary"] = self._create_weekly_summary(historical)
            
            # KPI snapshot (latest values for dashboard cards)
            results["kpi_snapshot"] = self._create_kpi_snapshot(historical)
            
            # Wave analysis
            results["wave_analysis"] = self._create_wave_analysis(historical)
        
        if regional is not None:
            results["regional_summary"] = self._create_regional_summary(regional)
        
        if vaccines is not None:
            results["vaccine_summary"] = self._create_vaccine_summary(vaccines)
        
        # Save all gold tables
        self._save_all(results)
        
        self.logger.success(f"Gold layer: {len(results)} tables created")
        return results
    
    def _create_daily_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create daily summary fact table."""
        self.logger.info("Creating daily summary...")
        
        cols = [
            "date", "confirmed", "deaths", "recovered", "active",
            "new_cases", "new_deaths", "new_recovered",
            "seven_day_avg_cases", "seven_day_avg_deaths",
            "mortality_rate", "recovery_rate",
            "daily_growth_rate", "doubling_time",
            "cases_per_100k", "deaths_per_100k",
            "positivity_rate", "weekly_trend", "is_peak",
        ]
        
        available_cols = [c for c in cols if c in df.columns]
        summary = df[available_cols].copy()
        
        self.logger.metric("daily_summary_rows", len(summary))
        return summary
    
    def _create_monthly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create monthly aggregation table."""
        self.logger.info("Creating monthly summary...")
        
        df_copy = df.copy()
        df_copy["year_month"] = df_copy["date"].dt.to_period("M").astype(str)
        
        monthly = df_copy.groupby("year_month").agg(
            total_new_cases=("new_cases", "sum"),
            total_new_deaths=("new_deaths", "sum"),
            total_new_recovered=("new_recovered", "sum"),
            avg_daily_cases=("new_cases", "mean"),
            max_daily_cases=("new_cases", "max"),
            avg_mortality_rate=("mortality_rate", "mean"),
            avg_recovery_rate=("recovery_rate", "mean"),
            avg_growth_rate=("daily_growth_rate", "mean"),
            peak_count=("is_peak", "sum"),
            end_confirmed=("confirmed", "last"),
            end_deaths=("deaths", "last"),
            end_recovered=("recovered", "last"),
        ).reset_index()
        
        # Month-over-month change
        monthly["mom_cases_change"] = monthly["total_new_cases"].pct_change() * 100
        monthly["mom_deaths_change"] = monthly["total_new_deaths"].pct_change() * 100
        
        monthly = monthly.round(2)
        self.logger.metric("monthly_summary_rows", len(monthly))
        return monthly
    
    def _create_weekly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create weekly aggregation table."""
        self.logger.info("Creating weekly summary...")
        
        df_copy = df.copy()
        df_copy["year_week"] = (
            df_copy["date"].dt.isocalendar().year.astype(str) + "-W" +
            df_copy["date"].dt.isocalendar().week.astype(str).str.zfill(2)
        )
        
        weekly = df_copy.groupby("year_week").agg(
            week_start=("date", "min"),
            week_end=("date", "max"),
            total_new_cases=("new_cases", "sum"),
            total_new_deaths=("new_deaths", "sum"),
            avg_daily_cases=("new_cases", "mean"),
            avg_seven_day=("seven_day_avg_cases", "mean"),
            max_daily_cases=("new_cases", "max"),
        ).reset_index()
        
        # Week-over-week change
        weekly["wow_change"] = weekly["total_new_cases"].pct_change() * 100
        weekly["trend"] = weekly["wow_change"].apply(
            lambda x: "increasing" if x > 10
            else ("decreasing" if x < -10 else "stable")
        )
        
        numeric_cols = weekly.select_dtypes(include=["float64", "int64"]).columns
        weekly[numeric_cols] = weekly[numeric_cols].round(2)
        self.logger.metric("weekly_summary_rows", len(weekly))
        return weekly
    
    def _create_kpi_snapshot(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create a single-row KPI snapshot for dashboard cards.
        Contains the latest value of all 15 KPIs.
        """
        self.logger.info("Creating KPI snapshot...")
        
        latest = df.iloc[-1] if len(df) > 0 else pd.Series()
        yesterday = df.iloc[-2] if len(df) > 1 else pd.Series()
        
        # Calculate changes
        cases_change = int(latest.get("new_cases", 0))
        deaths_change = int(latest.get("new_deaths", 0))
        
        snapshot = pd.DataFrame([{
            # KPI 1: Total Confirmed Cases
            "kpi_01_total_confirmed": int(latest.get("confirmed", 0)),
            
            # KPI 2: Daily New Cases
            "kpi_02_daily_new_cases": cases_change,
            
            # KPI 3: 7-Day Rolling Average
            "kpi_03_seven_day_avg": round(latest.get("seven_day_avg_cases", 0), 1),
            
            # KPI 4: Total Deaths
            "kpi_04_total_deaths": int(latest.get("deaths", 0)),
            
            # KPI 5: Mortality Rate
            "kpi_05_mortality_rate": round(latest.get("mortality_rate", 0), 2),
            
            # KPI 6: Recovery Rate
            "kpi_06_recovery_rate": round(latest.get("recovery_rate", 0), 2),
            
            # KPI 7: Active Cases
            "kpi_07_active_cases": int(latest.get("active", 0)),
            
            # KPI 8: Daily Growth Rate
            "kpi_08_growth_rate": round(latest.get("daily_growth_rate", 0), 4),
            
            # KPI 9: Doubling Time
            "kpi_09_doubling_time": round(latest.get("doubling_time", 0) or 0, 1),
            
            # KPI 10: Cases per 100K
            "kpi_10_cases_per_100k": round(latest.get("cases_per_100k", 0), 2),
            
            # KPI 11: Deaths per 100K
            "kpi_11_deaths_per_100k": round(latest.get("deaths_per_100k", 0), 2),
            
            # KPI 12: Regional Hotspot Index (from regional data)
            "kpi_12_hotspot_index": 0,  # Updated from regional
            
            # KPI 13: Testing Positivity Rate
            "kpi_13_positivity_rate": round(latest.get("positivity_rate", 0), 2),
            
            # KPI 14: Weekly Trend
            "kpi_14_weekly_trend": latest.get("weekly_trend", "stable"),
            
            # KPI 15: Is Peak
            "kpi_15_is_peak": bool(latest.get("is_peak", False)),
            
            # Metadata
            "snapshot_date": latest.get("date", datetime.now()).isoformat() if hasattr(latest.get("date", ""), "isoformat") else str(latest.get("date", "")),
            "population": self.population,
            "generated_at": datetime.now().isoformat(),
        }])
        
        self.logger.success("KPI snapshot created with 15 KPIs")
        return snapshot
    
    def _create_wave_analysis(self, df: pd.DataFrame) -> pd.DataFrame:
        """Identify and characterize COVID-19 waves."""
        self.logger.info("Analyzing COVID-19 waves...")
        
        # Identify waves using 7-day average threshold
        df_copy = df[["date", "seven_day_avg_cases", "new_cases", "new_deaths"]].copy()
        
        # A wave starts when 7-day avg exceeds the 50th percentile
        threshold = df_copy["seven_day_avg_cases"].quantile(0.5)
        df_copy["above_threshold"] = df_copy["seven_day_avg_cases"] > threshold
        
        # Find wave transitions
        df_copy["wave_change"] = df_copy["above_threshold"].astype(int).diff()
        
        waves = []
        wave_num = 0
        wave_start = None
        
        for idx, row in df_copy.iterrows():
            if row["wave_change"] == 1:  # Wave start
                wave_num += 1
                wave_start = row["date"]
            elif row["wave_change"] == -1 and wave_start is not None:  # Wave end
                wave_data = df_copy[
                    (df_copy["date"] >= wave_start) & (df_copy["date"] <= row["date"])
                ]
                waves.append({
                    "wave_number": wave_num,
                    "start_date": wave_start,
                    "end_date": row["date"],
                    "duration_days": (row["date"] - wave_start).days,
                    "total_cases": int(wave_data["new_cases"].sum()),
                    "total_deaths": int(wave_data["new_deaths"].sum()),
                    "peak_daily_cases": int(wave_data["new_cases"].max()),
                    "peak_7d_avg": round(wave_data["seven_day_avg_cases"].max(), 1),
                })
                wave_start = None
        
        wave_df = pd.DataFrame(waves) if waves else pd.DataFrame()
        self.logger.metric("waves_detected", len(waves))
        return wave_df
    
    def _create_regional_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create regional summary aggregation."""
        self.logger.info("Creating regional summary...")
        
        regional = df.groupby("region").agg(
            total_cases=("new_cases", "sum"),
            total_deaths=("new_deaths", "sum"),
            avg_daily_cases=("new_cases", "mean"),
            max_daily_cases=("new_cases", "max"),
            avg_hotspot_index=("hotspot_index", "mean"),
            max_hotspot_index=("hotspot_index", "max"),
            population=("region_population", "first"),
        ).reset_index()
        
        regional["cases_per_100k"] = (
            (regional["total_cases"] / regional["population"] * 100_000).round(2)
        )
        regional["deaths_per_100k"] = (
            (regional["total_deaths"] / regional["population"] * 100_000).round(2)
        )
        
        regional = regional.sort_values("avg_hotspot_index", ascending=False)
        
        self.logger.metric("regions_analyzed", len(regional))
        return regional
    
    def _create_vaccine_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create vaccination summary."""
        self.logger.info("Creating vaccine summary...")
        
        if df.empty:
            return pd.DataFrame()
        
        df_copy = df.copy()
        df_copy["year_month"] = df_copy["date"].dt.to_period("M").astype(str)
        
        monthly_vax = df_copy.groupby("year_month").agg(
            total_vaccinated=("total_vaccinations", "last"),
            avg_daily_vaccinations=("daily_vaccinations", "mean"),
            max_daily_vaccinations=("daily_vaccinations", "max"),
            vaccination_rate=("vaccination_rate", "last"),
        ).reset_index().round(2)
        
        return monthly_vax
    
    def _save_all(self, results: Dict[str, pd.DataFrame]):
        """Save all Gold tables."""
        for name, df in results.items():
            if df is not None and not df.empty:
                # CSV for Power BI / inspection (always works)
                csv_path = Path(self.output_path) / f"{name}.csv"
                df.to_csv(csv_path, index=False)
                
                # Parquet for analytics (if pyarrow available)
                try:
                    parquet_path = Path(self.output_path) / f"{name}.parquet"
                    df.to_parquet(parquet_path, index=False)
                except (ImportError, Exception):
                    pass
                
                self.logger.info(f"Saved {name}: {len(df)} rows → {csv_path}")
