#!/usr/bin/env bash
# Génère le mot de passe PostgreSQL utilisé par le stack Swarm.
# Le fichier est ignoré par Git (.gitignore) et ne quitte jamais le poste.
set -euo pipefail

mkdir -p secrets
if [ -f secrets/postgres_password ]; then
  echo "secrets/postgres_password existe déjà."
else
  openssl rand -base64 24 > secrets/postgres_password
  chmod 600 secrets/postgres_password
  echo "Mot de passe généré dans secrets/postgres_password (ne pas commiter)."
fi
