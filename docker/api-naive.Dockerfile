# syntax=docker/dockerfile:1
# Image API « naïve » : sert uniquement de point de comparaison de taille
# (une seule étape, image de base complète, utilisateur root, pas de HEALTHCHECK).
FROM python:3.11

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./

EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
