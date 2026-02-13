"""
Dashboard Generator
====================
Generates interactive HTML dashboards using Plotly as a
local alternative to Power BI. Also exports data files
compatible with Power BI import.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from src.utils.logger import PipelineLogger
from src.utils.helpers import ensure_directory, format_number


class DashboardGenerator:
    """
    Generates interactive dashboards and Power BI-ready data exports.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        viz_config = config.get("visualization", {})
        self.output_dir = ensure_directory(viz_config.get("output_dir", "dashboards/generated"))
        self.theme = viz_config.get("theme", "plotly_white")
        self.logger = PipelineLogger("visualization.dashboard", stage="DASHBOARD")
    
    def generate(self, gold_data: Dict[str, pd.DataFrame]) -> List[str]:
        """
        Generate all dashboard outputs.
        
        Args:
            gold_data: Dictionary of Gold layer DataFrames.
        
        Returns:
            List of generated file paths.
        """
        self.logger.info("Generating dashboards...")
        generated_files = []
        
        daily = gold_data.get("daily_summary")
        monthly = gold_data.get("monthly_summary")
        regional = gold_data.get("regional_summary")
        kpi = gold_data.get("kpi_snapshot")
        waves = gold_data.get("wave_analysis")
        
        try:
            import plotly.graph_objects as go
            from plotly.subplots import make_subplots
            import plotly.express as px
            
            # 1. Main Overview Dashboard
            if daily is not None:
                path = self._create_overview_dashboard(daily, kpi, go, make_subplots)
                generated_files.append(str(path))
            
            # 2. Regional Dashboard
            if regional is not None and not regional.empty:
                path = self._create_regional_dashboard(regional, go, px)
                generated_files.append(str(path))
            
            # 3. Trend Analysis Dashboard
            if daily is not None:
                path = self._create_trend_dashboard(daily, waves, go, make_subplots)
                generated_files.append(str(path))
            
            # 4. KPI Cards HTML
            if kpi is not None:
                path = self._create_kpi_cards(kpi)
                generated_files.append(str(path))
            
        except ImportError:
            self.logger.warning("Plotly not installed. Generating Chart.js HTML dashboards.")
            
            # Generate Chart.js-based dashboards as fallback
            if daily is not None:
                path = self._create_chartjs_overview(daily, kpi)
                generated_files.append(str(path))
            
            if regional is not None and not regional.empty:
                path = self._create_chartjs_regional(regional)
                generated_files.append(str(path))
            
            if kpi is not None:
                path = self._create_kpi_cards(kpi)
                generated_files.append(str(path))
        
        # 5. Power BI data exports (always generated)
        bi_files = self._export_power_bi_data(gold_data)
        generated_files.extend(bi_files)
        
        self.logger.success(f"Generated {len(generated_files)} dashboard files")
        return generated_files
    
    def _create_overview_dashboard(self, daily, kpi, go, make_subplots):
        """Create main overview dashboard."""
        self.logger.info("Creating overview dashboard...")
        
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=(
                "Daily New Cases & 7-Day Average",
                "Cumulative Cases & Deaths",
                "Mortality & Recovery Rates",
                "Daily Growth Rate",
                "Active Cases Over Time",
                "Testing Positivity Rate",
            ),
            vertical_spacing=0.08,
            horizontal_spacing=0.08,
        )
        
        # 1. Daily cases + 7-day average
        fig.add_trace(
            go.Bar(
                x=daily["date"], y=daily["new_cases"],
                name="Daily Cases", marker_color="rgba(55, 128, 191, 0.4)",
            ),
            row=1, col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=daily["date"], y=daily["seven_day_avg_cases"],
                name="7-Day Avg", line=dict(color="red", width=2),
            ),
            row=1, col=1,
        )
        
        # 2. Cumulative cases and deaths
        fig.add_trace(
            go.Scatter(
                x=daily["date"], y=daily["confirmed"],
                name="Total Cases", line=dict(color="blue"),
            ),
            row=1, col=2,
        )
        fig.add_trace(
            go.Scatter(
                x=daily["date"], y=daily["deaths"],
                name="Total Deaths", line=dict(color="red"),
            ),
            row=1, col=2,
        )
        
        # 3. Mortality & Recovery rates
        fig.add_trace(
            go.Scatter(
                x=daily["date"], y=daily["mortality_rate"],
                name="Mortality Rate %", line=dict(color="darkred"),
            ),
            row=2, col=1,
        )
        if "recovery_rate" in daily.columns:
            fig.add_trace(
                go.Scatter(
                    x=daily["date"], y=daily["recovery_rate"],
                    name="Recovery Rate %", line=dict(color="green"),
                ),
                row=2, col=1,
            )
        
        # 4. Growth rate
        fig.add_trace(
            go.Scatter(
                x=daily["date"], y=daily["daily_growth_rate"],
                name="Growth Rate %", line=dict(color="orange"),
                fill="tozeroy",
            ),
            row=2, col=2,
        )
        
        # 5. Active cases
        fig.add_trace(
            go.Scatter(
                x=daily["date"], y=daily["active"],
                name="Active Cases", fill="tozeroy",
                line=dict(color="purple"),
            ),
            row=3, col=1,
        )
        
        # 6. Positivity rate
        if "positivity_rate" in daily.columns:
            fig.add_trace(
                go.Scatter(
                    x=daily["date"], y=daily["positivity_rate"],
                    name="Positivity Rate %", line=dict(color="brown"),
                ),
                row=3, col=2,
            )
        
        fig.update_layout(
            title_text="🇲🇦 COVID-19 Morocco - Overview Dashboard",
            height=1200,
            template=self.theme,
            showlegend=True,
            legend=dict(orientation="h", y=-0.05),
        )
        
        output_path = self.output_dir / "overview_dashboard.html"
        fig.write_html(str(output_path), include_plotlyjs="cdn")
        self.logger.info(f"Overview dashboard saved: {output_path}")
        return output_path
    
    def _create_regional_dashboard(self, regional, go, px):
        """Create regional analysis dashboard."""
        self.logger.info("Creating regional dashboard...")
        
        fig = px.bar(
            regional.sort_values("avg_hotspot_index", ascending=True),
            x="avg_hotspot_index",
            y="region",
            orientation="h",
            color="cases_per_100k",
            color_continuous_scale="Reds",
            title="🗺️ Regional Hotspot Index - Morocco COVID-19",
            labels={
                "avg_hotspot_index": "Hotspot Index",
                "region": "Region",
                "cases_per_100k": "Cases/100K",
            },
        )
        
        fig.update_layout(
            height=600,
            template=self.theme,
        )
        
        output_path = self.output_dir / "regional_dashboard.html"
        fig.write_html(str(output_path), include_plotlyjs="cdn")
        self.logger.info(f"Regional dashboard saved: {output_path}")
        return output_path
    
    def _create_trend_dashboard(self, daily, waves, go, make_subplots):
        """Create trend analysis dashboard."""
        self.logger.info("Creating trend dashboard...")
        
        fig = make_subplots(
            rows=2, cols=1,
            subplot_titles=(
                "7-Day Rolling Average with Wave Detection",
                "Doubling Time Trend",
            ),
            vertical_spacing=0.12,
        )
        
        # 7-day average with peaks highlighted
        fig.add_trace(
            go.Scatter(
                x=daily["date"], y=daily["seven_day_avg_cases"],
                name="7-Day Average", line=dict(color="blue", width=2),
                fill="tozeroy", fillcolor="rgba(55, 128, 191, 0.1)",
            ),
            row=1, col=1,
        )
        
        # Highlight peaks
        if "is_peak" in daily.columns:
            peaks = daily[daily["is_peak"] == True]
            if len(peaks) > 0:
                fig.add_trace(
                    go.Scatter(
                        x=peaks["date"], y=peaks["seven_day_avg_cases"],
                        name="Wave Peaks", mode="markers",
                        marker=dict(color="red", size=10, symbol="triangle-up"),
                    ),
                    row=1, col=1,
                )
        
        # Doubling time
        if "doubling_time" in daily.columns:
            dt = daily[daily["doubling_time"].notna() & (daily["doubling_time"] < 365)]
            fig.add_trace(
                go.Scatter(
                    x=dt["date"], y=dt["doubling_time"],
                    name="Doubling Time (days)", line=dict(color="green"),
                ),
                row=2, col=1,
            )
        
        fig.update_layout(
            title_text="📈 COVID-19 Morocco - Trend Analysis",
            height=800,
            template=self.theme,
        )
        
        output_path = self.output_dir / "trend_dashboard.html"
        fig.write_html(str(output_path), include_plotlyjs="cdn")
        self.logger.info(f"Trend dashboard saved: {output_path}")
        return output_path
    
    def _create_kpi_cards(self, kpi: pd.DataFrame) -> Path:
        """Create KPI cards as standalone HTML."""
        self.logger.info("Creating KPI cards...")
        
        row = kpi.iloc[0] if len(kpi) > 0 else {}
        
        cards_html = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>COVID-19 Morocco - KPI Dashboard</title>
