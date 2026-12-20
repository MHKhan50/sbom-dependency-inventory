.PHONY: install test lint format run docker

install:
	python -m pip install "tomli; python_version < '3.11'" "pytest>=7"
	python -m pip install -e .

test:
	python -m pytest -q

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

run:
	sbominv --help

docker:
	docker build -t sbom-dependency-inventory .
	docker run --rm sbom-dependency-inventory
