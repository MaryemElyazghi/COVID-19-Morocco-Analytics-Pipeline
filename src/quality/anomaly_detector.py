"""
Anomaly Detector
=================
Statistical anomaly detection using Z-score, IQR,
and trend-based methods for COVID-19 time series data.
"""

from datetime import datetime
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from src.utils.logger import PipelineLogger


class AnomalyDetector:
    """
    Detects statistical anomalies in COVID-19 data.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        quality_config = (config or {}).get("quality", {}).get("checks", {}).get("anomaly_detection", {})
        self.z_threshold = quality_config.get("z_score_threshold", 3.0)
        self.min_data_points = quality_config.get("min_data_points", 7)
        self.logger = PipelineLogger("quality.anomaly", stage="QUALITY")
    
    def detect(self, df: pd.DataFrame,
               columns: List[str] = None) -> Tuple[pd.DataFrame, List[Dict]]:
        """
        Run anomaly detection on specified columns.
        
        Args:
            df: Input DataFrame.
            columns: Columns to check. Defaults to numeric columns.
        
        Returns:
            Tuple of (DataFrame with anomaly flags, list of anomaly details).
        """
        if columns is None:
            columns = ["new_cases", "new_deaths", "new_recovered"]
        
        columns = [c for c in columns if c in df.columns]
        
        if len(df) < self.min_data_points:
            self.logger.warning(
                f"Not enough data points ({len(df)}) for anomaly detection "
                f"(min={self.min_data_points})"
            )
            return df, []
        
        self.logger.info(f"Running anomaly detection on columns: {columns}")
        
        all_anomalies = []
        df = df.copy()
        
        for col in columns:
            # Z-Score method
            z_anomalies = self._zscore_detect(df, col)
            all_anomalies.extend(z_anomalies)
            
            # IQR method
            iqr_anomalies = self._iqr_detect(df, col)
            all_anomalies.extend(iqr_anomalies)
            
            # Sudden spike detection
            spike_anomalies = self._spike_detect(df, col)
            all_anomalies.extend(spike_anomalies)
            
            # Add anomaly flag column
            anomaly_dates = set(a["date"] for a in z_anomalies + iqr_anomalies + spike_anomalies)
            df[f"{col}_anomaly"] = df["date"].isin(anomaly_dates) if "date" in df.columns else False
        
        self.logger.metric("anomalies_found", len(all_anomalies))
        
        if all_anomalies:
            self.logger.warning(f"Detected {len(all_anomalies)} anomalies")
        else:
            self.logger.success("No anomalies detected")
        
        return df, all_anomalies
    
    def _zscore_detect(self, df: pd.DataFrame, col: str) -> List[Dict]:
        """Detect anomalies using Z-score method."""
        anomalies = []
        
        values = df[col].dropna()
        if len(values) < self.min_data_points:
            return []
        
        mean = values.mean()
        std = values.std()
        
        if std == 0:
            return []
        
        z_scores = (values - mean) / std
        
        for idx in z_scores[abs(z_scores) > self.z_threshold].index:
            anomalies.append({
                "method": "z_score",
                "column": col,
                "date": str(df.loc[idx, "date"]) if "date" in df.columns else str(idx),
                "value": float(df.loc[idx, col]),
                "z_score": round(float(z_scores.loc[idx]), 2),
                "threshold": self.z_threshold,
                "severity": "high" if abs(z_scores.loc[idx]) > self.z_threshold * 1.5 else "medium",
            })
        
        return anomalies
    
    def _iqr_detect(self, df: pd.DataFrame, col: str) -> List[Dict]:
        """Detect anomalies using IQR method."""
        anomalies = []
        
        values = df[col].dropna()
        if len(values) < self.min_data_points:
            return []
        
        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)
        iqr = q3 - q1
        
        if iqr == 0:
            return []
        
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        
        outliers = df[(df[col] < lower) | (df[col] > upper)]
        
        for idx, row in outliers.iterrows():
            anomalies.append({
                "method": "iqr",
                "column": col,
                "date": str(row["date"]) if "date" in df.columns else str(idx),
                "value": float(row[col]),
                "bounds": {"lower": round(lower, 2), "upper": round(upper, 2)},
                "severity": "medium",
            })
        
        return anomalies
    
    def _spike_detect(self, df: pd.DataFrame, col: str,
                      multiplier: float = 5.0) -> List[Dict]:
        """Detect sudden spikes (day-over-day changes exceeding threshold)."""
        anomalies = []
        
        if len(df) < 3:
            return []
        
        values = df[col].fillna(0)
        rolling_mean = values.rolling(window=7, min_periods=1).mean()
        
        for i in range(1, len(values)):
            if rolling_mean.iloc[i] > 0:
                ratio = values.iloc[i] / rolling_mean.iloc[i]
                if ratio > multiplier:
                    anomalies.append({
                        "method": "spike",
                        "column": col,
                        "date": str(df.iloc[i]["date"]) if "date" in df.columns else str(i),
                        "value": float(values.iloc[i]),
                        "rolling_mean": round(float(rolling_mean.iloc[i]), 2),
                        "spike_ratio": round(float(ratio), 2),
                        "severity": "high",
                    })
        
        return anomalies
    
    def get_summary(self, anomalies: List[Dict]) -> Dict:
        """Get summary statistics of detected anomalies."""
        if not anomalies:
            return {"total": 0, "by_method": {}, "by_severity": {}, "by_column": {}}
        
        by_method = {}
        by_severity = {}
        by_column = {}
        
        for a in anomalies:
            method = a.get("method", "unknown")
            by_method[method] = by_method.get(method, 0) + 1
            
            severity = a.get("severity", "unknown")
            by_severity[severity] = by_severity.get(severity, 0) + 1
            
            column = a.get("column", "unknown")
            by_column[column] = by_column.get(column, 0) + 1
        
        return {
            "total": len(anomalies),
            "by_method": by_method,
            "by_severity": by_severity,
            "by_column": by_column,
        }
