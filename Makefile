.PHONY: install run test lint format typecheck check

install:
	python -m pip install -e '.[dev]'

run:
	uvicorn lafinvest.main:app --reload

test:
	pytest --cov=lafinvest --cov-report=term-missing

lint:
	ruff check .

format:
	ruff format .

typecheck:
	mypy src

check: lint typecheck test
