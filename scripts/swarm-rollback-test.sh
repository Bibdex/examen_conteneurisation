#!/usr/bin/env bash
# Démonstration du rollback automatique Swarm.
#
# On force l'API à échouer au démarrage (FAIL_ON_START=true) : les nouvelles
# tâches tombent en erreur, update_config.failure_action=rollback rétablit
# automatiquement la spécification précédente.
set -euo pipefail

echo "== Mise à jour volontairement défectueuse (FAIL_ON_START=true) =="
docker exec manager1 docker service update --env-add FAIL_ON_START=true credit_api

echo "== Attente du rollback (environ 30 s) =="
sleep 30

echo "== Tâches du service =="
docker exec manager1 docker service ps credit_api --no-trunc

echo
echo "La dernière tâche doit être en état Running avec l'ancienne spécification"
echo "(sans FAIL_ON_START) : c'est le rollback automatique."
docker exec manager1 docker service inspect credit_api \
  --format '{{range .Spec.TaskTemplate.ContainerSpec.Env}}{{println .}}{{end}}'
