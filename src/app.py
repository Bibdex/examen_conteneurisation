"""API FastAPI de scoring crédit — Sujet 1.

Endpoints :
  POST /predict       -> décision (approve/refuse), score de risque, latence
  GET  /health        -> état du modèle, de PostgreSQL et de Redis
  GET  /metrics       -> métriques au format Prometheus
  GET  /model-info    -> version, date d'entraînement, AUC, seuil

La version du modèle est fournie par MODEL_VERSION, jamais codée en dur.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import pickle
import threading
import time
from contextlib import asynccontextmanager
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import generate_latest
from pydantic import BaseModel, Field

try:  # emplacement selon la version de prometheus_client
    from prometheus_client import CONTENT_TYPE_LATEST
except ImportError:  # pragma: no cover
    from prometheus_client.exposition import CONTENT_TYPE_LATEST

from cache import cache_get, cache_set, redis_ping
from db import db_ping, log_prediction
from features import CATEGORICAL_COLUMNS, COLUMNS, NUMERIC_COLUMNS
from metrics import (
    CACHE_HITS,
    HTTP_REQUESTS,
    MODEL_LOADED,
    MODEL_TRAINING_REFUSAL_RATE,
    PREDICTION_ERRORS,
    PREDICTIONS,
    PREDICTION_LATENCY,
)

MODEL_DIR = os.getenv("MODEL_DIR", "/models")
MODEL_VERSION = os.getenv("MODEL_VERSION", "v1")
THRESHOLD = float(os.getenv("THRESHOLD", "0.5"))
MODEL_WAIT_SECONDS = int(os.getenv("MODEL_WAIT_SECONDS", "180"))
FAIL_ON_START = os.getenv("FAIL_ON_START", "false").lower() == "true"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("credit_api")

if FAIL_ON_START:
    # Sert uniquement à la démonstration de rollback (Swarm et Kubernetes).
    logger.error("FAIL_ON_START=true : arrêt volontaire pour démontrer le rollback")
    os._exit(1)


class ModelManager:
    """Chargement du modèle, avec reprise si le volume n'est pas encore prêt."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pipeline: Any = None
        self._metrics: dict[str, Any] = {}
        self.ready = False

    def load_once(self) -> bool:
        model_path = os.path.join(MODEL_DIR, f"model_{MODEL_VERSION}.pkl")
        if not os.path.exists(model_path):
            return False
        try:
            with open(model_path, "rb") as handle:
                pipeline = pickle.load(handle)
            metrics: dict[str, Any] = {}
            metrics_path = os.path.join(MODEL_DIR, "metrics.json")
            if os.path.exists(metrics_path):
                with open(metrics_path, encoding="utf-8") as handle:
                    metrics = json.load(handle)
            info = metrics.get(MODEL_VERSION, {})
            with self._lock:
                self._pipeline = pipeline
                self._metrics = info
                self.ready = True
            MODEL_LOADED.set(1)
            if "refusal_rate_training" in info:
                MODEL_TRAINING_REFUSAL_RATE.labels(MODEL_VERSION).set(
                    float(info["refusal_rate_training"])
                )
            logger.info(
                "Modèle %s chargé (AUC=%s)",
                MODEL_VERSION,
                info.get("roc_auc", "n/a"),
            )
            return True
        except Exception:  # noqa: BLE001
            logger.exception("Échec de chargement du modèle")
            return False

    def wait_until_loaded(self) -> None:
        deadline = time.time() + MODEL_WAIT_SECONDS
        while not self.ready:
            if not self.load_once():
                if time.time() > deadline:
                    logger.error(
                        "Modèle %s introuvable dans %s après %s s",
                        MODEL_VERSION,
                        MODEL_DIR,
                        MODEL_WAIT_SECONDS,
                    )
                time.sleep(2)

    @property
    def pipeline(self) -> Any:
        with self._lock:
            return self._pipeline

    @property
    def metrics(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._metrics)


MANAGER = ModelManager()
# Chargement immédiat si le modèle est déjà présent ; sinon le thread de
# reprise (lifespan) réessaie jusqu'à MODEL_WAIT_SECONDS.
MANAGER.load_once()


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=MANAGER.wait_until_loaded, daemon=True).start()
    yield


