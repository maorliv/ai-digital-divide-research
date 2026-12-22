# AI Divide Research Platform

Research experiment platform (FastAPI backend, React frontend). V1 uses synthetic data only.
The frontend setup is added by its own node.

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
