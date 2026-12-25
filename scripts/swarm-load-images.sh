#!/usr/bin/env bash
# Charge dans chaque nœud dind les images nécessaires au stack.
# Alternative simple à un registre partagé : les images sont construites
# sur le poste puis injectées par `docker save | docker load`.
set -euo pipefail

IMAGES=(
  credit-api:1.0.0
  credit-web:1.0.0
  credit-trainer:1.0.0
  postgres:16-alpine
  redis:7-alpine
)
NODES=(manager1 manager2 manager3 worker1 worker2)

build_if_missing() {
  local image="$1" dockerfile="$2"
  if ! docker image inspect "$image" >/dev/null 2>&1; then
    echo "Construction de ${image}"
    docker build -f "$dockerfile" -t "$image" . >/dev/null
  fi
}

build_if_missing credit-api:1.0.0 docker/api.Dockerfile
build_if_missing credit-trainer:1.0.0 docker/trainer.Dockerfile
build_if_missing credit-web:1.0.0 docker/web.Dockerfile

for image in postgres:16-alpine redis:7-alpine; do
  if ! docker image inspect "$image" >/dev/null 2>&1; then
    echo "Pull de $image"
    docker pull "$image" >/dev/null
  fi
done

TAR_FILE=$(mktemp /tmp/swarm-images.XXXXXX.tar)
trap 'rm -f "$TAR_FILE"' EXIT
docker save -o "$TAR_FILE" "${IMAGES[@]}"

for node in "${NODES[@]}"; do
  echo "Chargement des images sur $node"
  docker exec -i "$node" docker load < "$TAR_FILE" >/dev/null
done
echo "Images disponibles sur les 5 nœuds."
