---
inclusion: always
---

# Technical Decisions and Engineering Standards

## Architecture

**Monorepo, modular monolith.** One FastAPI backend, one React frontend with role-specific areas, one shared PostgreSQL database.

Separate business logic from external services. Maintain module ownership and interfaces as defined in `structure.md`.

Do not introduce microservices, Redis, Kubernetes, distributed queues, an API gateway, Pact, or LangChain without demonstrated need and explicit approval.

## Stack

The following technology selections are the agreed planning baseline, pending joint confirmation with Yehli. Preserve these selections; do not introduce competing frameworks or libraries. University IT compatibility (hosting, Docker/DB availability, network/LLM access, approved storage and backup) remains an open question; do not block local V1 on it.

### Backend

- **Language/framework:** Python, FastAPI, Pydantic
- **ORM/migrations:** SQLAlchemy (synchronous), Alembic
- **Database:** PostgreSQL
- **Package manager:** uv with committed lockfile

Prefer sync `def` endpoints when performing blocking synchronous DB operations. Do not block the async event loop. Future LLM integration may use async where justified.

No LLM vendor, model, or framework is selected yet.

### Frontend

- **Language/framework:** React, TypeScript, Vite
- **UI library:** MUI (Material UI) with shared theme and Hebrew RTL
- **Routing:** React Router
- **State:** Local React state initially; no Redux by default
- **Package manager:** npm with committed lockfile

### API Contract

- REST/JSON, OpenAPI, base path `/api/v1/`, snake_case wire field names
- Pydantic handles server-side validation; use FastAPI's standard `detail`/422 error shape
- Centralize frontend error handling; surface understandable Hebrew messages to users
- Server-side authorization is required at the appropriate release stage; never rely only on frontend route guards

### Generated TypeScript Types and API Client

OpenAPI and code schemas are the API source of truth. Generate TypeScript types with `openapi-typescript`; place generated output in `frontend/src/shared/api/generated/`. Never manually edit generated files.

Generated types are type definitions only — they do not constitute a complete API client or endpoint implementation. Frontend features consume those types through a shared API access layer (in `frontend/src/shared/api/`) that centralizes request execution and error handling; features do not implement independent request or error-handling mechanisms.

API type generation is shared infrastructure: the generation configuration, reproducible generation command (`npm run gen:api` proposed, unless a jointly approved alternative is selected during setup), and CI drift-check mechanism must be coordinated before dependent frontend development begins. Validate the relevant tool options when implementing; do not describe this infrastructure as already existing. Contract changes must update generated artifacts in the same change.

## Data and Migrations

PostgreSQL is the single source of truth for persisted data. Use constraints, foreign keys, and appropriate transactions (e.g. a submission insert paired with a progress update together in one transaction). Apply explicit data ownership per module.

Use Alembic for all schema changes; no ad hoc manual schema drift. Maintain one shared SQLAlchemy `Base`/metadata; register all models centrally for Alembic in `backend/app/db_models.py`. Model definitions remain in their owning modules (see `structure.md`).

### Migration discipline

- Each developer uses an independent local database
- Shared synthetic seed fixtures; separate seed/reset commands
- Reset only dev/test databases, never research data
- Review generated migrations before committing
- Sync from main before creating or merging migrations
- Keep one migration head on main; resolve diverged heads with merge revisions, not by rewriting merged migrations
- Verify that migrations apply cleanly and that exactly one head exists in CI
- Coordinate cross-module schema changes

### Time and measurement units

- Store all timestamps as timezone-aware UTC using PostgreSQL `timestamptz`
- **Elapsed durations are stored and transmitted in milliseconds.** Use explicit unit suffixes in field names (e.g. `duration_ms`). This applies consistently across database storage, internal service interfaces, and API wire format.
- Elapsed duration and any optional active-time metric are distinct fields; do not conflate them.
- Start/end event semantics are defined in the relevant research protocol and feature specifications, not in steering.
- Make time-dependent logic controllable in tests via an injectable clock.

## Environments and Reproducibility

**Local development:** Docker Compose for PostgreSQL; backend via uv and frontend via npm outside containers. Pin an explicit PostgreSQL image tag, not `latest`. App Dockerfiles only if needed.

Keep developer-specific configuration and secrets out of Git. `.env.example` contains placeholder keys, not real values. Maintain separate dev/test/CI/demo/research environments. No real participant data in dev, test, or demo environments. A local demo must work without university hosting or a live LLM once dependencies are installed.

Capture versions in executable configurations: `.python-version`, `.nvmrc`, package `engines`, lockfiles, and the explicit DB image tag. Choose exact versions during setup; do not invent pins now. Use `.gitattributes` where appropriate. README is the canonical reference for setup, run, and test commands.

Reuse existing dependencies where possible. Justify additions and coordinate significant shared dependency changes.

## Verification and CI

Version control: GitHub. CI: GitHub Actions.

Linters/formatters: Ruff, ESLint, Prettier, TypeScript compiler. CI includes relevant tests, an API generation drift check, and migration verification. Exact scripts and configs are to be implemented; do not claim they exist. Python static type checking (mypy or pyright) is under consideration for V2, not mandatory in V1.

Markdown documentation is linted using markdownlint-cli2. The repository-root `.markdownlint-cli2.jsonc` is the single source of truth for Markdown lint rules and shared linting scope. The same configuration applies to local development and CI.

### Testing strategy

- pytest unit and integration tests for critical behavior: assignment, runtime flow, submissions, timing, condition enforcement, shared contracts, and failure cases
- Use real PostgreSQL for DB integration tests, not SQLite
- Isolated, repeatable synthetic fixtures; no live LLM calls in automated tests
- Add regression tests for meaningful defects when practical
- Vitest/React Testing Library only if important frontend logic warrants it
- Systematic frontend unit testing and Playwright E2E are under consideration for V2
- No arbitrary coverage quota; no mandatory TDD

Release-specific verification scope and V1-mandatory checklist belong in `docs/release-scope.md`.

## Coding Conventions

- **Language:** English for all code names and comments
- **Comments:** explain non-obvious reasons, not mechanics
- **Python:** snake_case functions, PascalCase classes
- **TypeScript:** camelCase functions, PascalCase components
- Avoid unjustified `any`; handle errors explicitly; avoid premature abstractions
- Validate inputs on the server
- Operational logs must not contain secrets, PII, or raw research content (approved research event storage is separate)
- Research constraints live in `research-guardrails.md`; implementation process lives in `development-workflow.md`
