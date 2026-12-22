# AI Divide Research Platform

Research experiment platform (FastAPI backend, React frontend). V1 uses synthetic data only.

## Backend setup

Requires Python 3.13 (`backend/.python-version`), [uv](https://docs.astral.sh/uv/) and Docker.

```powershell
docker compose up -d --wait postgres
Copy-Item .env.example backend/.env
cd backend
uv sync
```

## Run

```powershell
cd backend
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

## Seed and reset

Seeding runs the registered module seeders in a fixed order. `reset` deletes all
application rows and fails closed. It runs only when `APP_ENV` is explicitly set to
`development` or `test` (there is no default) and the actual database target agrees:
the host is local, the session database matches `DATABASE_URL`, and the database name
ends with `_test` for `test` and does not for `development`. Anything else is refused
before any row is deleted. Normal application startup does not need `APP_ENV`.

```powershell
cd backend
uv run python -m app.core.seeding seed --profile minimum
$env:APP_ENV = "development"   # required; unset or any other value is refused
uv run python -m app.core.seeding reset
```

## Test and checks

The tests need the PostgreSQL service from `compose.yaml`. They use the database
`ai_divide_test` (created on demand) and roll back every test.

```powershell
cd backend
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run python scripts/check_single_head.py
```

## Migrations

```powershell
cd backend
uv run alembic revision -m "describe change"
uv run alembic upgrade head
```

Keep exactly one head on `main`; `scripts/check_single_head.py` fails otherwise.

## Frontend setup

Requires Node.js 24 (`frontend/.nvmrc`) with npm 11 or later.

```powershell
cd frontend
npm ci
```

## Frontend run

```powershell
cd frontend
npm run dev
```

## Frontend test and checks

```powershell
cd frontend
npm test
npm run lint
npm run format:check
npm run typecheck
```

`npm run dev` forwards `/api` to the backend at `http://127.0.0.1:8000`.

## Generated API types

The frontend types in `frontend/src/shared/api/generated/` come from the backend OpenAPI
document and are never edited by hand. Regenerate them, and commit the result, whenever the
HTTP API changes. The command needs uv but no running backend or database.

```powershell
cd frontend
npm run gen:api
```

It writes `openapi.json` through `backend/scripts/export_openapi.py` and then `schema.ts`
with `openapi-typescript`. A second run on the same backend produces no diff.
