#!/usr/bin/env bash
# Sauvegarde de la base (pg_dump) et du volume PostgreSQL (archive tar).
set -euo pipefail

STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p backups

echo "== pg_dump =="
docker compose exec -T db pg_dump -U credit -d credit > "backups/credit-db-${STAMP}.sql"

echo "== Archive tar du volume dbdata =="
docker run --rm \
  -v credit-scoring_dbdata:/data \
  -v "$PWD/backups:/backup" \
  alpine:3.20 tar czf "/backup/dbdata-${STAMP}.tar.gz" -C /data .

echo "Sauvegardes créées :"
ls -lh "backups/credit-db-${STAMP}.sql" "backups/dbdata-${STAMP}.tar.gz"
