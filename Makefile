.PHONY: install dev test build

install:
	cd frontend && npm install
	cd backend && python3 -m venv .venv && .venv/bin/pip install -q uv && .venv/bin/uv sync

# Runs both servers. Ctrl+C stops both.
dev:
	@trap 'kill 0' INT TERM EXIT; \
	(cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000) & \
	(cd frontend && npm run dev) & \
	wait

test:
	cd backend && .venv/bin/pytest

build:
	cd frontend && npm run build
