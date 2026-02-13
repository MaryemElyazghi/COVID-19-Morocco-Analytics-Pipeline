"""
Schema Validator
=================
Validates data against expected schemas with type checking,
constraint enforcement, and detailed error reporting.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.utils.logger import PipelineLogger


# Expected schema definitions
SCHEMAS = {
    "historical": {
        "columns": {
            "date": {"type": "datetime64[ns]", "nullable": False},
            "country": {"type": "object", "nullable": False},
            "confirmed": {"type": "int64", "nullable": False, "min": 0},
            "deaths": {"type": "int64", "nullable": False, "min": 0},
            "recovered": {"type": "int64", "nullable": False, "min": 0},
            "active": {"type": "int64", "nullable": True},
            "new_cases": {"type": "int64", "nullable": False, "min": 0},
            "new_deaths": {"type": "int64", "nullable": False, "min": 0},
        },
        "min_rows": 100,
        "unique_keys": ["date"],
    },
    "regional": {
        "columns": {
            "date": {"type": "datetime64[ns]", "nullable": False},
            "region": {"type": "object", "nullable": False},
            "new_cases": {"type": "int64", "nullable": False, "min": 0},
        },
        "min_rows": 10,
        "unique_keys": ["date", "region"],
    },
    "vaccines": {
        "columns": {
            "date": {"type": "datetime64[ns]", "nullable": False},
            "total_vaccinations": {"type": "int64", "nullable": False, "min": 0},
        },
        "min_rows": 10,
        "unique_keys": ["date"],
    },
}


class SchemaValidator:
    """
    Validates DataFrames against predefined schemas.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.logger = PipelineLogger("quality.schema", stage="QUALITY")
        self.errors: List[Dict] = []
        self.warnings: List[Dict] = []
    
    def validate(self, df: pd.DataFrame, schema_name: str) -> Tuple[bool, List[Dict]]:
        """
        Validate a DataFrame against a named schema.
        
        Args:
            df: DataFrame to validate.
            schema_name: Name of the schema to validate against.
        
        Returns:
            Tuple of (is_valid, list of issues).
        """
        self.errors = []
        self.warnings = []
        
        schema = SCHEMAS.get(schema_name)
        if schema is None:
            self.logger.warning(f"No schema defined for '{schema_name}', skipping")
            return True, []
        
        self.logger.info(f"Validating schema '{schema_name}'...")
        
        # Check minimum rows
        self._check_row_count(df, schema.get("min_rows", 0), schema_name)
        
        # Check required columns
        self._check_columns(df, schema.get("columns", {}), schema_name)
        
        # Check data types
        self._check_types(df, schema.get("columns", {}), schema_name)
        
        # Check nullability
        self._check_nulls(df, schema.get("columns", {}), schema_name)
        
        # Check value constraints
        self._check_constraints(df, schema.get("columns", {}), schema_name)
        
        # Check uniqueness
        self._check_uniqueness(df, schema.get("unique_keys", []), schema_name)
        
        # Cross-field validation
        if schema_name == "historical":
            self._check_historical_logic(df)
        
        is_valid = len(self.errors) == 0
        all_issues = self.errors + self.warnings
        
        if is_valid:
            self.logger.success(
                f"Schema validation passed for '{schema_name}' "
                f"({len(self.warnings)} warnings)"
            )
        else:
            self.logger.error(
                f"Schema validation FAILED for '{schema_name}': "
                f"{len(self.errors)} errors, {len(self.warnings)} warnings"
            )
        
        return is_valid, all_issues
    
    def _check_row_count(self, df: pd.DataFrame, min_rows: int, schema_name: str):
        if len(df) < min_rows:
            self.errors.append({
                "check": "row_count",
                "schema": schema_name,
                "severity": "critical",
                "message": f"Expected >= {min_rows} rows, got {len(df)}",
            })
    
    def _check_columns(self, df: pd.DataFrame, columns: Dict, schema_name: str):
        expected = set(columns.keys())
        actual = set(df.columns)
        missing = expected - actual
        
        if missing:
            self.errors.append({
                "check": "missing_columns",
                "schema": schema_name,
                "severity": "critical",
                "message": f"Missing columns: {missing}",
            })
    
    def _check_types(self, df: pd.DataFrame, columns: Dict, schema_name: str):
        for col, spec in columns.items():
            if col not in df.columns:
                continue
            
            expected_type = spec.get("type")
            actual_type = str(df[col].dtype)
            
            # Allow flexible type matching
            type_compatible = (
                expected_type == actual_type or
                (expected_type == "int64" and actual_type in ["int64", "float64", "int32"]) or
                (expected_type == "object" and actual_type == "object") or
                ("datetime" in expected_type and "datetime" in actual_type)
            )
            
            if not type_compatible:
                self.warnings.append({
                    "check": "type_mismatch",
                    "schema": schema_name,
                    "severity": "warning",
                    "message": f"Column '{col}': expected {expected_type}, got {actual_type}",
                })
    
    def _check_nulls(self, df: pd.DataFrame, columns: Dict, schema_name: str):
        for col, spec in columns.items():
            if col not in df.columns:
                continue
            
            if not spec.get("nullable", True):
                null_count = df[col].isnull().sum()
                if null_count > 0:
                    null_pct = null_count / len(df) * 100
                    self.errors.append({
                        "check": "null_values",
                        "schema": schema_name,
                        "severity": "critical",
                        "message": (
                            f"Column '{col}' has {null_count} nulls "
                            f"({null_pct:.1f}%) but is non-nullable"
                        ),
                    })
    
    def _check_constraints(self, df: pd.DataFrame, columns: Dict, schema_name: str):
        for col, spec in columns.items():
            if col not in df.columns:
                continue
            
            min_val = spec.get("min")
            if min_val is not None:
                violations = (df[col] < min_val).sum()
                if violations > 0:
                    self.warnings.append({
                        "check": "min_constraint",
                        "schema": schema_name,
                        "severity": "warning",
                        "message": f"Column '{col}': {violations} values below minimum {min_val}",
                    })
    
    def _check_uniqueness(self, df: pd.DataFrame, unique_keys: List[str],
                          schema_name: str):
        if not unique_keys:
            return
        
        available_keys = [k for k in unique_keys if k in df.columns]
        if not available_keys:
            return
        
        duplicates = df.duplicated(subset=available_keys, keep=False).sum()
        if duplicates > 0:
            self.warnings.append({
                "check": "uniqueness",
                "schema": schema_name,
                "severity": "warning",
                "message": (
                    f"Found {duplicates} duplicate rows for keys: {available_keys}"
                ),
            })
    
    def _check_historical_logic(self, df: pd.DataFrame):
        """Cross-field validation for historical data."""
        # Deaths should never exceed confirmed
        if "deaths" in df.columns and "confirmed" in df.columns:
            violations = (df["deaths"] > df["confirmed"]).sum()
            if violations > 0:
                self.errors.append({
                    "check": "cross_field",
                    "schema": "historical",
                    "severity": "critical",
                    "message": f"Deaths exceed confirmed in {violations} records",
                })
        
        # Dates should be monotonically increasing
        if "date" in df.columns and len(df) > 1:
            if not df["date"].is_monotonic_increasing:
                self.warnings.append({
                    "check": "date_order",
                    "schema": "historical",
                    "severity": "warning",
                    "message": "Dates are not monotonically increasing",
                })
    
    def get_report(self) -> Dict:
        """Get validation report summary."""
        return {
            "total_errors": len(self.errors),
            "total_warnings": len(self.warnings),
            "is_valid": len(self.errors) == 0,
            "errors": self.errors,
            "warnings": self.warnings,
            "timestamp": datetime.now().isoformat(),
        }
