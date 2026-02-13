"""
Spark Session Manager
======================
Manages PySpark session lifecycle.
Simulates Databricks Community Edition runtime locally.
Supports Delta Lake for ACID transactions.
"""

import os
from typing import Any, Dict, Optional

from src.utils.logger import PipelineLogger


class SparkSessionManager:
    """
    Singleton Spark session manager with Delta Lake support.
    """
    
    _instance = None
    _spark = None
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, config: Dict[str, Any] = None):
        if self._spark is not None:
            return
        
        self.config = config or {}
        self.logger = PipelineLogger("processing.spark", stage="SPARK")
    
    def get_or_create(self):
        """
        Get or create a PySpark session.
        
        Returns:
            SparkSession instance.
        """
        if self._spark is not None:
            return self._spark
        
        try:
            from pyspark.sql import SparkSession
            
            spark_config = self.config.get("spark", {})
            
            self.logger.info("Initializing Spark session...")
            
            builder = (
                SparkSession.builder
                .appName(spark_config.get("app_name", "COVID19-Morocco-Pipeline"))
                .master(spark_config.get("master", "local[*]"))
                .config("spark.driver.memory", spark_config.get("driver_memory", "4g"))
                .config("spark.executor.memory", spark_config.get("executor_memory", "2g"))
                .config("spark.sql.shuffle.partitions", spark_config.get("shuffle_partitions", 4))
                .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
                .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
                .config("spark.jars.packages", "io.delta:delta-spark_2.12:3.1.0")
                .config("spark.databricks.delta.retentionDurationCheck.enabled", "false")
                .config("spark.ui.showConsoleProgress", "false")
            )
            
            self._spark = builder.getOrCreate()
            
            # Set log level
            self._spark.sparkContext.setLogLevel(
                spark_config.get("log_level", "WARN")
            )
            
            self.logger.success(
                f"Spark session created (version={self._spark.version})"
            )
            
            return self._spark
            
        except ImportError:
            self.logger.warning(
                "PySpark not available. Falling back to Pandas mode."
            )
            return None
        except Exception as e:
            self.logger.error(f"Failed to create Spark session: {e}")
            raise
    
    def get_spark(self):
        """Alias for get_or_create."""
        return self.get_or_create()
    
    def stop(self):
        """Stop the Spark session."""
        if self._spark:
            self._spark.stop()
            self._spark = None
            SparkSessionManager._spark = None
            self.logger.info("Spark session stopped")
    
    @property
    def is_available(self) -> bool:
        """Check if Spark is available."""
        try:
            from pyspark.sql import SparkSession
            return True
        except ImportError:
            return False
    
    def __enter__(self):
        return self.get_or_create()
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
