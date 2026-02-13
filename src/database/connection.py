"""
Database Connection Manager
============================
Manages PostgreSQL connections with connection pooling
and SQLite fallback for demo mode.
Supports both SQLAlchemy (if available) and direct sqlite3.
"""

import os
import re
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, Optional

from src.utils.logger import PipelineLogger


class DatabaseConnection:
    """
    Database connection manager supporting PostgreSQL and SQLite.
    Falls back to raw sqlite3 if SQLAlchemy is not available.
    """
    
    def __init__(self, config: Dict[str, Any], use_sqlite: bool = False):
        self.config = config.get("database", {})
        self.logger = PipelineLogger("database.connection", stage="DATABASE")
        self.use_sqlite = use_sqlite
        self._engine = None
        self._sqlite_path = None
        self._use_raw_sqlite = False
        
        if use_sqlite:
            self._setup_sqlite()
        else:
            self._setup_postgresql()
    
    def _setup_postgresql(self):
        """Setup PostgreSQL connection."""
        try:
            from sqlalchemy import create_engine, text
            
            host = self.config.get("host", "localhost")
            port = self.config.get("port", 5432)
            name = self.config.get("name", "covid_morocco")
            user = self.config.get("user", "covid_user")
            password = self.config.get("password", "covid_pass")
            pool_size = self.config.get("pool_size", 5)
            
            conn_str = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}"
            
            self._engine = create_engine(
                conn_str, pool_size=pool_size,
                max_overflow=self.config.get("max_overflow", 10),
                pool_timeout=self.config.get("connection_timeout", 30),
                echo=False,
            )
            
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            self.logger.success(f"PostgreSQL connected: {host}:{port}/{name}")
            
        except Exception as e:
            self.logger.warning(f"PostgreSQL unavailable: {e}. Falling back to SQLite.")
            self._setup_sqlite()
    
    def _setup_sqlite(self):
        """Setup SQLite fallback connection."""
        self.use_sqlite = True
        
        sqlite_path = self.config.get("sqlite_fallback", {}).get(
            "path", "data/covid_morocco.db"
        )
        os.makedirs(os.path.dirname(sqlite_path) or ".", exist_ok=True)
        self._sqlite_path = sqlite_path
        
        try:
            from sqlalchemy import create_engine
            self._engine = create_engine(f"sqlite:///{sqlite_path}", echo=False)
            self._use_raw_sqlite = False
            self.logger.info(f"SQLite connected (SQLAlchemy): {sqlite_path}")
        except ImportError:
            self._use_raw_sqlite = True
            conn = sqlite3.connect(sqlite_path)
            conn.close()
            self.logger.info(f"SQLite connected (sqlite3): {sqlite_path}")
    
    @property
    def engine(self):
        """Get SQLAlchemy engine (or None if using raw sqlite3)."""
        return self._engine
    
    @contextmanager
    def get_connection(self):
        """Get a database connection as context manager."""
        if self._use_raw_sqlite:
            conn = sqlite3.connect(self._sqlite_path)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            except Exception as e:
                conn.rollback()
                self.logger.error(f"Database error: {e}")
                raise
            finally:
                conn.close()
        else:
            conn = self._engine.connect()
            try:
                yield conn
                conn.commit()
            except Exception as e:
                conn.rollback()
                self.logger.error(f"Database error: {e}")
                raise
            finally:
                conn.close()
    
    def execute(self, query: str, params: dict = None):
        """Execute a SQL query."""
        if self._use_raw_sqlite:
            conn = sqlite3.connect(self._sqlite_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            try:
                if params:
                    ordered_params = []
                    def replacer(m):
                        ordered_params.append(params.get(m.group(1)))
                        return "?"
                    converted_query = re.sub(r':(\w+)', replacer, query)
                    cursor.execute(converted_query, ordered_params)
                else:
                    cursor.execute(query)
                conn.commit()
                result = cursor.fetchall()
                return result
            except Exception as e:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            from sqlalchemy import text
            with self.get_connection() as conn:
                result = conn.execute(text(query), params or {})
                return result
    
    def test_connection(self) -> bool:
        """Test database connectivity."""
        try:
            self.execute("SELECT 1")
            self.logger.success("Database connection test passed")
            return True
        except Exception as e:
            self.logger.error(f"Database connection test failed: {e}")
            return False
    
    def close(self):
        """Close the database engine."""
        if self._engine:
            self._engine.dispose()
        self.logger.info("Database connection closed")
