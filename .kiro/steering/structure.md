---
inclusion: always
---

# Repository Layout and Dependency Boundaries

## Target Directory Layout

The tree below describes intended locations, not existing files. Do not create empty directories or placeholder files prematurely.

```
AGENTS.md
.kiro/steering/{product,research-guardrails,tech,structure,development-workflow}.md
.kiro/specs/<feature>/
docs/release-scope.md
docs/integration-plan.md        # future
docs/decisions.md               # future; only when useful
contracts/                      # future cross-module agreements
scripts/{contract_sync.py,tests/}  # contract/spec sync check (provisional, pending Yehli's approval)
backend/
  app/
    main.py
    db_models.py                # central model registration for Alembic
    core/{config,database,clock}.py
    modules/
      experiments/{router,service,models,schemas}.py
      participants/
      runtime/
      ai_interaction/
      monitoring/
  migrations/
  tests/{unit,integration}/
  tests/conftest.py
  pyproject.toml
frontend/
  src/
    app/                        # top-level role routing and app composition
    features/{experiments,participants,runtime,ai-interaction,monitoring}/
    shared/{components,api,theme}/
    shared/api/generated/       # generated TypeScript types; never manually edited
                                # shared/api/ also contains the API access layer (request execution, error handling)
.github/workflows/
compose.yaml
README.md
```

Feature names are initial candidates; final boundaries come from spec design. A spec is a planning unit, not necessarily a one-to-one module mapping.

## Module Organization

### Backend

Each module is feature-oriented with separation of internal responsibilities: router, business service, schema, model, and optionally a repository layer where justified. `main.py` composes module routers with minimal shared code.

`core/` contains infrastructure only — config, database connection, injectable clock — not experiment business logic.

### Frontend

One application; `app/` handles top-level role routing and app composition. Features export their routes. One feature may also export a single, named component for another feature to mount, through its public `index.ts` and with a minimal prop interface. The only such export in V1 is `ChatPanel` from `ai-interaction`, which `runtime` mounts and which takes only `activityId`. No other cross-feature import is allowed. `shared/` contains only genuinely reused components, the API access layer and generated types, and the MUI theme. Frontend features consume the shared API access layer rather than implementing independent request or error-handling mechanisms; see `tech.md` for the type generation and client rules.

## Entity Ownership

The table below is the **authoritative working baseline** for specification design and implementation. Developers must not independently reinterpret or deviate from these assignments. Changes require joint approval, cross-spec impact analysis, and an update to this table and all affected documents before dependent implementation begins.

| Entity | Owning Module |
|---|---|
| Experiment, Task, Task Variant, Condition, Execution Path | `experiments` |
| Participant, assignment | `participants` |
| Submission, execution progress | `runtime` |
| AI interaction records | `ai_interaction` |
| Monitoring read logic | `monitoring` |

Models are defined in their owning modules. There is no shared domain-models folder.

## Cross-Module Dependency Rules

Modules own their business logic and associated data. The default interaction mode is through agreed public service interfaces.

- **Direct writes to another module's tables are prohibited.**
- **Direct cross-module reads are prohibited by default.**
- A narrowly scoped, read-only exception may be explicitly agreed and documented when justified (e.g. for monitoring or reporting). Any exception must preserve ownership, research integrity, and contract consistency.
- Cross-module foreign keys and central Alembic registration are legitimate schema/infrastructure dependencies; they do not grant permission to read or write another module's data.
- Use typed public internal interfaces (service contracts). Avoid circular dependencies.
- `runtime` obtains participant and assignment information through `participants`' defined public interface, not by querying its tables directly.

Cross-module contract approval and change procedures are governed by `development-workflow.md`.

## Contracts Directory

`contracts/` documents cross-module semantics, invariants, ownership, interaction sequences, and shared agreements not represented in OpenAPI.

Each contract must provide enough information for independent implementation, testing, and contract-compatible mocks. Depending on the nature of the contract, include:

- Owning module and consuming modules
- Public interface or interaction boundary
- Relevant input and output data shapes
- Expected behavior and applicable invariants
- Preconditions and postconditions, where relevant
- Relevant failure cases and error behavior

Do not duplicate interfaces, schemas, or types already defined authoritatively in code or OpenAPI — reference those definitions instead. OpenAPI is authoritative for HTTP endpoints; do not maintain a hand-edited duplicate endpoint list.

Shared initial models and migrations are developed jointly after cross-spec design review and before dependent parallel implementation begins (process in `development-workflow.md`).

## Naming Conventions

| Artifact | Convention |
|---|---|
| Python files and directories | snake_case |
| React component files | PascalCase |
| TypeScript utilities | camelCase |
| Frontend feature directories | kebab-case |
| Markdown files | kebab-case, except conventional names (README.md, AGENTS.md, Kiro-required names) |

## Test Layout

- Backend unit tests: grouped by feature under `tests/unit/`
- Backend integration tests: DB, API, and cross-module behavior under `tests/integration/`
- Shared fixtures: `tests/conftest.py`
- Frontend unit/component tests: colocated with feature code
- E2E tests: separate directory, introduced when systematic E2E testing is approved
