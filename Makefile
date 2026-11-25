.PHONY: install test lint typecheck eval doctor demo clean

install:
	uv sync --extra dev

test:
	uv run pytest -q

lint:
	uv run ruff check src tests

typecheck:
	uv run mypy src/sre_agent

doctor:
	uv run sre-agent doctor

demo:
	docker compose --profile demo up -d
	echo "agent: http://localhost:8080  searxng: http://localhost:8888  prom: http://localhost:9090"
	@echo "then: uv run sre-agent investigate --pod evals/fixtures/pod_oomkilled.txt --prometheus http://localhost:9090 --loki http://localhost:3100"

eval:
	uv run python evals/run_evals.py

clean:
	rm -rf data reports .venv
