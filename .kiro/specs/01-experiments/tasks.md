# Implementation Plan: Spec 01, Experiments

**Status:** Draft task plan for Full V1, written by Maor. Provisional. It authorizes no implementation. Nothing here is marked done, and no check listed here has been run.

Implementation owner: Maor. Source documents: `requirements.md` and `design.md` of this spec, `docs/release-scope.md`, `docs/open-decisions.md` and the contracts `experiment-definition-access` and `shared-conventions`. Criterion numbers in `_Requirements:_` lines are the local numbers of this spec's `requirements.md`. `_Design:_` lines cite sections, shared decisions (U-n) and correctness properties (P-n) of this spec's `design.md`.

## How to read this plan

- Each numbered parent task is one batch. The batch number is stable, so the integration plan can cite it as "Spec 01, Batch 4".
- A batch is implemented only after the developer authorizes it, and work stops at the end of the batch for developer approval (`development-workflow.md`). Subtasks are the steps inside one batch.
- Every subtask names its checks. A batch is complete only when all its subtasks pass those checks, the common gates below hold and the batch's completion criteria are observed. Do not tick a task without that evidence.

## Common gates for every batch

- **Authorization.** `python scripts/contract_sync.py check --require-agreed` must report this spec as synchronized with every tracked contract `Agreed` before a batch is authorized for implementation. When this plan was drafted all contracts were Provisional. They are now `Agreed` (2026-12-22). No batch is authorized until a developer records the reviewed hashes and the check reports this spec as synchronized. The tracked contracts are `experiment-definition-access` and `shared-conventions`.
- **Checks.** Backend: Ruff, pytest against real PostgreSQL with synthetic fixtures and the injectable clock, no live LLM. Frontend: ESLint, Prettier, the TypeScript compiler, and Vitest and React Testing Library only where the batch lists them. Report actual commands and results, and never report an unrun check as passed.
- **Schema and API artifacts.** A batch that changes models or migrations proves a clean apply and a single Alembic head. A batch that changes the HTTP API regenerates the TypeScript types with the shared `gen:api` command in the same change and passes the drift check.
- **Review.** Mandatory peer review applies to Batches 1, 2, 4, 5 and 6 (schema and migrations, the write gateway and persistence, consistent reads, the freeze and the shared service interface). Other batches follow the independent-merge rule only when they stay inside this module and no uncertainty remains.
- **Documentation.** Update affected documentation, run `npm run lint:md` on changed Markdown files, and record known gaps and actual test results.
- **Data.** Synthetic data only. No real participant data and no real company or offer content in seeds or tests.

## Shared foundation prerequisites

These are provided once by the coordinated shared-foundation batch that the future integration plan schedules. Spec 01 adopts them and does not build them. Where a Spec 01 batch needs one, it lists it as a prerequisite.

| Capability | Needed by | Note |
| --- | --- | --- |
| Backend skeleton: `main.py`, `core/config`, `core/database`, injectable clock `core/clock`, `db_models.py` central registration | Batch 1 onward | The clock is used for every timestamp (criterion 17.3) |
| Alembic setup with a single-head check in CI | Batch 1 | Spec 01's initial migration is merged inside the coordinated initial-models batch |
| Shared UUID type alias (U-16, `shared-conventions` open decision 1) | Batch 1 | Approval of the identifier type is a gate before the schema is merged |
| pytest fixtures for real PostgreSQL, synthetic data and the clock | Batch 1 onward | |
| Shared `Session` dependency and the researcher route area `/api/v1/researcher/...` (XD-13, D6) | Batch 2 onward | |
| Shared API access layer in `frontend/src/shared/api`, generated types and the `gen:api` drift check | Batch 7 onward | Features do not implement their own request or error handling |
| MUI theme with Hebrew RTL, Heebo font and the shared theme tokens | Batch 7 onward | |
| `app/` role routing that composes the experiments routes | Batch 7 onward | |
| Shared seed and reset commands with a fixed module order (U-20) | Batch 6 onward | Spec 01 provides its idempotent seed function. The command itself belongs to the foundation |
| Shared `release_scope` setting, default `minimum` | None | Spec 01 behaves identically in Minimum and Full V1. It is listed only because the mobile-plan batches are Full V1 deliverables |

## Scope and fallback

- **Target:** Full V1. Batches 1 to 8 and Task 11.1 deliver the Minimum V1 spine (design tier P0): experiments, tasks, `plain_text` variants, conditions, paths, assignability, preview and commit, reads under a reference, labels and the researcher screens. This set is the official Minimum V1 fallback and does not depend on `mobile_plan`.
- **Mandatory Full V1 additions:** Batches 9 and 10 (the `mobile_plan` task type and its authoring form). The interactive mobile-plan task is mandatory and is never optional. Under time pressure the mocked chat and its history keep priority, and the polish items of Batch 10 are trimmed before the task itself (`docs/release-scope.md`).
- **Not planned here:** path duplication, the path comparison matrix and the optimistic `version` edit guard (design tier P2, RC-8 to RC-10). They have no requirement text and need one before they could be planned. Also excluded: experiment duplication or deletion, deleting tasks and variants, unfreezing, researcher login and authorization, configurable welcome or closing content, questionnaires, evaluation, export and real LLM work (`Deferred Scope` of the requirements, V2).
- **Known gaps to report, not close:** no researcher authorization in V1 (D6, XD-13). A frozen experiment is never editable (D2, D7).

## External dependencies