<style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { font-family: 'Segoe UI', sans-serif; background: #f0f2f5; padding: 20px; }
    h1 { text-align: center; color: #1a1a2e; margin-bottom: 20px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; max-width: 1200px; margin: 0 auto; }
    .card { background: white; border-radius: 12px; padding: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); transition: transform 0.2s; }
    .card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
    .card .label { font-size: 12px; color: #666; text-transform: uppercase; letter-spacing: 0.5px; }
    .card .value { font-size: 28px; font-weight: 700; color: #1a1a2e; margin: 8px 0; }
    .card .unit { font-size: 12px; color: #999; }
    .card.red .value { color: #e74c3c; }
    .card.green .value { color: #27ae60; }
    .card.blue .value { color: #2980b9; }
    .card.orange .value { color: #f39c12; }
    .footer { text-align: center; margin-top: 20px; color: #999; font-size: 12px; }
</style></head><body>
<h1>🇲🇦 COVID-19 Morocco - Key Performance Indicators</h1>
<div class="grid">"""
        
        kpis = [
            ("Total Confirmed", "kpi_01_total_confirmed", "blue", "cases"),
            ("Daily New Cases", "kpi_02_daily_new_cases", "orange", "today"),
            ("7-Day Average", "kpi_03_seven_day_avg", "blue", "cases/day"),
            ("Total Deaths", "kpi_04_total_deaths", "red", "deaths"),
            ("Mortality Rate", "kpi_05_mortality_rate", "red", "%"),
            ("Recovery Rate", "kpi_06_recovery_rate", "green", "%"),
            ("Active Cases", "kpi_07_active_cases", "orange", "active"),
            ("Growth Rate", "kpi_08_growth_rate", "orange", "%"),
            ("Doubling Time", "kpi_09_doubling_time", "green", "days"),
            ("Cases/100K", "kpi_10_cases_per_100k", "blue", "per 100K"),
            ("Deaths/100K", "kpi_11_deaths_per_100k", "red", "per 100K"),
            ("Hotspot Index", "kpi_12_hotspot_index", "orange", "index"),
            ("Positivity Rate", "kpi_13_positivity_rate", "red", "%"),
            ("Weekly Trend", "kpi_14_weekly_trend", "blue", ""),
            ("Peak Status", "kpi_15_is_peak", "orange", ""),
        ]
        
        for label, key, color, unit in kpis:
            value = row.get(key, 0)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                display_value = format_number(value) if value > 1000 else f"{value:,.2f}" if isinstance(value, float) else f"{value:,}"
            else:
                display_value = str(value)
            
            cards_html += f"""
    <div class="card {color}">
        <div class="label">{label}</div>
        <div class="value">{display_value}</div>
        <div class="unit">{unit}</div>
    </div>"""
        
        cards_html += f"""
</div>
<div class="footer">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | COVID-19 Morocco Analytics Pipeline</div>
</body></html>"""
        
        output_path = self.output_dir / "kpi_cards.html"
        with open(output_path, "w") as f:
            f.write(cards_html)
        
        self.logger.info(f"KPI cards saved: {output_path}")
        return output_path
    
    def _create_chartjs_overview(self, daily: pd.DataFrame, kpi) -> Path:
        """Create overview dashboard using Chart.js (no plotly needed)."""
        self.logger.info("Creating Chart.js overview dashboard...")
        
        # Sample every Nth point for performance
        step = max(1, len(daily) // 300)
        sampled = daily.iloc[::step].copy()
        
        dates = sampled["date"].astype(str).tolist()
        new_cases = sampled["new_cases"].fillna(0).tolist()
        seven_day = sampled["seven_day_avg_cases"].fillna(0).tolist()
        confirmed = sampled["confirmed"].fillna(0).tolist()
        deaths = sampled["deaths"].fillna(0).tolist()
        mortality = sampled["mortality_rate"].fillna(0).tolist()
        recovery = sampled["recovery_rate"].fillna(0).tolist() if "recovery_rate" in sampled else []
        active = sampled["active"].fillna(0).tolist()
        
        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>COVID-19 Morocco - Overview Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: 'Segoe UI', sans-serif; background: #f5f6fa; padding: 20px; }}
    h1 {{ text-align: center; color: #2c3e50; margin-bottom: 24px; font-size: 24px; }}
    .charts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(500px, 1fr)); gap: 20px; max-width: 1400px; margin: 0 auto; }}
    .chart-card {{ background: white; border-radius: 12px; padding: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
    .chart-card h3 {{ color: #34495e; margin-bottom: 12px; font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; }}
    canvas {{ max-height: 300px; }}
    .footer {{ text-align: center; margin-top: 20px; color: #95a5a6; font-size: 12px; }}
</style></head><body>
<h1>COVID-19 Morocco - Overview Dashboard</h1>
<div class="charts">
    <div class="chart-card"><h3>Daily New Cases & 7-Day Average</h3><canvas id="c1"></canvas></div>
    <div class="chart-card"><h3>Cumulative Cases & Deaths</h3><canvas id="c2"></canvas></div>
    <div class="chart-card"><h3>Mortality & Recovery Rates (%)</h3><canvas id="c3"></canvas></div>
    <div class="chart-card"><h3>Active Cases</h3><canvas id="c4"></canvas></div>
</div>
<div class="footer">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | COVID-19 Morocco Analytics Pipeline</div>
<script>
const dates = {json.dumps(dates)};
const newCases = {json.dumps(new_cases)};
const sevenDay = {json.dumps(seven_day)};
const confirmed = {json.dumps(confirmed)};
const deathsArr = {json.dumps(deaths)};
const mortality = {json.dumps(mortality)};
const recovery = {json.dumps(recovery)};
const active = {json.dumps(active)};

const opt = (t) => ({{ responsive: true, plugins: {{ legend: {{ position: 'bottom' }}, title: {{ display: false }} }}, scales: {{ x: {{ display: true, ticks: {{ maxTicksLimit: 8 }} }} }} }});

new Chart('c1', {{ type: 'bar', data: {{ labels: dates, datasets: [
    {{ label: 'Daily Cases', data: newCases, backgroundColor: 'rgba(52,152,219,0.3)', borderColor: 'rgba(52,152,219,0.6)', borderWidth: 1 }},
    {{ label: '7-Day Avg', data: sevenDay, type: 'line', borderColor: '#e74c3c', borderWidth: 2, pointRadius: 0, fill: false }}
]}}, options: opt() }});

new Chart('c2', {{ type: 'line', data: {{ labels: dates, datasets: [
    {{ label: 'Total Cases', data: confirmed, borderColor: '#3498db', borderWidth: 2, pointRadius: 0, fill: false }},
    {{ label: 'Total Deaths', data: deathsArr, borderColor: '#e74c3c', borderWidth: 2, pointRadius: 0, fill: false }}
]}}, options: opt() }});

new Chart('c3', {{ type: 'line', data: {{ labels: dates, datasets: [
    {{ label: 'Mortality Rate %', data: mortality, borderColor: '#c0392b', borderWidth: 2, pointRadius: 0, fill: false }},
    {{ label: 'Recovery Rate %', data: recovery, borderColor: '#27ae60', borderWidth: 2, pointRadius: 0, fill: false }}
]}}, options: opt() }});

new Chart('c4', {{ type: 'line', data: {{ labels: dates, datasets: [
    {{ label: 'Active Cases', data: active, borderColor: '#8e44ad', backgroundColor: 'rgba(142,68,173,0.1)', borderWidth: 2, pointRadius: 0, fill: true }}
]}}, options: opt() }});
</script></body></html>"""
        
        output_path = self.output_dir / "overview_dashboard.html"
        with open(output_path, "w") as f:
            f.write(html)
        self.logger.info(f"Chart.js overview dashboard saved: {output_path}")
        return output_path
    
    def _create_chartjs_regional(self, regional: pd.DataFrame) -> Path:
        """Create regional dashboard using Chart.js."""
        self.logger.info("Creating Chart.js regional dashboard...")
        
        sorted_df = regional.sort_values("avg_hotspot_index", ascending=True)
        regions = sorted_df["region"].tolist()
        hotspot = sorted_df["avg_hotspot_index"].fillna(0).round(2).tolist()
        cases_100k = sorted_df["cases_per_100k"].fillna(0).round(2).tolist()
        
        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>COVID-19 Morocco - Regional Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
    body {{ font-family: 'Segoe UI', sans-serif; background: #f5f6fa; padding: 20px; }}
    h1 {{ text-align: center; color: #2c3e50; margin-bottom: 24px; }}
    .chart-card {{ background: white; border-radius: 12px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); max-width: 900px; margin: 0 auto; }}
</style></head><body>
<h1>COVID-19 Morocco - Regional Hotspot Analysis</h1>
<div class="chart-card"><canvas id="r1" height="400"></canvas></div>
<script>
new Chart('r1', {{
    type: 'bar',
    data: {{
        labels: {json.dumps(regions)},
        datasets: [
            {{ label: 'Hotspot Index', data: {json.dumps(hotspot)}, backgroundColor: 'rgba(231,76,60,0.6)', borderColor: '#e74c3c', borderWidth: 1 }},
            {{ label: 'Cases/100K', data: {json.dumps(cases_100k)}, backgroundColor: 'rgba(52,152,219,0.6)', borderColor: '#3498db', borderWidth: 1 }}
        ]
    }},
    options: {{ indexAxis: 'y', responsive: true, plugins: {{ legend: {{ position: 'bottom' }} }} }}
}});
</script></body></html>"""
        
        output_path = self.output_dir / "regional_dashboard.html"
        with open(output_path, "w") as f:
            f.write(html)
        self.logger.info(f"Chart.js regional dashboard saved: {output_path}")
        return output_path
    
    def _export_power_bi_data(self, gold_data: Dict[str, pd.DataFrame]) -> List[str]:
        """Export data files ready for Power BI import."""
        self.logger.info("Exporting Power BI data files...")
        
        bi_dir = ensure_directory(self.output_dir / "power_bi_data")
        exported = []
        
        for name, df in gold_data.items():
            if df is not None and not df.empty:
                csv_path = bi_dir / f"{name}.csv"
                df.to_csv(csv_path, index=False)
                exported.append(str(csv_path))
        
        self.logger.info(f"Exported {len(exported)} Power BI data files")
        return exported
