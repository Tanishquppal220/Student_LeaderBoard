.PHONY: help db-up db-down db-status db-logs backend frontend check test lint

help:
	@echo "Student Leaderboard - Development Commands"
	@echo "-------------------------------------------"
	@echo "  make db-up       Start PostgreSQL and Redis in background (Docker)"
	@echo "  make db-down     Stop PostgreSQL and Redis containers"
	@echo "  make db-status   Show status of database containers"
	@echo "  make db-logs     Follow PostgreSQL and Redis logs"
	@echo "  make backend     Run FastAPI backend locally with hot-reload"
	@echo "  make frontend    Run React frontend locally with Vite hot-reload"
	@echo "  make check       Run full backend & frontend linter/test suite"
	@echo "  make test        Run backend Pytest test suite"
	@echo "  make lint        Run backend Ruff and frontend Oxlint/Prettier"

db-up:
	docker compose up -d postgres redis

db-down:
	docker compose stop postgres redis

db-status:
	docker compose ps postgres redis

db-logs:
	docker compose logs -f postgres redis

backend:
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && uv run pytest -v

lint:
	cd backend && uv run ruff check .
	cd frontend && npm run lint && npm run format:check

check:
	cd backend && uv run ruff check . && uv run pytest
	cd frontend && npm run lint && npm run format:check && npm run build
