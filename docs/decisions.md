# Decisions

A short log of significant decisions and their rationale, with date and status (`development-workflow.md`). It is not a second source of current rules. The owning specs, contracts and steering files hold the rules, and an entry points to them. An entry with status `Proposed` becomes `Approved` only when the pull request that adds it merges with the approvals its content requires.

## DEC-001. Researcher access, routing, error shape and shell for synthetic V1

- **Date:** 2026-12-22
- **Status:** Proposed by Maor. Effective on merge of PR #20. Maor reports that Yehli approved verbally and authorized him to merge. This is a one-time exception to GitHub review for PRs #19–21. Resolves DG-04 of `docs/integration-plan.md` and the routing part of XD-13 in `docs/open-decisions.md`.
- **Sources:** Spec 01 D6, U-12 and U-13. Spec 02 OD-15 and AS-5. Spec 05 OD-14 and criteria 13.7 and 13.8. `docs/release-scope.md` (production authentication deferred). `tech.md` (server-side authorization at the appropriate release stage, never only frontend route guards).

### Decision

1. **No researcher login in synthetic V1.** V1 has no researcher authentication and no researcher authorization. It is used only for restricted synthetic demonstrations with synthetic data (`research-guardrails.md`).
2. **Researcher HTTP route area.** Every researcher endpoint is under `/api/v1/researcher/...`. Each module owns its own router inside that area, as its design states: Spec 01 under `/api/v1/researcher/experiments/...`, Spec 02 for participants and assignments, and Spec 05 under `/api/v1/researcher/experiments/{experiment_id}/monitoring`. Participant-facing endpoints stay outside it, under `/api/v1/runtime/...` and `/api/v1/ai-interaction/...`. The shared foundation (FND-4) provides the area as one shared prefix and one place where a server-side access dependency can be attached later without reshaping any endpoint. In V1 that place performs no check.
3. **Shared error shape (U-12).** Request validation uses the standard FastAPI 422 list shape. Every other domain error of a researcher route uses `detail` as an object with a stable upper-snake-case `code`. Each module defines its codes as a closed set next to its exceptions, with one mapping of exception, HTTP status and code. The shared API layer in `frontend/src/shared/api/` decodes both shapes in one place and maps codes to understandable Hebrew messages. Specs 02 and 05 use the same style. Where exception handlers are registered (Spec 04 JD-8, DG-15) is a separate decision and is not settled here.
4. **Researcher shell and feature-owned routes (U-13).** The researcher UI is under `/researcher/...` in the frontend `app/` composition, apart from the participant UI. The experiment shell `/researcher/experiments/:experimentId` belongs to Spec 01. It owns a React Router data-router `loader` for the experiment detail and builds its tabs from the `handle` metadata of its child routes. Spec 02 registers `.../participants` and Spec 05 registers `.../monitoring`. A feature imports no other feature and refreshes the shell with `useRevalidator` after a state change, for example after an assignment. Separating frontend routes is composition, not access control.
5. **Notice.** The Monitoring view states that this release shows participant entry codes without a researcher login and must not be used with real participants (Spec 05, criteria 13.7 and 13.8). This entry adds no other screen or requirement.

### Known gap and mandatory condition

The missing researcher authentication and authorization is a known gap of V1 (`docs/known-gaps.md`, KG-01). Server-side researcher authentication and authorization on the researcher route area is mandatory before any real participant, together with the ethics procedure and the other conditions in KG-01. A frontend route guard is never a substitute.

### Rationale

`docs/release-scope.md` defers production authentication, and V1 uses synthetic data only. One researcher route area lets authorization be added later at one point without changing any endpoint, its path or its contract. One error shape gives the shared API layer stable keys for Hebrew messages. The shell loader with feature-owned child routes needs no cross-feature import, no global store and no new library.

### Alternatives considered

- A simple shared password or login in V1. Rejected for V1: it is not production access control, it would still need an ethics-approved procedure before real use, and it adds work that the synthetic demonstration does not need.
- Researcher endpoints spread across module prefixes without a common area. Rejected: authorization would later have to be added to every route separately.
