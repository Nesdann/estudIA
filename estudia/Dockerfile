FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ESTUDIA_DATA_DIR=/data

RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system estudia \
    && useradd --system --gid estudia --home-dir /app estudia \
    && mkdir -p /app /data \
    && chown -R estudia:estudia /app /data

WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=estudia:estudia app ./app
COPY --chown=estudia:estudia frontend ./frontend

USER estudia
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
