# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # COVID-19 Morocco - Data Exploration Notebook
# 
# This notebook demonstrates how to explore the pipeline outputs
# and interact with the processed data.

# %%
import sys
sys.path.insert(0, "..")

import pandas as pd
import numpy as np
from pathlib import Path

# %% [markdown]
# ## 1. Load Pipeline Configuration

# %%
from src.utils.helpers import load_config

config = load_config()
print("Configuration loaded successfully")
print(f"Morocco population: {config['morocco']['population']:,}")

# %% [markdown]
# ## 2. Generate Sample Data (Demo Mode)

# %%
from src.ingestion.data_fetcher import DataFetcher

fetcher = DataFetcher(config)
datasets = fetcher.fetch_all(mode="demo")

print(f"Historical records: {len(datasets['historical'])}")
print(f"Vaccine records: {len(datasets['vaccines'])}")
print(f"Regional records: {len(datasets['regional'])}")

# %%
# Convert to DataFrame for exploration
df_historical = pd.DataFrame(datasets["historical"])
df_historical["date"] = pd.to_datetime(df_historical["date"])
df_historical.head()

# %% [markdown]
# ## 3. Run Processing Pipeline

# %%
from src.processing.bronze_layer import BronzeLayer
from src.processing.silver_layer import SilverLayer
from src.processing.gold_layer import GoldLayer

# Bronze
bronze = BronzeLayer(config, spark=None)
bronze_data = bronze.process(datasets)
print(f"Bronze layer: {len(bronze_data['historical'])} records")

# Silver
silver = SilverLayer(config, spark=None)
silver_data = silver.process(bronze_data)
print(f"Silver layer: {len(silver_data['historical'])} records")

# Gold
gold = GoldLayer(config, spark=None)
gold_data = gold.process(silver_data)
print(f"Gold tables: {list(gold_data.keys())}")

# %% [markdown]
# ## 4. Explore KPIs

# %%
df_daily = gold_data["daily_summary"]
print(f"Daily summary shape: {df_daily.shape}")
print(f"\nColumns: {list(df_daily.columns)}")
df_daily.tail(10)

# %%
# KPI Snapshot
kpi = gold_data.get("kpi_snapshot")
if kpi is not None:
    print("Latest KPI Snapshot:")
    print(kpi.to_string())

# %% [markdown]
# ## 5. Basic Visualizations (Plotly)

# %%
try:
    import plotly.express as px
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    
    # Daily new cases with 7-day rolling average
    fig = make_subplots(rows=2, cols=1,
                        subplot_titles=("Daily New Cases", "Mortality Rate %"))
    
    fig.add_trace(
        go.Bar(x=df_daily["date"], y=df_daily.get("new_cases", []),
               name="New Cases", opacity=0.5),
        row=1, col=1,
    )
    
    if "rolling_avg_7d" in df_daily.columns:
        fig.add_trace(
            go.Scatter(x=df_daily["date"], y=df_daily["rolling_avg_7d"],
                       name="7-Day Average", line=dict(color="red", width=2)),
            row=1, col=1,
        )
    
    if "mortality_rate" in df_daily.columns:
        fig.add_trace(
            go.Scatter(x=df_daily["date"], y=df_daily["mortality_rate"],
                       name="Mortality Rate", line=dict(color="darkred")),
            row=2, col=1,
        )
    
    fig.update_layout(height=600, title_text="COVID-19 Morocco Overview")
    fig.show()

except ImportError:
    print("Plotly not installed. Install with: pip install plotly")
    print("Displaying basic stats instead:")
    print(df_daily.describe())

# %% [markdown]
# ## 6. Data Quality Report

# %%
from src.quality.quality_checks import DataQualityFramework

quality = DataQualityFramework(config)
report = quality.run_all_checks(bronze_data, layer="bronze")

print(f"Quality Report Summary:")
print(f"  Overall Passed: {report['overall_passed']}")
print(f"  Checks Passed: {report['summary'].get('passed', 0)}")
print(f"  Checks Failed: {report['summary'].get('failed', 0)}")

# %% [markdown]
# ## 7. Database Query Examples

# %%
from src.database.loader import DatabaseLoader

loader = DatabaseLoader(config, use_sqlite=True)
results = loader.load_all(gold_data)
print(f"Loaded {sum(results.values())} total rows")

# Query the database
result = loader.db.execute(
    "SELECT date, confirmed, deaths, new_cases FROM daily_covid_stats ORDER BY date DESC LIMIT 5"
)
print("\nLatest 5 records:")
for row in result:
    print(f"  {row}")

loader.close()

# %%
print("\nExploration complete!")