| Dependency | Provider and contract | Needed by | Work that can proceed alone |
| --- | --- | --- | --- |
| Assignment write that calls `commit_assignment` inside one `participants` transaction, and the freeze warning built from one preview | Spec 02, Batches 2 and 3 for the assignment writer and creation, and Batch 6 for the freeze-warning dialog (`participants`), contract `experiment-definition-access` and `shared-conventions` decision 9 | Real integration at the joint checkpoint after Batch 5 | Batches 1 to 5 use a harness transaction that stands in for `participants` (design P1 and the commit tests). Real integration is not demonstrated until Spec 02 adopts the operations |
| Runtime reading the path and the variant content under a `definition_ref`, and presenting each task type | Spec 03, Batch 3 for the start sequence and Batch 8 for the integration checkpoint, and Batch 9 for the `mobile_plan` presentation (`runtime`), contract `experiment-definition-access` | Real integration at Spec 03, Batch 8 after Batch 6 and, for `mobile_plan`, at Spec 03, Batch 9 after Batch 9 | Batches 6 and 9 are tested against the contract with DTO-level tests. No Runtime code is needed |
| Monitoring reading the execution path and labels | Spec 05, Batches 1 and 8 (`monitoring`), contract `experiment-definition-access` (`monitoring` is an allowed caller of `get_execution_path`, XD-3) | Real integration at Spec 05, Batch 8, after Batch 6 | The operation exists and is tested. Spec 05 keeps its fallback for a failed read |
| Tab routes for Participants and Monitoring inside the experiment shell, and the shell revalidation after an assignment | Spec 02, Batches 5 and 6, and Spec 05, Batch 5 (U-13, RC-13) | After Batch 7 | The shell works with the experiments tabs alone. Spec 02 adds the revalidate call in its own UI batch |
| Shared seed command, reset command and `gen:api` | Shared foundation | Batch 6 for the seed hook, every API batch for `gen:api` | Local fixtures and the local OpenAPI export stand in until the foundation merges |

## Decisions and approvals that affect these tasks

| ID | Decision | Affected tasks | Needed before | What can proceed meanwhile |
| --- | --- | --- | --- | --- |
| U-1 and D13 | `definition_ref` mechanism (nullable unique value set at the freeze) | 1.1, 1.2, 5.2 | Batch 1 merges. Peer review (contract open decision 1 is resolved) | Design and local branch work |
| U-16 | Identifier type (UUID alias) | 1.1 | Batch 1 merges | Local work against the alias |
| XD-1, U-2 | Preview, whole-definition confirmation, commit and the per-operation transaction boundary | 5.1 to 5.4 | Carried by the Agreed contracts (2026-12-22) | Batches 1 to 4 |
| U-21 | Retryable `ExperimentBusy` for the preview, the check and the researcher detail | 4.1, 4.2, 5.1 | Carried by the Agreed contract (2026-12-22) | Batches 1 to 3 |
| XD-3 | `monitoring` may call `get_execution_path` | 6.1 | Carried by the Agreed contract (2026-12-22) | The operation itself |
| U-5, U-6, C-1, C-2 | Typed content, `mobile_plan` completeness rule and the contract output shape | 9.1 to 9.3, 10.1 | Interface carried by the Agreed contract. The completeness rule is reviewed in Batch 9 | Batches 1 to 8 |
| U-12 | Error shape and the closed set of codes | 2.1, 7.1 | Batch 2 is authorized | |
| U-13, XD-13 | Researcher route area, tab convention and shell refresh | 7.2 | Batch 7 is authorized | |
| U-14 | Hebrew display names of the two conditions, needing research wording confirmation | 2.3 | Before the demo. Seeded names use the design's proposal until confirmed | Implementation with the proposed names |
| U-15, U-18 | Text length limits and the lock timeout | 2.2, 2.6, 9.2 | Peer review of the schema | Values from the design are used as defaults |
| XD-5 | Timing semantics | None | Not applicable. This spec records no timing | Not applicable |

Concrete task content and wording of any real stimulus need research approval before real use. The seeds are fictional.

## Tasks

- [x] 1. Batch 1: Definition schema, constraints and migration
  - Deliverable: the module's persistent model for experiments, conditions, tasks, task variants, paths and activities, with the database constraints that enforce same-experiment references, name uniqueness, the two-condition rule and the frozen-with-reference rule, plus the Alembic migration. This is the module's part of the coordinated shared-foundation initial-models batch and is merged jointly with it.
  - Prerequisites: foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. U-1 and U-16 are carried by the Agreed contracts.
  - Verification: migration applies on an empty database with exactly one head. Raw-SQL constraint tests pass on real PostgreSQL.
  - Completion: observable in a new session. Each invalid raw insert is rejected by the database, and each valid insert is accepted.
  - Stop point: report and wait for approval. Peer review is mandatory (schema, migration, `definition_ref`).
  - [x] 1.1 Define the SQLAlchemy models in `experiments/models.py` and register them in `db_models.py`
    - Entities: `experiments` (`revision`, `frozen_at`, nullable unique `definition_ref`), `conditions`, `tasks` (`task_type`, `name_key`), `task_variants` (typed `content` JSONB, `instructions`, `scenario`), `execution_paths`, `activities` (`position`, nullable variant and condition). Every entity carries `created_at` and `updated_at` as `timestamptz` UTC set from the injectable clock, and the redundant `experiment_id` column on variants and activities.
    - The models hold definition data only. No participant identifier, participant-generated content, execution record, chat response, model name or time limit is stored.
    - _Requirements: 1.5, 5.3, 6.4, 6.5, 6.7, 7.3, 8.7, 11.1, 17.3, 17.5_
    - _Design: Data models, Entity relationships, Definition reference (U-1), Shared UUID alias (U-16)_
  - [x] 1.2 Add the constraints and cover them with raw-SQL tests
    - Composite foreign keys from activities to path, variant and condition of the same experiment, and from variants to their task. Unique `name_key` for tasks and paths per experiment and for variants per task. The condition `CHECK` constraints (key in `ai`, `no_ai`, flag equal to key, one row per key). `CHECK` that `frozen_at` and `definition_ref` are both null or both set. Deferrable unique `(path_id, position)` with `position >= 1`. Task type has no `CHECK`.
    - Tests on real PostgreSQL: an activity pointing at another experiment's variant or condition is rejected (edge case E10, P11). Duplicate names that differ only in case, whitespace or Unicode normalization are rejected, and the same variant name in two tasks is accepted (P12). A third condition, a duplicate key and a mismatched flag are rejected (P20). A reorder inside one transaction does not collide. An experiment row with only one of `frozen_at` and `definition_ref` is rejected.
    - _Requirements: 5.5, 6.9, 6.10, 7.1, 8.2, 8.7, 8.8_
    - _Design: Constraints, P11, P12, P20_
  - [x] 1.3 Create the Alembic migration and prove it
    - One reviewed migration for the tables above with the explicit PostgreSQL types, registered once through `db_models.py`. Rebase on the latest `main` migration head before merge.
    - Tests and checks: apply on an empty database, check exactly one head, and downgrade and upgrade on a development database only.
    - _Design: Migrations and seed data_

