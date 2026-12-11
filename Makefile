ROOT_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
UV = uv --directory "$(ROOT_DIR)"
# uv lit le .env (variables $PGUSER… résolues) et échoue s'il est absent.
UV_ENV = $(UV) run --env-file "$(ROOT_DIR)/.env"

.DEFAULT_GOAL := help
.PHONY: help install setup check-connections lake-env model-types test lint check

# Aide générée depuis les commentaires « ## » des cibles et les titres « ##@ ».
help: ## Afficher cette aide
	@awk 'BEGIN { FS = ":.*## " } \
	  /^##@ / { printf "\n%s\n", substr($$0, 5) } \
	  /^[a-z-]+:.*## / { printf "  %-18s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)
	@printf '\nDétails : LOCAL_DEV.md\n'

##@ Premiers pas
install: ## Installer Python, le venv et les dépendances (uv sync)
	$(UV) sync

setup: ## Installer prek et les hooks git
	sh scripts/hooks/setup.sh

check-connections: ## Vérifier l'accès aux données (DATA_PATH) et à Meilisearch (lecture seule)
	$(UV_ENV) python -m backend.api.scripts.check_connections

lake-env: ## Écrire .env.lecture (accès au lac en lecture) depuis les Secrets Kubernetes
	$(UV) run python scripts/lake_env.py

##@ Qualité
model-types: ## Régénérer les types de l'API (backend/api/app/model_types.py) depuis le modèle SQL
	$(UV) run python -m backend.api.scripts.generate_model_types

test: ## Lancer pytest (sans base ni Meilisearch)
	$(UV) run pytest

lint: ## Contrôles sur tout le dépôt (fichiers, secrets, ty, ruff, sqruff puis sqlfluff, front)
	$(UV) run prek run --all-files
	$(UV) run prek run ruff-check ruff-format sqruff sqlfluff frontend-lint frontend-format \
	  --hook-stage pre-push --all-files

check: lint test ## Tout vérifier avant une PR : lint puis tests
