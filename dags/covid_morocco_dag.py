"""
COVID-19 Morocco Analytics Pipeline - Airflow DAG
==================================================
Orchestrates the end-to-end data pipeline:
  API Ingestion → Bronze → Quality → Silver → Gold → PostgreSQL → Dashboards

Schedule: Daily at 06:00 UTC
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.trigger_rule import TriggerRule

# ─── Default Arguments ───────────────────────────────────────
default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "email": ["alerts@covid-pipeline.local"],
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
    "sla": timedelta(hours=1),
}

# ─── DAG Definition ──────────────────────────────────────────
with DAG(
    dag_id="covid_morocco_analytics_pipeline",
    default_args=default_args,
    description="End-to-end COVID-19 Morocco data pipeline: API → Bronze → Silver → Gold → PostgreSQL → Dashboards",
    schedule_interval="0 6 * * *",  # Daily at 06:00 UTC
    start_date=datetime(2025, 12, 1),
    catchup=False,
    max_active_runs=1,
    tags=["covid19", "morocco", "analytics", "data-engineering"],
    doc_md="""
    ## COVID-19 Morocco Analytics Pipeline
    
    **Owner:** Data Engineering Team  
    **Schedule:** Daily at 06:00 UTC  
    **SLA:** 1 hour  
    
    ### Pipeline Stages
    1. **Health Check** - Verify API availability
    2. **Ingestion** - Fetch data from disease.sh API
    3. **Bronze Layer** - Raw data landing with metadata
    4. **Quality Checks** - Schema validation + anomaly detection
    5. **Silver Layer** - Cleaned data + 15 KPIs
    6. **Gold Layer** - Business aggregations
    7. **Database Load** - Upsert to PostgreSQL
    8. **Dashboards** - Generate Plotly HTML + Power BI exports
    """,
) as dag:

    # ─── Task Functions ──────────────────────────────────────

    def check_api_health(**context):
        """Verify COVID-19 API is accessible."""
        import requests

        apis = [
            "https://disease.sh/v3/covid-19/historical/morocco?lastdays=5",
            "https://disease.sh/v3/covid-19/countries/morocco",
        ]
        for url in apis:
            try:
                resp = requests.get(url, timeout=15)
                if resp.status_code == 200:
                    context["ti"].xcom_push(key="api_status", value="healthy")
                    return "fetch_data"
            except requests.RequestException:
                continue

        context["ti"].xcom_push(key="api_status", value="fallback")
        return "generate_sample_data"

    def fetch_data(**context):
        """Fetch live data from COVID-19 APIs."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher(config_path="config/pipeline_config.yaml")
        data = fetcher.fetch_all_sources()
        raw_path = fetcher.save_raw_data(data)
        context["ti"].xcom_push(key="raw_data_path", value=raw_path)
        context["ti"].xcom_push(key="record_count", value=len(data.get("historical", {}).get("timeline", {}).get("cases", {})))

    def generate_sample_data(**context):
        """Generate sample data when API is unavailable."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.ingestion.data_fetcher import DataFetcher

        fetcher = DataFetcher(config_path="config/pipeline_config.yaml")
        data = fetcher.generate_sample_data()
        raw_path = fetcher.save_raw_data(data)
        context["ti"].xcom_push(key="raw_data_path", value=raw_path)
        context["ti"].xcom_push(key="record_count", value=len(data.get("historical", [])))

    def process_bronze(**context):
        """Process raw data into Bronze layer."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.processing.bronze_layer import BronzeLayer

        raw_path = context["ti"].xcom_pull(key="raw_data_path")
        bronze = BronzeLayer(config_path="config/pipeline_config.yaml")
        bronze_path = bronze.process(raw_path)
        context["ti"].xcom_push(key="bronze_path", value=bronze_path)

    def run_quality_checks(**context):
        """Run data quality validation."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.quality.quality_checks import QualityCheckRunner

        bronze_path = context["ti"].xcom_pull(key="bronze_path")
        runner = QualityCheckRunner(config_path="config/pipeline_config.yaml")
        report = runner.run_all_checks(bronze_path)
        context["ti"].xcom_push(key="quality_report", value=report)

        # Fail task if critical issues found
        if report.get("critical_errors", 0) > 0:
            raise ValueError(
                f"Quality check failed: {report['critical_errors']} critical errors. "
                f"See report: {report.get('report_path', 'N/A')}"
            )

    def process_silver(**context):
        """Process Bronze → Silver with KPI computation."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.processing.silver_layer import SilverLayer

        bronze_path = context["ti"].xcom_pull(key="bronze_path")
        silver = SilverLayer(config_path="config/pipeline_config.yaml")
        silver_path = silver.process(bronze_path)
        context["ti"].xcom_push(key="silver_path", value=silver_path)

    def process_gold(**context):
        """Process Silver → Gold business aggregations."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.processing.gold_layer import GoldLayer

        silver_path = context["ti"].xcom_pull(key="silver_path")
        gold = GoldLayer(config_path="config/pipeline_config.yaml")
        gold_paths = gold.process(silver_path)
        context["ti"].xcom_push(key="gold_paths", value=gold_paths)

    def load_to_postgresql(**context):
        """Load Gold layer data into PostgreSQL."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.database.loader import DatabaseLoader

        gold_paths = context["ti"].xcom_pull(key="gold_paths")
        loader = DatabaseLoader(config_path="config/pipeline_config.yaml")
        loader.create_tables()
        load_result = loader.load_all(gold_paths)
        context["ti"].xcom_push(key="load_result", value=load_result)

    def refresh_materialized_views(**context):
        """Refresh PostgreSQL materialized views."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.database.loader import DatabaseLoader

        loader = DatabaseLoader(config_path="config/pipeline_config.yaml")
        loader.refresh_views()

    def generate_dashboards(**context):
        """Generate Plotly dashboards and Power BI exports."""
        import sys, os
        sys.path.insert(0, os.path.join(os.environ.get("AIRFLOW_HOME", "/opt/airflow")))
        from src.visualization.dashboard_generator import DashboardGenerator

        gold_paths = context["ti"].xcom_pull(key="gold_paths")
        generator = DashboardGenerator(config_path="config/pipeline_config.yaml")
        dashboard_paths = generator.generate_all(gold_paths)
        context["ti"].xcom_push(key="dashboard_paths", value=dashboard_paths)

    def generate_alerts(**context):
        """Check quality report and generate alerts if needed."""
        quality_report = context["ti"].xcom_pull(key="quality_report")
        load_result = context["ti"].xcom_pull(key="load_result")

        alerts = []
        if quality_report and quality_report.get("warnings", 0) > 0:
            alerts.append(f"⚠️ {quality_report['warnings']} quality warnings detected")
        if quality_report and quality_report.get("anomalies_detected", 0) > 0:
            alerts.append(f"📊 {quality_report['anomalies_detected']} anomalies found in data")

        if alerts:
            print("PIPELINE ALERTS:")
            for alert in alerts:
                print(f"  {alert}")

        context["ti"].xcom_push(key="alerts", value=alerts)

    def notify_completion(**context):
        """Log pipeline completion metrics."""
        record_count = context["ti"].xcom_pull(key="record_count") or 0
        alerts = context["ti"].xcom_pull(key="alerts") or []

        print("=" * 60)
        print("✅ COVID-19 Morocco Pipeline - Execution Complete")
        print(f"   Records processed: {record_count}")
        print(f"   Alerts: {len(alerts)}")
        print(f"   Execution date: {context['ds']}")
        print("=" * 60)

    # ─── Task Definitions ────────────────────────────────────

    start = EmptyOperator(task_id="start")

    t_health_check = BranchPythonOperator(
        task_id="check_api_health",
        python_callable=check_api_health,
        doc="Check if COVID-19 API is accessible, branch accordingly",
    )

    t_fetch = PythonOperator(
        task_id="fetch_data",
        python_callable=fetch_data,
        doc="Fetch live COVID-19 data from disease.sh API",
    )

    t_sample = PythonOperator(
        task_id="generate_sample_data",
        python_callable=generate_sample_data,
        doc="Generate realistic sample data (API fallback)",
    )

    t_join = EmptyOperator(
        task_id="join_ingestion",
        trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS,
    )

    t_bronze = PythonOperator(
        task_id="process_bronze",
        python_callable=process_bronze,
        doc="Land raw data in Bronze layer with metadata",
    )

    t_quality = PythonOperator(
        task_id="run_quality_checks",
        python_callable=run_quality_checks,
        doc="Schema validation, anomaly detection, freshness checks",
    )

    t_silver = PythonOperator(
        task_id="process_silver",
        python_callable=process_silver,
        doc="Clean data and compute 15 KPIs",
    )

    t_gold = PythonOperator(
        task_id="process_gold",
        python_callable=process_gold,
        doc="Create business aggregations (daily, monthly, regional, wave analysis)",
    )

    t_load_db = PythonOperator(
        task_id="load_postgresql",
        python_callable=load_to_postgresql,
        doc="Upsert Gold data into PostgreSQL tables",
    )

    t_refresh_views = PythonOperator(
        task_id="refresh_materialized_views",
        python_callable=refresh_materialized_views,
        doc="Refresh PostgreSQL materialized views",
    )

    t_dashboards = PythonOperator(
        task_id="generate_dashboards",
        python_callable=generate_dashboards,
        doc="Generate Plotly HTML dashboards and Power BI CSV exports",
    )

    t_alerts = PythonOperator(
        task_id="generate_alerts",
        python_callable=generate_alerts,
        trigger_rule=TriggerRule.ALL_DONE,
        doc="Analyze quality report and generate alert notifications",
    )

    t_notify = PythonOperator(
        task_id="notify_completion",
        python_callable=notify_completion,
        trigger_rule=TriggerRule.ALL_DONE,
        doc="Log final pipeline execution metrics",
    )

    end = EmptyOperator(
        task_id="end",
        trigger_rule=TriggerRule.ALL_DONE,
    )

    # ─── Task Dependencies ───────────────────────────────────
    # fmt: off
    start >> t_health_check >> [t_fetch, t_sample]
    [t_fetch, t_sample] >> t_join
    t_join >> t_bronze >> t_quality >> t_silver >> t_gold
    t_gold >> [t_load_db, t_dashboards]
    t_load_db >> t_refresh_views
    [t_refresh_views, t_dashboards] >> t_alerts >> t_notify >> end
    # fmt: on
