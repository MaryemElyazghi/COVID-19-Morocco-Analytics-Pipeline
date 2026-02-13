.PHONY: help install demo full refresh api test lint clean docker-up docker-down

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies
	python -m pip install --upgrade pip
	pip install -r requirements.txt

install-dev: ## Install dev dependencies
	python -m pip install --upgrade pip
	pip install -r requirements.txt
	pre-commit install

demo: ## Run pipeline in demo mode (no external dependencies)
	python -m src.main --mode demo

full: ## Run full pipeline (requires PostgreSQL)
	python -m src.main --mode full

refresh: ## Refresh pipeline (skip ingestion)
	python -m src.main --mode refresh

api: ## Start the FastAPI server (port 8000)
	uvicorn src.api.app:app --reload --host 0.0.0.0 --port 8000

api-prod: ## Start API in production mode
	uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --workers 4

test: ## Run unit tests
	python -m pytest tests/unit/ -v --tb=short

test-all: ## Run all tests with coverage
	python -m pytest tests/ -v --tb=short --cov=src --cov-report=html --cov-report=term-missing

test-integration: ## Run integration tests
	python -m pytest tests/integration/ -v --tb=short

lint: ## Run linters
	black --check src/ tests/
	flake8 src/ tests/ --max-line-length 100
	isort --check-only src/ tests/

format: ## Auto-format code
	black src/ tests/
	isort src/ tests/

clean: ## Clean generated files
	rm -rf data/raw/*.json data/processed/*.parquet data/delta/*.parquet
	rm -rf dashboards/generated/*.html dashboards/generated/power_bi_data/
	rm -rf logs/*.log logs/quality_reports/
	rm -rf data/*.db
	rm -rf __pycache__ .pytest_cache htmlcov .coverage
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

docker-up: ## Start Docker services (PostgreSQL + Airflow)
	docker-compose up -d

docker-down: ## Stop Docker services
	docker-compose down

docker-build: ## Build Docker image
	docker-compose build

docker-run: ## Run pipeline in Docker
	docker-compose run --rm pipeline python -m src.main --mode full
