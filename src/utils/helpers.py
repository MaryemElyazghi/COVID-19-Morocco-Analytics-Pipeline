"""
Shared helper functions for the pipeline.
"""

import os
import hashlib
import time
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(path=None):
        """Fallback: load .env file manually."""
        if path and Path(path).exists():
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, _, value = line.partition("=")
                        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_project_root() -> Path:
    """Get the project root directory."""
    current = Path(__file__).resolve()
    # Navigate up from src/utils/helpers.py to project root
    return current.parent.parent.parent


def load_config(config_path: str = None) -> Dict[str, Any]:
    """
    Load pipeline configuration from YAML file with environment variable expansion.
    
    Args:
        config_path: Path to config file. Defaults to config/pipeline_config.yaml
    
    Returns:
        Configuration dictionary.
    """
    # Load .env file
    env_path = get_project_root() / "config" / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    
    if config_path is None:
        config_path = get_project_root() / "config" / "pipeline_config.yaml"
    
    config_path = Path(config_path)
    
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
    
    # Expand environment variables in config
    config = _expand_env_vars(config)
    
    return config


def _expand_env_vars(config: Any) -> Any:
    """Recursively expand environment variables in config values."""
    if isinstance(config, dict):
        return {k: _expand_env_vars(v) for k, v in config.items()}
    elif isinstance(config, list):
        return [_expand_env_vars(item) for item in config]
    elif isinstance(config, str) and "${" in config:
        # Handle ${VAR:-default} pattern
        import re
        pattern = r'\$\{(\w+)(?::-(.*?))?\}'
        
        def replace_var(match):
            var_name = match.group(1)
            default = match.group(2) or ""
            return os.environ.get(var_name, default)
        
        return re.sub(pattern, replace_var, config)
    return config


def retry_with_backoff(max_retries: int = 3, backoff_factor: float = 2.0,
                       exceptions: tuple = (Exception,)):
    """
    Decorator for retrying functions with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts.
        backoff_factor: Multiplier for backoff delay.
        exceptions: Tuple of exceptions to catch.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = backoff_factor ** attempt
                        time.sleep(delay)
            raise last_exception
        return wrapper
    return decorator


def timer(func):
    """Decorator to measure function execution time."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        return result, elapsed
    return wrapper


def compute_hash(data: str) -> str:
    """Compute MD5 hash for data deduplication."""
    return hashlib.md5(data.encode()).hexdigest()


def date_range(start_date: str, end_date: str = None,
               fmt: str = "%Y-%m-%d") -> list:
    """
    Generate a list of dates between start and end.
    
    Args:
        start_date: Start date string.
        end_date: End date string. Defaults to today.
        fmt: Date format string.
    
    Returns:
        List of date strings.
    """
    start = datetime.strptime(start_date, fmt)
    end = datetime.strptime(end_date, fmt) if end_date else datetime.now()
    
    dates = []
    current = start
    while current <= end:
        dates.append(current.strftime(fmt))
        current += timedelta(days=1)
    
    return dates


def ensure_directory(path: str) -> Path:
    """Create directory if it doesn't exist."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def format_number(n: float, decimals: int = 2) -> str:
    """Format large numbers with comma separators."""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.{decimals}f}M"
    elif n >= 1_000:
        return f"{n / 1_000:.{decimals}f}K"
    return f"{n:.{decimals}f}"


def calculate_growth_rate(current: float, previous: float) -> Optional[float]:
    """Calculate percentage growth rate."""
    if previous == 0 or previous is None:
        return None
    return ((current - previous) / previous) * 100


def calculate_doubling_time(growth_rate: float) -> Optional[float]:
    """Calculate doubling time using Rule of 70."""
    if growth_rate is None or growth_rate <= 0:
        return None
    return 70 / growth_rate


def get_timestamp() -> str:
    """Get current timestamp as formatted string."""
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def safe_divide(numerator: float, denominator: float,
                default: float = 0.0) -> float:
    """Safe division that handles zero denominators."""
    if denominator == 0 or denominator is None:
        return default
    return numerator / denominator