- [x] 2. Batch 2: Authoring gateway and definition management for experiments, tasks and `plain_text` variants
  - Deliverable: the researcher HTTP API under `/api/v1/researcher` to create, list, rename, edit and read the parts of an experiment other than paths, with one write gateway that serializes edits, rejects every edit on a frozen experiment and commits before it answers.
  - Prerequisites: Batch 1 merged. The shared `Session` dependency and the researcher route area. Contract approval of U-12 for the error shape.
  - Verification: unit tests for validation and the registry. Integration tests on real PostgreSQL for the gateway, uniqueness races and the frozen rejection. A test that iterates every mutating router function.
  - Completion: through the API a researcher can create an experiment with its two conditions, add tasks and `plain_text` variants, and every invalid input is rejected with a field-specific 422 and nothing persisted.
  - Stop point: report and wait for approval. Peer review is mandatory (persistence, the write gateway).
  - [x] 2.1 Define domain exceptions and their single HTTP mapping
    - `errors.py` with the exceptions named in the design, a closed set of upper-snake-case `detail.code` values for non-validation errors, and the standard FastAPI 422 list shape for validation. Validation errors carry the field and a stable `type` such as `duplicate_name`.
    - Test: every exception class has exactly one mapping, and `ExperimentFrozen` maps to 409 `EXPERIMENT_FROZEN`.
    - _Requirements: 1.3, 4.6_
    - _Design: Error handling, U-12_
  - [x] 2.2 Implement the `editable_experiment` write gateway
    - Behavior: set the lock timeout, lock the experiment row `FOR UPDATE` with `populate_existing`, raise `ExperimentNotFound`, raise `ExperimentFrozen` before any service-level validation, run the change, increase `revision`, set `updated_at` from the clock and flush. Each route commits explicitly as its last step before it builds the response. A lock timeout maps to the retryable `EXPERIMENT_BUSY`.
    - Tests: every definition-editing function and route goes through the gateway, found by iterating the router's mutating routes so a new route cannot be missed (P3). A frozen experiment, set directly in the fixture, rejects each with no change to any row, `revision` or `updated_at`. A session that fails on commit yields an error response and unchanged stored data (P21). Experiments that are not frozen stay editable while another is frozen. An edit never changes `definition_ref` or `frozen_at`.
    - _Requirements: 3.1, 3.2, 4.6, 4.7, 4.9, 17.3_
    - _Design: Two writers of the experiment row, P3, P21_
  - [x] 2.3 Implement experiment creation, listing and rename
    - Creation inserts the experiment and both condition rows in one transaction with the Hebrew display names and flags, and is the only code that inserts a condition. The list returns identifier, name and the frozen flag, ordered deterministically, and is empty before the first creation. A draft with no tasks, variants or paths is valid. No duplication or deletion endpoint exists.
    - Tests: a blank or whitespace-only name is rejected with a field-specific error (edge case E1). The first creation moves the list from empty to one item (E18). The two conditions exist with `ai_access_allowed` true and false (P20). The router exposes no duplicate or delete route.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 7.1_
    - _Design: Data models, P20_
  - [x] 2.4 Implement task creation and editing
    - A task has a non-blank name, an optional researcher-facing description and a `task_type` that is fixed at creation (V1 value `plain_text` until Batch 9). Name uniqueness is enforced through the `name_key` constraint, and an `IntegrityError` on it becomes a field-specific Validation Error. No application logic depends on a particular study scenario.
    - Tests: duplicates that differ in case or surrounding whitespace are rejected (E17). A concurrent create race ends with exactly one task. `task_type` cannot change on edit (P16). The description is stored apart from variant content.
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6_
    - _Design: Researcher HTTP resources, P12, P16_
  - [x] 2.5 Implement `plain_text` variant creation and editing through the task-type registry
    - A variant has a non-blank name, instructions, an optional scenario and optional `source_materials` held in typed content with `task_type` and `schema_version`. Text is stored exactly as entered. The variant holds no condition, response type, file-upload setting or time limit. A variant with blank instructions is saved as a draft. Several variants per task are allowed, and the same name is allowed in different tasks. Missing optional fields are never an issue.
    - Tests: round trip of Hebrew, mixed-direction text, line breaks and markup-like characters, unchanged (P13, edge case E14). Blank instructions are accepted as a draft and `missing_fields` names `instructions` (P14). Unknown keys in content are rejected. Content whose type differs from the task's type is a Validation Error.
    - _Requirements: 6.1, 6.2, 6.3, 6.5, 6.6, 6.7, 6.8, 6.9, 6.10, 6.11_
    - _Design: Task content DTO, Task-type registry, P13, P14_
  - [x] 2.6 Enforce input limits and the logging rule
    - Maximum lengths for every text field, as listed in the design and confirmed in peer review. Text of exactly the maximum is accepted and longer text is rejected with a Validation Error. Operational logs hold ids, codes and counts and never names, instructions, scenario or any variant content.
    - Tests: boundary tests per field (maximum accepted, maximum plus one rejected). A log-capture test over every error path asserts that no researcher-entered text appears.
    - _Requirements: 17.1, 17.4_
    - _Design: Task content DTO notes, Error handling, U-15_

