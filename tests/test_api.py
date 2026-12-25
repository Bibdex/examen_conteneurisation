"""Tests de l'API de scoring (sans PostgreSQL ni Redis)."""
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)

PAYLOAD = {
    "status_checking_account": "A11",
    "duration_months": 24,
    "credit_history": "A32",
    "purpose": "A43",
    "credit_amount": 5951,
    "savings_account": "A61",
    "employment_since": "A73",
    "installment_rate": 2,
    "personal_status_sex": "A92",
    "other_debtors": "A101",
    "residence_since": 2,
    "property": "A121",
    "age": 30,
    "other_installment_plans": "A143",
    "housing": "A152",
    "num_existing_credits": 1,
    "job": "A173",
    "num_dependents": 1,
    "telephone": "A191",
    "foreign_worker": "A201",
}


def test_health_returns_model_loaded():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["model_loaded"] is True
    assert body["model_version"] == "v1"


def test_model_info_exposes_metrics():
    response = client.get("/model-info")
    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] == "v1"
    assert "roc_auc" in body
    assert "trained_at" in body


def test_predict_returns_a_decision():
    response = client.post("/predict", json=PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] in {"approve", "refuse"}
    assert 0.0 <= body["risk_score"] <= 1.0
    assert body["model_version"] == "v1"
    assert body["latency_ms"] >= 0


def test_predict_rejects_invalid_age():
    response = client.post("/predict", json={**PAYLOAD, "age": 5})
    assert response.status_code == 422


def test_predict_rejects_unknown_category():
    response = client.post("/predict", json={**PAYLOAD, "purpose": "A99"})
    assert response.status_code == 422


def test_metrics_are_prometheus_text():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "prediction_requests_total" in response.text
    assert "model_training_refusal_rate" in response.text
