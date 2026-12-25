#!/usr/bin/env bash
# Démonstration du rolling update Kubernetes sans interruption :
# une charge tourne pendant que l'image de l'API est mise à jour.
#
#   scripts/k8s-rolling-update.sh http://localhost:30080 credit-api:1.0.1
set -euo pipefail

URL=${1:-http://localhost:30080}
IMAGE=${2:-credit-api:1.0.1}
NS=${NS:-credit}

echo "== Démarrage de la charge (${URL}) =="
python3 src/loadtest.py --url "$URL" --n 3000 --concurrency 10 > /tmp/loadtest.out 2>&1 &
LOAD_PID=$!
sleep 3

echo "== Rolling update vers ${IMAGE} =="
kubectl -n "$NS" set image deployment/api api="$IMAGE"
kubectl -n "$NS" rollout status deployment/api --timeout=180s

echo "== Attente de la fin de la charge =="
wait "$LOAD_PID" || true
tail -n 8 /tmp/loadtest.out

echo
echo "Un compteur d'erreurs à 0 pendant la mise à jour prouve l'absence d'interruption."
