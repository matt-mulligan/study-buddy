.PHONY: install dev types test test-backend test-frontend typecheck check-types build

OPENAPI = cd backend && .venv/bin/python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" > ../frontend/.nuxt/openapi.json
GENERATE = cd frontend && npx openapi-typescript .nuxt/openapi.json -o app/types/api.d.ts

install:
	cd frontend && npm install
	cd backend && python3 -m venv .venv && .venv/bin/pip install -q uv && .venv/bin/uv sync

# Runs both servers. Ctrl+C stops both.
dev:
	@trap 'kill 0' INT TERM EXIT; \
	(cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000) & \
	(cd frontend && npm run dev) & \
	wait

# Regenerates the frontend's API types. Run this after changing the API.
types:
	$(OPENAPI)
	$(GENERATE)

# `make -j test` runs these side by side.
test: test-backend test-frontend typecheck check-types

test-backend:
	cd backend && .venv/bin/pytest -q

test-frontend:
	cd frontend && npm test

typecheck:
	cd frontend && npm run typecheck

# Fails if the API types are out of date.
check-types:
	$(OPENAPI)
	$(GENERATE) --check

build:
	cd frontend && npm run build
