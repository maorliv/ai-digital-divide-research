# Integration Plan: Full V1

**Status:** Draft integration plan for Full V1. Provisional. It authorizes no implementation, approves no contract, records no synchronization hash, confirms no research decision and confirms no ownership. Nothing here is marked done, and no check listed here has been run against application code, because no application code exists yet.

Prepared on Monday 21 December 2026 from `main` at merge commit `d97d54b` (PR #17), which contains the corrected cross-spec baseline of PR #16 (`fec4676`) and the five task plans. Yehli's latest reviews of PR #16 (approved at `69d3837`) and PR #17 (approved at `2d0f844`) are the review baseline. Both approvals are explicitly limited to engineering direction and planning. They do not approve any contract, record any hash, authorize any batch or confirm any delegation.

Revision 2, Monday 21 December 2026, after the Codex review of `b430b68` on PR #18 and a focused correction request: owner and executor roles with a handoff procedure, foundation gates aligned with `docs/open-decisions.md`, the real-integration edge from `S02-B06` to `S01-B05`, corrected and fully specified next-node selection with ledger maintenance, generation and drift prerequisites for every node that changes, consumes or verifies the generated API, and the Full seed and mobile-plan prerequisites of Monitoring's Full acceptance. Revision 2 approves nothing.

Sources: `.kiro/steering/*.md`, `AGENTS.md`, `docs/release-scope.md`, `docs/open-decisions.md`, `contracts/*.md`, `.kiro/specs/01-experiments` to `05-monitoring` (requirements, design, tasks and `contract-state.json`). The five `tasks.md` files are authoritative for the content of every batch and subtask. This plan orders them, gates them and assigns them to two developer tracks. It does not copy their per-subtask test lists, which stay normative in `tasks.md`. If this plan and a `tasks.md` disagree on the content of a batch, `tasks.md` wins and the disagreement is reported as a defect of this plan.

## 1. Purpose, scope and reading guide

This plan is the output of step 5 of the sequence in `development-workflow.md`. It covers:

- all 46 batches and 144 subtasks of the five specs, with their identifiers unchanged (Section 10 and Appendix A);
- the shared foundation that those batches assume but no spec builds (Section 4);
- the dependency graph, critical path and parallel opportunities (Section 6);
- two asynchronous developer tracks (Section 7);
- the schedule to Tuesday 22 December 2026 evening, with Wednesday 23 December reserved for stabilization (Section 8);
- the independent Minimum V1 fallback, Full V1 acceptance, real integrations and seed ordering (Section 9 and Section 4.6);
- branching, pull request sequencing, reviews, synchronization and failure recovery (Section 12);
- a deterministic rule for choosing the next eligible batch per developer, written so that a future reusable Kiro workflow can apply it (Section 13);
- the unresolved decisions and a recommendation for each (Section 14).

It is not a design, a spec, a research protocol or an approval record. Planned status and implemented status are distinct. Every status in this document is `not started` until the ledger in Section 13 says otherwise with evidence.

## 2. Baseline facts verified at drafting time

| Fact | Evidence |
| --- | --- |
| `main` is at `d97d54b`, the merge of PR #17, and equals `origin/main`. | `git log`, `git fetch origin` |
| PR #16 and PR #17 are merged. No other pull request is open. | `gh pr view 16`, `gh pr view 17`, `gh pr list --state open` |
| All five task plans exist: 11, 9, 11, 7 and 8 batches and 41, 28, 31, 21 and 23 subtasks. | `.kiro/specs/*/tasks.md`, counted by the generator of this plan |
| The repository holds no `backend/`, `frontend/`, `.github/`, `compose.yaml` or `README.md`. The shared foundation does not exist. | Directory listing of the repository root |
| All six contracts are `Provisional`. | `contracts/*.md` headers |
| Every `contract-state.json` has `null` for every contract hash and for `steering_hash`. No spec is synchronized. | `.kiro/specs/*/contract-state.json`, `python scripts/contract_sync.py check --require-agreed` reports `UNSYNC` for all five specs |
| `docs/release-scope.md` is a shared document whose interactive mobile-plan and AD-1 clauses are working decisions. Approval of the shared document by both developers is pending. | `docs/release-scope.md`, `docs/open-decisions.md` |
| Entry-attempt limiting by code is deferred beyond synthetic V1 and is mandatory before any real participant. | `docs/release-scope.md`, Spec 03 scope notes |
| V1 uses synthetic data only. Nothing in this plan involves real participants or a live LLM. | `research-guardrails.md`, `docs/release-scope.md` |

Consequence: no batch is authorized today, and under `contracts/README.md` none can be authorized until the tracked contracts of its spec are `Agreed` and the spec is synchronized. The shared foundation is gated too: `docs/open-decisions.md` places the approval of the six contracts, the identifier type (XD-10), the `definition_ref` mechanism (XD-1) and the researcher routing (XD-13) before the shared foundation. So no FND node can be authorized before those approvals and DG-00 (Section 4.2). Spec synchronization is not part of the foundation gate, because the foundation belongs to no spec (UD-31).

## 3. Conventions used by the tables

Identifiers are stable and are the only keys the future workflow may use.

| Identifier | Form | Meaning |
| --- | --- | --- |
| Node | `S01-B04`, `S05-B08.min`, `FND-1`, `ACC-0` | One unit of authorization, implementation and merge. `S<spec>-B<batch>` is "Spec 01, Batch 4" of the task plans. |
| Stage | `.min`, `.full` | Batches 11 of Spec 01, 9 of Spec 02 and 8 of Spec 05 have a Minimum V1 part and a Full V1 part with different prerequisites. Each part is its own node. They are still one batch each in the count of 46. |
| Subtask | `S01/1.1` | Subtask `1.1` of Spec 01. Ids are exactly those of `tasks.md`. |
| Foundation | `FND-1` to `FND-4` | Shared work that the task plans list as "provided by the coordinated shared-foundation batch". These five nodes (FND-1, FND-2, FND-3A, FND-3B, FND-4) are not among the 46 batches. |
| Acceptance | `ACC-0`, `ACC-1` | Joint acceptance runs for Minimum V1 and Full V1. They are not among the 46 batches. |
| Owner | `Maor`, `Yehli`, `Joint` | The module lead, or the proposed owner of an FND node. Never changed by this plan or by a handoff (Section 7.1). |
| Executor | `Maor`, `Yehli`, `Joint` | The developer who implements the node. Default: the owner. Changed only by a completed handoff (Section 7.2). |
| API | `changes`, `consumes`, `verifies`, `none` | Whether the node changes the HTTP API, builds on the generated types, runs the drift check, or none of these (Section 4.5). |
| Foundation gate | `GF` | All six contract gates hold. It applies to every FND node (Section 5.1). |
| Spec gate | `GS-01` to `GS-05` | `python scripts/contract_sync.py check --require-agreed --spec <spec>` exits 0: every tracked contract is `Agreed` and the spec is synchronized. |
| Contract gate | `GC-SC`, `GC-EDA`, `GC-PEA`, `GC-RAC`, `GC-RRA`, `GC-AIR` | The contract is `Agreed` (see Section 5). |
| Decision gate | `DG-00` to `DG-15` | A decision that blocks a node until it is resolved in a repository document (Section 5). |
| Integration checkpoint | `IC-1` to `IC-8` | A point where a fake is replaced by the real provider (Section 9). |
| Peer review | `M`, `I` | `M` is mandatory under `development-workflow.md` and the stop points of `tasks.md`. `I` means the independent-merge rule may apply when the owner executes, and the default is review when any impact is uncertain. Any node executed by a non-owner needs the owner's review (Section 7.1). |
| Order | integer | The position in the deterministic global order (Section 6.2). |
| Level | integer | The longest chain of hard prerequisites ending at the node (Section 6.3). |
| Wave | `W1` to `W5` | A schedule window derived from the level (Section 8). |

Column values are comma-separated identifiers, and `-` means none. Tables with these columns are intended to be parsed. Do not reorder columns or rename identifiers without updating Section 13.

"Hard prerequisite" means: the prerequisite node must be merged to `main` before this node may be authorized. "Soft" dependencies, where the task plan says "or its fake", are not prerequisites. They appear in Section 9 as fakes with a named replacement checkpoint.

## 4. Inventory and shared foundation

### 4.1 Inventory of the 46 batches and 144 subtasks

| Spec | Module | Owner | Batches | Subtasks | Batch ids | Subtask id range |
| --- | --- | --- | --- | --- | --- | --- |
| Spec 01 | experiments | Maor | 11 | 41 | S01-B01 to S01-B11 | S01/1.1 to S01/11.2 |
| Spec 02 | participants | Maor | 9 | 28 | S02-B01 to S02-B09 | S02/1.1 to S02/9.3 |
| Spec 03 | runtime | Yehli | 11 | 31 | S03-B01 to S03-B11 | S03/1.1 to S03/11.2 |
| Spec 04 | ai_interaction | Yehli | 7 | 21 | S04-B01 to S04-B07 | S04/1.1 to S04/7.3 |
| Spec 05 | monitoring | Maor | 8 | 23 | S05-B01 to S05-B08 | S05/1.1 to S05/8.2 |
| Total | - | - | 46 | 144 | - | - |

Two developer tracks, per the assignment in `docs/release-scope.md` (proposed there, pending Yehli's confirmation, and treated here as the working split the requester specified):

| Track | Specs | Batches | Subtasks | Share of subtasks |
| --- | --- | --- | --- | --- |
| Maor | 01, 02, 05 | 28 | 92 | 64% |
| Yehli | 03, 04 | 18 | 52 | 36% |

The tracks are unbalanced. Section 14 (UD-23) recommends how the foundation work reduces the imbalance without moving any spec.

### 4.2 Shared foundation (FND nodes)

The task plans of all five specs list the same prerequisites as "provided once by the coordinated shared-foundation batch" and none of them builds it. This plan schedules that work as five nodes. Their ownership is proposed here and needs both developers' confirmation (DG-00, UD-01). They are shared infrastructure, so every one needs mandatory peer review.

| Node | Title | Proposed owner | Deliverable | Verification and completion |
| --- | --- | --- | --- | --- |
| FND-1 | Backend skeleton and database foundation | Maor | `backend/` with `main.py`, `core/config`, `core/database`, injectable `core/clock`, `db_models.py`; `pyproject.toml` with `uv.lock`, `.python-version`, Ruff; Alembic with a single-head check script; the shared UUID type alias (Spec 01 U-16); pytest fixtures for real PostgreSQL, synthetic data and the clock; `compose.yaml` with a pinned PostgreSQL tag; `.env.example` with placeholder keys including `PARTICIPANT_CREDENTIAL_SECRET`; `README.md` with the real setup, run and test commands. | Fresh clone: dependencies install, PostgreSQL starts from `compose.yaml`, an empty migration applies with exactly one head, one pytest test passes against real PostgreSQL, Ruff passes. Exact commands are fixed here and recorded in `README.md`. |
| FND-2 | Frontend skeleton, theme, shared API layer and generated types | Yehli | `frontend/` with Vite, React, TypeScript, `package-lock.json`, `.nvmrc` and `engines`; the MUI theme with Hebrew RTL, bundled Heebo and the tokens of `ui-ux-guidelines.md`; `app/` role routing; `shared/api` access layer (request execution, central Hebrew error handling, bearer header support); `npm run gen:api` with output in `shared/api/generated/`; ESLint, Prettier, TypeScript and Vitest configuration. | `npm ci`, lint, format check, type check and one Vitest test pass. `gen:api` regenerates the types from the backend OpenAPI export with no diff on a second run. |
| FND-3A | CI part A: backend, migration, Markdown and contract-sync jobs | Yehli | `.github/workflows/` jobs for Ruff, pytest against a PostgreSQL service, migration apply plus single-head check, `npm run lint:md`, and `python scripts/contract_sync.py check` plus the `scripts/tests` suite. Branch protection settings are proposed in the PR text and applied by a repository admin. | A pull request run shows every job green. A deliberately failing check, tried on a throwaway branch, turns the run red. |
| FND-3B | CI part B: frontend jobs and the generated-API drift check | Yehli | The frontend CI jobs (install, ESLint, Prettier, TypeScript, Vitest) and the generated-API drift check that fails when `gen:api` output differs from the committed files. | A pull request with a changed backend schema and stale generated types fails the drift job. After regeneration it passes. |
| FND-4 | Cross-cutting backend: researcher route area, shared session, error shape, release scope, seed and reset commands | Maor | The shared `Session` dependency, the researcher route area `/api/v1/researcher/...`, the shared error shape and one application-level registration point for exception handlers (Spec 04 JD-8, working direction), the shared `release_scope` setting with default `minimum`, and the seed and reset commands with a fixed module order and the profiles `minimum` and `full`. Reset is limited to development and test databases. | Unit tests for the setting default, the error shape and handler registration. The seed command runs an empty module registry twice without error and the reset refuses a non-development database. |

Foundation rules:

- The foundation builds only what the five task plans list as prerequisites. It adds no framework, library or service that `tech.md` does not already name.
- The exact commands (`uv`, `npm run gen:api`, the test and migration commands) are chosen in FND-1 and FND-2 and written into `README.md`. This plan does not claim they exist today.
- Every FND node is gated by `GF` (all six contracts `Agreed`) and by DG-00, DG-01, DG-02 and DG-04. `docs/open-decisions.md` sets the approval of the six contracts, the identifier type (XD-10), the `definition_ref` mechanism (XD-1) and the routing (XD-13) before the shared foundation, so the foundation cannot run ahead of them. FND-1 builds the UUID alias only after DG-01 is resolved, so no provisional identifier type is merged. The spec gates and decision gates of every spec node stay as they are.
- Spec synchronization (`record`) is not part of `GF`, because the FND nodes belong to no spec. It is still required by each spec gate before any spec node (UD-31).
- Every change to `.github/workflows/`, `package.json`, `pyproject.toml`, lockfiles, `backend/app/main.py`, `backend/app/db_models.py` and `frontend/src/app/` is a shared-file change (Section 12.4).

### 4.3 Ownership of data and modules

Ownership follows `structure.md` and is not changed by this plan. Each module writes only its own tables. The only cross-module writes are `lock_assignment` and `commit_assignment`, both owned by `participants` and `experiments` as stated in `shared-conventions` decision 9. Models are defined in their owning modules and registered centrally in `backend/app/db_models.py`.

| Module | Tables and persisted data | Cross-module access allowed by contracts |
| --- | --- | --- |
| `experiments` | experiments, conditions, tasks, task variants, execution paths, activities | Provides `experiment-definition-access` to `participants`, `runtime` and `monitoring` |
| `participants` | participants, assignments, request identifiers | Provides `participant-entry-and-assignment` to `runtime`, `ai_interaction` and `monitoring`. Calls `experiments` |
| `runtime` | execution progress, submissions | Provides `runtime-activity-context` to `ai_interaction` and `runtime-results-access` to `monitoring`. Calls `participants` and `experiments` |
| `ai_interaction` | interaction records | Provides `ai-interaction-records-access` to `monitoring`. Calls `runtime` and `participants` |
| `monitoring` | none (read-only) | Calls the four other modules through their service functions only |

### 4.4 Migration order and the single Alembic head

Four batches create tables: `S01-B01`, `S02-B01`, `S03-B01` and `S04-B01`. `monitoring` creates none. The task plans call this the "coordinated initial-models batch".

- One Alembic head on `main` at all times. Each of the four migrations is reviewed before it is committed and merged in its own pull request.
- Merge order is `S01-B01`, then `S02-B01` (it holds a composite foreign key to `execution_paths`), then whichever of `S03-B01` and `S04-B01` is ready. Whoever merges second rebases onto the new head and updates `down_revision` before merge. Diverged heads are resolved with a merge revision, never by rewriting a merged migration (`tech.md`).
- `S03-B01` and `S04-B01` carry no foreign key to another module's table (Spec 04 states this explicitly), so they do not wait for `S02-B01`. They wait only for FND-1 and FND-3A.
- Recommendation (UD-22): merge `S04-B01` in the same window as the other three even though it is a Full V1 batch, so that no migration lands late on top of a moving head. The Minimum V1 fallback does not depend on it (`release_scope` `minimum` registers no router and creates no record).
- The `monitoring` module and every later batch that changes a model repeats the clean-apply and single-head proof in its own pull request.

### 4.5 CI, generated API and drift check

- FND-3A makes the backend, migration, Markdown and contract-sync jobs required for every merge. Every spec node has FND-1 and FND-3A in its prerequisite closure, which the generator checks, so the migration and single-head job exists before any model change.
- Every node whose API column in Section 6.1 is `changes`, `consumes` or `verifies` has FND-3B as a direct hard prerequisite, and FND-3B depends on FND-2. The `gen:api` command and the drift check are therefore merged before such a node can be authorized, and the selection of Section 13 needs no special case. This answers the Codex finding on PR #18.
- `changes`: a backend node that changes the HTTP API and regenerates the types in the same pull request. `consumes`: a frontend node built on the generated types. `verifies`: a verification node that runs the drift check. `none`: no HTTP surface (schema-only, service-only or foundation).
- The classification comes from the batch text: routes, endpoints, payloads and response shapes. Borderline nodes (`S01-B09`, `S03-B05`, `S03-B09`) are classified `changes`. The edge this adds was already implied by their earlier prerequisites, so it costs no time. If a node classified `none` turns out to change the API, its pull request regenerates the types, and this plan corrects the classification in a later revision (UD-33).
- Generated TypeScript types live only in `frontend/src/shared/api/generated/` and are never edited by hand. Every batch that changes the HTTP API regenerates them in the same pull request with the `gen:api` command that FND-2 defines.
- A generated-file merge conflict is resolved by regenerating from the merged `main`, never by choosing a side.
- `python scripts/contract_sync.py check` runs in CI as a report. `--require-agreed` is an authorization gate checked by the workflow and the developers, not a merge gate for ordinary batches.

### 4.6 Shared synthetic fixtures and seed profiles

The fixtures are synthetic and fictional. Seeds never contain a real company, offer, person or participant.

| Fixture | Owner | Rule |
| --- | --- | --- |
| pytest database, session and clock fixtures | FND-1 | Real PostgreSQL, isolated per test, injectable clock for every timestamp |
| Seed command and reset command | FND-4 | Fixed module order, profile selection, reset only on development and test databases |
| Experiments seed, profile `minimum` | `S01-B06` (task 6.5) | One experiment, one `plain_text` task with two fictional variants, two counterbalanced paths using both conditions. Fixed label and identifiers. Idempotent |
| Experiments seed, profile `full` | `S01-B09` (task 9.4) | A second experiment with its own fixed label and identifiers: one `plain_text` task and one `mobile_plan` task with two fully fictional variants, in two counterbalanced paths. Created complete before any participant is assigned to it |
| Participants seed, profile `minimum` | `S02-B09.min` (task 9.1) | One unassigned participant, two assigned on different paths, one locked, all on the Minimum experiment |
| Participants seed, profile `full` | `S02-B09.full` (task 9.1) | A Full V1 set that uses only the Full experiment |
| Runtime, AI and Monitoring data | none | Produced by running the real participant, chat and researcher flows. Not seeded |

Seed ordering rules, which every node that touches seeds must follow (Yehli's PR #17 review, point 5):

1. Assignment freezes an experiment definition. A seed never extends or edits an experiment that already has an assignment, and never raises a freeze error on rerun.
2. Per profile, the order is: reset (development and test only, when requested), Experiments profile, Participants profile, then real flows.
3. The `full` profile is created complete and separately from the `minimum` profile. It is added beside the Minimum experiment, or the development and test database is rebuilt with the controlled reset and reseed. A Minimum V1 demo uses only the `minimum` profile.
4. Both profiles are idempotent and independent. A second run leaves the same identifiers and, for the Minimum experiment, the same `revision` and content.
5. Production-like research data is never reset. The reset command refuses any database that is not a development or test database.

## 5. Gates, contracts and decisions

### 5.1 Contract and spec-synchronization gates

A batch may be authorized only when every contract its spec tracks is `Agreed` and the spec is synchronized (`contracts/README.md`, "State of a spec"). Tracking is derived from the contract headers.

| Gate | Applies to | Contracts that must be `Agreed` | Synchronization record needed |
| --- | --- | --- | --- |
| GF | FND-1, FND-2, FND-3A, FND-3B, FND-4 | GC-SC, GC-EDA, GC-PEA, GC-RAC, GC-RRA, GC-AIR | None. The FND nodes belong to no spec (UD-31) |
| GS-01 | 01-experiments | GC-EDA, GC-SC | `record` for both contracts and the steering hash |
| GS-02 | 02-participants | GC-EDA, GC-PEA, GC-SC | `record` for three contracts and the steering hash |
| GS-03 | 03-runtime | GC-EDA, GC-PEA, GC-RAC, GC-RRA, GC-SC | `record` for five contracts and the steering hash |
| GS-04 | 04-ai-interaction | GC-AIR, GC-PEA, GC-RAC, GC-SC | `record` for four contracts and the steering hash |
| GS-05 | 05-monitoring | GC-AIR, GC-EDA, GC-PEA, GC-RRA, GC-SC | `record` for five contracts and the steering hash |

| Contract gate | Contract file | Owner | Consumers | Status today | Needed by gates |
| --- | --- | --- | --- | --- | --- |
| GC-SC | `shared-conventions` | Joint | all modules | Provisional | GS-01 to GS-05 |
| GC-EDA | `experiment-definition-access` | experiments | participants, runtime, monitoring | Provisional | GS-01, GS-02, GS-03, GS-05 |
| GC-PEA | `participant-entry-and-assignment` | participants | runtime, ai_interaction, monitoring | Provisional | GS-02, GS-03, GS-04, GS-05 |
| GC-RAC | `runtime-activity-context` | runtime | ai_interaction | Provisional | GS-03, GS-04 |
| GC-RRA | `runtime-results-access` | runtime | monitoring | Provisional | GS-03, GS-05 |
| GC-AIR | `ai-interaction-records-access` | ai_interaction | monitoring | Provisional | GS-04, GS-05 |

Rules that follow from `contracts/README.md`:

- Approval needs both developers. Each contract is approved in its own pull request so that the approval is traceable and a later contract change makes only its dependents stale.
- An approved contract does not authorize implementation. Authorization is a separate explicit act per node (Section 13).
- The foundation needs all six contracts `Agreed` (GF), following `docs/open-decisions.md`. So the contract session of wave W0 precedes all implementation, including the foundation.
- `record` needs an explicit developer instruction and the exact hashes reviewed. This plan records none and an agent must not run `record` on its own initiative.
- Spec 03 and Spec 05 track five contracts each, so no batch of either spec can be authorized until all six contracts are `Agreed`, even where a batch uses only fakes. Spec 02 and Spec 04 need three and four. Spec 01 needs two. Approving the contracts in the order GC-SC, GC-EDA, GC-PEA, GC-RAC, GC-RRA, GC-AIR unlocks Spec 01 first, Spec 02 second and Spec 04 when GC-RAC and GC-AIR are in.
- The steering hash covers `.kiro/steering/*.md`, `AGENTS.md`, `docs/release-scope.md` and `contracts/README.md`. `docs/integration-plan.md` is not part of it, so merging this plan makes no spec stale. Any later edit to those four groups makes every spec stale, so such edits (UD-17, UD-18) must be merged before the hashes are recorded, and not during the sprint.
- A contract change during the sprint makes its dependent specs stale. A stale spec has no authorized batch until the lead synchronizes it (Section 12.6).

### 5.2 Decision gates

A decision gate is resolved only by a repository document that records the outcome: an `Agreed` contract, an updated spec or design merged through a reviewed pull request, or an entry in `docs/decisions.md`. A chat statement, a review comment or a working decision in `open-decisions.md` is not a resolution. All gates are `open` today.

| Gate | Decision | Resolution evidence required | Decision owner | Detail |
| --- | --- | --- | --- | --- |
| DG-00 | Foundation scope, the five FND nodes and their ownership are agreed by both developers | Review of the pull request that merges this plan, or a decision entry | Maor and Yehli | UD-01 |
| DG-01 | Identifier type: one UUID alias (Spec 01 U-16, `shared-conventions` open decision 1) | `GC-SC` Agreed with the type stated | Maor and Yehli | UD-03 |
| DG-02 | `definition_ref` mechanism: nullable unique value set at the first assignment (Spec 01 U-1, D13) | `GC-EDA` Agreed with the mechanism stated | Maor and Yehli | UD-04 |
| DG-03 | Assignment preview, whole-definition confirmation, atomic commit, per-operation transaction boundary, retryable `ExperimentBusy`, lock in its own transaction (XD-1, U-2, U-21, DD-1, DD-2) | `GC-EDA`, `GC-PEA` and `GC-SC` Agreed with the text | Maor and Yehli | UD-02 |
| DG-04 | Researcher route area without login, error shape and shell convention (XD-13, U-12, U-13) | `GC-SC` or the Spec 01 design merged, and a known-gaps entry | Maor and Yehli | UD-16 |
| DG-05 | Credential assumption: signed identity-only credential, bearer header, synthetic V1 only (DD-3, PA-4, XD-2, JD-5) | `GC-PEA` Agreed with the assumption stated | Maor and Yehli | UD-05 |
| DG-06 | Participant-side storage policy: `sessionStorage` credential and the three-field pending-creation metadata (PA-4, DD-11) | Joint review recorded in the Spec 02 and Spec 03 designs | Maor and Yehli | UD-06 |
| DG-07 | Runtime results shape: known-participant check, started rows only, `session_finished_at`, measurement indicator (XD-4) | `GC-RRA` Agreed | Yehli and Maor | UD-02 |
| DG-08 | Typed content and the `mobile_plan` completeness rule and output shape (U-5, U-6, C-1, C-2, I-1, I-3, I-7) | `GC-EDA` Agreed with typed content | Maor and Yehli | UD-07 |
| DG-09 | Chat hosting and activity context: `ChatPanel` takes only `activityId`, history endpoint, one mock label owner (XD-7, JD-3, JD-6) | `GC-RAC` and `GC-SC` Agreed with decision 10 | Maor and Yehli | UD-08 |
| DG-10 | Chat request that overlaps the end of an activity: committed-state authorization read, both orderings tested before the chat path is implemented (XD-8, JD-2) | `GC-RAC` Agreed, and the ordering tests exist as the first tests of the chat path | Maor and Yehli | UD-09 |
| DG-11 | Pairing guarantee and records contract: atomic pairs, `created_at` meaning, `InteractionStoreError` (XD-9, JD-1, JD-7) | `GC-AIR` Agreed | Maor and Yehli | UD-10 |
| DG-12 | Retry mechanism and recovery rules of the chat (OD-1 to OD-4) | Spec 04 design merged with the decision recorded | Maor and Yehli | UD-11 |
| DG-13 | Linkage guarantees: participant id unique and never reused, one occurrence per `activity_id`, one confirmed submission per participant and activity (XD-10) | `GC-PEA`, `GC-EDA`, `GC-RRA` Agreed with the guarantees stated | Maor and Yehli | UD-02 |
| DG-14 | Spec 05 MA-1: a failed progress read keeps a stale earlier state or shows unknown | Spec 05 design updated and merged | Maor | UD-13 |
| DG-15 | Spec 04 JD-8: where the validation exception handler is registered | Spec 04 design updated and FND-4 registration point merged | Yehli with the shared API owner | UD-12 |

Gates with a documented fallback do not block any node. They are listed in Section 14 with `Blocking: no` (the `shared_snapshot` convention MA-4, the Monitoring plan and roster access of XD-3, the Hebrew condition names U-14, the limits U-15 and U-18, and the research decisions XD-5, XD-6, XD-8 analysis, XD-9 failed prompts, XD-11 and PD-1).

## 6. Dependency graph, critical path and parallel work

### 6.1 Node table

One row per node, in the deterministic global order. Hard prerequisites are the direct edges only. Eligibility checks use the transitive closure (Section 13).

| Order | Node | Title | Owner | Default executor | Tier | Level | Wave | Hard prerequisites | API | Spec or foundation gate | Decision gates | Peer review | Integration checkpoint |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | FND-1 | Backend skeleton and database foundation | Maor | Maor | 0 | 1 | W1 | - | none | GF | DG-00, DG-01, DG-02, DG-04 | M | - |
| 2 | FND-2 | Frontend skeleton, theme, shared API layer and generated types | Yehli | Yehli | 0 | 2 | W1 | FND-1 | none | GF | DG-00, DG-01, DG-02, DG-04 | M | - |
| 3 | FND-3A | CI part A: backend, migration, Markdown and contract-sync jobs | Yehli | Yehli | 0 | 2 | W1 | FND-1 | none | GF | DG-00, DG-01, DG-02, DG-04 | M | - |
| 4 | FND-3B | CI part B: frontend jobs and the generated-API drift check | Yehli | Yehli | 0 | 3 | W2 | FND-2, FND-3A | none | GF | DG-00, DG-01, DG-02, DG-04 | M | - |
| 5 | FND-4 | Cross-cutting backend: researcher route area, shared session, error shape, release scope, seed and reset commands | Maor | Maor | 0 | 2 | W1 | FND-1 | none | GF | DG-00, DG-01, DG-02, DG-04 | M | - |
| 6 | S01-B01 | Definition schema, constraints and migration | Maor | Maor | 1 | 3 | W2 | FND-1, FND-3A | none | GS-01 | DG-01, DG-02 | M | - |
| 7 | S01-B02 | Authoring gateway and definition management for experiments, tasks and `plain_text` variants | Maor | Maor | 1 | 4 | W2 | S01-B01, FND-4, FND-3B | changes | GS-01 | DG-04 | M | - |
| 8 | S03-B01 | Runtime schema, constraints and migration | Yehli | Yehli | 1 | 3 | W2 | FND-1, FND-3A | none | GS-03 | DG-01 | M | - |
| 9 | S01-B03 | Execution paths, activities and the path rules | Maor | Maor | 1 | 5 | W2 | S01-B02, FND-3B | changes | GS-01 | - | I | - |
| 10 | S02-B01 | Participant schema, constraints and code generation | Maor | Maor | 1 | 4 | W2 | FND-1, FND-3A, S01-B01 | none | GS-02 | DG-01 | M | - |
| 11 | S03-B02 | Entry, credential handling and session state | Yehli | Yehli | 1 | 4 | W2 | S03-B01, FND-3B | changes | GS-03 | DG-05 | M | - |
| 12 | S05-B01 | Read snapshot, provider gateways and capability profile | Maor | Maor | 1 | 3 | W2 | FND-1, FND-3A | none | GS-05 | - | M | - |
| 13 | S01-B04 | Consistent definition reads and the researcher detail | Maor | Maor | 1 | 6 | W3 | S01-B03, FND-3B | changes | GS-01 | DG-03 | M | - |
| 14 | S02-B02 | Researcher assignment writer, preview endpoint and overview | Maor | Maor | 1 | 5 | W2 | S02-B01, FND-4, FND-3B | changes | GS-02 | DG-03 | M | - |
| 15 | S03-B03 | Lock, path loading and activity start with condition data | Yehli | Yehli | 1 | 5 | W2 | S03-B02, FND-3B | changes | GS-03 | DG-03 | M | - |
| 16 | S05-B02 | Evidence model, record matching and counts | Maor | Maor | 1 | 4 | W2 | S05-B01 | none | GS-05 | - | M | - |
| 17 | S01-B05 | Assignment preview, assignability check and atomic commit with freeze | Maor | Maor | 1 | 7 | W3 | S01-B04 | none | GS-01 | DG-03 | M | IC-1 |
| 18 | S02-B05 | Participants tab, roster and status display | Maor | Maor | 1 | 6 | W3 | S02-B02, FND-2, FND-3B | consumes | GS-02 | - | I | IC-8 |
| 19 | S03-B04 | Submission confirmation, idempotency and session finish | Yehli | Yehli | 1 | 6 | W3 | S03-B03, FND-3B | changes | GS-03 | - | M | - |
| 20 | S05-B03 | Participation state, occurrence status and timing view | Maor | Maor | 1 | 5 | W2 | S05-B02 | none | GS-05 | DG-14 | M | - |
| 21 | S01-B06 | Reads under a definition reference, labels, module boundary and first seed | Maor | Maor | 1 | 8 | W3 | S01-B05, FND-4 | none | GS-01 | - | M | - |
| 22 | S02-B03 | Participant creation with a request identifier and optional assignment | Maor | Maor | 1 | 6 | W3 | S02-B02, FND-3B | changes | GS-02 | - | M | - |
| 23 | S02-B04 | Entry, credential, identification, lock and listing (cross-module service interface) | Maor | Maor | 1 | 6 | W3 | S02-B01, S02-B02 | none | GS-02 | DG-05 | M | - |
| 24 | S02-B06 | Assignment dialogs and the freeze warning | Maor | Maor | 1 | 8 | W3 | S02-B02, S02-B05, S01-B05, FND-3B | consumes | GS-02 | - | I | IC-1 |
| 25 | S03-B05 | Failed confirmations, interruption record and the dormant terminal states | Yehli | Yehli | 1 | 7 | W3 | S03-B04, FND-3B | changes | GS-03 | - | M | - |
| 26 | S03-B06 | Results interface for Monitoring | Yehli | Yehli | 1 | 7 | W3 | S03-B04 | none | GS-03 | DG-07 | M | - |
| 27 | S03-B07 | Participant interface | Yehli | Yehli | 1 | 7 | W3 | S03-B02, S03-B03, S03-B04, FND-2, FND-3B | consumes | GS-03 | DG-06 | I | - |
| 28 | S05-B04 | Overview and participant detail endpoints | Maor | Maor | 1 | 6 | W3 | S05-B01, S05-B02, S05-B03, FND-4, FND-3B | changes | GS-05 | DG-04 | M | - |
| 29 | S02-B07 | Creation dialog and the request lifecycle | Maor | Maor | 1 | 9 | W4 | S02-B03, S02-B06, FND-3B | consumes | GS-02 | DG-06 | M | - |
| 30 | S03-B08 | Minimum V1 integration checkpoint | Yehli | Yehli | 1 | 9 | W4 | S03-B01, S03-B02, S03-B03, S03-B04, S03-B05, S03-B06, S03-B07, S01-B06, S02-B04, FND-3B | verifies | GS-03 | - | M | IC-2 |
| 31 | S05-B05 | Researcher interface foundation and the roster page | Maor | Maor | 1 | 7 | W3 | S05-B04, FND-2, FND-3B | consumes | GS-05 | DG-04 | I | IC-8 |
| 32 | S01-B07 | Researcher interface shell, experiment list and task screens | Maor | Maor | 1 | 7 | W3 | S01-B02, S01-B04, FND-2, FND-3B | consumes | GS-01 | DG-04 | I | IC-8 |
| 33 | S02-B09.min | Seed, module verification and demo readiness (Minimum V1 part) | Maor | Maor | 1 | 10 | W4 | S02-B01, S02-B02, S02-B03, S02-B04, S02-B05, S02-B06, S02-B07, S01-B06, FND-3B | verifies | GS-02 | - | I | - |
| 34 | S05-B06 | Participant detail page | Maor | Maor | 1 | 8 | W3 | S05-B05, FND-3B | consumes | GS-05 | - | I | - |
| 35 | S01-B08 | Path editor, keyboard ordering and validation report | Maor | Maor | 1 | 8 | W3 | S01-B03, S01-B07, FND-3B | consumes | GS-01 | - | I | - |
| 36 | S05-B08.min | Spec 05 verification and demo readiness (Minimum V1 part) | Maor | Maor | 1 | 9 | W4 | S05-B01, S05-B02, S05-B03, S05-B04, S05-B05, S05-B06, S01-B06, S02-B04, S03-B06, FND-3B | verifies | GS-05 | - | M | IC-3 |
| 37 | S01-B11.min | Spec 01 verification and demo readiness (Minimum V1 part) | Maor | Maor | 1 | 9 | W4 | S01-B01, S01-B02, S01-B03, S01-B04, S01-B05, S01-B06, S01-B07, S01-B08, FND-3B | verifies | GS-01 | - | I | - |
| 38 | ACC-0 | Minimum V1 acceptance run (joint) | Joint | Joint | 1 | 11 | W4 | S01-B11.min, S02-B09.min, S03-B08, S05-B08.min | none | - | - | M | IC-2 |
| 39 | S04-B01 | Interaction record schema, constraints and migration | Yehli | Yehli | 2 | 3 | W2 | FND-1, FND-3A | none | GS-04 | DG-01, DG-11 | M | - |
| 40 | S04-B02 | Release-scoped composition and per-request enforcement | Yehli | Yehli | 2 | 4 | W2 | S04-B01, FND-4, FND-3B | changes | GS-04 | DG-05, DG-09, DG-15 | M | - |
| 41 | S04-B03 | Chat turn, mock response source and duplicate-safe persistence | Yehli | Yehli | 2 | 5 | W2 | S04-B02, FND-3B | changes | GS-04 | DG-10, DG-11, DG-12 | M | - |
| 42 | S04-B04 | Activity history and records access for Monitoring | Yehli | Yehli | 2 | 6 | W3 | S04-B03, FND-3B | changes | GS-04 | DG-09, DG-11 | M | - |
| 43 | S04-B05 | Chat panel core | Yehli | Yehli | 2 | 7 | W3 | S04-B03, S04-B04, FND-2, FND-3B | consumes | GS-04 | DG-09 | I | - |
| 44 | S03-B10 | Chat availability, activity context and chat hosting (Full V1) | Yehli | Yehli | 2 | 10 | W4 | S03-B08, FND-3B | consumes | GS-03 | DG-09, DG-10 | M | IC-5 |
| 45 | S04-B06 | Failure, retry and accessibility behavior of the panel | Yehli | Yehli | 2 | 8 | W3 | S04-B05, FND-3B | consumes | GS-04 | DG-12 | M | - |
| 46 | S04-B07 | Integration with Runtime, Participants and Monitoring and Full V1 verification | Yehli | Yehli | 2 | 11 | W4 | S04-B01, S04-B02, S04-B03, S04-B04, S04-B05, S04-B06, S02-B04, S03-B10, FND-3B | verifies | GS-04 | - | M | IC-5 |
| 47 | S05-B07 | Recorded conversation history (mandatory Full V1) | Maor | Maor | 2 | 9 | W4 | S05-B04, S05-B06, FND-3B | changes | GS-05 | DG-11, DG-13 | M | - |
| 48 | S01-B09 | Mobile-plan task type, backend (mandatory Full V1) | Maor | Maor | 3 | 9 | W4 | S01-B02, S01-B03, S01-B06, FND-3B | changes | GS-01 | DG-08 | M | IC-4 |
| 49 | S02-B08 | Participants tab usability for Full V1 | Maor | Maor | 3 | 9 | W4 | S02-B05, S02-B06, FND-3B | consumes | GS-02 | - | I | - |
| 50 | S03-B09 | Interactive mobile-plan task presentation (mandatory Full V1) | Yehli | Yehli | 3 | 10 | W4 | S03-B08, FND-3B | changes | GS-03 | DG-08 | I | IC-4 |
| 51 | S01-B10 | Mobile-plan authoring form and Full V1 interface refinements (mandatory Full V1) | Maor | Maor | 3 | 10 | W4 | S01-B08, S01-B09, FND-3B | consumes | GS-01 | - | I | - |
| 52 | S02-B09.full | Seed, module verification and demo readiness (Full V1 part) | Maor | Maor | 4 | 11 | W4 | S02-B09.min, S02-B08, S01-B09, FND-3B | verifies | GS-02 | - | I | - |
| 53 | S05-B08.full | Spec 05 verification and demo readiness (Full V1 part) | Maor | Maor | 4 | 12 | W5 | S05-B08.min, S05-B07, S04-B07, S02-B09.full, S03-B09, FND-3B | verifies | GS-05 | - | M | IC-6 |
| 54 | S01-B11.full | Spec 01 verification and demo readiness (Full V1 part) | Maor | Maor | 4 | 11 | W4 | S01-B11.min, S01-B09, S01-B10, FND-3B | verifies | GS-01 | - | I | - |
| 55 | S03-B11 | Spec 03 verification and demo readiness | Yehli | Yehli | 4 | 13 | W5 | S03-B01, S03-B02, S03-B03, S03-B04, S03-B05, S03-B06, S03-B07, S03-B08, S03-B09, S03-B10, S04-B07, S05-B08.full, FND-3B | verifies | GS-03 | - | I | IC-7 |
| 56 | ACC-1 | Full V1 acceptance run (joint) | Joint | Joint | 4 | 14 | W5 | ACC-0, S01-B11.full, S02-B09.full, S03-B11, S04-B07, S05-B08.full | none | - | - | M | IC-7 |

Tier values: 0 foundation, 1 Minimum V1 spine and its checks, 2 Full V1 mocked chat and history, 3 Full V1 mobile-plan task and participant usability, 4 Full V1 acceptance. The tier order encodes the release-scope priority: the minimum working path first, then the mocked chat and its history, then the mobile-plan task and its polish (`docs/release-scope.md`, XD-12). Owner `Joint` nodes need both developers. The Default executor equals the Owner. The executor in force is the one in the node ledger (Section 13.3).

Stage rule: a `.full` node requires its `.min` node merged first. This is a sequencing choice of this plan that keeps the Minimum V1 fallback complete before Full V1 additions. The task plans do not state it.

### 6.2 Deterministic global order

The Order column is produced by Kahn's algorithm. At each step the ready node with the lowest `(tier, -height, id)` is taken, where `height` is the length of the longest chain of dependents above the node. This puts the Minimum V1 spine first, the critical chain ahead of side work, and breaks every tie by identifier. The order is a topological order, so a node never precedes its prerequisites. It is fixed until this plan changes.

### 6.3 Critical path

The longest chain of hard prerequisites has 14 nodes:

`FND-1 -> FND-3A -> S01-B01 -> S01-B02 -> S01-B03 -> S01-B04 -> S01-B05 -> S01-B06 -> S03-B08 -> S03-B10 -> S04-B07 -> S05-B08.full -> S03-B11 -> ACC-1`

The chain shows where time is decided:

- The Spec 01 chain `S01-B01` to `S01-B06` gates the Runtime Minimum checkpoint `S03-B08`, because `S03-B08` requires the real Experiments read interface (`S01-B06`).
- `S03-B08` gates the Full chat path (`S03-B10`), which gates the AI Interaction integration `S04-B07`, which gates the Monitoring history acceptance `S05-B08.full`, which gates the Runtime Full acceptance `S03-B11`, which gates `ACC-1`.
- FND-3B has the same level as `S01-B01`, so it has no slack: `S01-B02` waits for both (Section 4.5).
- `S05-B08.full` also requires `S02-B09.full` (the Full participant seed, which itself requires the Full Experiments profile of `S01-B09`) and `S03-B09` (the mobile-plan presentation). Spec 05 Task 8.2 runs real participant and chat flows on the seeded Full experiment, including the history of a mobile-plan occurrence with AI access, so it cannot pass without them. This answers the Codex finding on PR #18. `S03-B11` and `ACC-1` inherit both through `S05-B08.full`.
- `S02-B06` requires `S01-B05`, because Spec 02 Batch 6 lists "Spec 01, Batch 5 for real integration" and the freeze warning is built from the real preview (IC-1).
- The two cross-spec acceptance dependencies of Yehli's PR #17 review are explicit edges: `S05-B08.full` requires `S04-B07`, `S03-B11` requires both `S04-B07` and `S05-B08.full`, and `S04-B07` requires `S03-B10`. `S04-B07` does not require any Spec 05 batch (it accepts a contract-conforming reader), and `S03-B10` does not require `S04-B07` (it merges with the stub). The graph has no cycle.

### 6.4 Acyclicity and completeness

The generator of this plan checked, before the document was written, that: every prerequisite is a node of the table; Kahn's algorithm consumes all 56 nodes (no cycle); every one of the 46 batches appears as at least one node; and the 144 subtask identifiers match those of the five `tasks.md` files. The same check is repeatable by anyone: load the Node table, split `Hard prerequisites` on commas, and verify that a topological sort exists.

### 6.5 Parallel opportunities

Levels with several nodes can run in parallel across the two tracks. Nodes at the same level never depend on each other.

| Level | Wave | Nodes that can run in parallel | Owner Maor | Owner Yehli |
| --- | --- | --- | --- | --- |
| 1 | W1 | FND-1 | FND-1 | - |
| 2 | W1 | FND-2, FND-3A, FND-4 | FND-4 | FND-2, FND-3A |
| 3 | W2 | FND-3B, S01-B01, S03-B01, S05-B01, S04-B01 | S01-B01, S05-B01 | FND-3B, S03-B01, S04-B01 |
| 4 | W2 | S01-B02, S02-B01, S03-B02, S05-B02, S04-B02 | S01-B02, S02-B01, S05-B02 | S03-B02, S04-B02 |
| 5 | W2 | S01-B03, S02-B02, S03-B03, S05-B03, S04-B03 | S01-B03, S02-B02, S05-B03 | S03-B03, S04-B03 |
| 6 | W3 | S01-B04, S02-B05, S03-B04, S02-B03, S02-B04, S05-B04, S04-B04 | S01-B04, S02-B05, S02-B03, S02-B04, S05-B04 | S03-B04, S04-B04 |
| 7 | W3 | S01-B05, S03-B05, S03-B06, S03-B07, S05-B05, S01-B07, S04-B05 | S01-B05, S05-B05, S01-B07 | S03-B05, S03-B06, S03-B07, S04-B05 |
| 8 | W3 | S01-B06, S02-B06, S05-B06, S01-B08, S04-B06 | S01-B06, S02-B06, S05-B06, S01-B08 | S04-B06 |
| 9 | W4 | S02-B07, S03-B08, S05-B08.min, S01-B11.min, S05-B07, S01-B09, S02-B08 | S02-B07, S05-B08.min, S01-B11.min, S05-B07, S01-B09, S02-B08 | S03-B08 |
| 10 | W4 | S02-B09.min, S03-B10, S03-B09, S01-B10 | S02-B09.min, S01-B10 | S03-B10, S03-B09 |
| 11 | W4 | ACC-0, S04-B07, S02-B09.full, S01-B11.full | S02-B09.full, S01-B11.full | S04-B07 |
| 12 | W5 | S05-B08.full | S05-B08.full | - |
| 13 | W5 | S03-B11 | - | S03-B11 |
| 14 | W5 | ACC-1 | - | - |

Notable parallel opportunities:

- After FND-1, FND-2, FND-3A and FND-4 can run at once on two tracks.
- The four schema batches and `S05-B01` start from FND-1 and FND-3A, so both developers work from the first hour of the batch phase. API-changing nodes also wait for FND-3B. Yehli's Spec 03 spine (`S03-B01` to `S03-B07`) and Spec 04 backend (`S04-B01` to `S04-B04`) need no Maor node merged apart from FND-1. They use contract-conforming fakes.
- Maor's Spec 05 backend (`S05-B01` to `S05-B04`) needs no other spec's batch and runs beside the Spec 01 chain.
- The three frontends (`S01-B07`, `S02-B05`, `S05-B05`) wait only for FND-2, FND-3B and their own backend batches.
- `S03-B09` (mobile-plan presentation) and `S03-B10` (chat host) both follow `S03-B08` and can be split across a review wait.

### 6.6 Cross-spec dependencies

Cross-spec hard edges (merge prerequisites), taken from the "Prerequisites" and "External dependencies" sections of the task plans:

| Consumer node | Provider node | Consumer owner | Provider owner | Type |
| --- | --- | --- | --- | --- |
| S02-B01 | S01-B01 | Maor | Maor | hard |
| S02-B06 | S01-B05 | Maor | Maor | hard |
| S03-B08 | S01-B06 | Yehli | Maor | hard |
| S03-B08 | S02-B04 | Yehli | Maor | hard |
| S02-B09.min | S01-B06 | Maor | Maor | hard |
| S05-B08.min | S01-B06 | Maor | Maor | hard |
| S05-B08.min | S02-B04 | Maor | Maor | hard |
| S05-B08.min | S03-B06 | Maor | Yehli | hard |
| S04-B07 | S02-B04 | Yehli | Maor | hard |
| S04-B07 | S03-B10 | Yehli | Yehli | hard |
| S02-B09.full | S01-B09 | Maor | Maor | hard |
| S05-B08.full | S04-B07 | Maor | Yehli | hard |
| S05-B08.full | S02-B09.full | Maor | Maor | hard |
| S05-B08.full | S03-B09 | Maor | Yehli | hard |
| S03-B11 | S04-B07 | Yehli | Yehli | hard |
| S03-B11 | S05-B08.full | Yehli | Maor | hard |

## 7. Two asynchronous developer tracks, owners and executors

The tracks run independently. A developer is never blocked waiting for the other developer's unmerged code, because every cross-spec soft dependency has a contract-conforming fake (Section 9) and every hard prerequisite is a merged node. The only synchronous points are contract approval, peer review, handoffs, the integration checkpoints and the joint acceptance runs.

### 7.1 Owner and executor

Each node has an **owner** and an **executor**.

- The owner is the lead of the node's module in `docs/release-scope.md` (Maor for Specs 01, 02 and 05, Yehli for Specs 03 and 04), or the proposed owner of an FND node (Section 4.2). Ownership never moves through this plan or through a handoff. The owner keeps the module's spec and design, its contracts as provider, its synchronization records, the decisions it owns and the authorization of its nodes.
- The executor implements the node. By default the executor is the owner. A jointly approved handoff (Section 7.2) can make the other developer the executor of one named node, because of availability or Kiro credit or usage limits. The executor follows the owner's approved spec, design and contracts, works only inside the node's scope and stops at the node's stop point.
- `Joint` nodes (`ACC-0`, `ACC-1`) are authorized and executed by both developers and are never handed off.
- Peer review stays independent of execution. The required reviewers of a node pull request are the developers who authored none of its commits. Commits made by Kiro or another agent count as commits of the developer who ran it.

| Case | Required reviewer | Review required for |
| --- | --- | --- |
| Executor is the owner | The other developer | `M` nodes. `I` nodes follow the independent-merge rule of `development-workflow.md` |
| Executor is not the owner | The owner | Every node, `M` and `I`. The owner's review also confirms conformance with the module's design and boundaries |
| Commits from both developers (handoff during a node) | Both developers, each stating that they reviewed the other's commits | Every node |
| `Joint` node | Both developers | Every node |

A developer never approves a pull request that contains only their own commits. A green CI result never replaces a required review.

### 7.2 Handoff procedure

1. Either developer proposes a handoff of one named node with its reason: `availability` or `credit-limit`.
2. Both developers post the matching `HANDOFF` command (Section 13.2). The handoff takes effect when the second command exists. A handoff is never inferred from silence, from a review or from someone starting work.
3. The owner then posts a fresh `AUTHORIZE` for the node. An authorization posted before the handoff lapses (Section 13.2, rule 3).
4. If the node is already in work, the previous executor pushes the branch, writes in the pull request or a branch note what is done and what is not, and stops. The new executor continues on that branch or starts a fresh branch from `main`. The review rule for commits from both developers then applies.
5. The next ledger pull request records the handoff in the handoff ledger (Section 13.3).
6. A handoff back to the owner uses the same procedure.
7. A handoff changes no gate, prerequisite, Order, spec or contract, and does not change `structure.md` or the ownership table of `docs/release-scope.md`.

This procedure is a proposal of this plan. Both developers approve it in the review of this plan before any handoff is used (UD-29).

### 7.3 Rules for both tracks

- Work in Order among the eligible nodes (Section 13). Do not start a node whose prerequisites are not merged. Do not stack a pull request on an unmerged prerequisite unless the developer says so for that node.
- At most one node awaiting merge and one other node in work per developer (Section 13.6, step 4).
- Reviews of the other developer's pull requests come before starting a new node, because review latency sits on the critical path.
- Fakes are only contract-conforming test doubles outside the module boundary. A fake never bypasses a boundary.

### 7.4 Maor's default queue

Nodes whose owner, and therefore default executor, is Maor, plus the `Joint` nodes. A completed handoff moves a node into the other developer's selection (Section 13.6) without changing its owner or its Order.

| Order | Node | Title | Level | Wave | Hard prerequisites | API | Peer review | Default reviewer |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | FND-1 | Backend skeleton and database foundation | 1 | W1 | - | none | M | yali4343 |
| 5 | FND-4 | Cross-cutting backend: researcher route area, shared session, error shape, release scope, seed and reset commands | 2 | W1 | FND-1 | none | M | yali4343 |
| 6 | S01-B01 | Definition schema, constraints and migration | 3 | W2 | FND-1, FND-3A | none | M | yali4343 |
| 7 | S01-B02 | Authoring gateway and definition management for experiments, tasks and `plain_text` variants | 4 | W2 | S01-B01, FND-4, FND-3B | changes | M | yali4343 |
| 9 | S01-B03 | Execution paths, activities and the path rules | 5 | W2 | S01-B02, FND-3B | changes | I | yali4343 |
| 10 | S02-B01 | Participant schema, constraints and code generation | 4 | W2 | FND-1, FND-3A, S01-B01 | none | M | yali4343 |
| 12 | S05-B01 | Read snapshot, provider gateways and capability profile | 3 | W2 | FND-1, FND-3A | none | M | yali4343 |
| 13 | S01-B04 | Consistent definition reads and the researcher detail | 6 | W3 | S01-B03, FND-3B | changes | M | yali4343 |
| 14 | S02-B02 | Researcher assignment writer, preview endpoint and overview | 5 | W2 | S02-B01, FND-4, FND-3B | changes | M | yali4343 |
| 16 | S05-B02 | Evidence model, record matching and counts | 4 | W2 | S05-B01 | none | M | yali4343 |
| 17 | S01-B05 | Assignment preview, assignability check and atomic commit with freeze | 7 | W3 | S01-B04 | none | M | yali4343 |
| 18 | S02-B05 | Participants tab, roster and status display | 6 | W3 | S02-B02, FND-2, FND-3B | consumes | I | yali4343 |
| 20 | S05-B03 | Participation state, occurrence status and timing view | 5 | W2 | S05-B02 | none | M | yali4343 |
| 21 | S01-B06 | Reads under a definition reference, labels, module boundary and first seed | 8 | W3 | S01-B05, FND-4 | none | M | yali4343 |
| 22 | S02-B03 | Participant creation with a request identifier and optional assignment | 6 | W3 | S02-B02, FND-3B | changes | M | yali4343 |
| 23 | S02-B04 | Entry, credential, identification, lock and listing (cross-module service interface) | 6 | W3 | S02-B01, S02-B02 | none | M | yali4343 |
| 24 | S02-B06 | Assignment dialogs and the freeze warning | 8 | W3 | S02-B02, S02-B05, S01-B05, FND-3B | consumes | I | yali4343 |
| 28 | S05-B04 | Overview and participant detail endpoints | 6 | W3 | S05-B01, S05-B02, S05-B03, FND-4, FND-3B | changes | M | yali4343 |
| 29 | S02-B07 | Creation dialog and the request lifecycle | 9 | W4 | S02-B03, S02-B06, FND-3B | consumes | M | yali4343 |
| 31 | S05-B05 | Researcher interface foundation and the roster page | 7 | W3 | S05-B04, FND-2, FND-3B | consumes | I | yali4343 |
| 32 | S01-B07 | Researcher interface shell, experiment list and task screens | 7 | W3 | S01-B02, S01-B04, FND-2, FND-3B | consumes | I | yali4343 |
| 33 | S02-B09.min | Seed, module verification and demo readiness (Minimum V1 part) | 10 | W4 | S02-B01, S02-B02, S02-B03, S02-B04, S02-B05, S02-B06, S02-B07, S01-B06, FND-3B | verifies | I | yali4343 |
| 34 | S05-B06 | Participant detail page | 8 | W3 | S05-B05, FND-3B | consumes | I | yali4343 |
| 35 | S01-B08 | Path editor, keyboard ordering and validation report | 8 | W3 | S01-B03, S01-B07, FND-3B | consumes | I | yali4343 |
| 36 | S05-B08.min | Spec 05 verification and demo readiness (Minimum V1 part) | 9 | W4 | S05-B01, S05-B02, S05-B03, S05-B04, S05-B05, S05-B06, S01-B06, S02-B04, S03-B06, FND-3B | verifies | M | yali4343 |
| 37 | S01-B11.min | Spec 01 verification and demo readiness (Minimum V1 part) | 9 | W4 | S01-B01, S01-B02, S01-B03, S01-B04, S01-B05, S01-B06, S01-B07, S01-B08, FND-3B | verifies | I | yali4343 |
| 38 | ACC-0 | Minimum V1 acceptance run (joint) | 11 | W4 | S01-B11.min, S02-B09.min, S03-B08, S05-B08.min | none | M | both |
| 47 | S05-B07 | Recorded conversation history (mandatory Full V1) | 9 | W4 | S05-B04, S05-B06, FND-3B | changes | M | yali4343 |
| 48 | S01-B09 | Mobile-plan task type, backend (mandatory Full V1) | 9 | W4 | S01-B02, S01-B03, S01-B06, FND-3B | changes | M | yali4343 |
| 49 | S02-B08 | Participants tab usability for Full V1 | 9 | W4 | S02-B05, S02-B06, FND-3B | consumes | I | yali4343 |
| 51 | S01-B10 | Mobile-plan authoring form and Full V1 interface refinements (mandatory Full V1) | 10 | W4 | S01-B08, S01-B09, FND-3B | consumes | I | yali4343 |
| 52 | S02-B09.full | Seed, module verification and demo readiness (Full V1 part) | 11 | W4 | S02-B09.min, S02-B08, S01-B09, FND-3B | verifies | I | yali4343 |
| 53 | S05-B08.full | Spec 05 verification and demo readiness (Full V1 part) | 12 | W5 | S05-B08.min, S05-B07, S04-B07, S02-B09.full, S03-B09, FND-3B | verifies | M | yali4343 |
| 54 | S01-B11.full | Spec 01 verification and demo readiness (Full V1 part) | 11 | W4 | S01-B11.min, S01-B09, S01-B10, FND-3B | verifies | I | yali4343 |
| 56 | ACC-1 | Full V1 acceptance run (joint) | 14 | W5 | ACC-0, S01-B11.full, S02-B09.full, S03-B11, S04-B07, S05-B08.full | none | M | both |

### 7.5 Yehli's default queue

Nodes whose owner, and therefore default executor, is Yehli, plus the `Joint` nodes. A completed handoff moves a node into the other developer's selection (Section 13.6) without changing its owner or its Order.

| Order | Node | Title | Level | Wave | Hard prerequisites | API | Peer review | Default reviewer |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | FND-2 | Frontend skeleton, theme, shared API layer and generated types | 2 | W1 | FND-1 | none | M | maorliv |
| 3 | FND-3A | CI part A: backend, migration, Markdown and contract-sync jobs | 2 | W1 | FND-1 | none | M | maorliv |
| 4 | FND-3B | CI part B: frontend jobs and the generated-API drift check | 3 | W2 | FND-2, FND-3A | none | M | maorliv |
| 8 | S03-B01 | Runtime schema, constraints and migration | 3 | W2 | FND-1, FND-3A | none | M | maorliv |
| 11 | S03-B02 | Entry, credential handling and session state | 4 | W2 | S03-B01, FND-3B | changes | M | maorliv |
| 15 | S03-B03 | Lock, path loading and activity start with condition data | 5 | W2 | S03-B02, FND-3B | changes | M | maorliv |
| 19 | S03-B04 | Submission confirmation, idempotency and session finish | 6 | W3 | S03-B03, FND-3B | changes | M | maorliv |
| 25 | S03-B05 | Failed confirmations, interruption record and the dormant terminal states | 7 | W3 | S03-B04, FND-3B | changes | M | maorliv |
| 26 | S03-B06 | Results interface for Monitoring | 7 | W3 | S03-B04 | none | M | maorliv |
| 27 | S03-B07 | Participant interface | 7 | W3 | S03-B02, S03-B03, S03-B04, FND-2, FND-3B | consumes | I | maorliv |
| 30 | S03-B08 | Minimum V1 integration checkpoint | 9 | W4 | S03-B01, S03-B02, S03-B03, S03-B04, S03-B05, S03-B06, S03-B07, S01-B06, S02-B04, FND-3B | verifies | M | maorliv |
| 38 | ACC-0 | Minimum V1 acceptance run (joint) | 11 | W4 | S01-B11.min, S02-B09.min, S03-B08, S05-B08.min | none | M | both |
| 39 | S04-B01 | Interaction record schema, constraints and migration | 3 | W2 | FND-1, FND-3A | none | M | maorliv |
| 40 | S04-B02 | Release-scoped composition and per-request enforcement | 4 | W2 | S04-B01, FND-4, FND-3B | changes | M | maorliv |
| 41 | S04-B03 | Chat turn, mock response source and duplicate-safe persistence | 5 | W2 | S04-B02, FND-3B | changes | M | maorliv |
| 42 | S04-B04 | Activity history and records access for Monitoring | 6 | W3 | S04-B03, FND-3B | changes | M | maorliv |
| 43 | S04-B05 | Chat panel core | 7 | W3 | S04-B03, S04-B04, FND-2, FND-3B | consumes | I | maorliv |
| 44 | S03-B10 | Chat availability, activity context and chat hosting (Full V1) | 10 | W4 | S03-B08, FND-3B | consumes | M | maorliv |
| 45 | S04-B06 | Failure, retry and accessibility behavior of the panel | 8 | W3 | S04-B05, FND-3B | consumes | M | maorliv |
| 46 | S04-B07 | Integration with Runtime, Participants and Monitoring and Full V1 verification | 11 | W4 | S04-B01, S04-B02, S04-B03, S04-B04, S04-B05, S04-B06, S02-B04, S03-B10, FND-3B | verifies | M | maorliv |
| 50 | S03-B09 | Interactive mobile-plan task presentation (mandatory Full V1) | 10 | W4 | S03-B08, FND-3B | changes | I | maorliv |
| 55 | S03-B11 | Spec 03 verification and demo readiness | 13 | W5 | S03-B01, S03-B02, S03-B03, S03-B04, S03-B05, S03-B06, S03-B07, S03-B08, S03-B09, S03-B10, S04-B07, S05-B08.full, FND-3B | verifies | I | maorliv |
| 56 | ACC-1 | Full V1 acceptance run (joint) | 14 | W5 | ACC-0, S01-B11.full, S02-B09.full, S03-B11, S04-B07, S05-B08.full | none | M | both |

Review load without handoffs: Yehli reviews 20 mandatory-review pull requests of Maor's nodes and Maor reviews 17 of Yehli's, counting the foundation nodes. Each handoff adds a required owner review for that node. Reviews of `Joint` nodes are done by both.

Subtask load by owner: Maor 92 (64%), Yehli 52 (36%). With FND-2, FND-3A and FND-3B on Yehli's track and FND-1 and FND-4 on Maor's, the gap shrinks and remains. A handoff can rebalance single nodes without moving ownership (UD-23).

## 8. Schedule to Tuesday 22 December 2026

Targets: Full V1 complete by Tuesday evening, 22 December 2026. Wednesday, 23 December is reserved for stabilization. The prototype date in `docs/release-scope.md` is 24 December 2026 and the demonstration is 7 January 2027. These are milestones and not proof of completion.

### 8.1 Feasibility statement

At drafting time (Monday 21 December, evening) there is no backend, frontend, CI or README. All six contracts are Provisional and no spec is synchronized. The plan has 56 nodes with a critical path of 14 nodes (including the joint acceptance), 31 of the 46 batches need mandatory peer review by the other developer, and the Spec 03 submission flow carries a mandatory PostgreSQL fault-injection gate. Completing all of that by Tuesday evening is possible only if the contract approvals and the foundation merge in the first hours of Tuesday, both developers work in parallel with fast mutual review, and no batch needs a rework cycle. This plan keeps the target and does not claim it is likely. UD-24 proposes fixed go or no-go checkpoints so that a shortfall is seen early and handled by the trim order below, not at the last hour.

Quality is not traded for time. These stay in every case: mandatory peer review, real-PostgreSQL tests, the Spec 03 Task 5.1 gate, per-request enforcement of the AI condition, atomic persistence of submissions and interaction records, exact storage of what the participant submitted, isolation by participant and activity, and honest reporting of unrun checks.

### 8.2 Waves

Windows are indicative targets in local time. A wave starts only when its gate holds. Nodes of a wave are those of the Wave column in Section 6.1.

| Wave | Window | Gate to start | Maor nodes | Yehli nodes | Exit evidence |
| --- | --- | --- | --- | --- | --- |
| W0 | Mon 21 Dec night to Tue 22 Dec 09:00 | This plan reviewed and merged | Contract approval pull requests and decision records. `record` runs only after review and only when a developer instructs them. Request authorization of FND-1 and FND-4 once GF, DG-00, DG-01, DG-02 and DG-04 are resolved | Contract approval review. Request authorization of FND-2, FND-3A and FND-3B once the same gates are resolved | Six contracts `Agreed` (GF), DG-00, DG-01, DG-02 and DG-04 resolved for the foundation. Five specs synchronized (`check --require-agreed` exits 0) and the other blocking decisions of Section 5 resolved before the first spec node |
| W1 | Tue 09:00 to 10:30 | GF, DG-00, DG-01, DG-02 and DG-04 resolved, and each FND node authorized by its owner | FND-1, FND-4 | FND-2, FND-3A | FND-1, FND-2, FND-3A and FND-4 merged, CI green on a pull request |
| W2 | Tue 10:30 to 13:30 | W1 exit and the spec gate of each started spec | S01-B01, S01-B02, S01-B03, S02-B01, S05-B01, S02-B02, S05-B02, S05-B03 | FND-3B, S03-B01, S03-B02, S03-B03, S04-B01, S04-B02, S04-B03 | FND-3B merged before any API node. Four migrations merged on one head |
| W3 | Tue 13:30 to 17:00 | CK-1 passed | S01-B04, S01-B05, S02-B05, S01-B06, S02-B03, S02-B04, S02-B06, S05-B04, S05-B05, S01-B07, S05-B06, S01-B08 | S03-B04, S03-B05, S03-B06, S03-B07, S04-B04, S04-B05, S04-B06 | S01-B06, S02-B04, S03-B06 and S05-B04 merged. S03-B05 with the Task 5.1 gate passed |
| W4 | Tue 17:00 to 19:30 | CK-2 passed | S02-B07, S02-B09.min, S05-B08.min, S01-B11.min, ACC-0, S05-B07, S01-B09, S02-B08, S01-B10, S02-B09.full, S01-B11.full | S03-B08, ACC-0, S03-B10, S04-B07, S03-B09 | Minimum V1 checkpoint S03-B08 and ACC-0 passed. Chat integration S04-B07 passed |
| W5 | Tue 19:30 to 21:00 | CK-3 passed | S05-B08.full, ACC-1 | S03-B11, ACC-1 | ACC-1 run on real flows. Known-gaps list and honest results written |
| W6 | Wed 23 Dec | None | Stabilization only | Stabilization only | Defect fixes, reruns, documentation. No new feature and no new batch unless both developers decide it in writing |

A node listed in a wave may start earlier when its prerequisites are merged and it is authorized. The wave is a target window, not a gate on the node.

### 8.3 Checkpoints and cut line

| Checkpoint | Time | Question | If the answer is no |
| --- | --- | --- | --- |
| CK-1 | Tue 12:00 | Are the foundation and the four migrations merged on one head, with CI green? | Stop starting new Full V1 nodes. Concentrate both tracks on the foundation. Report |
| CK-2 | Tue 16:00 | Are `S01-B06`, `S02-B04`, `S03-B06`, `S05-B04` merged and `S03-B05` Task 5.1 passed? | Freeze tier 3 nodes. Minimum V1 only until it passes |
| CK-3 | Tue 18:30 | Did `S03-B08` (Minimum V1 integration checkpoint) pass with real providers? | Run `ACC-0` first. Apply the trim order. Full V1 nodes continue only for tier 2 |
| CK-4 | Tue 20:30 | Is every Full V1 acceptance condition of Section 9.2 met? | Report the exact shortfall. Remaining Full V1 work needs a joint written decision before it uses Wednesday |

Trim order under time pressure, taken from `docs/release-scope.md`, `docs/open-decisions.md` (XD-12) and the task plans, applied from the first item. The mocked chat and its history are the last to be postponed and the mobile-plan task itself is never cut:

1. Polish items of `S01-B10` task 10.3 (header counts, unsaved-changes guard).
2. `S02-B08` in the order: path filter, filters in the URL, clickable summary, create-another, search by code. Plain counts and the roster remain.
3. Polish of the mobile-plan presentation in `S03-B09`.
4. In Spec 04: simulated latency, the Discard action, the randomized invariant scan, then the breadth of frontend tests.
5. Anything else is a scope change that needs a coordinated update of `docs/release-scope.md` and the approval of both developers.

Never trimmed: the items listed in Section 8.1.

## 9. Minimum V1 fallback, Full V1 acceptance, real integrations and seeds

### 9.1 Independent Minimum V1 fallback

The Minimum V1 fallback is the set of nodes with tier 0 or 1 plus `ACC-0`. It does not depend on any `mobile_plan` content, on Spec 04, on any chat endpoint or on any interaction record. With `release_scope` set to `minimum` the `ai_interaction` router is not registered, the chat component is bundled but never mounted, and Monitoring does not request interaction records (Spec 04 scope notes, Spec 05 scope notes).

Fallback nodes: `FND-1`, `FND-2`, `FND-3A`, `FND-3B`, `FND-4`, `S01-B01`, `S01-B02`, `S03-B01`, `S01-B03`, `S02-B01`, `S03-B02`, `S05-B01`, `S01-B04`, `S02-B02`, `S03-B03`, `S05-B02`, `S01-B05`, `S02-B05`, `S03-B04`, `S05-B03`, `S01-B06`, `S02-B03`, `S02-B04`, `S02-B06`, `S03-B05`, `S03-B06`, `S03-B07`, `S05-B04`, `S02-B07`, `S03-B08`, `S05-B05`, `S01-B07`, `S02-B09.min`, `S05-B06`, `S01-B08`, `S05-B08.min`, `S01-B11.min`, `ACC-0`.

That is 38 nodes. Every fallback node has all its hard prerequisites inside the fallback set, which the generator verified. The fallback needs only the Minimum parts of `S01-B11`, `S02-B09` and `S05-B08`, and no Spec 04 node. The AI-free Minimum V1 flow delivers: experiment definition with tasks, `plain_text` variants, conditions and linear paths; participant code creation and assignment; entry, activity execution and confirmed submission with authoritative server timestamps; the researcher view of results; no AI chat and no leakage of unauthorized AI functionality.

### 9.2 Full V1 acceptance (ACC-1)

Full V1 is accepted only when all of the following hold, with evidence recorded in the ledger and in the demo checklist. Acceptance uses real participant, chat and researcher flows on the seeded `full` profile. A provider-only checkpoint, a fake, or `S04-B04` alone is not an end-to-end demonstration (Yehli's PR #17 review).

1. Every node of Section 6.1 except `ACC-1` is merged, with its peer review and CI recorded.
2. `python scripts/contract_sync.py check --require-agreed` exits 0 for all five specs, with no contract changed after the last `record`.
3. The Minimum V1 flow still passes with `release_scope` set to `minimum`: no chat endpoint, no AI interface, no interaction record and no Monitoring history request.
4. The Full flow passes for both conditions: with AI access the participant sees the mocked chat with one mock label, messages are stored as atomic pairs, the Monitoring view shows the recorded conversation for the occurrence. In the no-AI condition the server refuses chat requests on a direct call and the interface shows no chat.
5. An empty recorded history is stated only as "no recorded messages". The view never concludes that no chat was attempted, because atomic pairs lose failed prompts (Spec 04 RD-2, Spec 05 MA-21).
6. The interactive mobile-plan task works end to end: authored through the configurable form, presented with interactive offer details to the participant, and its confirmed submission is persisted and shown to the researcher.
7. The complete submission flow passes the Spec 03 Task 5.1 verified-resolution and PostgreSQL fault-injection tests. Until they pass, the flow is not shown in any demo.
8. The two-tab ordering tests of the chat against the end of an activity pass, and the stale-tab window is documented as a known gap.
9. Any anomalous no-AI history case appears only as a clearly labeled synthetic integrity-test fixture at the provider level, never produced by bypassing the participant authorization path.
10. CI is green on `main`: Ruff, pytest against real PostgreSQL, ESLint, Prettier, TypeScript, Vitest where listed, `npm run lint:md`, migration apply with exactly one head, and the generated-API drift check.
11. The written manual end-to-end demo checklist covers condition enforcement, submission persistence and result visibility, with the module sections of `S01-B11`, `S02-B09`, `S03-B11`, `S04-B07` and `S05-B08`, and it was executed. The location of the combined checklist is open (UD-27).
12. Known gaps and actual command results are written down, and unrun checks are listed as unrun.

Full V1 acceptance is not a claim of pilot readiness, accessibility compliance, ethics approval or readiness for real participants. Entry-attempt limiting by code, researcher authorization, research timing approval and the research decisions of Section 14 remain open for any real study.

### 9.3 Integration checkpoints and fakes

Fakes are contract-conforming test doubles owned by the consumer. Each is replaced at a named checkpoint, and drift found there is fixed through the contract change process, never by bypassing a module boundary.

| Checkpoint | Consumer node | Provider node | Fake used until | Replaced and verified in | Contract |
| --- | --- | --- | --- | --- | --- |
| IC-1 | S02-B02, S02-B03, S02-B06 | S01-B05 | Fake `experiments.service` for preview and commit in `S02-B02` and `S02-B03`, which may merge with it | `S02-B06`, which has `S01-B05` as a hard prerequisite. Its verification uses the real `get_assignment_preview` and `commit_assignment` in one `participants` transaction and confirms the single freeze transaction. Final proof in `S02-B09.min` and `ACC-0` (UD-22) | GC-EDA, GC-SC |
| IC-8 | S02-B05, S05-B05 | S01-B07 | Stub shell and router | Real shell and tabs when `S01-B07` is merged. Final proof in `S02-B09.min` and `S05-B08.min` | none (frontend composition) |
| IC-2 | S03-B02, S03-B03, S03-B06 | S02-B04, S01-B06 | Fake `participants` (lock commits before it returns) and fake `experiments` | `S03-B08` task 8.1 and `ACC-0` | GC-PEA, GC-EDA |
| IC-3 | S05-B01 to S05-B07 | S01-B06, S02-B04, S03-B06 | Fakes of the three providers and the capability-profile fallbacks | `S05-B08.min` task 8.1 | GC-EDA, GC-PEA, GC-RRA |
| IC-4 | S03-B09 | S01-B09 | Fake typed content DTO | Real `mobile_plan` content read in `S03-B09` verification and `S03-B11` | GC-EDA |
| IC-5 | S04-B02 to S04-B06 | S02-B04, S03-B10 | Fake `participants` and fake `runtime`, and a stub chat host | `S04-B07` tasks 7.1 and 7.2 with the real `ChatPanel` mounted by the real Runtime host | GC-PEA, GC-RAC |
| IC-6 | S05-B07 | S04-B04, S04-B07 | Fake records reader, history withheld | `S05-B08.full` task 8.2 on real data from real flows on the Full seed (`S02-B09.full`) with the real mobile-plan presentation (`S03-B09`). Neither a fake nor `S04-B04` alone is enough | GC-AIR |
| IC-7 | S03-B11 | S04-B07, S05-B08.full | The stub `ChatPanel` of `S03-B10` | `S03-B11` Full V1 run and `ACC-1` | GC-RAC, GC-AIR |

Dependency direction check: Runtime does not call AI Interaction on the backend (`shared-conventions` decision 8 and 10). The `ChatPanel` mount is a frontend composition through the single permitted export. The Spec 04 to Spec 03 edge is the `get_activity_context` read, and the Spec 03 acceptance edge to Spec 04 is a test-time edge, not a runtime call. No cycle results.

### 9.4 Real integrations that Full V1 requires

- Experiments to Runtime: ordered path and typed variant content under `definition_ref` (IC-2, IC-4).
- Participants to Runtime: entry resolution, assignment, and the lock that commits its own transaction (IC-2).
- Experiments and Participants: one transaction for assignment with freeze (IC-1).
- Runtime to Monitoring: submissions, progress and `session_finished_at` (IC-3).
- Runtime to AI Interaction: the activity context for per-request enforcement (IC-5).
- Participants to AI Interaction: `identify_participant` (IC-5).
- AI Interaction to Monitoring: the recorded conversation (IC-6).
- No real LLM and no real participant anywhere in V1.

## 10. Batch tables

This section is the machine-readable batch inventory. One row per node. `Deliverable`, `Source prerequisites`, `Verification`, `Completion` and `Stop point` are copied from the batch lines of the corresponding `tasks.md`. If a source line and this table differ, the source wins. The columns `Owner`, `Default executor`, `Hard prerequisites`, `API`, `Spec or foundation gate`, `Decision gates`, `Peer review` and `Integration checkpoint` are in Section 6.1 and are not repeated. `Source prerequisites` is the text of `tasks.md`. Where it says `or its fake`, the fake is allowed and no edge exists, except where Section 6.3 states an edge.

### 10.1 Spec 01 batches (track Maor)

| Node | Title | Subtasks | Deliverable | Source prerequisites | Verification | Completion | Stop point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S01-B01 | Definition schema, constraints and migration | 1.1, 1.2, 1.3 | the module's persistent model for experiments, conditions, tasks, task variants, paths and activities, with the database constraints that enforce same-experiment references, name uniqueness, the two-condition rule and the frozen-with-reference rule, plus the Alembic migration. This is the module's part of the coordinated shared-foundation initial-models batch and is merged jointly with it. | foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. Joint approval of U-1 and U-16. | migration applies on an empty database with exactly one head. Raw-SQL constraint tests pass on real PostgreSQL. | observable in a new session. Each invalid raw insert is rejected by the database, and each valid insert is accepted. | report and wait for approval. Peer review is mandatory (schema, migration, `definition_ref`). |
| S01-B02 | Authoring gateway and definition management for experiments, tasks and `plain_text` variants | 2.1, 2.2, 2.3, 2.4, 2.5, 2.6 | the researcher HTTP API under `/api/v1/researcher` to create, list, rename, edit and read the parts of an experiment other than paths, with one write gateway that serializes edits, rejects every edit on a frozen experiment and commits before it answers. | Batch 1 merged. The shared `Session` dependency and the researcher route area. Contract approval of U-12 for the error shape. | unit tests for validation and the registry. Integration tests on real PostgreSQL for the gateway, uniqueness races and the frozen rejection. A test that iterates every mutating router function. | through the API a researcher can create an experiment with its two conditions, add tasks and `plain_text` variants, and every invalid input is rejected with a field-specific 422 and nothing persisted. | report and wait for approval. Peer review is mandatory (persistence, the write gateway). |
| S01-B03 | Execution paths, activities and the path rules | 3.1, 3.2, 3.3, 3.4 | researcher creation and editing of linear paths and their activities with an atomic replace-style save, and the pure rule function that decides assignability and builds the validation report. | Batch 2 merged. | unit tests over a generated grid of snapshots for the rules. Integration tests on real PostgreSQL for the path save, including a forced mid-save failure. | a saved path returns its report. A path is assignable if and only if its report is empty, and a failed save leaves the stored path as it was. | report and wait for approval. |
| S01-B04 | Consistent definition reads and the researcher detail | 4.1, 4.2 | the shared read algorithm that returns one consistent snapshot of a mutable definition, and the researcher experiment detail built from it. | Batch 3 merged. Contract approval of the retryable `ExperimentBusy` (U-21) before the batch is authorized. | the deterministic concurrency tests on real PostgreSQL with separate sessions and no sleeps. | the detail endpoint returns every part of one state, and a write that lands between its queries never produces a mixed result. | report and wait for approval. Peer review is mandatory (consistent reads feed freeze and confirmation). |
| S01-B05 | Assignment preview, assignability check and atomic commit with freeze | 5.1, 5.2, 5.3, 5.4 | the three service functions through which Participants previews, checks and commits an assignment, with the freeze applied inside the caller's transaction and never undone by this module. | Batch 4 merged. Joint approval of the three contracts for XD-1 and U-2 before the batch is authorized. A `participants` stand-in transaction for tests. | the transaction-boundary and concurrency suites on real PostgreSQL, including lost-connection cases. | a new session sees the freeze and the stand-in assignment together or neither, repeated commits return one reference, and no edit succeeds after the freeze. | report and wait for approval. Peer review is mandatory (shared contract and the persistence of the freeze). Spec 02 adoption is a joint checkpoint for the integration plan. |
| S01-B06 | Reads under a definition reference, labels, module boundary and first seed | 6.1, 6.2, 6.3, 6.4, 6.5 | the read functions that Runtime and Monitoring use for a frozen definition, the display labels, tests that fix the module boundary, and the first idempotent synthetic seed. | Batch 5 merged. The shared seed command for the hook-up of the seed. | contract-shape tests, boundary tests and the seed run twice. | a consumer can read the ordered path and the variant content under a reference, nothing returns an ORM object, and the seed leaves one valid experiment on two runs. | report and wait for approval. Peer review is mandatory (shared service interface). |
| S01-B07 | Researcher interface shell, experiment list and task screens | 7.1, 7.2, 7.3, 7.4 | the Hebrew right-to-left researcher screens to list experiments and to create, edit and view tasks and `plain_text` variants inside the experiment shell, with centralized Hebrew error messages. | Batches 2 and 4 merged. Shared API layer, generated types, the MUI theme and `app/` routing from the foundation. Approval of the researcher route convention (U-13, XD-13). | ESLint, Prettier, TypeScript, Vitest and React Testing Library for the listed logic, and the manual checks named below. | a researcher can create an experiment and its tasks and variants in the browser, and every failure keeps the entered text. | report and wait for approval. |
| S01-B08 | Path editor, keyboard ordering and validation report | 8.1, 8.2, 8.3 | the path screens where a researcher builds linear paths by keyboard or pointer and sees every issue of the path in Hebrew with the affected positions. | Batches 3 and 7 merged. | Vitest and React Testing Library for the list helpers and the report panel, plus manual keyboard-only and zoom checks. | a researcher can build, reorder, save and fix a path using only the keyboard. | report and wait for approval. |
| S01-B09 | Mobile-plan task type, backend (mandatory Full V1) | 9.1, 9.2, 9.3, 9.4 | the `mobile_plan` task type in the registry with its content model, completeness rule, typed output and fictional seed content, without changing the `plain_text` path. | Batches 2, 3 and 6 merged. Contract approval of typed content and of the `mobile_plan` completeness rule (U-5, U-6, C-1, C-2) before the batch is authorized. | unit tests per required field and on real PostgreSQL for the end-to-end content and path behavior. | a `mobile_plan` variant saves as a draft, reports exactly what is missing, becomes assignable when complete, and is returned under a reference with both offers in stored order. | report and wait for approval. Peer review is mandatory (shared contract output shape). |
| S01-B10 | Mobile-plan authoring form and Full V1 interface refinements (mandatory Full V1) | 10.1, 10.2, 10.3, 10.4 | the dedicated Hebrew form to configure both offers and their details, task-type selection in the task editor, and the refinements that make the researcher interface complete for Full V1. | Batches 8 and 9 merged. | Vitest and React Testing Library for the form and parsing logic, plus manual accessibility checks. | a researcher can author a complete `mobile_plan` variant in the browser, see exactly which fields are missing, and use it in a path. | report and wait for approval. Under time pressure, the polish items of 10.3 are the first to be trimmed. The form itself is not. |
| S01-B11.full | Spec 01 verification and demo readiness (Full V1 part) | 11.1, 11.2 (Full parts) | the evidence that the module meets its acceptance criteria and its part of the V1 verification list, and its section of the manual end-to-end demo checklist. | Minimum V1 (Task 11.1 and the Minimum V1 part of 11.2): Batches 1 to 8 merged, with no dependency on Batches 9 and 10. Full V1 additions (the Full V1 parts of 11.1 and 11.2): Batches 9 and 10 merged as well. Shared CI jobs for tests, drift check and migration head. | Minimum V1: the full backend and frontend suites, lint, type checks, the migration and generation checks, and the researcher flow with `plain_text` only. Full V1 adds: the same checks over the `mobile_plan` code and the mobile-plan researcher flow. | Minimum V1: results are reported with actual commands, failures and skipped checks, and the demo checklist covers the `plain_text` researcher steps. Full V1 adds: the same reporting for the `mobile_plan` work and the mobile-plan steps of the checklist. Minimum V1 completion never waits for Full V1 additions. | report and wait for approval. |
| S01-B11.min | Spec 01 verification and demo readiness (Minimum V1 part) | 11.1, 11.2 (min parts) | the evidence that the module meets its acceptance criteria and its part of the V1 verification list, and its section of the manual end-to-end demo checklist. | Minimum V1 (Task 11.1 and the Minimum V1 part of 11.2): Batches 1 to 8 merged, with no dependency on Batches 9 and 10. Full V1 additions (the Full V1 parts of 11.1 and 11.2): Batches 9 and 10 merged as well. Shared CI jobs for tests, drift check and migration head. | Minimum V1: the full backend and frontend suites, lint, type checks, the migration and generation checks, and the researcher flow with `plain_text` only. Full V1 adds: the same checks over the `mobile_plan` code and the mobile-plan researcher flow. | Minimum V1: results are reported with actual commands, failures and skipped checks, and the demo checklist covers the `plain_text` researcher steps. Full V1 adds: the same reporting for the `mobile_plan` work and the mobile-plan steps of the checklist. Minimum V1 completion never waits for Full V1 additions. | report and wait for approval. |

### 10.2 Spec 02 batches (track Maor)

| Node | Title | Subtasks | Deliverable | Source prerequisites | Verification | Completion | Stop point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S02-B01 | Participant schema, constraints and code generation | 1.1, 1.2 | the participant table with its constraints and migration, and server-side generation of unique six-digit codes. This is the module's part of the coordinated shared-foundation initial-models batch. | foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. Spec 01, Batch 1 merged for the foreign-key targets. Joint approval of the identifier type and uniqueness guarantees. | raw-SQL constraint tests on real PostgreSQL, unit tests for code generation, migration apply with one head. | each invalid raw insert is rejected by the database, and concurrent creations never share a code. | report and wait for approval. Peer review is mandatory (schema, migration, identifier guarantees). |
| S02-B02 | Researcher assignment writer, preview endpoint and overview | 2.1, 2.2, 2.3, 2.4, 2.5 | the researcher API to assign, reassign and unassign a path before the lock, with the freeze applied inside the same transaction through the Experiments commit, and the endpoints that give the researcher interface its preview and its roster overview. | Batch 1 merged. Contract approval for XD-1, DD-1, DD-2 and U-21 before the batch is authorized. A fake `experiments.service` that matches the contract until Spec 01, Batch 5 is merged. | integration tests on real PostgreSQL for atomicity, the precondition and every outcome class, including lost connections. Concurrency tests with threads and a barrier. | a new session sees the assignment together with its freeze or neither, and no refused or unknown write overwrites another researcher's change. | report and wait for approval. Peer review is mandatory (assignment persistence, the freeze transaction, execution-path allocation). |
| S02-B03 | Participant creation with a request identifier and optional assignment | 3.1, 3.2 | creation of one participant in an experiment, with or without a path, that is safe to retry and reports the creation outcome apart from the assignment outcome. | Batch 2 merged. | integration tests on real PostgreSQL for replay, mismatch, concurrent duplicates and uncertain commits. | a confirmed creation is never lost or duplicated by a retry, and a replay can never change an assignment or a lock. | report and wait for approval. Peer review is mandatory (research data persistence, retry safety). |
| S02-B04 | Entry, credential, identification, lock and listing (cross-module service interface) | 4.1, 4.2, 4.3, 4.4, 4.5 | the service functions that Runtime, AI Interaction and Monitoring call: entry by code, identification by credential, assignment read, the idempotent lock in its own transaction, and the roster listing. | Batches 1 and 2 merged. Joint approval of the credential assumption (DD-3, XD-2) and of the three contracts before the batch is authorized. The configured credential secret. | contract-shape tests, credential tampering tests, lock and concurrency tests on real PostgreSQL with a stub Runtime caller. | each entry case is told apart, the lock survives a later caller failure, and nothing here reports a locked participant as started. | report and wait for approval. Peer review is mandatory (participant identification, shared contracts, the lock). |
| S02-B05 | Participants tab, roster and status display | 5.1, 5.2, 5.3 | the Hebrew right-to-left Participants tab inside the experiment shell, with the roster, the status chips, counts, locked-row presentation and shell revalidation. | Batch 2 merged. Shared API layer, theme and `app/` routing. Spec 01, Batch 7 for the shell, or a stub shell for tests. | Vitest and React Testing Library for the roster model and the revalidation, and the manual checks named below. | a researcher sees every participant with code and status, and never sees a locked participant described as started. | report and wait for approval. |
| S02-B06 | Assignment dialogs and the freeze warning | 6.1, 6.2, 6.3 | the reassign, assign and unassign dialogs, with the freeze warning built from one preview, disabled path choices with reasons, and correct handling of rejections, stale confirmations, busy previews and unknown outcomes. | Batches 2 and 5 merged. Spec 01, Batch 5 for real integration. A shared location for the Hebrew reason messages, or a local copy (DD-8). | Vitest and React Testing Library for the warning flow and the path choice list, and the manual checks named below. | the warning, the issues, the path names, the eligibility of each choice and the confirmation always describe one state, and an assignment is never sent without a confirmation that came from the latest preview. | report and wait for approval. |
| S02-B07 | Creation dialog and the request lifecycle | 7.1, 7.2, 7.3 | the creation dialog that creates a participant, shows the code, and recovers safely from lost replies and reloads, with creation and assignment outcomes shown separately. | Batches 3 and 6 merged. Joint review of the three-field `sessionStorage` metadata (DD-11) before the batch is authorized. If review rejects it, the page-memory fallback is built and the storage tasks are dropped by decision. | Vitest and React Testing Library with a fake `sessionStorage` and a real server for the replay cases. | one logical submission never creates two participants, a reload never sends a request by itself, and no code or credential reaches any browser storage. | report and wait for approval. Peer review is mandatory (retry safety and storage policy). |
| S02-B08 | Participants tab usability for Full V1 | 8.1, 8.2 | the roster usability features of the design's P1 tier. They are mandatory for Full V1 and are trimmed first under time pressure, in the order given below. | Batches 5 and 6 merged. | Vitest and React Testing Library for the roster model and the URL state. | a researcher can find a participant by code, filter by status and path, copy a code and create several participants in a row without a default path. | report and wait for approval. Cut order if time runs out: path filter, filters in the URL, clickable summary, create-another, search by code. Plain counts and the roster remain. |
| S02-B09.full | Seed, module verification and demo readiness (Full V1 part) | 9.1, 9.2, 9.3 (Full parts) | the synthetic participant seed, the evidence that the module meets its acceptance criteria and its part of the V1 verification list, and its section of the manual end-to-end demo checklist. | Minimum V1 (Tasks 9.1 to 9.3 apart from the Full V1 additions): Batches 1 to 7 merged, with no dependency on Batch 8. Full V1 additions: Batch 8 merged as well, and the Full V1 Experiments seed profile (Spec 01, Task 9.4) for the Full V1 participant set. The Experiments seed. Shared CI jobs for tests, drift check and migration head. | Minimum V1: the full backend and frontend suites, lint, type checks, the migration and generation checks, and the researcher flow without the Batch 8 features. Full V1 adds: the Batch 8 tests and the checks over the Batch 8 features. | Minimum V1: results are reported with actual commands, failures and skipped checks, and the demo checklist covers the core researcher steps. Full V1 adds: the same reporting for Batch 8 and its checklist steps. Minimum V1 completion never waits for Batch 8. | report and wait for approval. |
| S02-B09.min | Seed, module verification and demo readiness (Minimum V1 part) | 9.1, 9.2, 9.3 (min parts) | the synthetic participant seed, the evidence that the module meets its acceptance criteria and its part of the V1 verification list, and its section of the manual end-to-end demo checklist. | Minimum V1 (Tasks 9.1 to 9.3 apart from the Full V1 additions): Batches 1 to 7 merged, with no dependency on Batch 8. Full V1 additions: Batch 8 merged as well, and the Full V1 Experiments seed profile (Spec 01, Task 9.4) for the Full V1 participant set. The Experiments seed. Shared CI jobs for tests, drift check and migration head. | Minimum V1: the full backend and frontend suites, lint, type checks, the migration and generation checks, and the researcher flow without the Batch 8 features. Full V1 adds: the Batch 8 tests and the checks over the Batch 8 features. | Minimum V1: results are reported with actual commands, failures and skipped checks, and the demo checklist covers the core researcher steps. Full V1 adds: the same reporting for Batch 8 and its checklist steps. Minimum V1 completion never waits for Batch 8. | report and wait for approval. |

### 10.3 Spec 03 batches (track Yehli)

| Node | Title | Subtasks | Deliverable | Source prerequisites | Verification | Completion | Stop point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S03-B01 | Runtime schema, constraints and migration | 1.1, 1.2, 1.3 | the persistent model for participation, activity progress, submissions and submission interruptions with the constraints that enforce state, timing and uniqueness rules, plus the Alembic migration and the DTOs and fakes the next batches use. This is the module's part of the coordinated shared-foundation initial-models batch. | foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. Joint approval of the identifier type. Contract-conforming fakes for `participants` and `experiments`. | raw-SQL constraint tests on real PostgreSQL, migration apply with one head. | each invalid raw insert or update is rejected by the database, and the module imports no other module's tables. | report and wait for approval. Peer review is mandatory (schema, migration, research data persistence, time measurement). |
| S03-B02 | Entry, credential handling and session state | 2.1, 2.2 | participant entry by code, per-request identification, and the session state endpoint that restores the position after a refresh, with no lock and no activity row yet. | Batch 1 merged. Spec 02, Batch 4 or its fake. Joint approval of the credential assumption (PA-4, XD-2) before the batch is authorized. | integration tests with the fakes for each entry outcome and for restoration. | each entry outcome is told apart, entry requests no lock and creates no row, and a refresh restores the same state. | report and wait for approval. Peer review is mandatory (participant identification and progression). |
| S03-B03 | Lock, path loading and activity start with condition data | 3.1, 3.2, 3.3 | the first-start sequence that locks the assignment, loads the path and creates the participation, and the start and resume of the current activity, with task content delivered unchanged and the start time recorded after content retrieval. | Batch 2 merged. Spec 01, Batch 6 or its fake. Contract approval of the lock transaction boundary before the batch is authorized. | integration tests on real PostgreSQL with the fakes, including failure injection and concurrency with threads and a barrier. | a refresh, retry or double start never resets `started_at`, a content failure starts nothing, and an acknowledged lock survives any later failure. | report and wait for approval. Peer review is mandatory (time measurement, execution-path progression, AI condition data). |
| S03-B04 | Submission confirmation, idempotency and session finish | 4.1, 4.2, 4.3, 4.4 | the atomic confirmation of a submission with server-side timing, idempotent retries, race safety and the session-finished fact, tested on real PostgreSQL. | Batch 3 merged. The concurrency tests of 4.4 must pass before this batch merges (PA-3, B5). Batch 4 may merge as an intermediate increment only if an uncertain commit outcome fails closed and no message or record claims that an unconfirmed attempt persisted nothing. The complete submission flow is not accepted as ready, and is not shown in any demo, until Batch 5 (Task 5.1) passes. | unit tests for the idempotency classification and duration, integration tests with threads and a barrier, and fault injection between statements. | a confirmed submission always has its start, end and duration and a `completed` activity, a retry never creates a second one, and no state shows one without the other. Until Batch 5 passes, the batch is an intermediate increment and its uncertain outcomes fail closed. | report and wait for approval. Peer review is mandatory (submission persistence, time measurement, evaluation of data integrity). |
| S03-B05 | Failed confirmations, interruption record and the dormant terminal states | 5.1, 5.2, 5.3 | the verified handling of an uncertain commit, the technical-interruption record, and the single `transition()` function with the retained-output write path that makes the non-completed terminal states safe to reach later, without any V1 transition reaching them. | Batch 4 merged. Research approval of A3 to A6 is not required, because the batch implements the provisional baseline behind single points. | service-level tests, PostgreSQL concurrency and fault-injection tests with a second connection holding the row lock. | the system claims "not saved" only after a rollback or a verification that held the row lock, and a terminal activity retains received output without ever becoming a confirmed submission. Passing Task 5.1 on PostgreSQL is the mandatory gate for accepting the complete submission flow, marking it ready or demonstrating it (Batches 7, 8 and 11 show the flow only after it). | report and wait for approval. Peer review is mandatory (submission persistence, time measurement, data integrity). |
| S03-B06 | Results interface for Monitoring | 6.1, 6.2 | `list_submissions` and `get_progress` as read-only cross-module functions that return DTOs, with the provisional completeness, known-participant and measurement-indicator behavior. | Batch 4 merged. Contract approval of `runtime-results-access` (XD-4) before Spec 05 depends on the provisional shape. Spec 02, Batch 4 or its fake for the known-participant check. | contract-shape tests, the known-participant outcomes, and consistency scans on real PostgreSQL. | Monitoring can read every confirmed submission and every started activity, and a failed read is never an empty result. | report and wait for approval. Peer review is mandatory (shared contract). |
| S03-B07 | Participant interface | 7.1, 7.2, 7.3, 7.4 | the Hebrew right-to-left participant screens: entry, activity with a common free-text answer editor, submission handling with a safe retry key, stale-response protection, the finished and blocked pages, with no AI element in Minimum V1. | Batches 2, 3 and 4 merged. Shared API layer, theme and `app/` routing. Joint approval of the credential storage policy (PA-4) before the batch is authorized. | Vitest and React Testing Library for the key helper, the stale-response guard and the message mapping, plus the manual end-to-end checks named below. | a participant can enter, complete every activity in order, and always sees an accurate message about whether a submission was saved. | report and wait for approval. |
| S03-B08 | Minimum V1 integration checkpoint | 8.1, 8.2 | the Minimum V1 end-to-end flow with the real `participants` and `experiments` modules instead of the fakes, and the evidence for the V1 verification list items that belong to Runtime. | Batches 1 to 7 merged, including Batch 5 with Task 5.1 passed, so the complete submission flow may be accepted and shown. Spec 01, Batch 6 and Spec 02, Batch 4 merged. Shared CI jobs for tests, drift check and migration head. | the contract-conformance suite run against the real modules, the full backend and frontend suites, and a manual end-to-end run with synthetic data. | enter, lock, complete every activity with confirmed submissions, and read the results through `list_submissions` and `get_progress`, with no AI element anywhere. | report and wait for approval. The developer approves this checkpoint before Full V1 starts. Peer review is mandatory (integration of shared contracts). |
| S03-B09 | Interactive mobile-plan task presentation (mandatory Full V1) | 9.1, 9.2, 9.3 | the participant view for the `mobile_plan` task type: two offer cards, a details dialog per offer with four tabs, local state only, no tracking, identical in every condition. | Batch 8 merged. Spec 01, Batch 9 or its fake with the typed content DTO. Contract approval of typed content and the presentation requirements (I-1, I-3, I-7) before the batch is authorized. | Vitest and React Testing Library for the view and its keyboard behavior, plus the manual checks named below. | a participant can open each offer's details and read every tab by keyboard or pointer, with nothing recorded about which was opened. | report and wait for approval. Under time pressure the polish of this view is trimmed before the task itself, and the mocked chat of Batch 10 keeps priority. |
| S03-B10 | Chat availability, activity context and chat hosting (Full V1) | 10.1, 10.2, 10.3 | the authoritative activity context that AI Interaction queries, and the activity-view region that mounts the chat component only where chat is available. The batch merges with a stub component, and the real component replaces it at the joint checkpoint Spec 04, Batch 7. | Batch 8 merged. Contract approval of `runtime-activity-context` and `shared-conventions` decision 10 before the batch is authorized. Tests of both orderings of a chat request that overlaps the end of an activity before the chat path is implemented (XD-8). The real component is not a prerequisite for merging Batch 10, which merges with the stub. The real mount is demonstrated at the joint checkpoint Spec 04, Batch 7, which requires this batch, and Full V1 acceptance (Batch 11) requires that checkpoint. | service-level and PostgreSQL tests for the context values and ordering, Vitest for the host region with a stub component. | chat is available exactly when the assignment allows it and the activity is in progress, the label appears once, and no chat request leaves the view otherwise. | report and wait for approval. Peer review is mandatory (AI condition enforcement, shared contract). |
| S03-B11 | Spec 03 verification and demo readiness | 11.1, 11.2 | the evidence that the module meets its acceptance criteria and its part of the V1 verification list, its section of the manual end-to-end demo checklist and its known gaps, including the entry-limiting gate. | Batches 1 to 10 merged. The shared CI jobs. For the Full V1 manual acceptance (Task 11.1 Full V1 run and Task 11.2 Full V1 steps) two joint checkpoints must have passed: Spec 04, Batch 7 (the real `ChatPanel` mounted by this module's host, replacing the stub) and Spec 05, Batch 8 with Task 8.2 (real Monitoring history read from the real Spec 04 provider, not a fake and not Spec 04, Batch 4 alone). The Minimum V1 checkpoint (Batch 8) never waits for them. Neither checkpoint requires Batch 11, so the graph has no cycle: Spec 04, Batch 7 needs Batch 10, and Spec 05, Task 8.2 needs Spec 04, Batch 7. | the full backend and frontend suites, lint, type checks, the migration and generation checks, and the Full V1 run with the real chat component and the real Monitoring history. | results are reported with actual commands, failures and skipped checks, and the demo checklist covers the participant steps of this module. | report and wait for approval. |

### 10.4 Spec 04 batches (track Yehli)

| Node | Title | Subtasks | Deliverable | Source prerequisites | Verification | Completion | Stop point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S04-B01 | Interaction record schema, constraints and migration | 1.1, 1.2 | the `interaction_record` table with the constraints that enforce ordering, pairing, uniqueness and exact storage, and its migration. This is the module's part of the coordinated shared-foundation initial-models batch. | foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. Contract approval of the pairing guarantee (JD-1). | raw-SQL constraint tests on real PostgreSQL, migration apply with one head. | each invalid raw insert is rejected by the database, and nothing in the schema states or implies that a message was received or read. | report and wait for approval. Peer review is mandatory (schema, migration, research data persistence). |
| S04-B02 | Release-scoped composition and per-request enforcement | 2.1, 2.2, 2.3 | the router composition that exists only in Full V1, and the authorizer that identifies the participant and obtains a fresh activity context for every request before anything else happens. | Batch 1 merged. Contract approval of `runtime-activity-context` and the credential assumption before the batch is authorized. | the authorization matrix and the end-to-end refusal tests on real PostgreSQL with fakes. | a request is served only when identification and a fresh context both succeed and show access allowed and the activity active, and every other outcome serves nothing and writes nothing. | report and wait for approval. Peer review is mandatory (AI condition enforcement). |
| S04-B03 | Chat turn, mock response source and duplicate-safe persistence | 3.1, 3.2, 3.3, 3.4, 3.5 | the send path that validates a message, obtains a synthetic reply from the replaceable mock source, and persists the participant message and the answer atomically, with safe replay and no duplicate under retries or races. | Batch 2 merged. Approval of the retry mechanism (OD-4) and contract approval of the pairing guarantee (JD-1) and of the committed-state authorization direction (JD-2) before the batch is authorized. | unit tests for the source, validation and turn construction, integration tests on real PostgreSQL for atomicity, replay, concurrency and uncertain outcomes. | one logical request yields at most one participant record and one answer record, a failed turn leaves nothing, and the stored text equals the returned text. | report and wait for approval. Peer review is mandatory (persistence of interaction records, AI condition enforcement, research data integrity). |
| S04-B04 | Activity history and records access for Monitoring | 4.1, 4.2 | the participant history read for the current activity and the read-only `list_interactions` operation for Monitoring. | Batch 3 merged. Contract approval of `ai-interaction-records-access` (JD-1, JD-7) and of the history endpoint (JD-3) before the batch is authorized. | integration tests on real PostgreSQL for scoping, ordering, emptiness and failure semantics, and a no-modification check. | a participant sees only the conversation of the current authorized activity, and Monitoring can read recorded history that is independent of the current activity state and never confuses a failed read with an empty one. | report and wait for approval. Peer review is mandatory (shared contract, participant isolation). |
| S04-B05 | Chat panel core | 5.1, 5.2, 5.3 | the exported `ChatPanel` component with history, sending, the pending state, validation and refusal handling, and the single mock label, working against a stub host and the real endpoints. | Batches 3 and 4 merged. Shared API layer, generated types for the `full` schema, theme and the bearer header. Contract approval of the hosting mechanism (JD-3). | Vitest and React Testing Library for the reducer, the discard of late responses, validation, refusal and the independence from the editor, with a stub host. | a participant can send a message, see the answer once in order, reload and see the same conversation, and a refused or unavailable chat shows no input and no conversation. | report and wait for approval. |
| S04-B06 | Failure, retry and accessibility behavior of the panel | 6.1, 6.2, 6.3 | the participant-facing failure handling that never claims more than is known, the safe retry and discard behavior, the redirect presentation, the mock label and the accessibility pass. | Batch 5 merged. Approval of the retry mechanism and the recovery rules (OD-1 to OD-4). | Vitest and React Testing Library for the retry and discard flows, plus the manual checks named below. | after any failure the participant sees a message that does not state what is unknown, a retry never creates a duplicate, and the label appears exactly where chat is available. | report and wait for approval. Peer review is mandatory (retry and failure semantics visible to the participant). Under time pressure the Discard action is trimmed before the retry. |
| S04-B07 | Integration with Runtime, Participants and Monitoring and Full V1 verification | 7.1, 7.2, 7.3 | the chat running inside the real activity view with the real identification and activity context, the records read by Monitoring, and the module's evidence and demo checklist section. | Batches 1 to 6 merged. Spec 02, Batch 4 and Spec 03, Batch 10 merged. Spec 05's records reader or a contract-conforming reader. Shared CI jobs for tests, drift check and migration head. | the contract-conformance suite run against the real modules, the full backend and frontend suites, and the Full V1 manual run with synthetic data. | an AI-condition activity shows the chat and persists its history, a no-AI activity shows nothing and a direct request is refused, and the history is readable by Monitoring. | report and wait for approval. Peer review is mandatory (integration of shared contracts). |

### 10.5 Spec 05 batches (track Maor)

| Node | Title | Subtasks | Deliverable | Source prerequisites | Verification | Completion | Stop point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S05-B01 | Read snapshot, provider gateways and capability profile | 1.1, 1.2 | the module's only way to read other modules: a read-only snapshot helper, one typed gateway per provider operation with explicit read outcomes, the capability profile that gates every unapproved contract dependency, and the boundary tests that keep Monitoring read-only. | foundation items for the backend skeleton and the session factory. Contract-conforming fakes for the four providers. Joint agreement on the shared snapshot convention (MA-4), or the fallback. | integration tests on real PostgreSQL for the snapshot, savepoints and isolation, unit tests for the gateways and the profile, and a static import-boundary test. | every provider read goes through a gateway that returns a success, a named failure or a failed read, no generic exception is caught, and no write, export or foreign table access exists. | report and wait for approval. Peer review is mandatory (shared contract usage and the snapshot convention). |
| S05-B02 | Evidence model, record matching and counts | 2.1, 2.2, 2.3 | the pure functions that decide which records belong to which participant and occurrence, which are in scope, how occurrences are counted and which records are withheld, with no I/O. | Batch 1 merged. | table-driven unit tests over the decision tables, including injected foreign and mismatching records. | a record is attached only through matching stable identifiers and a full configuration match, a record outside the selected experiment never shows content or identifiers, and the confirmed count follows the exact counting rule. | report and wait for approval. Peer review is mandatory (research data integrity and evaluation independence). |
| S05-B03 | Participation state, occurrence status and timing view | 3.1, 3.2, 3.3 | the pure classification of each participant into exactly one display state with its evidence, the occurrence status, the timing view and the AI permission view, with every unsupported inference falling toward unknown. | Batch 2 merged. A decision on MA-1 (a stale earlier state versus unknown now) before the batch is authorized. | table-driven tests for every rule under the `current`, `drafted` and `full_history` profiles. | no state is inferred from a lock, silence, elapsed time or a count, and each unsupported case is unknown with its missing evidence stated. | report and wait for approval. Peer review is mandatory (time display, AI condition information). |
| S05-B04 | Overview and participant detail endpoints | 4.1, 4.2, 4.3 | the two backend loads that the researcher screens use: the roster overview with the summary, and the participant detail, each in one snapshot with its own read marker, source status and message-class codes. | Batches 1 to 3 merged. The researcher route area. Contract approval of the drafted provider text before Spec 05 relies on it, or the fallbacks. | integration tests on real PostgreSQL with provider fakes, then the same tests against the real modules at the integration checkpoint. | the overview and the detail return every successful source, name every failed or stale source, and never present a failed read as empty. | report and wait for approval. Peer review is mandatory (shared contract usage, research data presentation). |
| S05-B05 | Researcher interface foundation and the roster page | 5.1, 5.2, 5.3, 5.4 | the Hebrew right-to-left Monitoring tab with the roster, the four primary fields, the status cards, the freshness and refresh behavior, and the synthetic-demonstration notice. | Batch 4 merged. Shared API layer, theme, `app/` routing and the experiment shell (Spec 01, Batch 7), or a stub shell. Approval of the researcher route convention (XD-13). | Vitest for the retained-load reducer, the roster model, the Hebrew messages and the storage rule, plus the manual checks named below. | a researcher sees every participant with code, path, state and count, can refresh by hand, and a partial failure never shows empty data as a result. | report and wait for approval. |
| S05-B06 | Participant detail page | 6.1, 6.2, 6.3 | the participant detail page with every planned occurrence, outputs, timing, permission, outcomes and the honest separate sections, rendered as plain text with no interpretation. | Batch 5 merged. Batch 4 detail load. | Vitest for the time formatting and the output rendering, plus the manual checks named below. | a researcher can open a participant and see what was planned, what was recorded and what is missing, with every value labeled by its source and none invented. | report and wait for approval. |
| S05-B07 | Recorded conversation history (mandatory Full V1) | 7.1, 7.2, 7.3 | the history load and its presentation, grouped by planned occurrence, shown only when the linkage guarantees hold and every verification passes, and withheld honestly otherwise. | Batches 4 and 6 merged. Spec 04, Batch 4 or its fake. Contract approval of the linkage guarantees and of the records contract before the batch is authorized. | table-driven tests of the message decision table under each profile, integration tests on real PostgreSQL and Vitest for the presentation. | a researcher sees the recorded mock conversation of an occurrence with the mock disclosure, and an unverified, failed or ambiguous history is never shown as empty or as someone else's. | report and wait for approval. Peer review is mandatory (research data integrity, AI condition information). Under time pressure this batch has priority over every secondary item. |
| S05-B08.full | Spec 05 verification and demo readiness (Full V1 part) | 8.2 | the evidence that the module meets its acceptance criteria and its part of the V1 verification list, including the integration checkpoint with the real providers, the Full V1 acceptance gate and the module's section of the manual end-to-end demo checklist. | Minimum V1 (Task 8.1): Batches 1 to 6 merged, and Spec 01, Batch 6, Spec 02, Batch 4 and Spec 03, Batch 6 merged. No dependency on Batch 7 or on Spec 04. Full V1 additions (Task 8.2): Batch 7 merged as well, and the joint checkpoint Spec 04, Batch 7 passed with the real `ChatPanel` mounted by the real Spec 03 Batch 10 host and the real Spec 04 provider (`list_interactions`), not a fake provider and not Spec 04, Batch 4 alone. Spec 04, Batch 7 does not require Spec 05, Batch 8 (it accepts a contract-conforming reader), so the dependency has no cycle. Shared CI jobs for tests, drift check and migration head, and demonstration data produced by running the participant flow on the Full V1 seed profile. | Minimum V1: the contract-conformance suite for the Experiments, Participants and Runtime providers, the full backend and frontend suites, and the manual scenarios that need no history. Full V1 adds: the records provider conformance against the real Spec 04 provider and the history scenarios on data produced by real participant and chat flows. | Minimum V1: the checkpoint holds with the real Experiments, Participants and Runtime providers, with every result reported honestly. Full V1 adds: the gate shows history end to end. Minimum V1 completion never waits for Batch 7 or Spec 04. | report and wait for approval. Peer review is mandatory (integration of shared contracts). |
| S05-B08.min | Spec 05 verification and demo readiness (Minimum V1 part) | 8.1 | the evidence that the module meets its acceptance criteria and its part of the V1 verification list, including the integration checkpoint with the real providers, the Full V1 acceptance gate and the module's section of the manual end-to-end demo checklist. | Minimum V1 (Task 8.1): Batches 1 to 6 merged, and Spec 01, Batch 6, Spec 02, Batch 4 and Spec 03, Batch 6 merged. No dependency on Batch 7 or on Spec 04. Full V1 additions (Task 8.2): Batch 7 merged as well, and the joint checkpoint Spec 04, Batch 7 passed with the real `ChatPanel` mounted by the real Spec 03 Batch 10 host and the real Spec 04 provider (`list_interactions`), not a fake provider and not Spec 04, Batch 4 alone. Spec 04, Batch 7 does not require Spec 05, Batch 8 (it accepts a contract-conforming reader), so the dependency has no cycle. Shared CI jobs for tests, drift check and migration head, and demonstration data produced by running the participant flow on the Full V1 seed profile. | Minimum V1: the contract-conformance suite for the Experiments, Participants and Runtime providers, the full backend and frontend suites, and the manual scenarios that need no history. Full V1 adds: the records provider conformance against the real Spec 04 provider and the history scenarios on data produced by real participant and chat flows. | Minimum V1: the checkpoint holds with the real Experiments, Participants and Runtime providers, with every result reported honestly. Full V1 adds: the gate shows history end to end. Minimum V1 completion never waits for Batch 7 or Spec 04. | report and wait for approval. Peer review is mandatory (integration of shared contracts). |

### 10.6 Foundation and acceptance nodes

| Node | Title | Deliverable | Hard prerequisites | Verification and completion | Stop point |
| --- | --- | --- | --- | --- | --- |
| FND-1 | Backend skeleton and database foundation | `backend/` with `main.py`, `core/config`, `core/database`, injectable `core/clock`, `db_models.py`; `pyproject.toml` with `uv.lock`, `.python-version`, Ruff; Alembic with a single-head check script; the shared UUID type alias (Spec 01 U-16); pytest fixtures for real PostgreSQL, synthetic data and the clock; `compose.yaml` with a pinned PostgreSQL tag; `.env.example` with placeholder keys including `PARTICIPANT_CREDENTIAL_SECRET`; `README.md` with the real setup, run and test commands. | - | Fresh clone: dependencies install, PostgreSQL starts from `compose.yaml`, an empty migration applies with exactly one head, one pytest test passes against real PostgreSQL, Ruff passes. Exact commands are fixed here and recorded in `README.md`. | Report and wait for approval. Peer review is mandatory (shared infrastructure) |
| FND-2 | Frontend skeleton, theme, shared API layer and generated types | `frontend/` with Vite, React, TypeScript, `package-lock.json`, `.nvmrc` and `engines`; the MUI theme with Hebrew RTL, bundled Heebo and the tokens of `ui-ux-guidelines.md`; `app/` role routing; `shared/api` access layer (request execution, central Hebrew error handling, bearer header support); `npm run gen:api` with output in `shared/api/generated/`; ESLint, Prettier, TypeScript and Vitest configuration. | FND-1 | `npm ci`, lint, format check, type check and one Vitest test pass. `gen:api` regenerates the types from the backend OpenAPI export with no diff on a second run. | Report and wait for approval. Peer review is mandatory (shared infrastructure) |
| FND-3A | CI part A: backend, migration, Markdown and contract-sync jobs | `.github/workflows/` jobs for Ruff, pytest against a PostgreSQL service, migration apply plus single-head check, `npm run lint:md`, and `python scripts/contract_sync.py check` plus the `scripts/tests` suite. Branch protection settings are proposed in the PR text and applied by a repository admin. | FND-1 | A pull request run shows every job green. A deliberately failing check, tried on a throwaway branch, turns the run red. | Report and wait for approval. Peer review is mandatory (shared infrastructure) |
| FND-3B | CI part B: frontend jobs and the generated-API drift check | The frontend CI jobs (install, ESLint, Prettier, TypeScript, Vitest) and the generated-API drift check that fails when `gen:api` output differs from the committed files. | FND-2, FND-3A | A pull request with a changed backend schema and stale generated types fails the drift job. After regeneration it passes. | Report and wait for approval. Peer review is mandatory (shared infrastructure) |
| FND-4 | Cross-cutting backend: researcher route area, shared session, error shape, release scope, seed and reset commands | The shared `Session` dependency, the researcher route area `/api/v1/researcher/...`, the shared error shape and one application-level registration point for exception handlers (Spec 04 JD-8, working direction), the shared `release_scope` setting with default `minimum`, and the seed and reset commands with a fixed module order and the profiles `minimum` and `full`. Reset is limited to development and test databases. | FND-1 | Unit tests for the setting default, the error shape and handler registration. The seed command runs an empty module registry twice without error and the reset refuses a non-development database. | Report and wait for approval. Peer review is mandatory (shared infrastructure) |
| ACC-0 | Minimum V1 acceptance run (joint) | Run the Minimum V1 demonstration checklist on the `minimum` seed profile with `release_scope` set to `minimum`, using real flows: define, assign, enter, submit, view results. | S01-B11.min, S02-B09.min, S03-B08, S05-B08.min | Checklist executed and results recorded. The Minimum V1 checks of the four module batches have passed. | Both developers sign off in the pull request that records the result |
| ACC-1 | Full V1 acceptance run (joint) | Run the Full V1 acceptance of Section 9.2 on the `full` seed profile with real participant, chat and researcher flows. | ACC-0, S01-B11.full, S02-B09.full, S03-B11, S04-B07, S05-B08.full | All twelve conditions of Section 9.2 hold, or the shortfall is listed. | Both developers sign off in the pull request that records the result |

## 11. Approval requirements per node

Every node needs, in this order and without exception:

1. **Spec gate and decision gates** of its row in Section 6.1 are satisfied, with evidence in the gate ledger.
2. **Explicit authorization** by the owner of that node, as a valid `AUTHORIZE` command (Section 13.2). `Joint` nodes need both developers. When a handoff names the other developer as executor, the handoff needs both developers' `HANDOFF` commands and a fresh `AUTHORIZE` by the owner (Section 7.2). A merged prerequisite, an `Agreed` contract, a merged plan, a ticked checkbox or the approval of a previous batch is never an authorization. `development-workflow.md` requires developer approval before the next batch, and a stop point after each batch.
3. **Implementation** only of the authorized node. Routine internal choices inside the approved design are allowed. A change of an approved requirement, the architecture or a significant dependency stops the work and goes to the developers.
4. **Peer review** by the required reviewers of Section 7.1: the developer who did not execute, for `M` nodes and by default when impact is uncertain, and the owner for every node a non-owner executed. A green CI result never replaces a required review.
5. **Stop point.** The developer reports actual commands, results, failures and skipped checks, and waits for approval. Tasks are ticked in `tasks.md` only with evidence and only when the batch is merged.
6. **Shared contracts, schemas, research-impacting protocol changes** also need the approvals named in `development-workflow.md`, including the research approval for protocol effects.

## 12. Branching, pull requests, synchronization and failure recovery

### 12.1 Branching and pull request sequencing

- One branch per node, from the latest `main`: `feature/s<spec>-b<batch>-<kebab-title>`, for example `feature/s01-b01-definition-schema`. Stage nodes add `-min` or `-full`. Foundation nodes use `feature/fnd-<n>-<kebab-title>`. Short-lived branches only.
- Sync from `main` before starting and before opening the pull request. Rebase, do not merge `main` into a feature branch, unless the branch is shared.
- One pull request per node. Target `main`. The title starts with `[<node>]`, or `[<node> part k/K]` for a split node, because Section 13 identifies nodes by that prefix. Request review from the required reviewers of Section 7.1: `yali4343` when Maor executes and `maorliv` when Yehli executes.
- Pull request size follows `development-workflow.md`: up to 200 changed lines preferred, 400 reasonable, split above 1,000 where practical. A node that is larger is split along its subtasks, each part a pull request with an explicit dependency stated in the text. The parts together are the node, and the node is merged-complete only when all parts are merged.
- Merge in the Order of Section 6.1 for dependent nodes. Independent nodes may merge in any order. Do not stack pull requests on an unmerged prerequisite. If a stack is unavoidable and the developer approves it, retarget the dependent pull request to `main` after its base merges.
- The pull request text states: the node id, the subtasks covered, the gates satisfied with their evidence, the actual commands run and their results, the unrun checks, the contract or spec effects, and the dependent specs that become stale.
- A pull request never ticks tasks of a node it does not complete, and never edits another spec's `contract-state.json`.

### 12.2 Mandatory peer review

Mandatory for any change that affects time measurement, AI condition enforcement, submission and research data persistence, execution-path progression, evaluation independence, configuration traceability, participant privacy, shared contracts, schemas or migrations, shared infrastructure or central integration files (`development-workflow.md`). The `M` markings in Section 6.1 follow the stop points of the task plans. Two source texts disagree and this plan takes the stricter reading: the common gates of Spec 04 name Batch 7 as independent while its stop point requires peer review, and the common gates of Spec 01 omit Batch 9 while its stop point requires it. UD-21 asks the developers to confirm.

### 12.3 Documentation and Markdown

Every pull request that edits Markdown runs `npm run lint:md` and resolves violations without changing the lint configuration. Spec files are not edited by integration work except for ticking completed tasks with evidence.

### 12.4 Shared files

These files are edited by several nodes and are the usual conflict points.

| Shared file or area | Rule |
| --- | --- |
| `backend/app/main.py` | One router registration line per module, additive, in module order. `ai_interaction` is registered only when `release_scope` is `full` |
| `backend/app/db_models.py` | One import per module model file, additive |
| `backend/migrations/versions/` | One head. Rebase and fix `down_revision` before merge. Check the head count in CI |
| `frontend/src/app/` | Each feature exports its routes. One composition line per feature |
| `frontend/src/shared/api/` and `generated/` | Only FND-2 and API-changing nodes touch them. Regenerate on conflict |
| `package.json`, `package-lock.json`, `pyproject.toml`, `uv.lock` | Dependency additions are justified in the pull request. Regenerate the lockfile on conflict |
| `.github/workflows/` | FND-3A and FND-3B only. Other nodes ask for a change in a review |
| Seed command registry | One entry per module, in the fixed order (Section 4.6) |
| `contracts/`, `.kiro/steering/`, `docs/release-scope.md`, `AGENTS.md` | Never edited by a batch. A change is its own pull request with both developers' approval, and it makes specs stale |
| `.kiro/specs/<spec>/tasks.md` | Only the checkbox of a completed, merged node, in the owning developer's pull request |

### 12.5 Environment and secrets

Each developer uses an independent local PostgreSQL from `compose.yaml`. `.env` is never committed. `PARTICIPANT_CREDENTIAL_SECRET` has at least 32 bytes and a placeholder only in `.env.example`. Logs contain no secret, personal data or raw research content. Reset commands run only against development and test databases.

### 12.6 Contract change and synchronization during the sprint

1. A contract change is a pull request of the owner module's lead, approved by the other developer, and it lists the dependent specs.
2. The dependent specs become stale (`check` exit 1). A stale spec has no newly authorized batch until its lead has reviewed the change (the impact-analysis skill reports it), updated the spec if needed, and a developer has run `record` with `--approved-by` and the exact reviewed hashes.
3. A batch already in progress for a stale spec continues locally and stops before merge until the spec is synchronized.
4. Do not edit steering, `AGENTS.md`, `docs/release-scope.md` or `contracts/README.md` after recording unless the change is necessary. Each edit stales all five specs.

### 12.7 Failure recovery

| Situation | Detection | Response |
| --- | --- | --- |
| CI is red on a pull request | Required check fails | Fix on the branch. Never bypass a check, disable a lint rule or weaken a test to pass. Report the cause in the pull request |
| A batch's own test reveals a defect in a merged prerequisite | Failing test traced to a merged node | Open a corrective pull request on the prerequisite owner's track. Do not patch another developer's module inside a dependent batch |
| Two migration heads | Single-head CI check | Add a merge revision. Never rewrite a merged migration |
| Mandatory reviewer unavailable | No review for 60 minutes on a critical-path pull request (proposed threshold) | Ask directly. Do not merge without the review. If the review cannot happen, mark the node `blocked` and start an eligible independent node |
| Review requests changes | `CHANGES_REQUESTED` | The author addresses them on the same branch and re-requests review. The node stays implemented, not merged |
| Contract drift found at a checkpoint | Conformance suite fails | Fix through the contract change process (Section 12.6). Never bypass a boundary or edit a fake to hide it |
| Generated types drift | Drift job red | Run `gen:api` on the merged `main`, commit the regenerated files |
| Spec 03 Task 5.1 gate fails | Fault-injection or verified-resolution test fails | The complete submission flow is not marked ready and not shown. Batch 4 may remain merged only as the fail-closed intermediate increment. Fix before `S03-B08` |
| A merged batch must be undone | Defect found after merge | Revert with a new pull request. No force push, no history rewrite on `main` |
| Seed rerun mutates a frozen experiment | Seed test fails | Treat as a seed defect. Rebuild the development database by the controlled reset and reseed, never by editing the frozen experiment |
| Schedule slips | A checkpoint of Section 8.3 is missed | Apply the trim order. Report the shortfall. Do not skip review or tests |
| Ledger disagrees with Git or GitHub | Section 13.5 verification | Git and GitHub win. The workflow outputs `DRIFT` and selects nothing until a ledger pull request corrects the rows |
| Executor unavailable or out of Kiro credits during a node | Executor reports it | Push the branch with a status note and stop. Hand off only through Section 7.2. Without a completed handoff the node waits. Nobody else takes it over informally |
| A secret or participant-like data is committed | Review or scan | Rotate the secret, remove the data through a reviewed pull request and report. Do not claim the history is clean |

## 13. Deterministic next-eligible-node selection

This section is written for a future reusable Kiro workflow and must be applied exactly. The workflow never infers authorization, never posts a command or approves anything on a developer's behalf, and never starts work on a node that is not authorized.

### 13.1 Facts and their authoritative sources

Work status is a set of independent facts and is never merged into one word. Each fact has one authoritative source. The ledger tables of Section 13.3 cache these facts for readers. They are maintained by Section 13.4 and checked by Section 13.5, and they are never the only evidence.

| Fact | Meaning | Authoritative source |
| --- | --- | --- |
| authorized | The owner allowed implementation of exactly this node by its current executor | A valid `AUTHORIZE` command (Section 13.2) |
| executor | The developer who implements the node | The owner, unless a completed `HANDOFF` pair names the other developer (Section 7.2) |
| implemented | Work exists and is not merged | A branch for the node with at least one commit, or an open pull request whose title starts with `[<node>]` |
| changes requested | A required reviewer asked for changes | The latest review of a required reviewer on the pull request's current head has state `CHANGES_REQUESTED` |
| awaiting merge | The pull request waits for review or CI | An open, non-draft pull request for the node with no `CHANGES_REQUESTED` review on its current head |
| merged | The node is on `main` | A merged pull request titled `[<node>]`, or merged pull requests `[<node> part k/K]` for every k from 1 to K, whose merge commits are reachable from `origin/main`, with the required checks green on the merged head and an approving review on that head by every required reviewer of Section 7.1 |
| blocked | A named condition stops the node | A `BLOCK` command not followed by an `UNBLOCK` command for the node |
| contract gate resolved | `GC-*` holds | The contract's `Status` line on `origin/main` starts with `Agreed` |
| spec gate resolved | `GS-*` holds | `python scripts/contract_sync.py check --require-agreed --spec <spec>` exits 0 on a clean checkout of `origin/main` |
| decision gate resolved | `DG-*` holds | Its gate ledger row on `origin/main` says `resolved` and cites evidence of the kind Section 5.2 requires, and that evidence exists on `origin/main` |
| not started | None of the above | Default |

### 13.2 Commands

Developers record authorization, handoff and blocking as commands in GitHub comments on any issue or pull request of `maorliv/ai-digital-divide-research`. Each command is on its own line, at the start of the line, written exactly as below. Maor's account is `maorliv` and Yehli's is `yali4343`. A comment edited after posting is ignored, so a command cannot change silently. A deleted comment does not count.

| Command | Posted by | Effect |
| --- | --- | --- |
| `AUTHORIZE <node>` | The owner. For a `Joint` node, both developers | Authorizes the node for the executor in force when it is posted |
| `HANDOFF <node> EXECUTOR=<Maor or Yehli> REASON=<availability or credit-limit>` | Both developers, with the same node and executor | Changes the executor when the second of the two comments is posted |
| `REVOKE <node>` | The owner or the current executor | Cancels the authorization |
| `BLOCK <node> REASON=<text>` | Either developer | Marks the node blocked |
| `UNBLOCK <node>` | Either developer | Clears the block |

An `AUTHORIZE` command is valid only while all of these hold:

1. It was posted by the required account or accounts and was not edited.
2. No later `REVOKE` for the node exists.
3. No `HANDOFF` pair for the node was completed after it. A handoff needs a fresh authorization, so the owner confirms who executes.
4. No first-parent commit on `origin/main` committed after it changes a gate file of the node: a contract tracked by the node's spec (all six contracts for an FND node), a steering-hash file (`.kiro/steering/*.md`, `AGENTS.md`, `docs/release-scope.md`, `contracts/README.md`) or the spec's `contract-state.json`. This is how an authorization lapses when its spec becomes stale. It also means an authorization must follow the synchronization it depends on.

None of these is an authorization: this plan or its merge, a merged prerequisite, an `Agreed` contract, a resolved gate, a ticked checkbox, green CI, an approving review of a previous node, of a plan or of a contract, a chat message, a general wish to proceed, and any output of the workflow.

### 13.3 Ledgers

Gate ledger. `open` is the only state any gate holds at drafting time. The contract and spec gates are listed for readers and are always verified from their sources.

| Gate | State | Evidence | Ledger pull request |
| --- | --- | --- | --- |
| GS-01 | open | - | - |
| GS-02 | open | - | - |
| GS-03 | open | - | - |
| GS-04 | open | - | - |
| GS-05 | open | - | - |
| GC-SC | open | - | - |
| GC-EDA | open | - | - |
| GC-PEA | open | - | - |
| GC-RAC | open | - | - |
| GC-RRA | open | - | - |
| GC-AIR | open | - | - |
| DG-00 | open | - | - |
| DG-01 | open | - | - |
| DG-02 | open | - | - |
| DG-03 | open | - | - |
| DG-04 | open | - | - |
| DG-05 | open | - | - |
| DG-06 | open | - | - |
| DG-07 | open | - | - |
| DG-08 | open | - | - |
| DG-09 | open | - | - |
| DG-10 | open | - | - |
| DG-11 | open | - | - |
| DG-12 | open | - | - |
| DG-13 | open | - | - |
| DG-14 | open | - | - |
| DG-15 | open | - | - |

Node ledger. Every cell is empty at drafting time: no node is authorized, implemented, merged or blocked, and every executor is the default. The pull request of this plan is not a node.

| Order | Node | Owner | Executor | Authorized | Implemented | Merged | Blocked |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | FND-1 | Maor | Maor | - | - | - | - |
| 2 | FND-2 | Yehli | Yehli | - | - | - | - |
| 3 | FND-3A | Yehli | Yehli | - | - | - | - |
| 4 | FND-3B | Yehli | Yehli | - | - | - | - |
| 5 | FND-4 | Maor | Maor | - | - | - | - |
| 6 | S01-B01 | Maor | Maor | - | - | - | - |
| 7 | S01-B02 | Maor | Maor | - | - | - | - |
| 8 | S03-B01 | Yehli | Yehli | - | - | - | - |
| 9 | S01-B03 | Maor | Maor | - | - | - | - |
| 10 | S02-B01 | Maor | Maor | - | - | - | - |
| 11 | S03-B02 | Yehli | Yehli | - | - | - | - |
| 12 | S05-B01 | Maor | Maor | - | - | - | - |
| 13 | S01-B04 | Maor | Maor | - | - | - | - |
| 14 | S02-B02 | Maor | Maor | - | - | - | - |
| 15 | S03-B03 | Yehli | Yehli | - | - | - | - |
| 16 | S05-B02 | Maor | Maor | - | - | - | - |
| 17 | S01-B05 | Maor | Maor | - | - | - | - |
| 18 | S02-B05 | Maor | Maor | - | - | - | - |
| 19 | S03-B04 | Yehli | Yehli | - | - | - | - |
| 20 | S05-B03 | Maor | Maor | - | - | - | - |
| 21 | S01-B06 | Maor | Maor | - | - | - | - |
| 22 | S02-B03 | Maor | Maor | - | - | - | - |
| 23 | S02-B04 | Maor | Maor | - | - | - | - |
| 24 | S02-B06 | Maor | Maor | - | - | - | - |
| 25 | S03-B05 | Yehli | Yehli | - | - | - | - |
| 26 | S03-B06 | Yehli | Yehli | - | - | - | - |
| 27 | S03-B07 | Yehli | Yehli | - | - | - | - |
| 28 | S05-B04 | Maor | Maor | - | - | - | - |
| 29 | S02-B07 | Maor | Maor | - | - | - | - |
| 30 | S03-B08 | Yehli | Yehli | - | - | - | - |
| 31 | S05-B05 | Maor | Maor | - | - | - | - |
| 32 | S01-B07 | Maor | Maor | - | - | - | - |
| 33 | S02-B09.min | Maor | Maor | - | - | - | - |
| 34 | S05-B06 | Maor | Maor | - | - | - | - |
| 35 | S01-B08 | Maor | Maor | - | - | - | - |
| 36 | S05-B08.min | Maor | Maor | - | - | - | - |
| 37 | S01-B11.min | Maor | Maor | - | - | - | - |
| 38 | ACC-0 | Joint | Joint | - | - | - | - |
| 39 | S04-B01 | Yehli | Yehli | - | - | - | - |
| 40 | S04-B02 | Yehli | Yehli | - | - | - | - |
| 41 | S04-B03 | Yehli | Yehli | - | - | - | - |
| 42 | S04-B04 | Yehli | Yehli | - | - | - | - |
| 43 | S04-B05 | Yehli | Yehli | - | - | - | - |
| 44 | S03-B10 | Yehli | Yehli | - | - | - | - |
| 45 | S04-B06 | Yehli | Yehli | - | - | - | - |
| 46 | S04-B07 | Yehli | Yehli | - | - | - | - |
| 47 | S05-B07 | Maor | Maor | - | - | - | - |
| 48 | S01-B09 | Maor | Maor | - | - | - | - |
| 49 | S02-B08 | Maor | Maor | - | - | - | - |
| 50 | S03-B09 | Yehli | Yehli | - | - | - | - |
| 51 | S01-B10 | Maor | Maor | - | - | - | - |
| 52 | S02-B09.full | Maor | Maor | - | - | - | - |
| 53 | S05-B08.full | Maor | Maor | - | - | - | - |
| 54 | S01-B11.full | Maor | Maor | - | - | - | - |
| 55 | S03-B11 | Yehli | Yehli | - | - | - | - |
| 56 | ACC-1 | Joint | Joint | - | - | - | - |

Handoff ledger. No handoff exists.

| Node | From | To | Reason | Command comments | Ledger pull request |
| --- | --- | --- | --- | --- | --- |
| - | - | - | - | - | - |

### 13.4 Ledger maintenance

1. Only ledger pull requests edit the tables of Section 13.3. A node pull request never edits them, which avoids conflicts between nodes and self-certification.
2. A ledger pull request uses a branch `ledger/<yyyy-mm-dd>-<n>`, a title starting with `ledger:`, and changes only rows of Section 13.3. Every changed cell cites its source in the formats of item 5. One developer authors it and the other approves it after checking each citation against GitHub. That approval confirms accuracy and approves nothing that is recorded.
3. A ledger update is due after each merge of a node, each valid `AUTHORIZE`, completed `HANDOFF` pair, `REVOKE`, `BLOCK` or `UNBLOCK`, and each gate resolution. Several updates may share one ledger pull request. The developer who performed the act opens it or adds to an open one.
4. A decision gate is resolved only by its ledger row, because the row is its record. Every other fact takes effect at its source and the ledger follows.
5. Cell formats: Authorized `<account> <comment URL> <UTC time>`, one entry per required account. Executor `Maor` or `Yehli`. Implemented `#<pull request> <branch>`. Merged `#<pull request> <7-character merge commit>`, one per part. Blocked `<comment URL> <reason>`. Handoff ledger: node, from, to, reason, both comment URLs and the ledger pull request. Gate ledger: state, evidence (path at a commit, or a merged pull request) and the ledger pull request.
6. The workflow may print the rows that are due as `LEDGER_UPDATE` lines. It never opens, approves or merges a ledger pull request and never posts a command.

### 13.5 Verification before every selection

1. Fetch `origin` and read the Node table and the ledgers from `origin/main`, never from a feature branch.
2. Collect the facts of Section 13.1 from their sources and apply the validity rules of Section 13.2.
3. If a ledger cell contradicts a source, output `DRIFT` with each contradiction and stop. Examples: a node marked merged whose pull request is not merged, an authorization that cites a missing, edited or wrong-account comment, an executor that differs from the completed handoffs, or a decision gate marked resolved whose evidence is absent.
4. A source fact newer than the ledger is not a contradiction. Selection uses the source fact, and the output adds `LEDGER_STALE` with the `LEDGER_UPDATE` rows that are due. A decision gate with no resolved row is open.

### 13.6 Selection algorithm

For developer `D` and mode `full` (default) or `minimum_only`, after Section 13.5 passes:

1. **Candidates.** `C` is the list, in Order, of unmerged nodes whose executor is `D`, plus unmerged `Joint` nodes. In mode `minimum_only` keep tiers 0 and 1. If `C` is empty, output `DONE`.
2. **Review duty.** If `D` is a required reviewer (Section 7.1) of an open, non-draft node pull request and has not reviewed its current head, output `REVIEW` for the lowest-Order such node.
3. **Resume.** If an authorized node of `C` has changes requested, or has a branch with commits and no pull request, output `RESUME` for the lowest-Order such node.
4. **Work-in-progress limit.** Let `A` be the authorized nodes of `C` that are awaiting merge. If `A` holds two or more nodes, output `AWAIT_MERGE` for the lowest-Order node of `A`. A developer never has more than one node awaiting merge plus one other node in work.
5. **Eligibility.** For each node `N` of `C` not in `A`, `missing(N)` lists, in this order: the unmerged nodes of the transitive closure of `N`'s hard prerequisites, in Order; the unresolved gates of `N` in the sequence GS-01 to GS-05, GC-SC, GC-EDA, GC-PEA, GC-RAC, GC-RRA, GC-AIR, DG-00 to DG-15 (an FND node's gates are the six contract gates plus its decision gates); and `BLOCKED` when a block is active. `N` is eligible when `missing(N)` is empty. Every node in the closure of an eligible node is merged, so an eligible node never depends on a node of `A`.
6. **Start.** If an eligible node is authorized, output `START` for the lowest-Order such node. Authorized nodes come first, so that a developer who authorized a node out of Order is respected.
7. **Request.** Otherwise, if a node is eligible, output `REQUEST_AUTHORIZATION` for the lowest-Order eligible node and do nothing else. Never output `START` for a node that is not authorized.
8. **Await.** Otherwise, if `A` holds one node, output `AWAIT_MERGE` for it.
9. **Wait.** Otherwise output `WAIT` for the lowest-Order node of `C` with its `missing` list.

When `A` holds one node and step 6 or 7 applies, the output names that node in `AWAITING`. That is the only case in which a developer is offered a second node. `AWAIT_MERGE` is output only when no independent eligible node exists (step 8) or the limit of step 4 is reached.

Output, one line, with fields separated by a semicolon and a space:

`DECISION=<START|REQUEST_AUTHORIZATION|RESUME|AWAIT_MERGE|REVIEW|WAIT|DRIFT|DONE>; DEVELOPER=<Maor or Yehli>; NODE=<node or ->; ORDER=<n or ->; AWAITING=<node or ->; MISSING=<ids or ->`

It is followed by `LEDGER_STALE` and the due rows when Section 13.5 found newer facts. The inputs are the Node table, the ledgers and the Git and GitHub sources. Order is a total order, and closure, gates and validity are pure functions of those inputs. No step depends on the time of day, randomness or intent, so the output is deterministic.

### 13.7 Worked examples

The generator of this plan ran the algorithm above on the Node table to produce these outputs. Facts that a row does not mention are `not started`, unreviewed and unblocked.

| Example | State | Developer | Output |
| --- | --- | --- | --- |
| E1 | Drafting time: no gate resolved, nothing authorized or merged | Maor | `DECISION=WAIT; DEVELOPER=Maor; NODE=FND-1; ORDER=1; AWAITING=-; MISSING=GC-SC, GC-EDA, GC-PEA, GC-RAC, GC-RRA, GC-AIR, DG-00, DG-01, DG-02, DG-04` |
| E2 | Drafting time, as E1 | Yehli | `DECISION=WAIT; DEVELOPER=Yehli; NODE=FND-2; ORDER=2; AWAITING=-; MISSING=FND-1, GC-SC, GC-EDA, GC-PEA, GC-RAC, GC-RRA, GC-AIR, DG-00, DG-01, DG-02, DG-04` |
| E3 | Every gate resolved, nothing authorized or merged | Maor | `DECISION=REQUEST_AUTHORIZATION; DEVELOPER=Maor; NODE=FND-1; ORDER=1; AWAITING=-; MISSING=-` |
| E4 | As E3 | Yehli | `DECISION=WAIT; DEVELOPER=Yehli; NODE=FND-2; ORDER=2; AWAITING=-; MISSING=FND-1` |
| E5 | As E3, and a completed handoff makes Yehli the executor of FND-1 (Maor unavailable) | Yehli | `DECISION=REQUEST_AUTHORIZATION; DEVELOPER=Yehli; NODE=FND-1; ORDER=1; AWAITING=-; MISSING=-` |
| E6 | As E5, seen by Maor | Maor | `DECISION=WAIT; DEVELOPER=Maor; NODE=FND-4; ORDER=5; AWAITING=-; MISSING=FND-1` |
| E7 | Foundation merged, every gate resolved. Maor's S01-B01 is authorized and its pull request awaits review | Maor | `DECISION=REQUEST_AUTHORIZATION; DEVELOPER=Maor; NODE=S05-B01; ORDER=12; AWAITING=S01-B01; MISSING=-` |
| E8 | As E7, and Maor has also authorized S05-B01, not yet started | Maor | `DECISION=START; DEVELOPER=Maor; NODE=S05-B01; ORDER=12; AWAITING=S01-B01; MISSING=-` |
| E9 | As E8, and the S05-B01 pull request also awaits review | Maor | `DECISION=AWAIT_MERGE; DEVELOPER=Maor; NODE=S01-B01; ORDER=6; AWAITING=-; MISSING=-` |
| E10 | As E7, and Yehli must review the open S01-B01 pull request | Yehli | `DECISION=REVIEW; DEVELOPER=Yehli; NODE=S01-B01; ORDER=6; AWAITING=-; MISSING=-` |

Notes on the examples:

- E2 and E4 correct revision 1, which said that Yehli's first candidate, `FND-3A`, follows "the same logic" as `FND-1`. `FND-2`, `FND-3A` and `FND-3B` all need `FND-1` merged, so Yehli has no eligible node until Maor's `FND-1` merges, even when every gate is resolved. In revision 2 Yehli's lowest-Order candidate is `FND-2`, because the API edges of Section 4.5 put more nodes behind it. E5 and E6 show the handoff alternative when Maor is unavailable: Yehli receives `REQUEST_AUTHORIZATION`, and the node still needs Maor's `AUTHORIZE` as owner (UD-32).
- E7 and E8 show the rule for a pull request awaiting merge. Maor is offered the independent eligible node `S05-B01` beside the waiting `S01-B01`, and E9 shows the limit once both await review.
- E10 shows that review duty precedes Yehli's own work.

## 14. Unresolved decisions and recommendations

Each row is an open point. The recommendation is a proposal for the decision owner. It is not an approval, and nothing here records a decision. `Blocking: yes` means a node cannot be authorized until the decision is resolved with the evidence of Section 5.

| Id | Open point | Affects | Blocking | Recommendation (not an approval) | Decision owner |
| --- | --- | --- | --- | --- | --- |
| UD-01 | Foundation scope, the five FND nodes and who owns them. The five task plans assume a foundation that no spec builds | FND-1, FND-2, FND-3A, FND-3B, FND-4 | yes | Adopt the split of Section 4.2: Maor FND-1 and FND-4, Yehli FND-2, FND-3A and FND-3B. Confirm in the review of the pull request that merges this plan. The FND nodes stay gated by GF, DG-01, DG-02 and DG-04 as well | Maor and Yehli |
| UD-02 | Approval of the six Provisional contracts, including the first changes named in `open-decisions.md` (decision 9 and UUID alias, preview snapshot and `ExperimentBusy`, typed content, `definition_ref`, lock transaction, credential assumption, `runtime-results-access` wording) | All spec nodes (GS-01 to GS-05), DG-03, DG-07, DG-13 | yes | One joint session. One pull request per contract in the order GC-SC, GC-EDA, GC-PEA, GC-RAC, GC-RRA, GC-AIR. Then the leads synchronize and a developer runs `record` with the reviewed hashes. Do this before the first batch is authorized | Maor and Yehli |
| UD-03 | Identifier type: UUID behind one shared alias | S01-B01, S02-B01, S03-B01, S04-B01 | yes | Approve the alias with GC-SC. All five designs already assume it | Maor and Yehli |
| UD-04 | `definition_ref` mechanism (nullable unique value set at the first assignment) | S01-B01, S01-B05, S01-B06 | yes | Approve as designed with GC-EDA. It is the only design that satisfies the freeze and the unique reference together | Maor and Yehli |
| UD-05 | Credential assumption: signed identity-only 24-hour credential, bearer header, `sessionStorage`, synthetic V1 only | S02-B04, S03-B02, S04-B02 | yes | Approve for synthetic V1 only, list the known gaps (guessable six-digit code, no revocation) and keep the entry-attempt limit as a pre-real-participant gate | Maor and Yehli |
| UD-06 | Three-field `sessionStorage` metadata for pending creation (DD-11) and the credential storage helper (PA-4) | S02-B07, S03-B07 | yes | Approve, with the page-memory fallback already specified if rejected | Maor and Yehli |
| UD-07 | Typed content, `mobile_plan` completeness rule and contract output shape | S01-B09, S03-B09 | yes | Approve inside GC-EDA before Full V1 work. The interactive task is a mandatory Full V1 deliverable | Maor and Yehli |
| UD-08 | Chat hosting by `runtime`, `ChatPanel` with only `activityId`, history endpoint and the single mock label owner | S03-B10, S04-B02, S04-B04, S04-B05 | yes | Approve with GC-RAC and GC-SC decision 10 | Maor and Yehli |
| UD-09 | Overlap of a chat request with the end of an activity: both orderings and the two-tab test | S03-B10, S04-B03 | yes | Write the ordering tests first in `S04-B03` and `S03-B10`. Keep the stale-tab window as a documented gap, as Yehli's PR #16 review asked | Maor and Yehli |
| UD-10 | Pairing guarantee, `created_at` meaning, `InteractionStoreError` (atomic pairs for synthetic V1) | S04-B01, S04-B03, S04-B04, S05-B07 | yes | Approve with GC-AIR. Failed-prompt loss stays a supervisor decision before real participants | Maor and Yehli |
| UD-11 | Chat retry mechanism and recovery rules (OD-4, OD-1 to OD-4) | S04-B03, S04-B06 | yes | Approve the per-request key with exact-text replay comparison as designed | Maor and Yehli |
| UD-12 | Where the validation exception handler is registered (JD-8) and the I-16 sentinel test | S04-B02, FND-4 | yes | Register one application-level handler in `main.py` through FND-4, as the working direction in Spec 04 states, and keep I-16 as a core gate | Yehli with the shared API owner |
| UD-13 | MA-1: failed progress read keeps a stale earlier state or shows unknown | S05-B03 | yes | Show unknown with the earlier state beside it, labeled as earlier. This avoids presenting a stale value as current, which fits the rule against fabricating or silently carrying values | Maor |
| UD-14 | MA-4 shared read snapshot convention | S05-B01 | no (fallback `per_source` with a visible note) | Approve in GC-SC decision 9 and use `shared_snapshot` where the providers accept the caller session | Maor and Yehli |
| UD-15 | XD-3 Monitoring access to the execution path and the extended roster | S05-B04 | no (capability profile fallbacks) | Approve with GC-EDA and GC-PEA so the `drafted` profile applies. Until then the Monitoring view shows unknown states honestly | Maor and Yehli |
| UD-16 | XD-13 researcher route area without login and the synthetic notice (U-13) | FND-4, S01-B02, S01-B07, S05-B04, S05-B05 | yes | Approve the routing convention and record the lack of authorization as a known gap. Server-side authorization is a pre-real-study gate | Maor and Yehli |
| UD-17 | Approval of the shared `docs/release-scope.md` (mobile-plan target, AD-1, entry-limit deferral) and scope of the delegation that Yehli asked to confirm | Hash recording | no for engineering, yes before recording hashes | Yehli confirms the delegation scope in a pull request comment. Both approve `release-scope.md` before any `record`, because the file is part of the steering hash | Maor and Yehli |
| UD-18 | Approval of the contract-sync mechanism and scripts (`contracts/README.md` status line says pending Yehli) | Hash recording | yes before recording | Approve or amend before the first `record`. Any later edit stales every spec | Maor and Yehli |
| UD-19 | U-14 Hebrew display names of the two conditions | S01-B02 (seeded names) | no (the design's proposal is used) | Keep the proposal for the demo and ask the supervisors to confirm before any real use | Supervisors, Maor |
| UD-20 | Limits and timeouts: U-15, U-18, C1, LD-6, LD-12 | S01-B02, S04-B03 | no (design defaults) | Confirm in the peer review of the batch that first uses them | Reviewer of each batch |
| UD-21 | Source conflict on peer review: Spec 04 Batch 7 and Spec 01 Batch 9 are `independent` in the common gates and `mandatory` in the stop points | S04-B07, S01-B09 | no | Treat both as mandatory, as this plan does. Confirm and align the task plans in a later pull request | Maor and Yehli |
| UD-22 | Spec 02 adoption of the real Spec 01 preview and commit has no task of its own, and `S04-B01` is a Full V1 migration that is best merged with the other three | S02-B06, S04-B01 | no | Revision 2 adds the hard edge `S02-B06` to `S01-B05` and verifies the adoption in `S02-B06` (IC-1). Confirm that no separate Spec 02 task is needed and that `S04-B01` merges with the initial migrations, without changing the task plans | Maor and Yehli |
| UD-23 | Workload imbalance: Maor 92 subtasks, Yehli 52, plus the shared-file review load | Schedule | no | Keep ownership as specified. Give Yehli the infrastructure nodes (done in this plan). Rebalance single nodes only through the handoff procedure of Section 7.2, which keeps ownership and adds the owner's review. A change of the ownership baseline is not assumed here | Maor and Yehli |
| UD-24 | Schedule feasibility and checkpoints | Section 8 | no | Adopt CK-1 to CK-4 and the trim order of Section 8.3 as the standing rule. Decide at CK-3 whether Wednesday stays stabilization only | Maor and Yehli |
| UD-25 | Research decisions: XD-5 and XD-6 timing boundaries, terminal states and stopped path, XD-8 analysis, XD-9 failed prompts, XD-11 retention, PD-1 abandonment | None for synthetic V1 | no | Keep open and report as known gaps. They need supervisor approval before any real participant | Supervisors, Maor and Yehli |
| UD-26 | Entry-attempt limiting by code (Runtime owns it) | None for synthetic V1 | no | Not built in V1. Record as a gate before any real participant | Yehli |
| UD-27 | Location and owner of the combined manual demo checklist. The specs write module sections and name no common file | S01-B11, S02-B09, S03-B11, S04-B07, S05-B08, ACC-0, ACC-1 | no | Create `docs/demo-checklist.md` in the first module that writes a section, and append per module. Confirm the path before `S01-B11.min` | Maor and Yehli |
| UD-28 | Branch protection and required checks matching the review policy | FND-3A | no | Enable required CI and one required review on `main` after FND-3A, through a repository admin | Repository admin |
| UD-29 | Owner and executor roles and the handoff procedure (Sections 7.1 and 7.2) | Any handoff | yes for handoffs | Approve in the review of this plan. Until then every executor is the owner | Maor and Yehli |
| UD-30 | Command comments as the record of authorization, handoff and blocking (Section 13.2), and where to post them | Section 13 | no | Approve the grammar. Optionally open one pinned issue for commands so they are easy to find. This plan creates no issue | Maor and Yehli |
| UD-31 | Whether spec synchronization (`record`) is also required before the foundation. `open-decisions.md` names contract approval, the identifier type, `definition_ref` and routing | FND-1 to FND-4 | no | This plan reads it as approval only (GF). Recording all five specs in the same W0 session, right after approval, removes the question and is recommended | Maor and Yehli |
| UD-32 | FND-1 is the only start point for both tracks. Yehli has no eligible node until it merges (Section 13.7, E2 and E4) | FND-1, schedule | no | Keep FND-1 minimal and review it first. If Maor is unavailable, use a handoff of FND-1 to Yehli (E5) | Maor and Yehli |
| UD-33 | API classification of each node (Section 4.5), including the borderline nodes S01-B09, S03-B05 and S03-B09 | API nodes | no | Confirm in review. A wrong `changes` costs no time, and a missed one is corrected by regenerating in its own pull request | Maor and Yehli |

Not reopened by this plan, and still subject to contract approval: the first-assignment freeze (XD-1), the chat ownership split (XD-7), atomic persisted pairs for synthetic data (XD-9), V1 handling of unrelated questions (XD-11), AD-1 (XD-5, XD-14), the deferral of cancellation, bulk creation and assignment history (XD-12), and Minimum V1 as the fallback (XD-12).

## 15. Validation of this plan

The document was produced by a generator that reads the five `tasks.md` files and the dependency data above, so that the tables cannot drift from the sources at drafting time. Checks run before delivery are reported in the pull request text with their actual results: the 46 and 144 counts, the identifier match, the topological sort over 56 nodes, the closure of the Minimum V1 fallback, FND-1 and FND-3A in every spec node's closure, FND-3B in every API node's closure, the edges of Section 6.3, the worked examples of Section 13.7 recomputed, `npm run lint:md` on this file, and `git diff --name-only` showing only `docs/integration-plan.md`. This section does not claim results. After merge, this plan is edited only by ledger pull requests (Section 13.4) or by pull requests that correct a defect, and a change to any Order or prerequisite is a plan change that both developers review.

## Appendix A. All 144 subtasks

Subtask ids and titles are exactly those of the `tasks.md` files. The checks of each subtask are the `Tests`, `Test` and `Checks` lines under it in `tasks.md`, which are normative and are not changed by this plan. A subtask is done when its batch is merged with those checks passed and reported. The node column gives the unit of authorization. Subtasks of stage nodes are listed under their `.min` node first, and the `.full` node covers the Full V1 parts of the same ids.

| Subtask | Batch | Node | Title |
| --- | --- | --- | --- |
| S01/1.1 | S01-B01 | S01-B01 | Define the SQLAlchemy models in `experiments/models.py` and register them in `db_models.py` |
| S01/1.2 | S01-B01 | S01-B01 | Add the constraints and cover them with raw-SQL tests |
| S01/1.3 | S01-B01 | S01-B01 | Create the Alembic migration and prove it |
| S01/2.1 | S01-B02 | S01-B02 | Define domain exceptions and their single HTTP mapping |
| S01/2.2 | S01-B02 | S01-B02 | Implement the `editable_experiment` write gateway |
| S01/2.3 | S01-B02 | S01-B02 | Implement experiment creation, listing and rename |
| S01/2.4 | S01-B02 | S01-B02 | Implement task creation and editing |
| S01/2.5 | S01-B02 | S01-B02 | Implement `plain_text` variant creation and editing through the task-type registry |
| S01/2.6 | S01-B02 | S01-B02 | Enforce input limits and the logging rule |
| S01/3.1 | S01-B03 | S01-B03 | Implement `path_rules.evaluate_path` as a pure function |
| S01/3.2 | S01-B03 | S01-B03 | Implement path creation and renaming |
| S01/3.3 | S01-B03 | S01-B03 | Implement the replace-style path save |
| S01/3.4 | S01-B03 | S01-B03 | Return the path's validation report from the save |
| S01/4.1 | S01-B04 | S01-B04 | Implement `definition.read_definition` with the pair check and bounded retry |
| S01/4.2 | S01-B04 | S01-B04 | Implement the researcher list and detail endpoints |
| S01/5.1 | S01-B05 | S01-B05 | Implement `check_path_assignable` and `get_assignment_preview` |
| S01/5.2 | S01-B05 | S01-B05 | Implement `commit_assignment` |
| S01/5.3 | S01-B05 | S01-B05 | Prove the transaction boundary with a `participants` stand-in |
| S01/5.4 | S01-B05 | S01-B05 | Prove the concurrency outcomes of edit and commit |
| S01/6.1 | S01-B06 | S01-B06 | Implement `get_execution_path` |
| S01/6.2 | S01-B06 | S01-B06 | Implement `get_task_variant_content` |
| S01/6.3 | S01-B06 | S01-B06 | Implement `get_definition_labels` |
| S01/6.4 | S01-B06 | S01-B06 | Fix the module boundary with tests |
| S01/6.5 | S01-B06 | S01-B06 | Provide the first idempotent synthetic seed for the module |
| S01/7.1 | S01-B07 | S01-B07 | Implement the experiments API wrappers, error mapper and Hebrew messages |
| S01/7.2 | S01-B07 | S01-B07 | Build the experiment list and the shell |
| S01/7.3 | S01-B07 | S01-B07 | Build the tasks tab with task and `plain_text` variant editors |
| S01/7.4 | S01-B07 | S01-B07 | Record the manual checks for this batch |
| S01/8.1 | S01-B08 | S01-B08 | Build the path editor with dependent selects and keyboard ordering |
| S01/8.2 | S01-B08 | S01-B08 | Build the validation report panel with Hebrew messages |
| S01/8.3 | S01-B08 | S01-B08 | Record the manual checks for this batch |
| S01/9.1 | S01-B09 | S01-B09 | Add the `mobile_plan` content model and registry entry |
| S01/9.2 | S01-B09 | S01-B09 | Implement the `mobile_plan` completeness rule and missing-field keys |
| S01/9.3 | S01-B09 | S01-B09 | Return typed `mobile_plan` content under a reference |
| S01/9.4 | S01-B09 | S01-B09 | Add the separate Full V1 seed profile with fictional `mobile_plan` content |
| S01/10.1 | S01-B10 | S01-B10 | Build the `mobile_plan` variant form |
| S01/10.2 | S01-B10 | S01-B10 | Add task-type selection to task creation and register the form |
| S01/10.3 | S01-B10 | S01-B10 | Add the header counts and the unsaved-changes guard |
| S01/10.4 | S01-B10 | S01-B10 | Record the manual checks for this batch |
| S01/11.1 | S01-B11 | S01-B11.min, S01-B11.full | Run the module checks and the Minimum V1 fallback |
| S01/11.2 | S01-B11 | S01-B11.min, S01-B11.full | Write the module's demo checklist section and known gaps |
| S02/1.1 | S02-B01 | S02-B01 | Define the participant model, constraints and migration |
| S02/1.2 | S02-B01 | S02-B01 | Implement server-side code generation |
| S02/2.1 | S02-B02 | S02-B02 | Define errors, the preview endpoint and the Experiments call seam |
| S02/2.2 | S02-B02 | S02-B02 | Implement the single assignment writer with the three-state precondition |
| S02/2.3 | S02-B02 | S02-B02 | Classify write outcomes and test lost connections |
| S02/2.4 | S02-B02 | S02-B02 | Implement unassignment, the overview endpoint and the route area |
| S02/2.5 | S02-B02 | S02-B02 | Prove the concurrent assignment races |
| S02/3.1 | S02-B03 | S02-B03 | Implement creation with the experiment-scoped request identifier |
| S02/3.2 | S02-B03 | S02-B03 | Implement the optional assignment step of a combined creation |
| S02/4.1 | S02-B04 | S02-B04 | Implement the credential |
| S02/4.2 | S02-B04 | S02-B04 | Implement `resolve_entry`, `identify_participant` and `get_assignment` |
| S02/4.3 | S02-B04 | S02-B04 | Implement `lock_assignment` in its own transaction |
| S02/4.4 | S02-B04 | S02-B04 | Prove the lock against competing researcher actions |
| S02/4.5 | S02-B04 | S02-B04 | Implement `list_participants` |
| S02/5.1 | S02-B05 | S02-B05 | Register the tab route and build the roster |
| S02/5.2 | S02-B05 | S02-B05 | Add the API wrappers, Hebrew messages and shell revalidation |
| S02/5.3 | S02-B05 | S02-B05 | Record the manual checks for this batch |
| S02/6.1 | S02-B06 | S02-B06 | Build the path choice list and the preview fetch |
| S02/6.2 | S02-B06 | S02-B06 | Build the freeze warning and the confirmation flow |
| S02/6.3 | S02-B06 | S02-B06 | Record the manual checks for this batch |
| S02/7.1 | S02-B07 | S02-B07 | Build the creation dialog and its submission lifecycle |
| S02/7.2 | S02-B07 | S02-B07 | Add the pending-creation metadata and its fallback |
| S02/7.3 | S02-B07 | S02-B07 | Record the manual checks for this batch |
| S02/8.1 | S02-B08 | S02-B08 | Add the code copy button, code search and clickable summary |
| S02/8.2 | S02-B08 | S02-B08 | Add the path filter, URL-held filters and create-another |
| S02/9.1 | S02-B09 | S02-B09.min, S02-B09.full | Provide the idempotent synthetic seed |
| S02/9.2 | S02-B09 | S02-B09.min, S02-B09.full | Run the module checks and the Minimum V1 fallback |
| S02/9.3 | S02-B09 | S02-B09.min, S02-B09.full | Write the module's demo checklist section and known gaps |
| S03/1.1 | S03-B01 | S03-B01 | Define the models and migration |
| S03/1.2 | S03-B01 | S03-B01 | Add the state and timing constraints and test them with raw SQL |
| S03/1.3 | S03-B01 | S03-B01 | Provide the DTOs and the contract-conforming fakes |
| S03/2.1 | S03-B02 | S03-B02 | Implement `POST /entry` and per-request identification |
| S03/2.2 | S03-B02 | S03-B02 | Implement `GET /session` and the stage model |
| S03/3.1 | S03-B03 | S03-B03 | Implement the first start: lock, load the path and create the rows |
| S03/3.2 | S03-B03 | S03-B03 | Implement the start and resume of the current activity with stale-request protection |
| S03/3.3 | S03-B03 | S03-B03 | Expose the condition data in the activity payload by release scope |
| S03/4.1 | S03-B04 | S03-B04 | Implement the idempotency classification and the submission request handling |
| S03/4.2 | S03-B04 | S03-B04 | Implement the all-or-nothing confirmation with timing and the session finish |
| S03/4.3 | S03-B04 | S03-B04 | Implement idempotent retry and lost-response handling |
| S03/4.4 | S03-B04 | S03-B04 | Prove the concurrency outcomes on PostgreSQL |
| S03/5.1 | S03-B05 | S03-B05 | Implement verified resolution of a failed or uncertain confirmation |
| S03/5.2 | S03-B05 | S03-B05 | Implement the single `transition()` function and the timing obligations of every state |
| S03/5.3 | S03-B05 | S03-B05 | Implement the retained-output write path and late-submission rejection |
| S03/6.1 | S03-B06 | S03-B06 | Implement `list_submissions` |
| S03/6.2 | S03-B06 | S03-B06 | Implement `get_progress` with the known-participant check and the measurement indicator |
| S03/7.1 | S03-B07 | S03-B07 | Build the entry page, the credential storage and the session hook |
| S03/7.2 | S03-B07 | S03-B07 | Build the activity page, answer editor and submission handling |
| S03/7.3 | S03-B07 | S03-B07 | Build the finished and blocked pages and the completion message |
| S03/7.4 | S03-B07 | S03-B07 | Record the manual checks for this batch |
| S03/8.1 | S03-B08 | S03-B08 | Replace the fakes and run the contract conformance suite |
| S03/8.2 | S03-B08 | S03-B08 | Run the Minimum V1 end-to-end flow and the module checks |
| S03/9.1 | S03-B09 | S03-B09 | Build `PlanCatalogView` and the type-selected content view |
| S03/9.2 | S03-B09 | S03-B09 | Keep the dialog local, accessible and failure-safe |
| S03/9.3 | S03-B09 | S03-B09 | Record the manual checks for this batch |
| S03/10.1 | S03-B10 | S03-B10 | Implement `get_activity_context` |
| S03/10.2 | S03-B10 | S03-B10 | Build `ChatHost` and the availability rule |
| S03/10.3 | S03-B10 | S03-B10 | Check layout parity and condition equivalence |
| S03/11.1 | S03-B11 | S03-B11 | Run the module checks for Full V1 |
| S03/11.2 | S03-B11 | S03-B11 | Write the module's demo checklist section and known gaps |
| S04/1.1 | S04-B01 | S04-B01 | Define the model, constraints and migration |
| S04/1.2 | S04-B01 | S04-B01 | Provide the errors, gateways and contract-conforming fakes |
| S04/2.1 | S04-B02 | S04-B02 | Compose the router by release scope |
| S04/2.2 | S04-B02 | S04-B02 | Implement `ActivityAuthorizer` as a route dependency |
| S04/2.3 | S04-B02 | S04-B02 | Implement error mapping, the technical-failure response and operational logging |
| S04/3.1 | S04-B03 | S04-B03 | Implement the `MockResponseSource` interface and the scripted source |
| S04/3.2 | S04-B03 | S04-B03 | Implement request validation for the send route |
| S04/3.3 | S04-B03 | S04-B03 | Implement the atomic chat turn and replay |
| S04/3.4 | S04-B03 | S04-B03 | Enforce authorization and exact behavior on retries |
| S04/3.5 | S04-B03 | S04-B03 | Prove concurrency and uncertain outcomes on PostgreSQL |
| S04/4.1 | S04-B04 | S04-B04 | Implement `GET /activities/{activity_id}/messages` |
| S04/4.2 | S04-B04 | S04-B04 | Implement `list_interactions` for `monitoring` |
| S04/5.1 | S04-B05 | S04-B05 | Build the component shell, history load and message list |
| S04/5.2 | S04-B05 | S04-B05 | Implement sending, the pending state and validation handling |
| S04/5.3 | S04-B05 | S04-B05 | Implement refusal handling and availability states |
| S04/6.1 | S04-B06 | S04-B06 | Implement retry with the same key and the unknown-outcome message |
| S04/6.2 | S04-B06 | S04-B06 | Implement Discard and the redirect presentation |
| S04/6.3 | S04-B06 | S04-B06 | Add the mock label, the Hebrew text catalog and the accessibility pass |
| S04/7.1 | S04-B07 | S04-B07 | Replace the fakes and run the contract conformance suite |
| S04/7.2 | S04-B07 | S04-B07 | Run the module checks and the Full V1 verification |
| S04/7.3 | S04-B07 | S04-B07 | Write the module's demo checklist section and known gaps |
| S05/1.1 | S05-B01 | S05-B01 | Implement `read_snapshot` |
| S05/1.2 | S05-B01 | S05-B01 | Implement the gateways, read outcomes and the capability profile |
| S05/2.1 | S05-B02 | S05-B02 | Implement scope, binding and the Full Configuration Match |
| S05/2.2 | S05-B02 | S05-B02 | Implement the withholding rules for unmatched and out-of-scope records |
| S05/2.3 | S05-B02 | S05-B02 | Implement the confirmed and planned counts |
| S05/3.1 | S05-B03 | S05-B03 | Implement the participation display state |
| S05/3.2 | S05-B03 | S05-B03 | Implement the status summary and read-time derivation |
| S05/3.3 | S05-B03 | S05-B03 | Implement the occurrence status, timing and permission view models |
| S05/4.1 | S05-B04 | S05-B04 | Implement the overview load |
| S05/4.2 | S05-B04 | S05-B04 | Implement the participant detail load |
| S05/4.3 | S05-B04 | S05-B04 | Implement the freshness fields, the researcher route area and the Hebrew message classes |
| S05/5.1 | S05-B05 | S05-B05 | Register the tab, build the layout and the list with its four fields |
| S05/5.2 | S05-B05 | S05-B05 | Build the status cards and the Hebrew state labels |
| S05/5.3 | S05-B05 | S05-B05 | Build the freshness behavior: refresh, retained load and partial failure |
| S05/5.4 | S05-B05 | S05-B05 | Build the loading, empty, error and stale states, the accessibility and the manual checks |
| S05/6.1 | S05-B06 | S05-B06 | Build the occurrence list and the detail sections |
| S05/6.2 | S05-B06 | S05-B06 | Build output and timing presentation |
| S05/6.3 | S05-B06 | S05-B06 | Build the direct-link and navigation behavior and the manual checks |
| S05/7.1 | S05-B07 | S05-B07 | Implement the history load |
| S05/7.2 | S05-B07 | S05-B07 | Implement the pairing and the missing-response statements |
| S05/7.3 | S05-B07 | S05-B07 | Build the history presentation |
| S05/8.1 | S05-B08 | S05-B08.min | Run the Minimum V1 integration checkpoint |
| S05/8.2 | S05-B08 | S05-B08.full | Run the Full V1 acceptance gate and write the demo checklist section |

## Appendix B. Source documents and review baseline

- `docs/release-scope.md`: Minimum V1 and Full V1 scope, the deferral list, and the V1 verification list.
- `docs/open-decisions.md`: XD-1 to XD-14 and the list of what stays undecided after the designs.
- `contracts/README.md` and the six contracts: ownership, approval, hash and synchronization rules.
- `.kiro/steering/*.md` and `AGENTS.md`: product, research guardrails, technology, structure, workflow and UI rules.
- `.kiro/specs/<spec>/requirements.md`, `design.md`, `tasks.md`, `contract-state.json` for the five specs.
- PR #16 review of `yali4343`: engineering direction supported, six corrections, approval at `69d3837`. No contract, hash, authorization or delegation approved.
- PR #17 review of `yali4343`: five task plans supported, six targeted points addressed at `2d0f844`, approval for planning only. Required in this plan: explicit prerequisites, seed ordering, real participant flow for acceptance, an independent Minimum V1 profile, and the resolved submission and chat dependency ordering.
