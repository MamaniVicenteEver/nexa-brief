# Nexa Brief — comandos del día a día. `make help` los lista.
SHELL := /bin/bash
SERVER := nexa-brief-server
INTRO_SECONDS ?= 2.5
WEB := nexa-brief-web
# StatReload walks every *.py under each reload root; keep the large
# src/templates tree out even when watchfiles is absent from the environment.
API_RELOAD_DIRS := $(foreach dir,$(wildcard $(SERVER)/src/adapters $(SERVER)/src/config $(SERVER)/src/content_strategy $(SERVER)/src/core $(SERVER)/src/designs $(SERVER)/src/modules $(SERVER)/src/presentation $(SERVER)/src/skills),--reload-dir $(patsubst $(SERVER)/%,%,$(dir)))
# La API en Docker corre con tu UID/GID para poder escribir en src/templates (montado).
export APP_UID ?= $(shell id -u)
export APP_GID ?= $(shell id -g)
# Docker scheduled publishing is opt-in; API publishing endpoints remain available.
export NEXA_ENABLE_AUTO_PUBLISHING ?= false
# One root .env value feeds local dev processes and Docker Compose.
export PUBLIC_APP_URL := $(shell sed -n 's/^PUBLIC_APP_URL=//p' .env 2>/dev/null | tail -n1)

# Optional development login settings live in the ignored root .env on the
# server. If absent, nexa-brief-web/.env.local remains authoritative locally.
root-dev-login := $(shell sed -n 's/^DEV_LOGIN=//p' .env 2>/dev/null | tail -n1)
root-dev-login-public := $(shell sed -n 's/^DEV_LOGIN_PUBLIC=//p' .env 2>/dev/null | tail -n1)
root-dev-login-public-key := $(shell sed -n 's/^DEV_LOGIN_PUBLIC_KEY=//p' .env 2>/dev/null | tail -n1)
root-dev-login-email := $(shell sed -n 's/^DEV_LOGIN_EMAIL=//p' .env 2>/dev/null | tail -n1)
root-dev-login-password := $(shell sed -n 's/^DEV_LOGIN_PASSWORD=//p' .env 2>/dev/null | tail -n1)
root-dev-allowed-origins := $(shell sed -n 's/^DEV_ALLOWED_ORIGINS=//p' .env 2>/dev/null | tail -n1)
ifeq ($(root-dev-login),true)
export DEV_LOGIN := true
endif
ifeq ($(root-dev-login-public),true)
export DEV_LOGIN_PUBLIC := true
endif
ifneq ($(strip $(root-dev-login-public-key)),)
export DEV_LOGIN_PUBLIC_KEY := $(root-dev-login-public-key)
endif
ifneq ($(strip $(root-dev-login-email)),)
export DEV_LOGIN_EMAIL := $(root-dev-login-email)
endif
ifneq ($(strip $(root-dev-login-password)),)
export DEV_LOGIN_PASSWORD := $(root-dev-login-password)
endif
ifneq ($(strip $(root-dev-allowed-origins)),)
export DEV_ALLOWED_ORIGINS := $(root-dev-allowed-origins)
endif

.DEFAULT_GOAL := help
.PHONY: help setup dev api web test lint format check seed-admin media-pull media-push media-status preview-media template-posters \
        docker-build docker-up docker-down docker-logs docker-verify docker-seed-admin public-up public-status

