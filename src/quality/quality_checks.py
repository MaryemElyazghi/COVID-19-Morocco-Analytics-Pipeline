"""
Data Quality Framework
=======================
Orchestrates all data quality checks including schema validation,
anomaly detection, freshness checks, and completeness validation.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from src.quality.schema_validator import SchemaValidator
from src.quality.anomaly_detector import AnomalyDetector
from src.utils.logger import PipelineLogger
from src.utils.helpers import ensure_directory


class DataQualityFramework:
    """
    Comprehensive data quality framework with automated alerting.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        quality_config = config.get("quality", {})
        self.enabled = quality_config.get("enabled", True)
        self.fail_on_critical = quality_config.get("fail_on_critical", True)
        
        self.schema_validator = SchemaValidator(config)
        self.anomaly_detector = AnomalyDetector(config)
        self.logger = PipelineLogger("quality.framework", stage="QUALITY")
        
        self.results: List[Dict] = []
        self.report_dir = ensure_directory("logs/quality_reports")
    
    def run_all_checks(self, data: Dict[str, pd.DataFrame],
                       layer: str = "silver") -> Dict[str, Any]:
        """
        Run all quality checks on the provided data.
        
        Args:
            data: Dictionary of DataFrames to validate.
            layer: Data layer name (bronze, silver, gold).
        
        Returns:
            Quality report dictionary.
        """
        if not self.enabled:
            self.logger.info("Data quality checks disabled")
            return {"status": "skipped"}
        
        self.logger.info(f"Running quality checks on {layer} layer...")
        self.results = []
        
        for name, df in data.items():
            if df is None or (isinstance(df, pd.DataFrame) and df.empty):
                continue
            
            self.logger.info(f"Checking dataset: {name}")
            
            # 1. Schema validation
            schema_ok, schema_issues = self.schema_validator.validate(df, name)
            self.results.append({
                "dataset": name,
                "check": "schema_validation",
                "passed": schema_ok,
                "issues": schema_issues,
            })
            
            # 2. Anomaly detection
            if isinstance(df, pd.DataFrame) and len(df) > 7:
                _, anomalies = self.anomaly_detector.detect(df)
                self.results.append({
                    "dataset": name,
                    "check": "anomaly_detection",
                    "passed": len([a for a in anomalies if a.get("severity") == "high"]) == 0,
                    "anomalies": anomalies,
                    "summary": self.anomaly_detector.get_summary(anomalies),
                })
            
            # 3. Freshness check
            freshness_ok = self._check_freshness(df, name)
            self.results.append({
                "dataset": name,
                "check": "freshness",
                "passed": freshness_ok,
            })
            
            # 4. Completeness check
            completeness = self._check_completeness(df, name)
            self.results.append({
                "dataset": name,
                "check": "completeness",
                **completeness,
            })
            
            # 5. Null analysis
            null_report = self._check_nulls(df, name)
            self.results.append({
                "dataset": name,
                "check": "null_analysis",
                **null_report,
            })
        
        # Generate report
        report = self._generate_report(layer)
        
        # Save report
        self._save_report(report, layer)
        
        # Check if pipeline should fail
        if self.fail_on_critical and not report["overall_passed"]:
            self.logger.error("Critical quality checks FAILED")
        
        return report
    
    def _check_freshness(self, df: pd.DataFrame, name: str) -> bool:
        """Check if data is fresh (not stale)."""
        max_stale_hours = (
            self.config.get("quality", {}).get("checks", {})
            .get("freshness", {}).get("max_stale_hours", 48)
        )
        
        if "date" not in df.columns:
            return True
        
        try:
            max_date = pd.to_datetime(df["date"]).max()
            staleness = datetime.now() - max_date
            is_fresh = staleness < timedelta(hours=max_stale_hours)
            
            if not is_fresh:
                self.logger.warning(
                    f"Dataset '{name}' is stale: last record is {staleness.days} days old"
                )
            
            return is_fresh
        except Exception:
            return True
    
    def _check_completeness(self, df: pd.DataFrame, name: str) -> Dict:
        """Check record completeness."""
        min_expected = (
            self.config.get("quality", {}).get("checks", {})
            .get("completeness", {}).get("min_expected_records", 100)
        )
        
        actual_count = len(df)
        passed = actual_count >= min_expected
        
        if not passed:
            self.logger.warning(
                f"Dataset '{name}': {actual_count} records (expected >= {min_expected})"
            )
        
        return {
            "passed": passed,
            "actual_count": actual_count,
            "expected_min": min_expected,
            "completeness_pct": round(min(actual_count / max(min_expected, 1) * 100, 100), 1),
        }
    
    def _check_nulls(self, df: pd.DataFrame, name: str) -> Dict:
        """Analyze null values across all columns."""
        critical_cols = (
            self.config.get("quality", {}).get("checks", {})
            .get("null_checks", {}).get("critical_columns", [])
        )
        max_null_pct = (
            self.config.get("quality", {}).get("checks", {})
            .get("null_checks", {}).get("max_null_percentage", 5.0)
        )
        
        null_counts = df.isnull().sum()
        null_pcts = (null_counts / len(df) * 100).round(2)
        
        null_details = {
            col: {"count": int(null_counts[col]), "percentage": float(null_pcts[col])}
            for col in df.columns if null_counts[col] > 0
        }
        
        # Check critical columns
        critical_failures = []
        for col in critical_cols:
            if col in null_details and null_details[col]["percentage"] > max_null_pct:
                critical_failures.append(col)
        
        passed = len(critical_failures) == 0
        
        if critical_failures:
            self.logger.warning(
                f"Critical null check failed for: {critical_failures}"
            )
        
        return {
            "passed": passed,
            "null_columns": null_details,
            "critical_failures": critical_failures,
            "total_null_cells": int(null_counts.sum()),
        }
    
    def _generate_report(self, layer: str) -> Dict:
        """Generate comprehensive quality report."""
        total_checks = len(self.results)
        passed_checks = sum(1 for r in self.results if r.get("passed", True))
        failed_checks = total_checks - passed_checks
        
        report = {
            "layer": layer,
            "timestamp": datetime.now().isoformat(),
            "overall_passed": failed_checks == 0,
            "summary": {
                "total_checks": total_checks,
                "passed": passed_checks,
                "failed": failed_checks,
                "pass_rate": round(passed_checks / max(total_checks, 1) * 100, 1),
            },
            "details": self.results,
        }
        
        status = "PASSED" if report["overall_passed"] else "FAILED"
        self.logger.info(
            f"Quality Report [{status}]: {passed_checks}/{total_checks} checks passed"
        )
        
        return report
    
    def _save_report(self, report: Dict, layer: str):
        """Save quality report to file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = self.report_dir / f"quality_report_{layer}_{timestamp}.json"
        
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2, default=str)
        
        self.logger.info(f"Quality report saved: {report_path}")