- [x] 3. Batch 3: Execution paths, activities and the path rules
  - Deliverable: researcher creation and editing of linear paths and their activities with an atomic replace-style save, and the pure rule function that decides assignability and builds the validation report.
  - Prerequisites: Batch 2 merged.
  - Verification: unit tests over a generated grid of snapshots for the rules. Integration tests on real PostgreSQL for the path save, including a forced mid-save failure.
  - Completion: a saved path returns its report. A path is assignable if and only if its report is empty, and a failed save leaves the stored path as it was.
  - Stop point: report and wait for approval.
  - [x] 3.1 Implement `path_rules.evaluate_path` as a pure function
    - Rules R1 to R5 over an in-memory snapshot, with the report ordered by position and code precedence, the single reason code chosen by the fixed precedence `PATH_HAS_NO_ACTIVITIES`, `REFERENCE_INVALID`, `ACTIVITY_VARIANT_NOT_SELECTED`, `ACTIVITY_CONDITION_NOT_SELECTED`, `VARIANT_CONTENT_INCOMPLETE`, and `assignable` defined as an empty report. Issues carry `activity_id` and position for activity-level codes. The function runs no queries and has no publish step.
    - Tests: every rule and every precedence pair. Several issues at once. The equivalence "assignable if and only if the report is empty" over a generated grid (P7). The same code on repeated evaluation (P8). `REFERENCE_INVALID` on hand-built snapshots, because the database rejects it for stored data. Evaluation of one path does not depend on other paths of the experiment.
    - _Requirements: 9.4, 9.5, 9.6, 9.7, 9.8, 9.9, 9.10, 9.12, 9.13, 10.2, 10.3, 10.4_
    - _Design: Path rules, P7, P8_
  - [x] 3.2 Implement path creation and renaming
    - A new path is empty and linear. Names are unique within the experiment after trimming and case folding. The path belongs to the gateway of Batch 2, so a frozen experiment rejects it.
    - Tests: duplicate and case-variant names rejected, a blank name rejected, frozen rejection.
    - _Requirements: 8.1, 8.2_
    - _Design: Researcher HTTP resources_
  - [x] 3.3 Implement the replace-style path save
    - `PUT /paths/{id}` takes the name and the whole ordered activity list. An item with an existing `activity_id` keeps it, a new item receives one, an absent item is removed, and positions become 1 to n from the array order. Variant and condition selections are optional, so drafts save. Unknown or duplicated `activity_id` and references to another experiment are Validation Errors that persist nothing. One variant may appear several times in a path and in several paths, with any condition. The save is one transaction. There is no automatic generation, balancing or randomization endpoint, and activities have no type other than task.
    - Tests: add, remove and reorder with kept ids and consecutive positions, and no `activity_id` shared between paths (P10). Removing the last activity leaves a saved, non-assignable path (E4). An edit that makes an assignable path not assignable is accepted (E5). A crafted cross-experiment reference is rejected by the service and by direct SQL (E10). A forced failure part way leaves the previous order (E15). The OpenAPI document has no generation route.
    - _Requirements: 3.3, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 8.9, 8.10, 8.11, 17.2_
    - _Design: Path save semantics, P10, P11_
  - [x] 3.4 Return the path's validation report from the save
    - The response of a path save carries the path and its report, computed in the same locked pass as the save through `evaluate_path`, so the report equals what the save stored. An incomplete variant used by the path is reported with the position of every affected activity.
    - Tests: a variant with blank instructions makes every using path non-assignable with each affected activity listed (E3). All issues of a multi-issue path are listed (E20).
    - _Requirements: 6.8, 10.1, 10.2_
    - _Design: Key data flows, Researcher edit_

- [x] 4. Batch 4: Consistent definition reads and the researcher detail
  - Deliverable: the shared read algorithm that returns one consistent snapshot of a mutable definition, and the researcher experiment detail built from it.
  - Prerequisites: Batch 3 merged. The retryable `ExperimentBusy` (U-21) is carried by the Agreed contract.
  - Verification: the deterministic concurrency tests on real PostgreSQL with separate sessions and no sleeps.
  - Completion: the detail endpoint returns every part of one state, and a write that lands between its queries never produces a mixed result.
  - Stop point: report and wait for approval. Peer review is mandatory (consistent reads feed freeze and confirmation).
  - [x] 4.1 Implement `definition.read_definition` with the pair check and bounded retry
    - Behavior: read the experiment row's `revision`, `frozen_at`, `name` and `updated_at` with a column-only query, load conditions, tasks, variants, paths and activities as plain columns into frozen dataclasses, read the pair again, accept only on equal pairs, retry up to three attempts and then raise `ExperimentBusy` with no data. Seven statements per attempt regardless of the number of paths. A missing experiment raises `ExperimentNotFound` at once. A snapshot without both conditions raises `StoredDefinitionInvalid`. Order is by `(created_at, id)` and by position.
    - Tests (P22, P6, P23) with a test-only statement listener and two sessions: a variant and an activity committed together between loads gives no spurious `REFERENCE_INVALID`. A freeze that does not change `revision` forces one retry and reports `frozen` true with the unchanged confirmation. A stale identity map does not leak into a read or a retry. Three discarded attempts raise `ExperimentBusy` with at most 21 statements. A rename between reads is never mixed with old content. The statement count is seven for 1 path and for 50 paths. Equal `created_at` values give a stable order. A writer started during a locked pass waits.
    - _Requirements: 2.3, 2.4, 10.3, 18.1_
    - _Design: Consistent reads of a mutable definition, P22, P23, U-21_
  - [x] 4.2 Implement the researcher list and detail endpoints
    - `GET /experiments/{id}` returns name, `updated_at`, conditions, tasks with variants and `missing_fields`, paths with activities in position order, each path's `assignable` flag and issues, and the path counts, all from one snapshot. It never returns `definition_ref` or the confirmation. `EXPERIMENT_BUSY` is a 409 with no partial body. An unknown experiment is a 404.
    - Tests: the detail of a seeded experiment has the report of each path (2.4). An unknown experiment gives the named not-found error (2.5). The route returns no `definition_ref`. A draft with no paths is viewable (E2). The report in the detail equals the report from the path save for the same state.
    - _Requirements: 2.3, 2.4, 2.5, 10.1, 10.3_
    - _Design: Researcher HTTP resources, GET /experiments/{id}_

