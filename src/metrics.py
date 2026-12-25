"""Métriques Prometheus exposées par l'API."""
from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Requêtes HTTP traitées",
    ["method", "path", "status"],
)
PREDICTIONS = Counter(
    "prediction_requests_total",
    "Prédictions réalisées",
    ["model_version", "decision"],
)
PREDICTION_LATENCY = Histogram(
    "prediction_latency_seconds",
    "Latence des prédictions (hors journalisation)",
    ["model_version"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0),
)
PREDICTION_ERRORS = Counter(
    "prediction_errors_total",
    "Prédictions en erreur",
    ["reason"],
)
CACHE_HITS = Counter(
    "cache_hits_total",
    "Résultats du cache Redis",
    ["result"],
)
MODEL_LOADED = Gauge("model_loaded", "1 si le modèle est chargé en mémoire")
MODEL_TRAINING_REFUSAL_RATE = Gauge(
    "model_training_refusal_rate",
    "Taux de refus constaté à l'entraînement (référence de dérive)",
    ["model_version"],
)
MODEL_VERSION_INFO = Gauge(
    "model_version_info",
    "Version du modèle servie (valeur informative)",
    ["model_version"],
)
