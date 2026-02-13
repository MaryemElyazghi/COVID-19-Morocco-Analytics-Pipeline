"""
Centralized logging configuration for the pipeline.
"""

import logging
import logging.config
import os
import sys
from pathlib import Path

import yaml


def setup_logging(config_path: str = None, default_level: int = logging.INFO) -> None:
    """
    Setup logging configuration from YAML file.
    
    Args:
        config_path: Path to logging config YAML. If None, uses default.
        default_level: Default logging level if config not found.
    """
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    if config_path is None:
        config_path = Path("config/logging_config.yaml")
    else:
        config_path = Path(config_path)
    
    if config_path.exists():
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
        
        # Ensure log directories exist
        for handler in config.get("handlers", {}).values():
            if "filename" in handler:
                Path(handler["filename"]).parent.mkdir(parents=True, exist_ok=True)
        
        logging.config.dictConfig(config)
    else:
        logging.basicConfig(
            level=default_level,
            format="%(asctime)s | %(name)-25s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler("logs/pipeline.log", encoding="utf-8"),
            ],
        )


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the pipeline namespace.
    
    Args:
        name: Logger name (will be prefixed with 'covid_pipeline.')
    
    Returns:
        Configured logger instance.
    """
    if not name.startswith("covid_pipeline"):
        name = f"covid_pipeline.{name}"
    
    logger = logging.getLogger(name)
    
    # If no handlers configured yet, do basic setup
    if not logging.root.handlers:
        setup_logging()
    
    return logger


class PipelineLogger:
    """
    Enhanced logger with pipeline-specific context.
    """
    
    def __init__(self, name: str, stage: str = "unknown"):
        self.logger = get_logger(name)
        self.stage = stage
        self._metrics = {}
    
    def info(self, msg: str, **kwargs):
        self.logger.info(f"[{self.stage}] {msg}", **kwargs)
    
    def warning(self, msg: str, **kwargs):
        self.logger.warning(f"[{self.stage}] ⚠️ {msg}", **kwargs)
    
    def error(self, msg: str, **kwargs):
        self.logger.error(f"[{self.stage}] ❌ {msg}", **kwargs)
    
    def debug(self, msg: str, **kwargs):
        self.logger.debug(f"[{self.stage}] {msg}", **kwargs)
    
    def success(self, msg: str):
        self.logger.info(f"[{self.stage}] ✅ {msg}")
    
    def metric(self, name: str, value, unit: str = ""):
        """Log a pipeline metric."""
        self._metrics[name] = {"value": value, "unit": unit}
        self.logger.info(f"[{self.stage}] 📊 METRIC {name}={value} {unit}")
    
    def get_metrics(self) -> dict:
        return self._metrics.copy()
