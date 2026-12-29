FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .
COPY seed/ ./seed/

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && python -m seed.load_seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
