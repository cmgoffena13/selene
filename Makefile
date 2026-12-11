.PHONY: ready format lint type-check test test-cov install upgrade run clean reset compile bump major minor patch

install:
	git init
	uv sync --all-extras
	uv run -- prek install
	test -f .env || cp .env.example .env

clean:
	rm -rf dist/ __pycache__/ .ruff_cache/ .pytest_cache/
	rm -f .coverage

reset: clean
	uv venv --clear
	$(MAKE) install

upgrade:
	uv sync --upgrade --all-extras

ready: lint format type-check test-cov

format: 
	uv run -- ruff format

lint:
	uv run -- ruff check --fix

type-check:
	uv run -- ty check

test:
	uv run -- pytest -v -n auto

test-cov:
	uv run -- pytest -v -n auto --cov=src --cov-report=term-missing

compile:
	rm -rf dist
	chmod +x .github/nuitka_build.sh
	./.github/nuitka_build.sh

bump:
	uv version --bump $(filter major minor patch,$(MAKECMDGOALS))

major minor patch:
	@: