# syntax=docker/dockerfile:1
# Image d'entraînement : multi-stage, non root, écrit dans /models.
FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements-train.txt .
RUN pip install --no-cache-dir -r requirements-train.txt

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"

RUN useradd --create-home --uid 10001 appuser

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY src/ ./src/
# Le jeu de données (80 Ko) est intégré à l'image pour garantir la
# reproductibilité de l'entraînement sans accès réseau.
COPY data/raw/german.data /data/german.data

RUN mkdir -p /models && chown appuser:appuser /models

USER appuser

ENTRYPOINT ["python", "/app/src/train.py"]
CMD ["--data", "/data/german.data", "--out", "/models"]
