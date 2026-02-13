"""
Bronze Layer (Raw Data Ingestion)
==================================
Ingests raw data into the data lake with minimal transformation.
Adds metadata columns and stores in Delta Lake format.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from src.utils.logger import PipelineLogger
from src.utils.helpers import ensure_directory


class BronzeLayer:
    """
    Bronze layer processor - raw data landing zone.
    Handles both Spark and Pandas modes.
    """
    
    def __init__(self, config: Dict[str, Any], spark=None):
        self.config = config
        self.spark = spark
        self.logger = PipelineLogger("processing.bronze", stage="BRONZE")
        
        data_config = config.get("data_layers", {}).get("bronze", {})
        self.output_path = data_config.get("path", "data/raw")
        ensure_directory(self.output_path)
    
    def process(self, datasets: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process raw data into Bronze layer.
        
        Args:
            datasets: Raw datasets from ingestion.
        
        Returns:
            Dictionary of Bronze layer DataFrames/paths.
        """
        self.logger.info("Processing Bronze layer...")
        results = {}
        
        # Process historical data
        historical = datasets.get("historical", [])
        if historical:
            results["historical"] = self._process_historical(historical)
            self.logger.metric("historical_records", len(historical))
        
        # Process regional data
        regional = datasets.get("regional", [])
        if regional:
            results["regional"] = self._process_regional(regional)
            self.logger.metric("regional_records", len(regional))
        
        # Process vaccine data
        vaccines = datasets.get("vaccines", [])
        if vaccines:
            results["vaccines"] = self._process_vaccines(vaccines)
            self.logger.metric("vaccine_records", len(vaccines))
        
        self.logger.success("Bronze layer processing complete")
        return results
    
    def _process_historical(self, records: List[Dict]) -> Any:
        """Process historical data into Bronze format."""
        self.logger.info(f"Processing {len(records)} historical records...")
        
        # Add metadata
        for record in records:
            record["_ingested_at"] = datetime.now().isoformat()
            record["_source_system"] = "disease.sh"
            record["_batch_id"] = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if self.spark:
            return self._to_spark_df(records, "historical")
        else:
            return self._to_pandas_df(records, "historical")
    
    def _process_regional(self, records: List[Dict]) -> Any:
        """Process regional data into Bronze format."""
        self.logger.info(f"Processing {len(records)} regional records...")
        
        for record in records:
            record["_ingested_at"] = datetime.now().isoformat()
            record["_source_system"] = "simulated"
            record["_batch_id"] = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if self.spark:
            return self._to_spark_df(records, "regional")
        else:
            return self._to_pandas_df(records, "regional")
    
    def _process_vaccines(self, records: List[Dict]) -> Any:
        """Process vaccination data into Bronze format."""
        self.logger.info(f"Processing {len(records)} vaccine records...")
        
        for record in records:
            record["_ingested_at"] = datetime.now().isoformat()
            record["_source_system"] = "disease.sh"
            record["_batch_id"] = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if self.spark:
            return self._to_spark_df(records, "vaccines")
        else:
            return self._to_pandas_df(records, "vaccines")
    
    def _to_spark_df(self, records: List[Dict], name: str):
        """Convert records to Spark DataFrame and persist."""
        from pyspark.sql import functions as F
        
        df = self.spark.createDataFrame(records)
        
        # Write to Delta Lake
        delta_path = f"{self.output_path}/{name}"
        (
            df.write
            .format("delta")
            .mode("overwrite")
            .save(delta_path)
        )
        
        self.logger.info(f"Spark DataFrame '{name}' saved to {delta_path}")
        return df
    
    def _to_pandas_df(self, records: List[Dict], name: str) -> pd.DataFrame:
        """Convert records to Pandas DataFrame and persist."""
        df = pd.DataFrame(records)
        
        # Save as Parquet (if pyarrow available) and CSV
        try:
            output_file = Path(self.output_path) / f"{name}.parquet"
            df.to_parquet(output_file, index=False)
        except ImportError:
            pass  # pyarrow not available, CSV is sufficient
        
        csv_file = Path(self.output_path) / f"{name}.csv"
        df.to_csv(csv_file, index=False)
        
        self.logger.info(
            f"Pandas DataFrame '{name}' saved ({len(df)} rows, {len(df.columns)} cols)"
        )
        return df
