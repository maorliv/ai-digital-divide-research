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
application rows and refuses to run unless `APP_ENV` is `development` or `test`.

```powershell
cd backend
uv run python -m app.core.seeding seed --profile minimum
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
