#!/usr/bin/env bash
# =============================================
# COVID-19 Morocco Pipeline - Full Mode
# =============================================
# Runs the pipeline with live API data and PostgreSQL.
# Requires: Docker (for PostgreSQL) or external PostgreSQL.
# =============================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "============================================="
echo "  COVID-19 Morocco Analytics Pipeline"
echo "  Mode: FULL"
echo "============================================="
echo ""

# Check dependencies
if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 is not installed."
    exit 1
fi

# Check virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
else
    source venv/bin/activate
fi

# Start PostgreSQL if Docker is available
if command -v docker &> /dev/null; then
    echo "Starting PostgreSQL with Docker..."
    docker-compose up -d postgres 2>/dev/null || {
        echo "WARNING: docker-compose failed. Starting standalone PostgreSQL..."
        docker run -d --name covid-postgres \
            -e POSTGRES_DB=covid_morocco \
            -e POSTGRES_USER=covid_user \
            -e POSTGRES_PASSWORD=covid_pass \
            -p 5432:5432 \
            postgres:15-alpine 2>/dev/null || echo "PostgreSQL may already be running."
    }
    echo "Waiting for PostgreSQL to be ready..."
    sleep 5
else
    echo "WARNING: Docker not found. Pipeline will fall back to SQLite."
fi

# Copy .env if not exists
if [ ! -f "config/.env" ]; then
    cp config/.env.example config/.env
    echo "Created config/.env from template"
fi

# Create directories
mkdir -p data/raw data/processed data/delta logs dashboards/generated

# Run pipeline
echo ""
echo "Starting pipeline..."
echo ""
python -m src.main --mode full

echo ""
echo "============================================="
echo "  Pipeline Complete!"
echo "  Dashboards: dashboards/generated/"
echo "  Database:   PostgreSQL (localhost:5432)"
echo "============================================="
