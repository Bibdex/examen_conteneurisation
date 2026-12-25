#!/usr/bin/env bash
# Supprime le cluster Swarm local (conteneurs dind, volumes, réseau).
set -euo pipefail

NETWORK="${SWARM_NETWORK:-swarm-net}"
NODES=(manager1 manager2 manager3 worker1 worker2)

for node in "${NODES[@]}"; do
  docker rm -f "$node" >/dev/null 2>&1 || true
  docker volume rm "${node}-docker" >/dev/null 2>&1 || true
done
docker network rm "$NETWORK" >/dev/null 2>&1 || true
echo "Cluster Swarm local supprimé."
