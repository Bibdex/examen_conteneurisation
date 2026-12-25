#!/usr/bin/env bash
# Déploie la supervision : Prometheus, Grafana (dashboard provisionné)
# et kube-state-metrics. Le mot de passe Grafana est lu dans .env.
set -euo pipefail

if [ ! -f .env ]; then
  echo "Créez d'abord un fichier .env (voir .env.example)." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1091
. ./.env
set +a
GRAFANA_PASSWORD="${GRAFANA_PASSWORD:-admin}"

kubectl apply -f monitoring/00-namespace.yaml
kubectl -n monitoring create secret generic grafana-admin \
  --from-literal=GF_SECURITY_ADMIN_PASSWORD="$GRAFANA_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f monitoring/

echo
echo "Prometheus : http://localhost:30900   Grafana : http://localhost:30300"
echo "Identifiants Grafana : admin / mot de passe défini dans .env"