- [ ] 5. Batch 5: Assignment preview, assignability check and atomic commit with freeze
  - Deliverable: the three service functions through which Participants previews, checks and commits an assignment, with the freeze applied inside the caller's transaction and never undone by this module.
  - Prerequisites: Batch 4 merged. The Agreed contracts carry XD-1 and U-2. A `participants` stand-in transaction for tests.
  - Verification: the transaction-boundary and concurrency suites on real PostgreSQL, including lost-connection cases.
  - Completion: a new session sees the freeze and the stand-in assignment together or neither, repeated commits return one reference, and no edit succeeds after the freeze.
  - Stop point: report and wait for approval. Peer review is mandatory (shared contract and the persistence of the freeze). Spec 02 adoption is a joint checkpoint for the integration plan.
  - [ ] 5.1 Implement `check_path_assignable` and `get_assignment_preview`
    - Check: evaluates the current stored path, returns `assignable` with the `experiment_id` or exactly one reason code, issues no reference, changes nothing, still works on a frozen experiment and raises `PathNotFound` for an unknown path. Preview: one snapshot with `experiment_id`, `frozen`, `confirmation`, and per path in `(created_at, id)` order the `path_id`, `path_name`, `assignable` and every issue. The confirmation is `<experiment_id>:<revision>` of the accepted snapshot. Both raise `ExperimentBusy` and `ExperimentNotFound` as the design states. The preview issues the same reasons as the researcher report.
    - Tests: reason code per rule and one code for several issues (E20). Another path stays assignable while one is not. Repeated evaluation returns the same code. Preview and check change no stored data, `revision` or `updated_at` (P9). The preview carries `path_name`, and a rename changes the confirmation. A change in a path other than the selected one changes the confirmation (E23). The preview names every issue and equals the researcher report for the same snapshot (P7). The data suffices for the freeze warning, so Spec 02 needs no other read (see the dependency on Spec 02).
    - _Requirements: 4.11, 9.1, 9.2, 9.3, 9.11, 9.14, 9.15, 18.1, 18.2, 18.3, 18.4, 18.5, 18.6_
    - _Design: Cross-module service interface, Confirmation, P6, P7, P9_
  - [ ] 5.2 Implement `commit_assignment`
    - Checks in the contract's order: the path exists, belongs to the expected experiment, lock the experiment row and load one snapshot, evaluate the path, then the confirmation rules. Not frozen needs a matching confirmation, then it sets `frozen_at` from the clock and generates `definition_ref`. Frozen accepts a missing or equal confirmation without writing and returns the existing reference, and rejects a different confirmation as stale. A rejected commit writes nothing. The function never calls `commit`, `rollback` or `close` on the received `Session`, never returns a confirmation as a reference or the reverse, and no function unfreezes.
    - Tests: each rejection (`PathNotFound`, `PathNotInExperiment`, `PathNotAssignable` with each reason code, `ConfirmationRequired`, `ConfirmationStale`) leaves the experiment as it was. Precedence follows P5: a stale confirmation with a broken path reports `PathNotAssignable`. A frozen experiment with a stale confirmation writes nothing. A repeated commit returns the same reference (E24). A commit for a path of another experiment freezes nothing (E25). The freeze leaves `revision` and the confirmation unchanged (P6). Once set, `frozen_at` and `definition_ref` never change (P2). A wrapper on the `Session` records that none of the three session-ending calls occurred.
    - _Requirements: 4.1, 4.2, 4.3, 4.5, 4.12, 4.13, 4.14, 4.15, 4.16, 4.17_
    - _Design: Assignment commit in one transaction, Confirmation, Definition reference, P1, P2, P5, P6_
  - [ ] 5.3 Prove the transaction boundary with a `participants` stand-in
    - A test harness plays the short `participants` transaction: lock a harness participant row, call `commit_assignment` with its `Session`, write a harness assignment row, commit.
    - Tests (P1), each verified from a new session: before the harness commits, the experiment is not frozen. After it commits, the freeze and the assignment row are both visible. A forced error in the assignment write, and a rollback reported by the database at `COMMIT`, each leave the experiment not frozen with a null reference and no assignment row, and leave an already frozen experiment frozen with the same reference. A lost connection is tested both before and after the server processes `COMMIT`: the harness reports the unknown outcome, and the new session sees the freeze and the assignment together or neither, never one. A separately committed harness participant survives every failure. The tests that exercise the guarded retry of Spec 02 (`expected_path_id`, `ASSIGNMENT_CHANGED`, `ASSIGNMENT_LOCKED`) belong to Spec 02 and are listed in its tasks.
    - _Requirements: 4.3, 4.4, 4.17_
    - _Design: Assignment commit in one transaction, Transaction boundaries per operation, P1_
  - [ ] 5.4 Prove the concurrency outcomes of edit and commit
    - Two sessions in threads with a barrier: an edit against a commit, two commits, and an edit after the freeze. The outcome is one consistent result, and the content later read under the issued reference equals the content that was evaluated at the commit.
    - Tests: an edit processed before the commit makes the older confirmation stale (E7). A commit processed first rejects the waiting edit with `ExperimentFrozen` (E6). The preview, check and reads stay available on the frozen experiment, and another experiment stays editable (E21). Reads under the reference are identical before and after later failed edits and failed commits (P4).
    - _Requirements: 4.6, 4.7, 4.8, 4.9, 4.10_
    - _Design: Freeze and concurrency, P3, P4, P5, P17_

