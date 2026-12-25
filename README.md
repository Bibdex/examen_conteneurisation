# Sujet 1 — API de scoring crédit conteneurisée

> **Docker → Docker Compose → Docker Swarm → Kubernetes**
> ITMA — Master 2 Data Sciences 2026-2027
> Module : Conteneurisation et orchestration (chapitres I à VIII) — Yacouba Adama KONE
> Projet de groupe (3 membres) — Sujet 1 : *Serving ML scalable*

Le service met en production un modèle de scoring crédit (jeu **Statlog German Credit**, 1 000 dossiers, 20 variables). Il s'exécute en plusieurs conteneurs, se met à jour sans interruption (rolling update, Canary) et est supervisé (Prometheus, Grafana, alertes) et sécurisé (Trivy, NetworkPolicy, secrets hors Git).

---

## 1. Membres et rôles

| Membre | Rôle de référent | Domaines |
|---|---|---|
| **Membre 1** | Données, modèle, images Docker et Compose | Phases A et B |
| **Membre 2** | Docker Swarm, Kubernetes et stratégies de déploiement | Phases C, D et E |
| **Membre 3** | Supervision, sécurité, coordination du rapport | Phase F, rapport, démo |

*Chaque membre contribue à toutes les phases ; le référent coordonne et vérifie son domaine.*

---

## 2. Architecture

```
                        ┌──────────────────────────────────────────┐
                        │              POSTE (Docker Desktop)      │
                        │                                          │
 navigateur ──8080──▶  │  web (nginx-unprivileged)                 │
                        │      │  /api/* (proxy)                    │
                        │      ▼                                   │
                        │    api (FastAPI, 4 réplicas en Swarm)     │
                        │      │        │       │                   │
                        │      │        │       └── Redis (cache)   │
                        │      │        └────────── PostgreSQL 16   │
                        │      │                   (journal)        │
                        │      └── /models : model_v1.pkl, v2.pkl   │
                        │                                          │
                        │  trainer (ponctuel) ──▶ volume models     │
                        └──────────────────────────────────────────┘
```

* **Réseau `front`** : client web ↔ API.
* **Réseau `back`** : API ↔ PostgreSQL, Redis, trainer.
* **Volumes** : `dbdata` (base), `models` (modèles entraînés), `registrydata` (registre local).

---

## 3. Prérequis

| Outil | Version / réglage |
|---|---|
| Docker Desktop | Windows ou macOS, backend WSL2 recommandé |
| Docker Compose | v2 (inclus dans Docker Desktop) |
| Kubernetes | activé dans Docker Desktop (*Settings → Kubernetes → Enable*) |
| kubectl | inclus avec Docker Desktop |
| `make` | facultatif (Git Bash sur Windows, Homebrew/Linux) |
| `trivy` | facultatif pour le scan de sécurité (`brew install trivy`, `choco install trivy`) |
| RAM | 8 Go minimum, **16 Go recommandés** (Swarm dind + Kubernetes) |

> Toutes les commandes `make` ont leur équivalent en commandes brutes dans les sections suivantes.

---

## 4. Démarrage rapide (poste vierge)

```bash
git clone <URL_DU_DEPOT> credit-scoring
cd credit-scoring

# 1. Secret local (jamais commité)
#    - workspace partagé au groupe : le .env est déjà présent avec le mot de passe convenu
#    - sinon : cp .env.example .env puis définissez POSTGRES_PASSWORD

# 2. Construction et lancement de toute l'application
make up
#    équivalent : docker compose up -d --build

# 3. Vérifications
docker compose ps
curl -s http://localhost:8000/health
```

Ouvrir l'interface agent : **http://localhost:8080**

Première prédiction :

```bash
curl -s -X POST http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d @data/sample_request.json | python3 -m json.tool
```

---

## 5. Arborescence du dépôt

