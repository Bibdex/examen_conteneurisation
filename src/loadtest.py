"""Générateur de charge simple pour l'API de scoring.

Exemple :
    python src/loadtest.py --url http://localhost:8000 --n 2000 --concurrency 10

Affiche le débit, la latence p50/p95/p99 et le nombre d'erreurs.
Code de sortie 1 si au moins une requête a échoué (utile pour prouver
l'absence d'erreur pendant un rolling update).
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

# Payload de base valide, légèrement varié à chaque requête.
BASE_PAYLOAD = {
    "status_checking_account": "A12",
    "duration_months": 24,
    "credit_history": "A32",
    "purpose": "A43",
    "credit_amount": 5000,
    "savings_account": "A61",
    "employment_since": "A73",
    "installment_rate": 2,
    "personal_status_sex": "A93",
    "other_debtors": "A101",
    "residence_since": 2,
    "property": "A121",
    "age": 35,
    "other_installment_plans": "A143",
    "housing": "A152",
    "num_existing_credits": 1,
    "job": "A173",
    "num_dependents": 1,
    "telephone": "A191",
    "foreign_worker": "A201",
}


def one_request(url: str) -> tuple[bool, float]:
    payload = dict(BASE_PAYLOAD)
    payload["credit_amount"] = random.randint(500, 20000)
    payload["duration_months"] = random.randint(4, 72)
    payload["age"] = random.randint(18, 75)
    body = json.dumps(payload).encode()
    request = Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urlopen(request, timeout=10) as response:
            response.read()
            return response.status == 200, time.perf_counter() - started
    except (HTTPError, URLError, TimeoutError, OSError):
        return False, time.perf_counter() - started


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1))))
    return ordered[index]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000/predict")
    parser.add_argument("--n", type=int, default=1000, help="nombre de requêtes")
    parser.add_argument("--concurrency", type=int, default=10)
    args = parser.parse_args()

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        results = list(pool.map(lambda _: one_request(args.url), range(args.n)))
    elapsed = time.perf_counter() - started

    latencies = [latency for ok, latency in results if ok]
    errors = len(results) - len(latencies)

    print(f"URL            : {args.url}")
    print(f"Requêtes       : {len(results)} ({args.concurrency} en parallèle)")
    print(f"Durée          : {elapsed:.1f} s")
    print(f"Débit          : {len(results) / elapsed:.1f} req/s")
    print(f"Latence p50    : {percentile(latencies, 50) * 1000:.0f} ms")
    print(f"Latence p95    : {percentile(latencies, 95) * 1000:.0f} ms")
    print(f"Latence p99    : {percentile(latencies, 99) * 1000:.0f} ms")
    print(f"Erreurs        : {errors}")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
