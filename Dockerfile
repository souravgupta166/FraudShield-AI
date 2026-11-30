
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

# Create a non-root application user
RUN groupadd --system app && \
    useradd --system --gid app --create-home app

# Install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy configuration files
COPY pytest.ini .
COPY alembic.ini .

# Copy application directories
COPY db ./db
COPY api ./api
COPY app ./app
COPY src ./src
COPY scripts ./scripts
COPY tests ./tests

# Run as non-root user
USER app

# Expose application port
EXPOSE 8000

# Apply database migrations, then start FastAPI
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
