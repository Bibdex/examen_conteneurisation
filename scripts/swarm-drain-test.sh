#!/usr/bin/env bash
# Test de panne Swarm : on vide (drain) un worker et on observe la
# replanification des réplicas de l'API sur les autres nœuds.
set -euo pipefail

echo "== État initial de credit_api =="
docker exec manager1 docker service ps credit_api --no-trunc

echo "== Drain de worker1 =="
docker exec manager1 docker node update --availability drain worker1 >/dev/null

echo "== Attente de la replanification =="
sleep 15
docker exec manager1 docker service ps credit_api --no-trunc

echo "== Réactivation de worker1 =="
docker exec manager1 docker node update --availability active worker1 >/dev/null
sleep 10
docker exec manager1 docker service ps credit_api --no-trunc

echo
echo "Comparez les deux sorties : les tâches du worker1 ont été replanifiées"
echo "sur un autre nœud, sans interruption de service."