app = FastAPI(
    title="Credit Scoring API",
    description="API de scoring crédit conteneurisée (Sujet 1)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreditRequest(BaseModel):
    """Un dossier de crédit : les 20 variables du jeu German Credit."""

    status_checking_account: str = Field(pattern=r"^A1[1-4]$")
    duration_months: int = Field(ge=1, le=120)
    credit_history: str = Field(pattern=r"^A3[0-4]$")
    purpose: str = Field(pattern=r"^A4[0-9]$")
    credit_amount: int = Field(gt=0, le=10_000_000)
    savings_account: str = Field(pattern=r"^A6[1-5]$")
    employment_since: str = Field(pattern=r"^A7[1-5]$")
    installment_rate: int = Field(ge=1, le=4)
    personal_status_sex: str = Field(pattern=r"^A9[1-5]$")
    other_debtors: str = Field(pattern=r"^A10[1-3]$")
    residence_since: int = Field(ge=1, le=8)
    property: str = Field(pattern=r"^A12[1-4]$")
    age: int = Field(ge=18, le=100)
    other_installment_plans: str = Field(pattern=r"^A14[1-3]$")
    housing: str = Field(pattern=r"^A15[1-3]$")
    num_existing_credits: int = Field(ge=1, le=4)
    job: str = Field(pattern=r"^A17[1-4]$")
    num_dependents: int = Field(ge=1, le=2)
    telephone: str = Field(pattern=r"^A19[12]$")
    foreign_worker: str = Field(pattern=r"^A20[12]$")


class CreditResponse(BaseModel):
    decision: str
    risk_score: float
    probability_good: float
    model_version: str
    latency_ms: float
    cached: bool


def _cache_key(payload: dict[str, Any]) -> str:
    digest = hashlib.sha256(
        f"{MODEL_VERSION}|{THRESHOLD}|".encode()
        + json.dumps(payload, sort_keys=True).encode()
    )
    return digest.hexdigest()


@app.middleware("http")
async def count_requests(request: Request, call_next):
    response = await call_next(request)
    HTTP_REQUESTS.labels(
        request.method, request.url.path, str(response.status_code)
    ).inc()
    return response


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "credit-scoring-api",
        "model_version": MODEL_VERSION,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health() -> JSONResponse:
    model_ok = MANAGER.ready
    body = {
        "status": "ok" if model_ok else "loading",
        "model_version": MODEL_VERSION,
        "model_loaded": model_ok,
        "database": "ok" if db_ping() else "unavailable",
        "cache": "ok" if redis_ping() else "unavailable",
        "threshold": THRESHOLD,
    }
    return JSONResponse(status_code=200 if model_ok else 503, content=body)


@app.get("/metrics")
def metrics_endpoint() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/model-info")
def model_info() -> dict[str, Any]:
    if not MANAGER.ready:
        raise HTTPException(status_code=503, detail="Modèle non chargé")
    info = MANAGER.metrics
    info.update(
        {
            "model_version": MODEL_VERSION,
            "threshold": THRESHOLD,
            "categorical_features": CATEGORICAL_COLUMNS,
            "numeric_features": NUMERIC_COLUMNS,
        }
    )
    return info


@app.post("/predict", response_model=CreditResponse)
def predict(request: CreditRequest) -> CreditResponse:
    if not MANAGER.ready:
        PREDICTION_ERRORS.labels("model_not_loaded").inc()
        raise HTTPException(status_code=503, detail="Modèle non chargé")

    started = time.perf_counter()
    payload = request.model_dump()
    key = _cache_key(payload)

    cached = cache_get(key)
    if cached is not None:
        data = cached
        CACHE_HITS.labels("hit").inc()
    else:
        try:
            frame = pd.DataFrame([{column: payload[column] for column in COLUMNS}])
            probability_good = float(MANAGER.pipeline.predict_proba(frame)[0, 1])
        except Exception:  # noqa: BLE001
            PREDICTION_ERRORS.labels("inference").inc()
            logger.exception("Échec d'inférence")
            raise HTTPException(status_code=500, detail="Erreur d'inférence")
        CACHE_HITS.labels("miss").inc()
        risk_score = round(1.0 - probability_good, 6)
        decision = "approve" if risk_score < THRESHOLD else "refuse"
        data = {
            "decision": decision,
            "risk_score": risk_score,
            "probability_good": round(probability_good, 6),
            "model_version": MODEL_VERSION,
        }
        cache_set(key, data)

    latency_ms = (time.perf_counter() - started) * 1000
    PREDICTIONS.labels(MODEL_VERSION, data["decision"]).inc()
    PREDICTION_LATENCY.labels(MODEL_VERSION).observe(latency_ms / 1000)
    log_prediction(
        MODEL_VERSION,
        payload,
        data["risk_score"],
        data["decision"],
        latency_ms,
    )

    return CreditResponse(
        decision=data["decision"],
        risk_score=data["risk_score"],
        probability_good=data["probability_good"],
        model_version=data["model_version"],
        latency_ms=round(latency_ms, 2),
        cached=cached is not None,
    )
