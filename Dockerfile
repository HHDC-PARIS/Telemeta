# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv/telemeta:/srv/telemeta/app

WORKDIR /srv/telemeta

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml setup.py README.rst requirements.txt ./
COPY telemeta ./telemeta
COPY app ./app

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -e ".[postgres,celery]"

RUN mkdir -p /srv/telemeta/data/media /srv/telemeta/data/static

EXPOSE 8000

CMD ["gunicorn", "--chdir", "/srv/telemeta/app", "--bind", "0.0.0.0:8000", "--workers", "3", "wsgi:application"]
