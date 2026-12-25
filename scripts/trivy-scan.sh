#!/usr/bin/env bash
# Scan Trivy des images (sévérités HIGH et CRITICAL).
# Les rapports sont archivés dans security/reports/.
#
#   scripts/trivy-scan.sh            -> scan de toutes les images
#   scripts/trivy-scan.sh IMAGE      -> scan d'une image précise
set -euo pipefail

mkdir -p security/reports

if [ -n "${1:-}" ]; then
  IMAGES=("$1")
else
  IMAGES=(
    credit-api:naive
    credit-api:1.0.0
    credit-web:1.0.0
    credit-trainer:1.0.0
  )
fi

for image in "${IMAGES[@]}"; do
  name=$(echo "$image" | tr '/:' '__')
  echo "== Trivy ${image} =="
  trivy image --severity HIGH,CRITICAL --exit-code 0 --format table "$image" \
    | tee "security/reports/${name}.txt"
done

echo "Rapports écrits dans security/reports/"