help: ## Lista los comandos
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[1m%-18s\033[0m %s\n", $$1, $$2}'

setup: ## Instala todo y crea .env, claves y usuario admin (se puede repetir)
	./scripts/setup.sh

# Optional host-specific development origin; production keeps PUBLIC_APP_URL.
-include .dev-local.mk
DEV_PUBLIC_APP_URL ?= $(PUBLIC_APP_URL)
dev: export PUBLIC_APP_URL := $(DEV_PUBLIC_APP_URL)
dev: export AUTH_URL := $(DEV_PUBLIC_APP_URL)
export NEXA_PROJECT_ROOT := $(CURDIR)
profile-quote = '$(subst ','"'"',$(1))'
_nexa_profile_selector_explicit := $(filter-out undefined default,$(origin NEXA_PROFILE_DIR) $(origin NEXA_DATA_PROFILE) $(origin NEXA_DATA_HOME))
export NEXA_DATA_HOME ?= $(HOME)/.local/share/nexa-brief
export NEXA_DATA_PROFILE ?= profesional
ifeq ($(_nexa_profile_selector_explicit),)
_nexa_dotenv_profile := $(shell python3 scripts/profile-default.py $(call profile-quote,$(CURDIR)/.env) || printf '__NEXA_PROFILE_ERROR__')
$(if $(findstring __NEXA_PROFILE_ERROR__,$(_nexa_dotenv_profile)),$(error No se pudo resolver el perfil de almacenamiento))
export NEXA_PROFILE_DIR ?= $(if $(_nexa_dotenv_profile),$(_nexa_dotenv_profile),$(NEXA_DATA_HOME)/profiles/$(NEXA_DATA_PROFILE))
else
export NEXA_PROFILE_DIR ?= $(NEXA_DATA_HOME)/profiles/$(NEXA_DATA_PROFILE)
endif
# Fail closed: $(shell) otherwise drops a failed resolver's exit code and exports an empty path.
profile-path-result = $(shell python3 scripts/profile-path.py $(call profile-quote,$(NEXA_PROFILE_DIR)) $(1) || printf '__NEXA_PROFILE_ERROR__')
profile-path = $(if $(findstring __NEXA_PROFILE_ERROR__,$(1)),$(error No se pudo resolver el perfil de almacenamiento),$(1))
validated-profile-web-data := $(call profile-path,$(call profile-path-result,web_data))
export NEXA_WEB_DATA_DIR ?= $(validated-profile-web-data)
export NEXA_CONNECTIONS_DIR ?= $(call profile-path,$(call profile-path-result,connections))
export NEXA_RENDERS_DIR ?= $(call profile-path,$(call profile-path-result,renders))
# Validate explicit Make command-line overrides too; shell functions otherwise see only the parent environment.
profile-overrides-check := $(shell NEXA_WEB_DATA_DIR=$(call profile-quote,$(NEXA_WEB_DATA_DIR)) NEXA_CONNECTIONS_DIR=$(call profile-quote,$(NEXA_CONNECTIONS_DIR)) NEXA_RENDERS_DIR=$(call profile-quote,$(NEXA_RENDERS_DIR)) NEXA_TIKTOK_DATA_DIR=$(call profile-quote,$(NEXA_TIKTOK_DATA_DIR)) python3 scripts/profile-path.py $(call profile-quote,$(NEXA_PROFILE_DIR)) web_data >/dev/null || printf '__NEXA_PROFILE_ERROR__')
$(if $(findstring __NEXA_PROFILE_ERROR__,$(profile-overrides-check)),$(error Las rutas no corresponden al perfil seleccionado))
SHARED_CONNECTIONS_DIR ?= $(NEXA_CONNECTIONS_DIR)
dev api: export SHARED_CONNECTIONS_DIR := $(SHARED_CONNECTIONS_DIR)
dev api: export ACCOUNTS_JSON_PATH := $(SHARED_CONNECTIONS_DIR)/accounts.json
dev api: export TIKTOK_SERVICE_UPLOAD_MEDIA := true
dev api: export TIKTOK_IDEMPOTENCY_NAMESPACE := development
dev api: export ENABLE_AUTO_PUBLISHING := false
connections-up: ## Inicia manualmente el servicio TikTok compartido cuando haga falta
	./scripts/start-connections.sh

dev: ## API (:8000) y web (:3000); TikTok compartido queda apagado
	@trap 'trap - INT TERM EXIT; kill 0' INT TERM EXIT; \
	(cd $(SERVER) && uv run uvicorn src.presentation.main:app --reload $(API_RELOAD_DIRS) --reload-delay 5 --host 0.0.0.0 --port 8000) & \
	(cd $(WEB) && pnpm dev --hostname 0.0.0.0 --port 3000) & \
	wait

api: ## Solo la API, sin iniciar TikTok compartido
	cd $(SERVER) && uv run uvicorn src.presentation.main:app --reload $(API_RELOAD_DIRS) --reload-delay 5 --host 0.0.0.0 --port 8000

web: ## Solo la web
	cd $(WEB) && pnpm dev --hostname 0.0.0.0 --port 3000

test: ## Tests del backend
	cd $(SERVER) && uv run pytest -q

lint: ## ruff (backend) + biome y tsc (web)
	cd $(SERVER) && uv run ruff check src tests
	cd $(WEB) && pnpm lint && pnpm exec tsc --noEmit

format: ## Formatea con ruff y biome
	cd $(SERVER) && uv run ruff check --fix src tests
	cd $(WEB) && pnpm check

check: lint test ## Lo mismo que corre la CI

seed-admin: ## Crea/actualiza el admin de la web: make seed-admin EMAIL=… PASSWORD=…
	cd $(WEB) && node scripts/seed-admin.mjs $(EMAIL) $(PASSWORD)

media-pull: ## Baja audios/videos de las plantillas (MEDIA_REMOTE en .env)
	./scripts/media.sh pull

media-push: ## Sube audios/videos nuevos de las plantillas al remoto
	./scripts/media.sh push

media-status: ## Qué medios faltan, sin copiar nada
	./scripts/media.sh status

preview-media: ## Versiones livianas de videos/imágenes para las vistas previas (se generan solas si falta)
	cd $(SERVER) && uv run python -m src.presentation.api.preview_media src/templates/nodemotion

template-posters: ## Capturas WebP de las intros renderizadas de NodeMotion
	cd $(SERVER) && uv run python scripts/generate_template_posters.py --intro-seconds $(INTRO_SECONDS) $(if $(FORCE),--force,)

docker-build: ## Construye las imágenes api + web
	docker compose build
	bash ./scripts/docker-clean-images.sh

docker-up: ## Levanta api + web en segundo plano, sin iniciar TikTok compartido
	docker compose up -d

docker-down: ## Detiene (conserva los volúmenes con datos)
	docker compose down

docker-logs: ## Logs en vivo
	docker compose logs -f

docker-verify: ## Build + up + salud + una llamada real a la API
	./scripts/verify-docker.sh

docker-seed-admin: ## Admin dentro del contenedor web: make docker-seed-admin EMAIL=… PASSWORD=…
	docker compose exec web node scripts/seed-admin.mjs $(EMAIL) $(PASSWORD)

public-up: ## Inicia la app local si falta y conecta el túnel público
	./cloudflare-tunnel/up.sh

public-status: ## Revisa la app local, el contenedor y el dominio público
	./cloudflare-tunnel/status.sh
