# Chemins avec espaces : MAKEFILE_LIST n'est pas fiable (fonctions make coupant sur les
# espaces) ; on le passe tel quel, entre guillemets, à dirname dans le shell.
ROOT_DIR := $(shell cd "$$(dirname "$(strip $(MAKEFILE_LIST))" | tail -n 1)" && pwd)
COMPOSE ?= docker-compose
COMPOSE_CMD = $(COMPOSE) --env-file "$(ROOT_DIR)/.env" -f "$(ROOT_DIR)/backend/api/docker-compose.yml"
# Projet Compose par défaut : nom du dossier du fichier Compose.
COMPOSE_PROJECT ?= api
# Services démarrés par docker-up (meilisearch hors périmètre, commenté dans docker-compose.yml).
SERVICES = api
API_URL ?= http://127.0.0.1:8000
UV = uv --directory "$(ROOT_DIR)"
# uv lit le .env (variables $PGUSER… résolues) et échoue s'il est absent. Chemin relatif :
# uv casse les chemins --env-file contenant des espaces ; --directory fixe déjà le cwd.
UV_ENV = $(UV) run --env-file .env
SCRIPTS = $(ROOT_DIR)/backend/api/scripts
CHECK_PORTS = "$(SCRIPTS)/check_ports.sh"
OFFER_STOP = "$(SCRIPTS)/offer_stop.sh"
WITH_PG_TUNNEL = "$(SCRIPTS)/with_pg_tunnel.sh"

.DEFAULT_GOAL := help
.PHONY: help install setup check-connections lake-env dev health model-types test lint check \
	push-algo docker-up docker-down docker-logs docker-check

# Aide générée depuis les commentaires « ## » des cibles et les titres « ##@ ».
help: ## Afficher cette aide
	@awk 'BEGIN { FS = ":.*## " } \
	  /^##@ / { printf "\n%s\n", substr($$0, 5) } \
	  /^[a-z-]+:.*## / { printf "  %-18s %s\n", $$1, $$2 }' "$(strip $(MAKEFILE_LIST))"
	@printf '\nDétails : LOCAL_DEV.md\n'

##@ Premiers pas
install: ## Installer Python, le venv et les dépendances (uv sync)
	$(UV) sync

setup: ## Installer prek et les hooks git
	sh scripts/hooks/setup.sh

check-connections: ## Vérifier l'accès aux données (fichier ou lac, tunnel inclus) en lecture seule
	$(WITH_PG_TUNNEL) $(UV_ENV) python -m backend.api.scripts.check_connections

lake-env: ## Écrire .env.lecture (accès au lac en lecture) depuis les Secrets Kubernetes
	$(UV) run python scripts/lake_env.py

##@ API en local (hors Docker)
dev: ## Démarrer l'API sur le port 8000 avec rechargement automatique
	@$(CHECK_PORTS) 8000
	$(WITH_PG_TUNNEL) $(OFFER_STOP) --run $(UV_ENV) uvicorn backend.api.app.main:app --reload

health: ## Vérifier que l'API répond (API_URL, 8000 par défaut)
	curl --fail --show-error --silent --max-time 5 '$(API_URL)/health'
	@printf '\n'

##@ Qualité
model-types: ## Régénérer les types de l'API depuis le modèle SQL (demande pipeline/ et scripts/)
	$(UV) run python -m scripts.generate_model_types

test: ## Lancer pytest (sans base ni service externe)
	$(UV) run pytest

lint: ## Contrôles sur tout le dépôt (fichiers, secrets, ty, ruff, sqruff puis sqlfluff, front)
	$(UV) run prek run --all-files
	$(UV) run prek run ruff-check ruff-format sqruff sqlfluff frontend-lint frontend-format \
	  --hook-stage pre-push --all-files

check: lint test ## Tout vérifier avant une PR : lint puis tests

##@ Algorithmes de projection
push-algo: ## Évaluer un algo sur dev, puis committer et pousser son dossier (algo=nom m="message")
	@$(UV) run python -m scripts.push_algo -- "$$algo" "$$m"

##@ Docker
docker-up: ## Construire et démarrer les conteneurs
	@$(CHECK_PORTS) --ignore-project $(COMPOSE_PROJECT) 8000
	$(COMPOSE_CMD) up --build -d --wait $(SERVICES)
	@$(OFFER_STOP) $(COMPOSE_CMD) stop $(SERVICES)

docker-down: ## Arrêter les conteneurs sans supprimer les volumes
	$(COMPOSE_CMD) down

docker-logs: ## Suivre les journaux des conteneurs
	$(COMPOSE_CMD) logs -f $(SERVICES)

docker-check: ## Valider la configuration Compose sans afficher les secrets
	$(COMPOSE_CMD) config --quiet
