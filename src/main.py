"""
COVID-19 Morocco Analytics Pipeline - Main Entry Point
========================================================
Orchestrates the full data pipeline from ingestion to visualization.

Usage:
    python -m src.main --mode full     # Full pipeline with API fetch
    python -m src.main --mode demo     # Demo mode with sample data
    python -m src.main --mode refresh  # Refresh only (skip ingestion)
"""

import argparse
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.utils.logger import PipelineLogger, setup_logging
from src.utils.helpers import load_config, ensure_directory


def run_pipeline(mode: str = "demo", config_path: str = None) -> dict:
    """
    Execute the full data pipeline.
    
    Args:
        mode: Pipeline execution mode ('full', 'demo', 'refresh').
        config_path: Path to configuration file.
    
    Returns:
        Pipeline execution report.
    """
    # Initialize
    setup_logging()
    logger = PipelineLogger("main", stage="PIPELINE")
    
    run_id = f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    start_time = time.time()
    started_at = datetime.now()
    
    logger.info("=" * 60)
    logger.info("🦠 COVID-19 MOROCCO ANALYTICS PIPELINE")
    logger.info(f"   Run ID:  {run_id}")
    logger.info(f"   Mode:    {mode}")
    logger.info(f"   Started: {started_at.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)
    
    report = {
        "run_id": run_id,
        "mode": mode,
        "started_at": started_at.isoformat(),
        "stages": {},
    }
    
    try:
        # Load configuration
        config = load_config(config_path)
        logger.success("Configuration loaded")
        
        # Ensure directories exist
        for dir_name in ["data/raw", "data/processed", "data/delta",
                          "logs", "dashboards/generated"]:
            ensure_directory(dir_name)
        
        # ========================================
        # STAGE 1: DATA INGESTION
        # ========================================
        logger.info("\n📥 STAGE 1: DATA INGESTION")
        stage_start = time.time()
        
        from src.ingestion.data_fetcher import DataFetcher
        
        fetcher = DataFetcher(config)
        
        use_sqlite = mode == "demo"
        
        if mode == "full":
            datasets = fetcher.fetch_all(mode="full")
        else:
            datasets = fetcher.fetch_all(mode="demo")
        
        report["stages"]["ingestion"] = {
            "status": "success",
            "duration": round(time.time() - stage_start, 2),
            "records": sum(
                len(v) if isinstance(v, list) else 1
                for v in datasets.values() if v
            ),
        }
        logger.success(f"Ingestion complete ({report['stages']['ingestion']['duration']}s)")
        
        # ========================================
        # STAGE 2: BRONZE LAYER (RAW LANDING)
        # ========================================
        logger.info("\n🥉 STAGE 2: BRONZE LAYER")
        stage_start = time.time()
        
        from src.processing.spark_session import SparkSessionManager
        from src.processing.bronze_layer import BronzeLayer
        
        # Try Spark, fallback to Pandas
        spark_mgr = SparkSessionManager(config)
        spark = None
        if spark_mgr.is_available and mode != "demo":
            try:
                spark = spark_mgr.get_or_create()
            except Exception as e:
                logger.warning(f"Spark not available, using Pandas: {e}")
        
        bronze = BronzeLayer(config, spark=spark)
        bronze_data = bronze.process(datasets)
        
        report["stages"]["bronze"] = {
            "status": "success",
            "duration": round(time.time() - stage_start, 2),
            "engine": "spark" if spark else "pandas",
        }
        logger.success(f"Bronze layer complete ({report['stages']['bronze']['duration']}s)")
        
        # ========================================
        # STAGE 3: DATA QUALITY CHECKS
        # ========================================
        logger.info("\n🛡️ STAGE 3: DATA QUALITY")
        stage_start = time.time()
        
        from src.quality.quality_checks import DataQualityFramework
        
        quality = DataQualityFramework(config)
        quality_report = quality.run_all_checks(bronze_data, layer="bronze")
        
        report["stages"]["quality"] = {
            "status": "success" if quality_report.get("overall_passed", True) else "warning",
            "duration": round(time.time() - stage_start, 2),
            "checks_passed": quality_report.get("summary", {}).get("passed", 0),
            "checks_failed": quality_report.get("summary", {}).get("failed", 0),
        }
        logger.success(f"Quality checks complete ({report['stages']['quality']['duration']}s)")
        
        # ========================================
        # STAGE 4: SILVER LAYER (CLEAN + ENRICH)
        # ========================================
        logger.info("\n🥈 STAGE 4: SILVER LAYER")
        stage_start = time.time()
        
        from src.processing.silver_layer import SilverLayer
        
        silver = SilverLayer(config, spark=spark)
        silver_data = silver.process(bronze_data)
        
        report["stages"]["silver"] = {
            "status": "success",
            "duration": round(time.time() - stage_start, 2),
        }
        logger.success(f"Silver layer complete ({report['stages']['silver']['duration']}s)")
        
        # ========================================
        # STAGE 5: GOLD LAYER (AGGREGATIONS)
        # ========================================
        logger.info("\n🥇 STAGE 5: GOLD LAYER")
        stage_start = time.time()
        
        from src.processing.gold_layer import GoldLayer
        
        gold = GoldLayer(config, spark=spark)
        gold_data = gold.process(silver_data)
        
        report["stages"]["gold"] = {
            "status": "success",
            "duration": round(time.time() - stage_start, 2),
            "tables": list(gold_data.keys()),
        }
        logger.success(f"Gold layer complete ({report['stages']['gold']['duration']}s)")
        
        # ========================================
        # STAGE 6: DATABASE LOADING
        # ========================================
        logger.info("\n💾 STAGE 6: DATABASE LOADING")
        stage_start = time.time()
        
        from src.database.loader import DatabaseLoader
        
        loader = DatabaseLoader(config, use_sqlite=use_sqlite)
        load_results = loader.load_all(gold_data)
        
        # Log pipeline run
        total_records = sum(load_results.values())
        
        report["stages"]["database"] = {
            "status": "success",
            "duration": round(time.time() - stage_start, 2),
            "rows_loaded": total_records,
            "tables": load_results,
        }
        logger.success(f"Database load complete ({report['stages']['database']['duration']}s)")
        
        # Refresh materialized views
        loader.refresh_materialized_views()
        
        # ========================================
        # STAGE 7: VISUALIZATION
        # ========================================
        logger.info("\n📊 STAGE 7: DASHBOARD GENERATION")
        stage_start = time.time()
        
        from src.visualization.dashboard_generator import DashboardGenerator
        
        dashboard_gen = DashboardGenerator(config)
        generated_files = dashboard_gen.generate(gold_data)
        
        report["stages"]["visualization"] = {
            "status": "success",
            "duration": round(time.time() - stage_start, 2),
            "files_generated": len(generated_files),
            "files": generated_files,
        }
        logger.success(f"Dashboards generated ({report['stages']['visualization']['duration']}s)")
        
        # ========================================
        # PIPELINE COMPLETE
        # ========================================
        total_duration = round(time.time() - start_time, 2)
        
        report["status"] = "success"
        report["total_duration"] = total_duration
        report["total_records"] = total_records
        report["completed_at"] = datetime.now().isoformat()
        
        # Log pipeline run to database
        loader.log_pipeline_run(
            run_id=run_id,
            status="success",
            mode=mode,
            started_at=started_at,
            records=total_records,
            duration=total_duration,
        )
        
        # Cleanup
        loader.close()
        if spark:
            spark_mgr.stop()
        
        logger.info("\n" + "=" * 60)
        logger.success(f"✅ PIPELINE COMPLETE")
        logger.info(f"   Duration: {total_duration}s")
        logger.info(f"   Records:  {total_records:,}")
        logger.info(f"   Mode:     {mode}")
        logger.info("=" * 60)
        
        return report
        
    except Exception as e:
        total_duration = round(time.time() - start_time, 2)
        logger.error(f"Pipeline FAILED: {e}")
        
        import traceback
        logger.error(traceback.format_exc())
        
        report["status"] = "failed"
        report["error"] = str(e)
        report["total_duration"] = total_duration
        
        return report


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="COVID-19 Morocco Analytics Pipeline"
    )
    parser.add_argument(
        "--mode",
        choices=["full", "demo", "refresh"],
        default="demo",
        help="Pipeline execution mode (default: demo)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to configuration file",
    )
    
    args = parser.parse_args()
    
    report = run_pipeline(mode=args.mode, config_path=args.config)
    
    # Exit with appropriate code
    sys.exit(0 if report.get("status") == "success" else 1)


if __name__ == "__main__":
    main()
