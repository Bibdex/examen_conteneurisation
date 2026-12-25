"""Journalisation des prédictions dans PostgreSQL.

La base est utilisée pour :
  * tracer chaque prédiction (entrées, score, version, latence) ;
  * comparer les versions de modèle pendant le canary ;
  * calculer les taux d'erreur / distributions de scores dans Grafana.

L'API doit rester disponible même si la base est momentanément indisponible :
toute erreur est journalisée en avertissement, jamais remontée au client.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

import psycopg2

logger = logging.getLogger("credit_api.db")

_DDL = """
CREATE TABLE IF NOT EXISTS predictions (
    id BIGSERIAL PRIMARY KEY,
    model_version TEXT NOT NULL,
    input JSONB NOT NULL,
    risk_score DOUBLE PRECISION NOT NULL,
    decision TEXT NOT NULL,
    latency_ms DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def _password() -> str:
    """Mot de passe lu du secret Swarm (fichier) ou de l'environnement."""
    path = os.getenv("POSTGRES_PASSWORD_FILE")
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            return handle.read().strip()
    return os.getenv("POSTGRES_PASSWORD", "")


def _connect():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "credit"),
        user=os.getenv("DB_USER", "credit"),
        password=_password(),
        connect_timeout=1,
    )


def log_prediction(
    model_version: str,
    payload: dict[str, Any],
    risk_score: float,
    decision: str,
    latency_ms: float,
) -> bool:
    """Insère une prédiction. Renvoie False si la base est indisponible."""
    conn = None
    try:
        conn = _connect()
        with conn:
            with conn.cursor() as cur:
                cur.execute(_DDL)
                cur.execute(
                    """
                    INSERT INTO predictions
                        (model_version, input, risk_score, decision, latency_ms)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        model_version,
                        json.dumps(payload),
                        float(risk_score),
                        decision,
                        float(latency_ms),
                    ),
                )
        return True
    except Exception as exc:  # noqa: BLE001 - l'API ne doit jamais échouer sur la base
        logger.warning("Journalisation PostgreSQL impossible : %s", exc)
        return False
    finally:
        if conn is not None:
            conn.close()


def db_ping() -> bool:
    """Test de connectivité rapide pour /health."""
    conn = None
    try:
        conn = _connect()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001
        return False
    finally:
        if conn is not None:
            conn.close()