- [ ] 6. Batch 6: Reads under a definition reference, labels, module boundary and first seed
  - Deliverable: the read functions that Runtime and Monitoring use for a frozen definition, the display labels, tests that fix the module boundary, and the first idempotent synthetic seed.
  - Prerequisites: Batch 5 merged. The shared seed command for the hook-up of the seed.
  - Verification: contract-shape tests, boundary tests and the seed run twice.
  - Completion: a consumer can read the ordered path and the variant content under a reference, nothing returns an ORM object, and the seed leaves one valid experiment on two runs.
  - Stop point: report and wait for approval. Peer review is mandatory (shared service interface).
  - [ ] 6.1 Implement `get_execution_path`
    - Input `path_id` and `definition_ref`. Output `experiment_id` and the activities in ascending position, each with `activity_id`, an explicit `position`, `task_id`, `task_variant_id`, `condition_id` and `ai_access_allowed`, derived only from the activity's condition. Reads take no lock and write nothing. An unknown path raises `PathNotFound`. A reference that does not match the path raises `DefinitionRefNotFound`, and a reference of another experiment never returns an empty success.
    - Tests: order and fields. The same result before and after later failed edits (P4, P23). The flag follows the condition and nothing else. Unknown, mismatched and cross-experiment references raise the named errors (E12, P18). A confirmation string passed as `definition_ref` is rejected, and no returned reference is accepted as a confirmation. `monitoring` is an allowed caller under the Agreed contract and the function behaves the same for it.
    - _Requirements: 4.8, 7.2, 11.2, 11.3, 11.4, 11.5, 12.1, 12.2, 12.3, 12.4, 12.5, 12.6_
    - _Design: Cross-module service interface, Reading under a reference, P4, P15, P18_
  - [ ] 6.2 Implement `get_task_variant_content`
    - Output is the typed `TaskVariantContent` (`instructions`, optional `scenario`, and `content` keyed by `task_type` with `schema_version`) as stored under the reference. For `plain_text` it returns `source_materials` when present. It never returns a Task Description, condition information, an answer type, a time limit or a model setting. `TaskVariantNotFound` and `DefinitionRefNotFound` are raised as named. `StoredContentInvalid` is raised, logged by id only and never returned as partial data. The Agreed contract does not list it, so it crosses the module boundary as an unlisted technical failure of the read, on which consumers do not branch (`shared-conventions.md`, decision 3).
    - Tests: round trip of text exactly as entered. The DTO has no condition or description key (P15). A variant of another experiment or one outside the referenced definition raises the named error. Content that no longer validates raises `StoredContentInvalid` and logs no content.
    - _Requirements: 5.4, 13.1, 13.2, 13.3, 13.4, 13.5_
    - _Design: Task content DTO, P15_
  - [ ] 6.3 Implement `get_definition_labels`
    - Input: optional id lists per kind (experiment, task, variant, condition, path) and an optional `definition_ref`. Output: display names keyed by id only. Unknown ids are omitted without error, and a request with no known id returns an empty result. With a reference, labels are those of that reference.
    - Tests: a mix of known and unknown ids returns only the known (E13). Only names are returned. Labels under a reference equal labels before a later failed edit.
    - _Requirements: 14.1, 14.2, 14.3, 14.4_
    - _Design: Cross-module service interface_
  - [ ] 6.4 Fix the module boundary with tests
    - Static check that `experiments` imports no other module and touches only its own tables (P19). Contract tests that every service function returns DTOs and no ORM object. The only cross-module write is `commit_assignment` (a test lists the write functions). Preview, check and reads leave `revision` and `updated_at` unchanged. The module stores no mock chat response, prepared prompt or model parameter and does not call `ai_interaction`.
    - _Requirements: 7.3, 7.4, 15.1, 15.2, 15.3, 15.4_
    - _Design: Backend layout, P19_
  - [ ] 6.5 Provide the first idempotent synthetic seed for the module
    - `seed.py` creates one experiment through the normal creation path, one `plain_text` task with two fictional variants and two counterbalanced paths that use both conditions. It is the deterministic Minimum V1 seed profile (a fixed experiment label and fixed identifiers), registered with the shared seed command, idempotent on a second run, and separate from the reset. Assigning a participant freezes an experiment definition, so this experiment is never extended with `mobile_plan` content after participants are assigned. The Full V1 content is a separate deterministic profile (Task 9.4). Contains no real company, offer or participant data.
    - Test: running the seed twice leaves one experiment and an assignable path in each path, with the same identifiers and the same `revision` on both runs.
    - _Requirements: 17.6_
    - _Design: Migrations and seed data, U-20_

- [ ] 7. Batch 7: Researcher interface shell, experiment list and task screens
  - Deliverable: the Hebrew right-to-left researcher screens to list experiments and to create, edit and view tasks and `plain_text` variants inside the experiment shell, with centralized Hebrew error messages.
  - Prerequisites: Batches 2 and 4 merged. Shared API layer, generated types, the MUI theme and `app/` routing from the foundation. Approval of the researcher route convention (U-13, XD-13).
  - Verification: ESLint, Prettier, TypeScript, Vitest and React Testing Library for the listed logic, and the manual checks named below.
  - Completion: a researcher can create an experiment and its tasks and variants in the browser, and every failure keeps the entered text.
  - Stop point: report and wait for approval.
  - [ ] 7.1 Implement the experiments API wrappers, error mapper and Hebrew messages
    - Wrappers over `shared/api` only, with no feature-specific request code. A central map from 422 field locations and `detail.code` values to Hebrew messages that name the rejected field or state that the experiment is read-only.
    - Test: the mapper covers every code in the closed set and a 422 with a nested location.
    - _Requirements: 16.1, 16.5_
    - _Design: Researcher interface behavior, Errors, U-12_
  - [ ] 7.2 Build the experiment list and the shell
    - List with name and an editability chip with text and an icon. An empty state and a create action. The shell route owns a loader for the detail, the header renders from loader data, tabs are router links built from child-route `handle` metadata, and any feature can revalidate it. Routes are exported by the feature and composed by `app/`.
    - Tests: with an editable detail rendered, a revalidation that returns a frozen experiment changes the header and turns the editors read-only without clearing unsaved text. The list shows the empty state and the frozen indication.
    - _Requirements: 2.1, 2.2, 16.1, 16.2, 16.8_
    - _Design: Frontend structure, Shell data and refresh (U-13)_
  - [ ] 7.3 Build the tasks tab with task and `plain_text` variant editors
    - Task list, task editor and variant editor with the form registry (`plain_text` form now). Plain-text fields render with line breaks preserved and `dir="auto"`. A failed save keeps the entered data on screen. A frozen experiment renders read-only with no editing controls.
    - Tests: a rejected save keeps the form values and shows the Hebrew field message. Line breaks and Hebrew with Latin text render as text, not markup.
    - _Requirements: 16.2, 16.5, 16.6, 16.7, 16.8_
    - _Design: Frontend structure, Plain text rendering_
  - [ ] 7.4 Record the manual checks for this batch
    - Manual: RTL layout of the shell, keyboard reachability and visible focus on tabs and forms, contrast of the status chip, 200 percent zoom of the experiment screens. Add the results to the Spec 01 part of the demo checklist and state anything not verified.
    - _Requirements: 16.1_
    - _Design: Manual checklist items_

