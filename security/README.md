# Sécurité — Sujet 1

## 1. Secrets

* Aucun secret n'est committé : `.env` et `secrets/` sont dans `.gitignore`.
* Compose : `POSTGRES_PASSWORD` est lu depuis `.env` (obligatoire).
* Swarm : `POSTGRES_PASSWORD_FILE=/run/secrets/postgres_password` (secret Swarm créé par `scripts/swarm-deploy.sh`).
* Kubernetes : secret `api-db-secret` créé depuis `.env` par `scripts/k8s-apply.sh`, jamais écrit dans un manifeste.

## 2. Images

* Images applicatives construites en multi-stage, base `python:3.11-slim`, utilisateur non root (`appuser`, uid 10001), `HEALTHCHECK`.
* Aucun tag `latest` dans les fichiers de déploiement (images applicatives en `1.0.0`, bases en tags majeurs fixes).
* `.dockerignore` pour exclure `.git`, secrets, sauvegardes du contexte de build.

## 3. Scan Trivy

```bash
make trivy
```

* `security/reports/credit-api_naive.txt` = image **avant** correction (une seule étape, base complète, root).
* `security/reports/credit-api_1.0.0.txt` = image **après** (multi-stage, slim, non root).
* Les rapports listent les vulnérabilités HIGH et CRITICAL. Les correctifs appliqués : base `slim` à jour, installation dans un venv copié (`--no-cache-dir`), pas de compilateur dans l'image finale, utilisateur non root, suppression des couches de construction.

## 4. NetworkPolicy Kubernetes

`k8s/networkpolicy.yaml` applique le principe **deny-all puis autorisations explicites** :

| Règle | Effet |
|---|---|
| `default-deny-all` | aucun trafic entrant ou sortant par défaut dans le namespace `credit` |
| `api-ingress` | l'API est joignable sur 8000 (NodePort, Prometheus) |
| `api-egress` | l'API ne peut joindre que PostgreSQL (5432), Redis (6379) et le DNS kube-system |
| `db-ingress` | seules les pods `app=credit-api` joignent PostgreSQL |
| `redis-ingress` | seules les pods `app=credit-api` joignent Redis |

## 5. RBAC / ServiceAccount

* Le ServiceAccount `api` a `automountServiceAccountToken: false` : l'application ne peut pas appeler l'API Kubernetes.
* Prometheus et kube-state-metrics disposent de rôles en lecture seule (`list`/`watch`).

## 6. Points à vérifier avant remise

- [ ] `grep -r "POSTGRES_PASSWORD=" .` ne révèle aucun mot de passe réel (hors `.env.example` vide).
- [ ] Rapports Trivy avant/après présents dans `security/reports/`.
- [ ] `kubectl -n credit get networkpolicy` montre les 5 règles.
- [ ] `docker exec credit-api id` renvoie `uid=10001(appuser)`.
