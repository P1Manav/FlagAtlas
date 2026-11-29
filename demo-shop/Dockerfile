FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY demo-shop/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY demo-shop/ .
COPY scripts/ ./scripts/

EXPOSE 8200

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8200"]