```
credit-scoring/
├── README.md                  # ce fichier
├── Makefile                   # build, up, swarm, k8s, tests, scans
├── .env.example               # modèle des variables locales
├── compose.yaml               # application multi-conteneurs
├── src/
│   ├── features.py            # 20 variables du jeu de données
│   ├── train.py               # entraînement v1 (logistic) et v2 (random forest)
│   ├── app.py                 # API FastAPI
│   ├── db.py                  # journalisation PostgreSQL
│   ├── cache.py               # cache Redis
│   ├── metrics.py             # métriques Prometheus
│   └── loadtest.py            # générateur de charge
├── docker/                    # Dockerfiles et configuration nginx
├── web/                       # client web statique
├── data/                      # german.data (80 Ko) + scripts
├── swarm/stack.yml            # stack Docker Swarm
├── k8s/                       # manifestes Kubernetes
├── canary/                    # déploiements Canary (stable / canary)
├── monitoring/                # Prometheus, Grafana, dashboard, alertes
├── scripts/                   # swarm, sauvegarde, canary, trivy...
├── security/                  # rapports Trivy et notes sécurité
├── .github/workflows/         # publication automatique des images (ghcr.io)
├── tests/                     # tests pytest de l'API
├── docs/rapport-plan.md       # plan du rapport
└── docs/rapport.pdf           # rapport PDF (18 pages)
```

---

## 6. Phase A — Modèle et API (chapitres I, II, VIII)

### 6.1 Données et entraînement

Le jeu **Statlog German Credit** (UCI) contient 1 000 dossiers, 20 variables, cible 1 = bon payeur / 2 = mauvais payeur.

