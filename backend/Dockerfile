FROM python:3.12-slim

WORKDIR /workspace

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/workspace/backend
ENV WORKSPACE_ROOT=/workspace

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r ./requirements.txt

COPY backend/ ./backend/
COPY policies/ ./policies/
COPY migrations/ ./migrations/
COPY demo-shop/ ./demo-shop/

WORKDIR /workspace/backend

EXPOSE 8100

HEALTHCHECK --interval=5s --timeout=3s --retries=10 --start-period=5s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100"]
