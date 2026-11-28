FROM python:3.12-slim

WORKDIR /workspace

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/workspace/backend
ENV WORKSPACE_ROOT=/workspace
ENV PORT=8100

# Install curl for reliable healthchecks
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r ./requirements.txt

# Create non-root user and ensure runtime directories exist with proper permissions
RUN useradd -m -u 1000 appuser && \
    mkdir -p /workspace/.runtime && \
    chown -R appuser:appuser /workspace

COPY --chown=appuser:appuser backend/ ./backend/
COPY --chown=appuser:appuser policies/ ./policies/
COPY --chown=appuser:appuser migrations/ ./migrations/
COPY --chown=appuser:appuser demo-shop/ ./demo-shop/

USER appuser
WORKDIR /workspace/backend

EXPOSE 8100

HEALTHCHECK --interval=5s --timeout=3s --retries=10 --start-period=5s \
  CMD curl -f http://127.0.0.1:${PORT:-8100}/health || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8100}"]
