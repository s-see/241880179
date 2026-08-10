# Makefile
.PHONY: test test-cov run lint

test:
	pytest tests/ -v

test-cov:
	pytest tests/ --cov=agentos --cov-report=term-missing --cov-fail-under=80

run:
	uvicorn agentos.api.app:app --reload --port 8000

lint:
	python -m py_compile agentos/*.py agentos/**/*.py
