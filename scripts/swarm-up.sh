#!/usr/bin/env bash
# Crée un cluster Swarm local « à un seul poste » : 3 managers + 2 workers.
# Chaque nœud est un conteneur docker:dind (daemon Docker dans Docker),
# comme dans le TP3 du module.
set -euo pipefail

DIND_IMAGE="${DIND_IMAGE:-docker:27.5.1-dind}"
NETWORK="${SWARM_NETWORK:-swarm-net}"
MANAGERS=(manager1 manager2 manager3)
WORKERS=(worker1 worker2)
ALL=("${MANAGERS[@]}" "${WORKERS[@]}")

echo "== Création du réseau ${NETWORK} =="
docker network create "$NETWORK" >/dev/null 2>&1 || true

echo "== Démarrage des nœuds dind =="
for node in "${ALL[@]}"; do
  docker rm -f "$node" >/dev/null 2>&1 || true
  args=(
    -d --name "$node" --hostname "$node"
    --network "$NETWORK" --privileged
    -v "${node}-docker:/var/lib/docker"
  )
  # Seul manager1 publie les ports : le routing mesh de Swarm redirige
  # ensuite vers n'importe quel nœud qui exécute une tâche.
  if [ "$node" = "manager1" ]; then
    args+=(-p 8000:8000 -p 8080:8080)
  fi
  docker run "${args[@]}" "$DIND_IMAGE" >/dev/null
done

echo "== Attente des démons Docker =="
for node in "${ALL[@]}"; do
  for _ in $(seq 1 60); do
    if docker exec "$node" docker version >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  docker exec "$node" docker version >/dev/null 2>&1 || {
    echo "Le démon Docker de $node ne répond pas." >&2
    exit 1
  }
  echo "   $node prêt"
done

echo "== Initialisation de Swarm =="
ADVERTISE_IP=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' manager1)
docker exec manager1 docker swarm init --advertise-addr "${ADVERTISE_IP}:2377"
MANAGER_TOKEN=$(docker exec manager1 docker swarm join-token -q manager)
WORKER_TOKEN=$(docker exec manager1 docker swarm join-token -q worker)

for node in manager2 manager3; do
  docker exec "$node" docker swarm join --token "$MANAGER_TOKEN" "${ADVERTISE_IP}:2377" >/dev/null
  echo "   $node rejoint en tant que manager"
done
for node in worker1 worker2; do
  docker exec "$node" docker swarm join --token "$WORKER_TOKEN" "${ADVERTISE_IP}:2377" >/dev/null
  echo "   $node rejoint en tant que worker"
done

echo "== Étiquetage des nœuds =="
# storage=true : nœud destiné à héberger PostgreSQL (épinglage).
docker exec manager1 docker node update --label-add storage=true manager1 >/dev/null
# compute=true : nœuds autorisés à exécuter l'API et le trainer.
for node in "${ALL[@]}"; do
  docker exec manager1 docker node update --label-add compute=true "$node" >/dev/null
done

echo "== Cluster prêt =="
docker exec manager1 docker node ls
