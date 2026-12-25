#!/usr/bin/env bash
# Déploie le stack Swarm : crée le secret PostgreSQL si besoin puis
# applique swarm/stack.yml.
set -euo pipefail

SECRET_FILE="secrets/postgres_password"
STACK_NAME="credit"

if [ ! -f "$SECRET_FILE" ]; then
  echo "Secret introuvable : $SECRET_FILE" >&2
  echo "Générez-le avec : make secrets" >&2
  exit 1
fi

if ! docker exec manager1 docker secret inspect postgres_password >/dev/null 2>&1; then
  docker cp "$SECRET_FILE" manager1:/tmp/postgres_password
  docker exec manager1 docker secret create postgres_password /tmp/postgres_password >/dev/null
  docker exec manager1 rm -f /tmp/postgres_password
  echo "Secret Swarm postgres_password créé."
else
  echo "Secret Swarm déjà présent."
fi

echo "== Déploiement du stack ${STACK_NAME} =="
docker exec -i manager1 docker stack deploy -c - "$STACK_NAME" < swarm/stack.yml

echo "== Services =="
docker exec manager1 docker service ls
