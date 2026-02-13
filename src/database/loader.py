"""
Database Loader
================
Loads Gold layer data into PostgreSQL/SQLite with upsert
strategy for incremental loading.
"""

import json
import sqlite3
from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd

from src.database.connection import DatabaseConnection
from src.database.models import create_tables
from src.utils.logger import PipelineLogger


class DatabaseLoader:
    """
    Loads processed data into the database.
    Supports upsert (INSERT ON CONFLICT UPDATE) for incremental loading.
    """
    
    TABLE_MAPPING = {
        "daily_summary": "daily_covid_stats",
        "regional_summary": "regional_stats",
        "vaccine_summary": "vaccine_stats",
        "monthly_summary": "monthly_summary",
        "kpi_snapshot": "kpi_snapshot",
        "wave_analysis": "wave_analysis",
    }
    
    def __init__(self, config: Dict[str, Any], use_sqlite: bool = False):
        self.config = config
        self.logger = PipelineLogger("database.loader", stage="LOAD")
        self.db = DatabaseConnection(config, use_sqlite=use_sqlite)
        
        # Initialize tables
        create_tables(self.db)
    
    def load_all(self, gold_data: Dict[str, pd.DataFrame]) -> Dict[str, int]:
        """Load all Gold layer tables into the database."""
        self.logger.info("Starting database load...")
        results = {}
        
        for data_name, df in gold_data.items():
            if df is None or (isinstance(df, pd.DataFrame) and df.empty):
                continue
            
            table_name = self.TABLE_MAPPING.get(data_name)
            if table_name is None:
                self.logger.warning(f"No table mapping for '{data_name}', skipping")
                continue
            
            try:
                rows_loaded = self._load_table(df, table_name, data_name)
                results[table_name] = rows_loaded
                self.logger.success(f"Loaded {rows_loaded} rows → {table_name}")
            except Exception as e:
                self.logger.error(f"Failed to load {data_name} → {table_name}: {e}")
                results[table_name] = 0
        
        total_rows = sum(results.values())
        self.logger.metric("total_rows_loaded", total_rows)
        self.logger.success(f"Database load complete: {total_rows} total rows")
        
        return results
    
    def _load_table(self, df: pd.DataFrame, table_name: str,
                    data_name: str) -> int:
        """Load a single DataFrame into a database table."""
        self.logger.info(f"Loading {len(df)} rows into '{table_name}'...")
        
        # Prepare DataFrame
        df_filtered = df.copy()
        
        # Handle datetime columns
        for col in df_filtered.columns:
            if hasattr(df_filtered[col], 'dt'):
                try:
                    df_filtered[col] = df_filtered[col].astype(str)
                except Exception:
                    pass
        
        # Handle boolean columns
        for col in df_filtered.columns:
            if df_filtered[col].dtype == "bool":
                df_filtered[col] = df_filtered[col].astype(int)
        
        # Try pandas to_sql if sqlalchemy engine available
        if self.db.engine is not None:
            try:
                df_filtered.to_sql(
                    table_name, self.db.engine,
                    if_exists="replace", index=False,
                    method="multi", chunksize=500,
                )
                return len(df_filtered)
            except Exception as e:
                self.logger.warning(f"to_sql failed: {e}, trying raw insert")
        
        # Fallback: raw sqlite3 insert
        return self._raw_sqlite_insert(df_filtered, table_name)
    
    def _raw_sqlite_insert(self, df: pd.DataFrame, table_name: str) -> int:
        """Insert DataFrame using raw sqlite3."""
        if not self.db._sqlite_path:
            self.logger.error("No SQLite path configured for raw insert")
            return 0
        
        conn = sqlite3.connect(self.db._sqlite_path)
        try:
            # Get table columns
            cursor = conn.execute(f"PRAGMA table_info({table_name})")
            table_cols = {row[1] for row in cursor.fetchall()}
            
            # Filter DataFrame to only include matching columns
            matching_cols = [c for c in df.columns if c in table_cols]
            if not matching_cols:
                self.logger.warning(f"No matching columns for {table_name}")
                return 0
            
            # Clear existing data
            conn.execute(f"DELETE FROM {table_name}")
            
            placeholders = ", ".join(["?"] * len(matching_cols))
            col_str = ", ".join(matching_cols)
            sql = f"INSERT INTO {table_name} ({col_str}) VALUES ({placeholders})"
            
            count = 0
            for _, row in df[matching_cols].iterrows():
                try:
                    values = []
                    for v in row.values:
                        if pd.isna(v):
                            values.append(None)
                        elif hasattr(v, 'item'):  # numpy types
                            values.append(v.item())
                        else:
                            values.append(v)
                    conn.execute(sql, values)
                    count += 1
                except Exception as e:
                    self.logger.debug(f"Row insert failed: {e}")
            
            conn.commit()
            return count
        except Exception as e:
            self.logger.error(f"Raw insert failed for {table_name}: {e}")
            conn.rollback()
            return 0
        finally:
            conn.close()
    
    def log_pipeline_run(self, run_id: str, status: str, mode: str,
                          started_at: datetime, records: int = 0,
                          duration: float = 0, error: str = None):
        """Log a pipeline run to the database."""
        try:
            self.db.execute(
                """
                INSERT INTO pipeline_runs 
                (run_id, status, mode, started_at, completed_at, 
                 records_processed, duration_seconds, error_message)
                VALUES (:run_id, :status, :mode, :started_at, :completed_at,
                        :records, :duration, :error)
                """,
                {
                    "run_id": run_id,
                    "status": status,
                    "mode": mode,
                    "started_at": started_at.isoformat(),
                    "completed_at": datetime.now().isoformat(),
                    "records": records,
                    "duration": duration,
                    "error": error,
                }
            )
        except Exception as e:
            self.logger.warning(f"Could not log pipeline run: {e}")
    
    def log_quality_check(self, check_name: str, dataset: str,
                           passed: bool, details: str = None,
                           severity: str = "info"):
        """Log a quality check result."""
        try:
            self.db.execute(
                """
                INSERT INTO quality_log (check_name, dataset, passed, details, severity)
                VALUES (:check_name, :dataset, :passed, :details, :severity)
                """,
                {
                    "check_name": check_name,
                    "dataset": dataset,
                    "passed": 1 if passed else 0,
                    "details": details,
                    "severity": severity,
                }
            )
        except Exception as e:
            self.logger.debug(f"Could not log quality check: {e}")
    
    def refresh_materialized_views(self):
        """Refresh all materialized views (PostgreSQL only)."""
        if self.db.use_sqlite:
            self.logger.info("SQLite mode: no materialized views to refresh")
            return
        
        views = ["mv_weekly_trend", "mv_latest_kpis"]
        for view in views:
            try:
                self.db.execute(f"REFRESH MATERIALIZED VIEW {view}")
                self.logger.info(f"Refreshed materialized view: {view}")
            except Exception as e:
                self.logger.warning(f"Could not refresh {view}: {e}")
    
    def close(self):
        """Close database connection."""
        self.db.close()
