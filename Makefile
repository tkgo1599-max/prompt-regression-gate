.PHONY: install test lint gate demo bench

install:
	pip install -e ".[dev]"

test:
	pytest --cov=pregate --cov-report=term

lint:
	ruff check src tests

gate:
	pregate -c pregate.yaml gate

demo:
	./scripts/demo.sh

bench:
	python benchmark/bench.py
