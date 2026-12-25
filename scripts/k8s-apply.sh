#!/usr/bin/env bash
# Applique les manifestes Kubernetes dans l'ordre :
#   1. namespace
#   2. secret (créé à partir du .env local, jamais committé)
#   3. tous les manifestes
set -euo pipefail

NS=credit
if [ ! -f .env ]; then
  echo "Créez d'abord un fichier .env (voir .env.example)." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1091
. ./.env
set +a
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD manquant dans .env}"

kubectl apply -f k8s/00-namespace.yaml
kubectl -n "$NS" create secret generic api-db-secret \
  --from-literal=POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/

echo
echo "Vérification : kubectl -n $NS get pods,svc,pvc,hpa"
