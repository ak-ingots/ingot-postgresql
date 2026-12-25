SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help
.DELETE_ON_ERROR:

SRC := ingot_postgresql tests

PYTHONS ?= 3.14 3.15
EXTRAS ?= binary

AGAINST ?= origin/main


##@ Checks

.PHONY: check
check: lint test coverage wheel-test integration cl-check  ## Every check: lint, test, coverage, wheel-test, integration, cl-check

.PHONY: lint
lint:  ## black --check, isort --check, flake8, mypy --strict
	uv run black --check --diff $(SRC)
	uv run isort --check-only --diff $(SRC)
	uv run flake8 $(SRC)
	uv run mypy $(SRC)

.PHONY: test
test:  ## unittest on the working tree
	uv run python -m unittest discover -s tests -t .

# The database is tested on a real server: the targets below start that of
# docker-compose.yml, and need Docker. Without it `make test` skips them.
WITH_SERVER := trap 'docker compose down --volumes --timeout 1' EXIT; \
	docker compose up --detach --wait --quiet-pull; \
	export INGOT_POSTGRESQL_TEST_PORT=$${INGOT_POSTGRESQL_TEST_PORT:-15432};

.PHONY: coverage
coverage:  ## unittest on the working tree under coverage, with PostgreSQL; fails below 99%
	@$(WITH_SERVER) \
	uv run coverage run -m unittest discover -s tests -t . && uv run coverage report

.PHONY: integration
integration:  ## tests.test_server against the PostgreSQL of docker-compose.yml [INGOT_POSTGRESQL_TEST_PORT=15432]
	@$(WITH_SERVER) \
	uv run python -m unittest -v tests.test_server

.PHONY: wheel-test
wheel-test: all  ## unittest on the built wheel, once per interpreter in PYTHONS
	@$(MAKE) --no-print-directory installed-test WHEEL="$$(echo dist/*.whl)"

# The tests of the bootstraps import ak-py-bootstrap: the same range as the dev
# group of pyproject.toml.
TEST_DEPS ?= ak-py-bootstrap>=0.14.0,<0.15

# The tests of tests/ on WHEEL, with TEST_DEPS, once per interpreter in PYTHONS: for `wheel-test`
# and for the workflow `index-test` of the meta repository, which the `release`
# workflow calls between TestPyPI and PyPI, on the files it has just published.
.PHONY: installed-test
installed-test:
	@test -n "$(WHEEL)" || { echo "WHEEL=path/to.whl is required"; exit 1; }
	@$(WITH_SERVER) \
	for py in $(PYTHONS); do \
		echo "== $(notdir $(WHEEL)) on Python $$py"; \
		tmp=$$(mktemp -d); \
		uv venv --quiet --python $$py "$$tmp/venv"; \
		uv pip install --quiet --python "$$tmp/venv/bin/python" "$(WHEEL)[$(EXTRAS)]" "$(TEST_DEPS)"; \
		cp -r tests README.md "$$tmp/"; \
		(cd "$$tmp" && INGOT_POSTGRESQL_WHEEL_TEST=1 venv/bin/python -m unittest discover -s tests -t .) \
			|| { rm -rf "$$tmp"; exit 1; }; \
		rm -rf "$$tmp"; \
	done


##@ Code

.PHONY: format
format:  ## Format code with isort and black
	uv run isort $(SRC)
	uv run black $(SRC)


##@ Build

.PHONY: all
all:  ## Build the sdist and the wheel into dist/
	rm -rf dist
	uv build --quiet


##@ Changelog

.PHONY: cl-check
cl-check:  ## Fail if the branch adds no news fragment [AGAINST=origin/main]
	uv run --group changelog towncrier check --compare-with $(AGAINST)

.PHONY: cl-preview
cl-preview:  ## Preview the collated changelog [VERSION=X.Y.Z]
	uv run --group changelog towncrier build --draft --version $(or $(VERSION),UNRELEASED)

.PHONY: cl-build
cl-build:  ## Collate changelog.d/ into CHANGELOG.md (VERSION=X.Y.Z)
	@test -n "$(VERSION)" || { echo "VERSION=X.Y.Z is required"; exit 1; }
	uv run --group changelog towncrier build --version $(VERSION) --yes


##@ Housekeeping

.PHONY: clean
clean:  ## Remove build artefacts and caches (keeps the virtualenv)
	rm -rf build dist .mypy_cache .coverage
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +

.PHONY: help
help:  ## Show this help
	@echo "ingot-postgresql - make targets:"
	@awk 'BEGIN {FS = ":.*## "} \
		/^##@ / {printf "\n%s\n", substr($$0, 5); next} \
		/^[a-z][a-zA-Z0-9_-]*:.*## / {printf "  %-12s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo
	@echo "Variables: PYTHONS, EXTRAS, AGAINST, VERSION"
