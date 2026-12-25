#!/usr/bin/env bash
# Pilotage du canary Kubernetes.
#
#   scripts/canary.sh start     -> api de base arrêtée, stable (v1) + canary (v2) 0 %
#   scripts/canary.sh 10        -> 10 % du trafic vers v2 (9 / 1 pods)
#   scripts/canary.sh 30        -> 30 % du trafic vers v2 (7 / 3 pods)
#   scripts/canary.sh promote   -> v2 généralisée
#   scripts/canary.sh abort     -> retour immédiat à v1
set -euo pipefail

NS=${NS:-credit}

case "${1:-}" in
  start)
    kubectl -n "$NS" delete hpa api --ignore-not-found >/dev/null
    kubectl -n "$NS" scale deployment api --replicas=0 >/dev/null
    kubectl -n "$NS" apply -f canary/api-stable.yaml -f canary/api-canary.yaml
    ;;
  10)
    kubectl -n "$NS" scale deployment api-stable --replicas=9
    kubectl -n "$NS" scale deployment api-canary --replicas=1
    ;;
  30)
    kubectl -n "$NS" scale deployment api-stable --replicas=7
    kubectl -n "$NS" scale deployment api-canary --replicas=3
    ;;
  promote)
    kubectl -n "$NS" scale deployment api-stable --replicas=0
    kubectl -n "$NS" scale deployment api-canary --replicas=9
    echo "v2 généralisée. Mettez à jour k8s/api.yaml (MODEL_VERSION=v2) si vous voulez pérenniser."
    ;;
  abort)
    kubectl -n "$NS" scale deployment api-canary --replicas=0
    kubectl -n "$NS" scale deployment api-stable --replicas=9
    echo "Canary retiré, retour à v1."
    ;;
  *)
    echo "Usage : $0 {start|10|30|promote|abort}" >&2
    exit 1
    ;;
esac
