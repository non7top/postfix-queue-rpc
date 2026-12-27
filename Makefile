DOCKER_UID := $(shell id -u)
DOCKER_GID := $(shell id -g)
export DOCKER_UID
export DOCKER_GID

.PHONY: build test lint uvx-check package clean

build:
	docker compose build

test:
	docker compose run --rm dev uv run --extra dev pytest
	docker compose down --remove-orphans

lint:
	docker compose run --rm dev uv run --extra dev ruff check src tests
	docker compose down --remove-orphans

uvx-check:
	docker compose run --rm dev uvx --from . postfix-queue-rpc --help
	docker compose down --remove-orphans

package:
	rm -rf dist/
	docker compose run --rm dev uv build
	docker compose down --remove-orphans

clean:
	docker compose down -v --remove-orphans
