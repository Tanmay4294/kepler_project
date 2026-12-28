FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FORMGUARD_DATABASE_PATH=/data/formguard/formguard.sqlite3 \
    FORMGUARD_STORAGE_DIR=/data/formguard/uploads \
    FORMGUARD_SESSION_TTL_SECONDS=86400 \
    FORMGUARD_CLEANUP_INTERVAL_SECONDS=60 \
    FORMGUARD_RATE_LIMIT_ENABLED=true \
    FORMGUARD_TRUST_PROXY_HEADERS=true

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-osd \
    libglib2.0-0 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/

RUN useradd --create-home --shell /usr/sbin/nologin formguard \
    && mkdir -p /data/formguard/uploads \
    && chown -R formguard:formguard /data/formguard /app

USER formguard
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