- [ ] 8. Batch 8: Path editor, keyboard ordering and validation report
  - Deliverable: the path screens where a researcher builds linear paths by keyboard or pointer and sees every issue of the path in Hebrew with the affected positions.
  - Prerequisites: Batches 3 and 7 merged.
  - Verification: Vitest and React Testing Library for the list helpers and the report panel, plus manual keyboard-only and zoom checks.
  - Completion: a researcher can build, reorder, save and fix a path using only the keyboard.
  - Stop point: report and wait for approval.
  - [ ] 8.1 Build the path editor with dependent selects and keyboard ordering
    - A row per activity with a task select, a variant select filtered to that task, an AI toggle with visible text mapped to the experiment's two conditions, and move up, move down and remove buttons with position-aware labels. An add button appends a row. Changing the task clears the variant and says so inline. After a move, focus stays on the moved row's button and a polite live region announces the new position. The same variant may be chosen several times. Saving is explicit and a failed save keeps the form.
    - Tests: helper tests for move, remove, dependent filtering and clearing the variant when the task changes. A frozen experiment shows the editor read-only.
    - _Requirements: 8.9, 16.2, 16.4, 16.6, 16.8_
    - _Design: Researcher interface behavior, Path editor, Keyboard ordering_
  - [ ] 8.2 Build the validation report panel with Hebrew messages
    - Show every issue of the last save beside the affected rows and in a summary, each with a Hebrew message per reason code and the activity position. While the form has unsaved changes the panel states that it shows the last save. Unselected fields show a neutral hint that is a display cue and not a validity decision.
    - Tests: a message exists for every reason code. A multi-issue report lists each issue with its position. A saved path with no issues shows no issue list.
    - _Requirements: 16.3, 16.5_
    - _Design: Researcher interface behavior, Inline validation_
  - [ ] 8.3 Record the manual checks for this batch
    - Manual: build, reorder and save a path by keyboard only, screen-reader pass over the editor and report, 200 percent zoom, contrast of the AI toggle. Record results and anything not verified. Do not claim accessibility compliance.
    - _Requirements: 16.4_
    - _Design: Manual checklist items_

- [ ] 9. Batch 9: Mobile-plan task type, backend (mandatory Full V1)
  - Deliverable: the `mobile_plan` task type in the registry with its content model, completeness rule, typed output and fictional seed content, without changing the `plain_text` path.
  - Prerequisites: Batches 2, 3 and 6 merged. The Agreed contract carries typed content. The `mobile_plan` completeness rule (U-5, U-6, C-1, C-2) is reviewed in this batch (contract open decision 3).
  - Verification: unit tests per required field and on real PostgreSQL for the end-to-end content and path behavior.
  - Completion: a `mobile_plan` variant saves as a draft, reports exactly what is missing, becomes assignable when complete, and is returned under a reference with both offers in stored order.
  - Stop point: report and wait for approval. Peer review is mandatory (shared contract output shape).
  - [ ] 9.1 Add the `mobile_plan` content model and registry entry
    - `task_type` is chosen at task creation and fixes the structure of its variants, never their wording. Content has exactly two offers with company, plan name, advertised price, data allowance, marketing text and four fixed tabs (plan details, domestic browsing, clarifications, countries). Unknown keys are rejected, so no tracking or hidden field can be stored. Stored order of offers is preserved. A write whose content type differs from the task's type is rejected. The registry isolates the types so an error in one cannot break `plain_text`.
    - Tests: exactly two offers, unknown keys rejected (including a search or filter field), blank country entries rejected, length boundaries at the maximum and one over, Hebrew and line breaks preserved (P13, P16).
    - _Requirements: 5.6, 19.1, 19.2, 19.5_
    - _Design: Task content DTO, Task-type registry, U-5, U-7_
  - [ ] 9.2 Implement the `mobile_plan` completeness rule and missing-field keys
    - A variant is incomplete while instructions, scenario, either offer, or an offer's company, plan name, price, data allowance or plan details is blank. Marketing text, domestic browsing, clarifications and countries are optional. An incomplete variant still saves as a draft, `missing_fields` returns stable keys such as `offers.1.tabs.plan_details`, and the path rule reports `VARIANT_CONTENT_INCOMPLETE` for each affected activity.
    - Tests: one test per required field in both offers shows that removing it makes the variant incomplete and the path non-assignable, and filling it restores assignability. An incomplete draft is accepted. A path of `plain_text` variants is unaffected (E22).
    - _Requirements: 6.8, 6.11, 9.9, 19.3_
    - _Design: Task-type registry, U-6, P14_
  - [ ] 9.3 Return typed `mobile_plan` content under a reference
    - `get_task_variant_content` returns the typed union for `mobile_plan` with `schema_version`, both offers in stored order, all text exactly as entered, and no condition or task description. The contract's output shape is the approved one.
    - Tests: round trip under a `definition_ref`. A `mobile_plan` and a `plain_text` variant return their own shapes. A variant of the referenced definition returns the same content after later failed edits.
    - _Requirements: 6.6, 13.1, 13.5, 19.2_
    - _Design: Task content DTO, P4, P13_
  - [ ] 9.4 Add the separate Full V1 seed profile with fictional `mobile_plan` content
    - Add a separate deterministic Full V1 seed profile: a second experiment with its own fixed label and identifiers that holds one `plain_text` task and one `mobile_plan` task with two fully fictional variants (invented companies, plans and countries), used in two counterbalanced paths. The profile is created complete through the normal creation path before any participant is assigned to it, and never by editing the frozen Minimum V1 experiment. If a developer database already holds assignments to the Minimum experiment, the Full profile is added beside it, or the dev and test database is rebuilt by the controlled reset and reseed, which is limited to development and test databases and never touches research data. Both profiles are idempotent and independent, and a Minimum V1 demo uses only the Minimum profile.
    - Test: running both profiles twice leaves two experiments with the same identifiers, the Minimum experiment's `revision` and content unchanged by the Full profile, the Full experiment complete and assignable before its first assignment, and no seed text matching a real company. A rerun after the participant seed has assigned to the Minimum experiment does not mutate it or raise a freeze error.
    - _Requirements: 17.6_
    - _Design: Migrations and seed data_

