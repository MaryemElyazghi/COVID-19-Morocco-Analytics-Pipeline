#!/usr/bin/env bash
# =============================================
# COVID-19 Morocco Pipeline - Demo Mode
# =============================================
# Runs the pipeline with generated sample data.
# No external services required.
# =============================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "============================================="
echo "  COVID-19 Morocco Analytics Pipeline"
echo "  Mode: DEMO"
echo "============================================="
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 is not installed."
    exit 1
fi

# Check virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "Installing dependencies..."
    source venv/bin/activate
    pip install -r requirements.txt
else
    source venv/bin/activate
fi

# Create directories
mkdir -p data/raw data/processed data/delta logs dashboards/generated

# Run pipeline
echo ""
echo "Starting pipeline..."
echo ""
python -m src.main --mode demo

echo ""
echo "============================================="
echo "  Pipeline Complete!"
echo "  Check dashboards/generated/ for outputs"
echo "  Check data/covid_morocco.db for SQLite data"
echo "============================================="
