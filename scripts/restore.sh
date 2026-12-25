#!/usr/bin/env bash
# Restauration après sinistre.
#
#   scripts/restore.sh backups/dbdata-XXXX.tar.gz   -> restaure le volume complet
#   scripts/restore.sh backups/credit-db-XXXX.sql    -> restaure le dump SQL
#
# La restauration du volume supprime les conteneurs et le volume courant :
# c'est la démonstration attendue par le sujet (compose down, suppression
# des volumes, restauration, même nombre de lignes).
set -euo pipefail

BACKUP=${1:?Usage: scripts/restore.sh backups/<fichier> [fichier]}
[ -f "$BACKUP" ] || { echo "Fichier introuvable : $BACKUP" >&2; exit 1; }

case "$BACKUP" in
  *.tar.gz)
    echo "== Arrêt et suppression du volume =="
    docker compose down
    docker volume rm credit-scoring_dbdata >/dev/null 2>&1 || true
    docker volume create credit-scoring_dbdata >/dev/null
    echo "== Extraction de l'archive dans le volume =="
    docker run --rm \
      -v credit-scoring_dbdata:/data \
      -v "$PWD/backups:/backup" \
      alpine:3.20 tar xzf "/backup/$(basename "$BACKUP")" -C /data
    echo "== Relance =="
    docker compose up -d
    ;;
  *.sql)
    echo "== Restauration SQL =="
    docker compose up -d db
    sleep 5
    docker compose exec -T db psql -U credit -d credit \
      -c "DROP TABLE IF EXISTS predictions;" >/dev/null
    docker compose exec -T db psql -U credit -d credit < "$BACKUP" >/dev/null
    docker compose up -d
    ;;
  *)
    echo "Extension non reconnue (.tar.gz ou .sql attendue)." >&2
    exit 1
    ;;
esac

echo "Vérification :"
docker compose exec -T db psql -U credit -d credit \
  -c "SELECT model_version, count(*) FROM predictions GROUP BY model_version;"