* `v1` : régression logistique (interprétable) — pipeline complet (OneHotEncoder + StandardScaler + modèle).
* `v2` : forêt aléatoire (300 arbres).
* Découpage 80 % / 20 % stratifié ; métriques enregistrées dans `metrics.json` (AUC, précision, rappel, F1, taux de refus à l'entraînement).
* Le conteneur `trainer` écrit `model_v1.pkl`, `model_v2.pkl` et `metrics.json` dans le volume `models`.

Entraînement local (sans Docker) :

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements-train.txt
python src/train.py --data data/raw/german.data --out /tmp/models
```

### 6.2 API FastAPI

| Endpoint | Rôle |
|---|---|
| `POST /predict` | décision (`approve`/`refuse`), score de risque, latence, indicateur cache |
| `GET /health` | état du modèle, de PostgreSQL et de Redis (readiness/liveness) |
| `GET /metrics` | métriques au format texte Prometheus |
| `GET /model-info` | version, date d'entraînement, AUC, seuil |

Points d'attention du sujet :

* `MODEL_VERSION` est fourni par variable d'environnement, **jamais codé en dur**.
* Chaque prédiction est journalisée dans PostgreSQL (entrées, score, version, latence).
* Les requêtes identiques sont servies depuis Redis (clé = SHA-256 version + seuil + payload).
* L'API reste disponible même si PostgreSQL ou Redis est temporairement indisponible.

### 6.3 Images Docker

| Image | Construction | Points exigés |
|---|---|---|
| `credit-api:1.0.0` | multi-stage, `python:3.11-slim`, venv, `USER appuser`, `HEALTHCHECK` | oui |
| `credit-api:naive` | une seule étape, `python:3.11`, root, sans HEALTHCHECK | comparaison |
| `credit-trainer:1.0.0` | multi-stage, non root | oui |
| `credit-web:1.0.0` | `nginx-unprivileged:1.27-alpine`, port 8080 | oui |

Comparaison de taille (exigence : image finale au moins 40 % plus légère) :

```bash
make compare-images
cat security/reports/image-sizes.csv
```

Publication dans un registre local avec tag de version :

```bash
make push        # localhost:5000/credit-api:1.0.0, credit-trainer:1.0.0, credit-web:1.0.0
```

### 6.4 Publication sur Docker Hub (optionnelle)

Le sujet accepte Docker Hub, GitHub Container Registry ou un registre local. Le registre local suffit pour la démonstration sur un seul poste. Pour publier sur **Docker Hub** (utile si Swarm ou Kubernetes tournent sur d'autres machines) :

```bash
docker login                                  # identifiants personnels, jamais commités
make push REGISTRY=votrecompte                # publie votrecompte/credit-api:1.0.0, etc.
# ou directement :
make hub-push DOCKERHUB_USER=votrecompte
```

Les manifestes Kubernetes référencent alors `image: votrecompte/credit-api:1.0.0`, ou bien :

```bash
kubectl -n credit set image deployment/api api=votrecompte/credit-api:1.0.0
```

Sur un poste partagé, terminez par `docker logout`.

### 6.5 Publication automatique sur ghcr.io (GitHub Container Registry)

Un workflow GitHub Actions (`.github/workflows/images.yml`) construit et publie automatiquement les trois images sur **ghcr.io** à chaque tag `v*` (par exemple `v1.0.0` → image `:1.0.0` et `:sha-<commit>`). Il utilise le `GITHUB_TOKEN` fourni par GitHub : aucun secret personnel n'est nécessaire.

```bash
git tag v1.0.0
git push origin v1.0.0      # déclenche la construction et la publication
```

Les images sont alors visibles dans l'onglet *Packages* du dépôt. Pour les utiliser dans Kubernetes :

```bash
kubectl -n credit set image deployment/api api=ghcr.io/bibdex/credit-api:1.0.0
```

> Les noms d'images doivent être en minuscules ; `bibdex` l'est déjà.

---

## 7. Phase B — Application multi-conteneurs (chapitres II suite, III)

```bash
make up
```

* Services : `trainer` (ponctuel), `api`, `db` (PostgreSQL 16), `cache` (Redis 7), `web` (nginx).
* **Deux réseaux** : `front` (web, api) et `back` (api, db, cache, trainer). PostgreSQL et Redis **ne publient aucun port** sur l'hôte.
* **Volumes nommés** : `dbdata` et `models`.

### Persistance des prédictions

```bash
docker compose exec db psql -U credit -d credit \
  -c "SELECT model_version, count(*) FROM predictions GROUP BY model_version;"

docker compose down          # conteneurs supprimés, volumes conservés
docker compose up -d
docker compose exec db psql -U credit -d credit \
  -c "SELECT count(*) FROM predictions;"   # même nombre de lignes
```

### Sauvegarde et restauration

```bash
make backup                   # pg_dump + archive tar du volume dbdata
scripts/restore.sh backups/dbdata-<date>.tar.gz   # restauration complète
```

---

## 8. Phase C — Docker Swarm (chapitre IV)

### 8.1 Pourquoi 3 managers ?

Swarm utilise Raft : une décision est valide à la **majorité stricte**. Avec 3 managers, le quorum est de 2 : le cluster tolère **la panne d'un manager**. Avec 2 managers, la perte d'un seul nœud suffirait à bloquer le cluster (quorum=2 atteint seulement si les deux sont vivants) ; avec 4 managers, on ne gagnerait aucune tolérance supplémentaire par rapport à 3. Trois managers + deux workers offrent donc le meilleur compromis tolérance/ressources pour un projet local.

### 8.2 Cluster local (nœuds docker:dind, comme au TP3)

```bash
make secrets        # génère secrets/postgres_password (ignoré par Git)
make swarm          # cluster + construction/chargement des images + déploiement + état
# pas à pas : make swarm-up && make swarm-load && make swarm-deploy
```

Vérifications :

```bash
make swarm-status   # nœuds, images présentes sur chaque nœud, stack, services, tâches
docker exec manager1 docker service ps credit_api
```

> Les images applicatives sont chargées sur **les 5 nœuds** avant le déploiement. Si
> `make swarm-status` ne montre aucune image `credit-*`, relancez `make swarm-load`.

Le stack `swarm/stack.yml` fournit : réseau overlay, secret `postgres_password` (`POSTGRES_PASSWORD_FILE`), **4 réplicas** de l'API, limites CPU/mémoire, base épinglée par label `storage=true`, `update_config` avec `failure_action: rollback`.

### 8.3 Tests de panne

```bash
make swarm-drain      # drain d'un worker + replanification des réplicas
make swarm-rollback   # tâche défectueuse -> rollback automatique
```

> Le script de rollback attend l'effet réel du rollback jusqu'à 120 s : Swarm met
> généralement 60 à 90 s à basculer, un simple `sleep 30` ne suffit pas.

---

## 9. Phase D — Kubernetes (chapitre V)

Prérequis : Kubernetes activé dans Docker Desktop.

```bash
make k8s-apply        # namespace, secret (depuis .env), puis tous les manifestes
kubectl -n credit get pods,svc,pvc,hpa
```

Par défaut, les manifestes utilisent les images locales `credit-api:1.0.0` (Docker Desktop partage le magasin d'images avec son Kubernetes). Pour utiliser des images Docker Hub, remplacez le nom d'image dans les manifestes ou exécutez `kubectl -n credit set image deployment/api api=votrecompte/credit-api:1.0.0`.

Le `trainer` est un **Job** : il remplit le PVC `models` (v1 et v2). Les 3 réplicas de l'API montent ce PVC ; en cluster mono-nœud (Docker Desktop), le PVC `ReadWriteOnce` est partagé par tous les pods du même nœud.

### Montée en charge automatique (HPA)

Dans un terminal :

```bash
python3 src/loadtest.py --url http://localhost:30080/predict --n 10000 --concurrency 20
```

Dans un autre :

```bash
kubectl -n credit get hpa -w       # 3 -> jusqu'à 10 pods (CPU > 70 %)
kubectl -n credit get pods -w
```

Arrêter la charge : le nombre de pods redescend.

### Auto-guérison

```bash
kubectl -n credit delete pod -l app=credit-api
kubectl -n credit get pods -w      # le pod est recréé
```

---

## 10. Phase E — Mise à jour sans interruption (chapitre VI)

### 10.1 Rolling update (`maxUnavailable: 0`)

```bash
# 1. Construire une nouvelle version (ex. : modifier app.py puis)
docker build -f docker/api.Dockerfile -t credit-api:1.0.1 .

# 2. Lancer une charge puis mettre à jour
scripts/k8s-rolling-update.sh http://localhost:30080 credit-api:1.0.1
#    -> charge + set image + rollout status ; 0 erreur attendu
```

La `readinessProbe` échoue tant que le modèle n'est pas chargé : un pod n'est routé qu'une fois prêt.

### 10.2 Canary du modèle v2

```bash
scripts/canary.sh start     # api (v1) arrêtée, api-stable 9 pods + api-canary 1 pod
scripts/canary.sh 10        # 10 % du trafic vers v2
scripts/canary.sh 30        # 30 % du trafic vers v2
```

Comparer les deux versions :

```bash
# Répartition des prédictions et score moyen par version
kubectl -n credit exec postgres-0 -- psql -U credit -d credit \
  -c "SELECT model_version, count(*), avg(risk_score) FROM predictions GROUP BY model_version;"

# /model-info d'un pod canary
kubectl -n credit exec -it $(kubectl -n credit get pods -l track=canary -o name | head -1) -- \
  python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/model-info').read().decode())"
```

Décision puis retour arrière :

```bash
scripts/canary.sh promote   # généraliser v2
# ou
scripts/canary.sh abort     # retirer le canary
kubectl -n credit rollout undo deployment/api   # démonstration du retour arrière
```

---

## 11. Phase F — Supervision et sécurité (chapitre VII)

### 11.1 Prometheus et Grafana

```bash
make monitoring-apply
```

* **Prometheus** : http://localhost:30900 (règles d'alerte visibles dans *Alerts*)
* **Grafana** : http://localhost:30300 — identifiants `admin` / mot de passe défini dans `.env` (`GRAFANA_PASSWORD`, `admin` par défaut)
* Dashboard provisionné : *Credit Scoring API — supervision* (RPS, latence p95, taux d'erreur, pods disponibles, prédictions par version, dérive des refus)

Règles d'alerte (`monitoring/prometheus-rules.yaml`) :

1. `ApiP95LatencyHigh` — latence p95 > 300 ms pendant 5 min ;
2. `PredictionRefusalDrift` — part de refus s'écartant de plus de 15 points du taux d'entraînement ;
3. `ApiDown` — aucune instance joignable depuis 2 min.

### 11.2 Trivy

```bash
make trivy
# rapports dans security/reports/ (avant = credit-api:naive, après = credit-api:1.0.0)
```

### 11.3 NetworkPolicy et secrets

* `k8s/networkpolicy.yaml` : **deny-all** puis autorisations explicites — seules les pods de l'API joignent PostgreSQL (5432) et Redis (6379) ; l'API n'a que ces flux sortants plus le DNS.
* Aucun secret dans Git : `.env`, `secrets/` sont ignorés ; les secrets Kubernetes/Swarm sont créés depuis le poste (voir `scripts/k8s-apply.sh` et `scripts/swarm-deploy.sh`).
* L'API tourne en utilisateur non root (`USER appuser`), `automountServiceAccountToken: false` pour le ServiceAccount `api`.

---

## 12. Tests

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
make test          # pytest : santé, prédiction, validation, métriques
```

Générateur de charge (utilisé pour les preuves de non-interruption) :

```bash
python3 src/loadtest.py --url http://localhost:8000/predict --n 2000 --concurrency 10
```

---

## 13. Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `POSTGRES_PASSWORD` requis au `make up` | `.env` absent | `cp .env.example .env` puis définir le mot de passe |
| Kubernetes : pods `Pending` | PVC non lié | vérifier `kubectl -n credit get pvc` ; Docker Desktop fournit la StorageClass par défaut |
| HPA : `<unknown>` | metrics-server absent | Docker Desktop : vérifier *Settings → Kubernetes* ; kind/minikube : installer metrics-server |
| Swarm : nœuds dind ne démarrent pas | `--privileged` refusé | utiliser le backend WSL2 de Docker Desktop |
| NetworkPolicy sans effet sur kind | CNI sans enforcement | `kind create cluster --config` avec Calico, ou `minikube start --cni=calico` |
| Ports 8000/8080 occupés | autre service | modifier `compose.yaml` / `k8s/api.yaml` (nodePort) |
| Trivy absent | outil non installé | `brew install trivy` / `choco install trivy` |

---

## 14. Correspondance avec le barème

| Livrable | Contenu | Poids |
|---|---|---|
| Dépôt Git | Dockerfiles multi-stage, Compose, stack Swarm, manifestes Kubernetes, canary, README reproductible | 8 pts |
| Rapport | architecture, choix techniques, résultats et analyse | 4 pts |
| Démonstration | déploiement, mise à jour, panne simulée, réponses | 6 pts |
| Qualité | sécurité, supervision, bonnes pratiques transverses | 2 pts |

---

## 15. Checklist avant la démonstration

- [ ] `make up` puis `curl http://localhost:8000/health` renvoie 200
- [ ] prédictions identiques avant/après `docker compose down` / `up` (persistance)
- [ ] `make backup` puis restauration testée (même nombre de lignes)
- [ ] `make swarm` : `credit_api` en 4/4 tâches, images `credit-*` sur les 5 nœuds
- [ ] `make swarm-drain` et `make swarm-rollback` exécutés, sorties conservées
- [ ] `make k8s-apply` : tous les pods `Running` du namespace `credit`
- [ ] `make k8s-train` terminé (modèles dans le PVC), HPA visible
- [ ] charge + HPA : 3 pods -> 5 ou plus, puis retour à 3
- [ ] rolling update avec 0 erreur (`scripts/k8s-rolling-update.sh`)
- [ ] canary 10 % puis 30 %, comparaison SQL des deux versions
- [ ] `make monitoring-apply` : dashboard Grafana et alertes visibles
- [ ] `make trivy` : rapports avant/après dans `security/reports/`
- [ ] captures insérées dans `docs/rapport.pdf` (encadrés « à compléter »)
- [ ] `.env`, `secrets/` et `uploads/` jamais commités

## 16. Livrables de remise

- [ ] Dépôt Git accessible en lecture, historique de commits montrant les contributions de chacun
- [ ] Rapport PDF de 12 à 20 pages (`docs/rapport-plan.md` comme trame)
- [ ] Démonstration en direct (20 min + 15 min de questions)
- [ ] README vérifié depuis un poste vierge
- [ ] Aucun secret en clair dans le dépôt