- [ ] 10. Batch 10: Mobile-plan authoring form and Full V1 interface refinements (mandatory Full V1)
  - Deliverable: the dedicated Hebrew form to configure both offers and their details, task-type selection in the task editor, and the refinements that make the researcher interface complete for Full V1.
  - Prerequisites: Batches 8 and 9 merged.
  - Verification: Vitest and React Testing Library for the form and parsing logic, plus manual accessibility checks.
  - Completion: a researcher can author a complete `mobile_plan` variant in the browser, see exactly which fields are missing, and use it in a path.
  - Stop point: report and wait for approval. Under time pressure, the polish items of 10.3 are the first to be trimmed. The form itself is not.
  - [ ] 10.1 Build the `mobile_plan` variant form
    - Sections for variant name, instructions, scenario, then offer 1 and offer 2, each with its five fields and a details group (three tab texts and a countries text area with one country per line and a live count). The form states that offer order is the order participants see. Required fields are marked from the server's `missing_fields` after each save. It uses MUI outlined fields from the shared theme, keeps values when the shell revalidates, and renders read-only on a frozen experiment.
    - Tests: required markers follow `missing_fields`, the countries parser splits one entry per line and counts them, and a failed save keeps the values.
    - _Requirements: 19.4, 16.1, 16.6, 16.7, 16.8_
    - _Design: Researcher interface behavior, Mobile-plan form_
  - [ ] 10.2 Add task-type selection to task creation and register the form
    - The task editor offers `plain_text` and `mobile_plan` at creation, shows the type as fixed afterwards, and selects the variant form from the registry. The `plain_text` form is unchanged.
    - Tests: the registry selects the form by type, and an unknown type shows an error instead of a blank form.
    - _Requirements: 19.1, 19.4_
    - _Design: Frontend structure, variant-forms registry_
  - [ ] 10.3 Add the header counts and the unsaved-changes guard
    - The persistent header shows how many paths are assignable out of all paths, taken from the detail summary, and explains a frozen experiment. A router blocker and `beforeunload` ask before leaving a form with unsaved changes.
    - Tests: the counts follow the summary, and the guard fires only for a dirty form.
    - _Requirements: 16.8_
    - _Design: Researcher interface behavior, Persistent header_
  - [ ] 10.4 Record the manual checks for this batch
    - Manual: author a `mobile_plan` variant by keyboard, screen-reader pass over the form, 200 percent zoom, contrast of required markers. Confirm that content text can be selected and copied in the participant view once Spec 03 renders it, and that no copy or transfer control exists. Record results and gaps.
    - _Requirements: 19.4_
    - _Design: Manual checklist items_

- [ ] 11. Batch 11: Spec 01 verification and demo readiness
  - Deliverable: the evidence that the module meets its acceptance criteria and its part of the V1 verification list, and its section of the manual end-to-end demo checklist.
  - Prerequisites: Minimum V1 (Task 11.1 and the Minimum V1 part of 11.2): Batches 1 to 8 merged, with no dependency on Batches 9 and 10. Full V1 additions (the Full V1 parts of 11.1 and 11.2): Batches 9 and 10 merged as well. Shared CI jobs for tests, drift check and migration head.
  - Verification: Minimum V1: the full backend and frontend suites, lint, type checks, the migration and generation checks, and the researcher flow with `plain_text` only. Full V1 adds: the same checks over the `mobile_plan` code and the mobile-plan researcher flow.
  - Completion: Minimum V1: results are reported with actual commands, failures and skipped checks, and the demo checklist covers the `plain_text` researcher steps. Full V1 adds: the same reporting for the `mobile_plan` work and the mobile-plan steps of the checklist. Minimum V1 completion never waits for Full V1 additions.
  - Stop point: report and wait for approval.
  - [ ] 11.1 Run the module checks and the Minimum V1 fallback
    - Run Ruff, pytest (unit and integration against real PostgreSQL), ESLint, Prettier, TypeScript and Vitest, the migration single-head check and the `gen:api` drift check. Then run the researcher flow with `plain_text` variants only to show that the fallback holds. This part needs only Batches 1 to 8. Once Batches 9 and 10 are merged, repeat the checks and run the mobile-plan flow as the Full V1 addition.
    - Report every command and result honestly. List unrun checks as unrun.
    - _Requirements: 17.1, 17.2, 17.3_
    - _Design: Testing strategy_
  - [ ] 11.2 Write the module's demo checklist section and known gaps
    - Minimum V1 steps (Batches 1 to 8): create an experiment, a `plain_text` task and two variants, two paths, see the report and the header counts, fix every reason code, reorder by keyboard, assign through Spec 02, see the freeze, confirm that a second open tab is rejected with the Hebrew read-only message and keeps its input, and confirm the header changes without a reload after assignment. Full V1 additions (after Batches 9 and 10): create a mobile-plan task with two variants and use them in both paths.
    - Known gaps to list: no researcher authorization (D6), no unfreezing, no deletion, no duplication, assignment adoption and Runtime presentation depend on Specs 02 and 03.
    - _Design: Manual checklist items, Items for pull request disclosure_
