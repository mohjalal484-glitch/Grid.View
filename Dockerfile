FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GRIDVIEW_ENV=production \
    GRIDVIEW_INSTANCE_PATH=/data \
    GRIDVIEW_UPLOAD_FOLDER=/data/listing_uploads \
    GRIDVIEW_VERIFICATION_FOLDER=/data/private_verification \
    GRIDVIEW_COOKIE_SECURE=true

WORKDIR /app
COPY . .
RUN apt-get update && apt-get install -y --no-install-recommends util-linux \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir . \
    && mkdir -p /data/listing_uploads /data/private_verification \
    && useradd --create-home --uid 10001 gridview \
    && chown -R gridview:gridview /data

ENTRYPOINT ["sh", "/app/entrypoint.sh"]
EXPOSE 8000
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} app:app"]
