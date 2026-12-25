# Makefile du projet Sujet 1 — scoring crédit conteneurisé
# Cibles principales : build, up, down, push, swarm-*, k8s-*, loadtest, trivy, clean

SHELL := /bin/sh
# Registre local par défaut ; pour Docker Hub : make push REGISTRY=votrecompte
REGISTRY ?= localhost:5000
# Optionnel : make hub-push DOCKERHUB_USER=votrecompte
DOCKERHUB_USER ?=

.PHONY: help build build-naive up down logs ps train \
        backup restore registry-up push hub-push compare-images \
        secrets swarm swarm-up swarm-down swarm-load swarm-deploy \
        swarm-status swarm-drain swarm-rollback \
        k8s-apply k8s-status k8s-train k8s-canary k8s-delete k8s-rolling \
        monitoring-apply \
        loadtest trivy test clean

help:
	@echo "Cibles : build up down logs backup restore push swarm-up swarm-deploy swarm-drain swarm-rollback"
	@echo "         k8s-apply k8s-train k8s-canary k8s-delete loadtest trivy test clean"

# --- Images et application locale -------------------------------------------------

build:
	docker compose build

build-naive:
	docker build -f docker/api-naive.Dockerfile -t credit-api:naive .

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f api trainer

ps:
	docker compose ps

train:
	docker compose run --rm trainer

test:
	python3 -m pytest -q

# --- Registre ----------------------------------------------------------------------

registry-up:
	docker compose --profile registry up -d registry

push: build
	@if [ "$(REGISTRY)" = "localhost:5000" ]; then \
		docker compose --profile registry up -d registry; \
	fi
	docker tag credit-api:1.0.0 $(REGISTRY)/credit-api:1.0.0
	docker tag credit-trainer:1.0.0 $(REGISTRY)/credit-trainer:1.0.0
	docker tag credit-web:1.0.0 $(REGISTRY)/credit-web:1.0.0
	docker push $(REGISTRY)/credit-api:1.0.0
	docker push $(REGISTRY)/credit-trainer:1.0.0
	docker push $(REGISTRY)/credit-web:1.0.0
	@echo "Images publiées dans $(REGISTRY) avec le tag 1.0.0"

hub-push:
	@test -n "$(DOCKERHUB_USER)" || { echo "Usage : make hub-push DOCKERHUB_USER=votrecompte"; exit 1; }
	docker login
	$(MAKE) push REGISTRY=$(DOCKERHUB_USER)

# --- Comparaison naive / optimisée ------------------------------------------------

compare-images: build build-naive
	@mkdir -p security/reports
	@{ echo "image,taille"; \
	   docker images --format '{{.Repository}}:{{.Tag}},{{.Size}}' | \
	     grep -E 'credit-api:(naive|1\.0\.0)' ; } > security/reports/image-sizes.csv
	@cat security/reports/image-sizes.csv

# --- Sauvegardes ------------------------------------------------------------------

backup:
	./scripts/backup.sh

restore:
	@./scripts/restore.sh "${FILE:?Usage : make restore FILE=backups/<fichier>}"

# --- Docker Swarm -----------------------------------------------------------------

secrets:
	./scripts/create-secrets.sh

swarm-up:
	./scripts/swarm-up.sh

swarm-down:
	./scripts/swarm-down.sh

swarm-load: build
	./scripts/swarm-load-images.sh

swarm-deploy: swarm-load secrets
	./scripts/swarm-deploy.sh

swarm: swarm-deploy
	./scripts/swarm-status.sh

swarm-status:
	./scripts/swarm-status.sh

swarm-drain:
	./scripts/swarm-drain-test.sh

swarm-rollback:
	./scripts/swarm-rollback-test.sh

# --- Kubernetes -------------------------------------------------------------------

k8s-apply:
	./scripts/k8s-apply.sh

k8s-status:
	kubectl -n credit get pods,svc,pvc,hpa -o wide
	kubectl -n credit get networkpolicy

k8s-train:
	kubectl -n credit wait --for=condition=complete job/trainer --timeout=300s || \
		kubectl -n credit logs job/trainer

k8s-canary:
	./scripts/canary.sh start

k8s-delete:
	kubectl delete -f k8s/ --ignore-not-found

k8s-rolling:
	./scripts/k8s-rolling-update.sh

# --- Supervision ------------------------------------------------------------------

monitoring-apply:
	./scripts/monitoring-apply.sh

# --- Charge et sécurité -----------------------------------------------------------

loadtest:
	python3 src/loadtest.py --url http://localhost:8000/predict --n 1000 --concurrency 10

trivy:
	./scripts/trivy-scan.sh

clean:
	docker compose down -v
	docker rm -f credit-trainer credit-api credit-db credit-cache credit-web credit-registry 2>/dev/null || true
