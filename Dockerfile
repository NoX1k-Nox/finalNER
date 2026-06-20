FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN pip install --no-cache-dir uv

# Copy dependency files and local graphiti package first (for layer caching)
COPY pyproject.toml uv.lock ./
COPY graphiti/ ./graphiti/

# Install all dependencies into a virtualenv at /app/.venv
RUN uv sync --no-dev --frozen

# Copy application code (changes more often than deps)
COPY app/ ./app/

RUN mkdir -p /app/logs /app/outputs

ENV PYTHONUNBUFFERED=1

CMD ["/app/.venv/bin/uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
