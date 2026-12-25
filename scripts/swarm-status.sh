#!/usr/bin/env bash
# État complet du cluster Swarm : nœuds, images présentes, stack, services, tâches.
# À lancer après make swarm pour vérifier que tout est prêt avant la démonstration.
set -euo pipefail

echo "== Nœuds =="
docker exec manager1 docker node ls

echo
echo "== Images applicatives sur chaque nœud =="
for node in manager1 manager2 manager3 worker1 worker2; do
  echo "--- $node ---"
  docker exec "$node" docker images --format '{{.Repository}}:{{.Tag}}' \
    | grep -E '^(credit-|postgres:|redis:)' || echo "  (aucune image applicative)"
done

echo
echo "== Stack et services =="
docker exec manager1 docker stack ls
docker exec manager1 docker service ls

echo
echo "== Tâches de l'API =="
docker exec manager1 docker service ps credit_api --no-trunc 2>/dev/null \
  || echo "Service credit_api absent : le stack n'est pas déployé."
