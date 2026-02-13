FROM python:3.11-slim

LABEL maintainer="data-engineer"
LABEL description="COVID-19 Morocco Analytics Pipeline"

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first for caching
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Create data directories
RUN mkdir -p data/bronze data/silver data/gold \
    logs/quality_reports \
    dashboards/generated/power_bi_data

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PIPELINE_ENV=docker

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import src; print('OK')" || exit 1

# Default command: run pipeline in demo mode
ENTRYPOINT ["python", "-m", "src.main"]
CMD ["--mode", "demo"]
