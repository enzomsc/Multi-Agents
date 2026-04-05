.PHONY: install run test lint type-check docker-build docker-run clean

install:
	python -m pip install --upgrade pip
	pip install -r requirements.txt

run:
	python main.py

lint:
	ruff check . --fix

type-check:
	mypy agents/ tools/ config/ utils/ main.py

docker-build:
	docker compose build

docker-run:
	docker compose up

docker-run-full:
	docker compose --profile full up

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	find . -name "*.pyc" -delete
