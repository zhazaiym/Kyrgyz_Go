FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt ./
COPY scripts/build_fixed_pillow.py ./scripts/build_fixed_pillow.py
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg build-essential libjpeg-dev zlib1g-dev libtiff-dev \
        libfreetype6-dev liblcms2-dev libwebp-dev libopenjp2-7-dev \
    && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir --upgrade "pip>=26.2" \
    && python scripts/build_fixed_pillow.py --wheel-dir /tmp/kyrgyzgo-pillow-wheels \
    && python -m pip install --no-cache-dir --find-links /tmp/kyrgyzgo-pillow-wheels -r requirements.txt \
    && rm -rf /tmp/kyrgyzgo-pillow-wheels \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /app app \
    && mkdir /app/media \
    && chown app:app /app/media

COPY --chown=app:app Dockerfile main.py create_admin.py alembic.ini ./
COPY --chown=app:app ML ./ML
COPY --chown=app:app mysite ./mysite
COPY --chown=app:app alembic ./alembic
COPY --chown=app:app scripts/ ./scripts/

USER app
EXPOSE 8000

CMD ["sh", "-c", "python -m alembic upgrade head && exec python -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --limit-concurrency 128 --backlog 256 --timeout-keep-alive 5 --ws-max-size 16384 --ws-max-queue 8 --ws-per-message-deflate false"]
