# Plan du rapport PDF (12–20 pages)

## Page de garde (1 p.)
Titre, établissement, module, enseignant, membres, date, lien Git.

## 1. Problème, données et modèle (2–3 p.)
* Contexte microfinance, besoin (< 300 ms, pics de fin de mois, changement de modèle sans coupure).
* Jeu Statlog German Credit : 1 000 dossiers, 20 variables, cible binaire.
* Prétraitement (OneHotEncoder, StandardScaler), découpage 80/20 stratifié.
* Résultats chiffrés : v1 (régression logistique) vs v2 (forêt aléatoire) — AUC, précision, rappel, F1, taux de refus.
* Tableau `metrics.json`.

## 2. Architecture (3–4 p.)
* Schéma Compose : services, réseaux `front`/`back`, volumes, flux.
* Schéma Swarm : 3 managers + 2 workers, overlay, placement, secrets.
* Schéma Kubernetes : Deployment, Service, ConfigMap, Secret, PVC, HPA, NetworkPolicy.
* Justification : isolation front/back, base et cache non exposés, PVC partagé.

## 3. Choix techniques (2–3 p.)
* Multi-stage / slim / non root / HEALTHCHECK, comparaison de taille naive vs optimisée (`security/reports/image-sizes.csv`).
* Quorum Swarm (3 managers) et conséquences sur la tolérance aux pannes.
* Rolling update `maxUnavailable: 0`, readinessProbe et chargement du modèle.
* Canary 10 % → 30 % : critères de décision (taux d'erreur, latence p95, distribution des scores).

## 4. Résultats des tests (4–6 p.)
* Persistance Compose : nombre de prédictions avant/après `down`/`up`.
* Sauvegarde/restauration : même nombre de lignes après restauration.
* Swarm : drain d'un worker (captures `service ps`), rollback automatique (tâche défectueuse).
* Kubernetes : HPA 3→5+ pods sous charge puis retour, auto-guérison après suppression d'un pod.
* Rolling update : charge en cours, 0 erreur (sortie de `loadtest.py`).
* Canary : comparaison v1/v2 (journal SQL + `/model-info`), décision argumentée.
* Supervision : dashboard Grafana, alertes déclenchées (capture).
* Trivy avant/après : nombre de vulnérabilités HIGH/CRITICAL.

## 5. Difficultés, limites, pistes (1–2 p.)
* PVC `ReadWriteOnce` en cluster multi-nœuds (nécessiterait ReadWriteMany).
* NetworkPolicy non appliquée selon le CNI (kind/Calico).
* Modèle v2 plus lourd en mémoire, compromis latence/qualité.
* Pistes : Blue/Green Kubernetes complet, Argo Rollouts, exporteur PostgreSQL, dashboards métier.

## 6. Répartition du travail (1 p.)
Tableau membre → phases → commits principaux.

## Annexes (1–2 p.)
Commandes clés, extraits de dashboards, références (UCI, documentation Docker/Kubernetes).
