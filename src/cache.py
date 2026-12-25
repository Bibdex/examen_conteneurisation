"""Cache Redis des requêtes identiques.

Clé = SHA-256(version du modèle + seuil + payload trié), ce qui garantit
qu'un changement de modèle ou de seuil ne sert jamais une réponse obsolète.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

logger = logging.getLogger("credit_api.cache")

_client: redis.Redis | None = None


def _client_instance() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis(
            host=os.getenv("CACHE_HOST", "cache"),
            port=int(os.getenv("CACHE_PORT", "6379")),
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
            decode_responses=True,
            # Échec immédiat : le cache est optionnel, l'API ne doit pas
            # accumuler des secondes de latence si Redis est indisponible.
            retry=Retry(NoBackoff(), 0),
        )
    return _client


def cache_get(key: str) -> dict[str, Any] | None:
    try:
        raw = _client_instance().get(key)
        return json.loads(raw) if raw else None
    except Exception as exc:  # noqa: BLE001 - le cache est optionnel
        logger.warning("Lecture Redis impossible : %s", exc)
        return None


def cache_set(key: str, value: dict[str, Any], ttl: int | None = None) -> None:
    try:
        _client_instance().setex(
            key, ttl or int(os.getenv("CACHE_TTL", "3600")), json.dumps(value)
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Écriture Redis impossible : %s", exc)


def redis_ping() -> bool:
    try:
        return bool(_client_instance().ping())
    except Exception:  # noqa: BLE001
        return False
