# Implementation Plan: Spec 03, Runtime

**Status:** Draft task plan for Full V1, written by Maor on Yehli's behalf as a working draft. The repository cannot verify a delegation of authority, so Yehli's review of this plan is the check (`docs/open-decisions.md`). Provisional. It authorizes no implementation. Nothing here is marked done, and no check listed here has been run. Yehli, who owns the implementation of this spec, reviews the plan in the pull request.

Implementation owner: Yehli. Source documents: `requirements.md` and `design.md` of this spec, `docs/release-scope.md`, `docs/open-decisions.md` and the contracts `participant-entry-and-assignment`, `experiment-definition-access`, `runtime-activity-context`, `runtime-results-access` and `shared-conventions`. Criterion numbers in `_Requirements:_` lines are the local numbers of this spec's `requirements.md`. `_Design:_` lines cite sections, assumptions (PA-n), decisions (DA-n, I-n) of this spec's `design.md`.

## How to read this plan

- Each numbered parent task is one batch. The batch number is stable, so the integration plan can cite it as "Spec 03, Batch 4".
- A batch is implemented only after the developer authorizes it, and work stops at the end of the batch for developer approval (`development-workflow.md`). Subtasks are the steps inside one batch.
- Every subtask names its checks. A batch is complete only when all its subtasks pass those checks, the common gates below hold and the batch's completion criteria are observed. Do not tick a task without that evidence.
- The timing rules (A1 to A6) are provisional and not research-approved. Tasks implement the provisional baseline as an explicit assumption, behind single capture points, so that a research decision changes one place.

## Common gates for every batch

- **Authorization.** `python scripts/contract_sync.py check --require-agreed` must report this spec as synchronized with every tracked contract `Agreed` before a batch is authorized for implementation. The tracked contracts are now `Agreed` (2026-12-22), but no `contract-state.json` hash is recorded yet, so the spec is not synchronized and no batch is authorized yet. The tracked contracts are `experiment-definition-access`, `participant-entry-and-assignment`, `runtime-activity-context`, `runtime-results-access` and `shared-conventions`.
- **Checks.** Backend: Ruff, pytest against real PostgreSQL with synthetic fixtures and the injectable clock, no live LLM. Frontend: ESLint, Prettier, the TypeScript compiler, and Vitest and React Testing Library where the batch lists them. Report actual commands and results, and never report an unrun check as passed.
- **Schema and API artifacts.** A batch that changes models or migrations proves a clean apply and a single Alembic head. A batch that changes the HTTP API regenerates the TypeScript types with the shared `gen:api` command in the same change and passes the drift check.
- **Review.** Mandatory peer review applies to Batches 1 to 6, 8 and 10 (time measurement, submission persistence, execution-path progression, AI condition enforcement, shared contracts, schemas and migrations). Batches 7, 9 and 11 follow the independent-merge rule only when they stay inside this module and no uncertainty remains.
- **Documentation.** Update affected documentation, run `npm run lint:md` on changed Markdown files, and record known gaps and actual test results.
- **Data.** Synthetic data only. No real participant data. Participant codes are demonstration labels.
- **Fakes.** Until the real providers exist, `participants` and `experiments` are replaced by contract-conforming fakes that use the same DTO shapes and named errors. A fake never bypasses a module boundary.

## Shared foundation prerequisites

These are provided once by the coordinated shared-foundation batch that the future integration plan schedules. Spec 03 adopts them and does not build them.

| Capability | Needed by | Note |
| --- | --- | --- |
| Backend skeleton: `main.py`, `core/config`, `core/database`, injectable clock `core/clock`, `db_models.py` | Batch 1 onward | The clock supplies every server timestamp, including `started_at` and the receipt time |
| Alembic with a single-head check in CI | Batch 1 | Spec 03's initial migration is merged inside the coordinated initial-models batch |
| Shared UUID alias (Spec 01 U-16) | Batch 1 | |
| pytest fixtures for real PostgreSQL, synthetic data and the clock | Batch 1 onward | |
| Shared `release_scope` setting, default `minimum`, with the `ai_interaction` router registered only for `full` (Spec 04 JD-4) | Batches 3, 7 and 10 | Decides whether the activity payload carries `ai_access_allowed` |
| Shared API access layer in `frontend/src/shared/api`, generated types, the bearer credential header, the drift check | Batch 7 onward | Runtime owns the credential storage code in the participant tab (PA-4) |
| MUI theme with Hebrew RTL and Heebo, and `app/` role routing | Batch 7 onward | |
| Shared seed and reset commands | Batch 11 | Runtime has no seed of its own beyond test fixtures |

## Scope and fallback

- **Target:** Full V1. Batches 1 to 8 deliver the Minimum V1 spine (design delivery order steps 1 to 6): entry, lock, sequencing, timing, submission persistence, results for Monitoring and the participant interface, with no AI element. Batch 8 is the Minimum V1 integration checkpoint. This set is the official Minimum V1 fallback.
- **Mandatory Full V1 additions:** Batch 9 (the interactive mobile-plan presentation, mandatory) and Batch 10 (the mocked chat hosting and the activity context for it). If time pressure forces a trade-off, the mocked chat and its history keep priority and the polish of the mobile-plan view is trimmed first. The task itself stays mandatory (`docs/release-scope.md`). Batch 9 and Batch 10 have no ordering dependency on each other apart from the shared start payload, and the integration plan sets their order.
- **Not built, with source:** the welcome screen, informed consent, explicit withdrawal and closing screen (Requirements 12 to 15) are proposed Full V1 additions that no one approved (PD-2). Neither `docs/release-scope.md` nor the design builds them (design section "Seams for Proposed Requirements 12 to 15"). They stay out of Full V1 unless a joint decision adds them with a coordinated release-scope update. Automatic abandonment detection (PD-1) and time-limit enforcement (AD-1, V2) are not built. Autosave and advanced recovery are deferred to V2. Researcher cancellation is not built, so the cancellation clauses of Requirements 1 and 8 stay inactive (Spec 02 DD-4).
- **Dormant states:** `failed`, `incomplete` and `timed_out` exist in the state set and in the database, and no V1 transition reaches them. Their data-integrity obligations are implemented behind one `transition()` function and verified at service level (Batch 5).
- **Entry-attempt limit:** Runtime owns the limiting of entry attempts by code on its entry route. It is not built for synthetic V1, and it is mandatory before any real participant (`docs/release-scope.md`, `docs/open-decisions.md` XD-2). Batch 11 records the gate in the known-gaps list. No batch of this plan builds it.
- **Known gaps to report, not close:** the stopped-path dead end (A4, A6) is unreachable in V1 transitions and stays an open research decision. Timing semantics are provisional. Real-participant readiness is not claimed.

## External dependencies

| Dependency | Provider and contract | Needed by | Work that can proceed alone |
| --- | --- | --- | --- |
| `resolve_entry`, `get_assignment`, `lock_assignment` (own transaction, no caller session) and `identify_participant` | Spec 02, Batch 4, contract `participant-entry-and-assignment` | Real integration at Batch 8 | A fake `participants` that matches the contract, including a lock that commits before it returns |
| `get_execution_path`, `get_task_variant_content` (typed content) | Spec 01, Batch 6 (`plain_text`) and Batch 9 (`mobile_plan`), contract `experiment-definition-access` | Real integration at Batch 8, and at Batch 9 for `mobile_plan` | A fake `experiments` that follows the DTO of the Agreed contract |
| Chat component `ChatPanel`, which takes only `activityId`, draws the single mock label, owns history and enforcement | Spec 04, Batches 5 and 6, contract `runtime-activity-context` and `shared-conventions` decision 10 | The real mount is shown at the joint checkpoint Spec 04, Batch 7. Batch 10 does not wait for it | A stub component with the same prop, so `ChatHost` and its availability rule are built and tested alone and merged |
| Consumer of `list_submissions` and `get_progress` | Spec 05, Batches 1 and 8 (`monitoring`), contract `runtime-results-access` | Real integration at Spec 05, Batch 8, after Batch 6 | The functions are tested against the contract with a contract-conforming reader |
| Consumer of `get_activity_context` | Spec 04, Batches 2 and 7 (`ai_interaction`), contract `runtime-activity-context` | Real integration at Spec 04, Batch 7, after Batch 10 | Contract-level tests |
| Shared `release_scope` setting and bearer header in `shared/api` | Shared foundation (Spec 04 JD-4, JD-5) | Batches 3, 7 and 10 | A local setting and header in tests |
| Shared seed command and `gen:api` | Shared foundation | Batch 11, every API batch | A local OpenAPI export stands in |

## Decisions and approvals that affect these tasks

The tracked contracts are `Agreed` (2026-12-22), so a contract approval named in the table below is given. What remains before a batch is authorized is spec synchronization (recorded hashes) and the owner's explicit authorization of the node. A joint or research approval that no contract carries stays open.

| ID | Decision | Affected tasks | Needed before | What can proceed meanwhile |
| --- | --- | --- | --- | --- |
| A1, A2 | Start boundary (after content retrieval, before return) and end boundary (receipt of the finally confirmed valid request) | 3.2, 4.2 | Research approval before final design approval and before the real study. They do not block the synthetic demonstration | Implementation as an explicit provisional assumption behind single capture points |
| A3 to A6, PD-1 | Terminal state definitions, progression, late submissions, retention, abandonment detection | 5.1 to 5.3 | Research approval before the real study | The dormant states, the single `transition()` function and the retained-output write function with its placeholder columns |
| XD-4 (B1, B2, B8) | `get_progress` shape: known-participant check, measurement indicator, started rows only, `session_finished_at` | 6.1, 6.2 | Contract approval of `runtime-results-access` before Spec 05 depends on it | The module-internal behavior and its isolated test module |
| PA-3, B5 | Submission approach: idempotency key, content hash, row lock, uniqueness, verified outcome. A working decision supported as engineering direction in Yehli's PR #16 and PR #17 reviews. Formal approval is pending | 4.1 to 4.4, 5.1 | Batch 4 may merge as an intermediate increment when its concurrency tests (4.4) pass and an uncertain commit outcome fails closed (`submission_outcome_unknown`, no claim that nothing was saved). The verified resolution and PostgreSQL fault-injection tests of 5.1 are a mandatory gate before the complete submission flow is accepted as ready or shown in a demo | Batch 4 as an intermediate increment, and Batch 5 as the next batch |
| XD-1, DD-1 | Lock commits its own transaction, and Runtime holds no local row lock when it calls it | 2.2, 3.1 | Contract approval before Batch 2 is authorized | The fake `participants` |
| PA-4, XD-2 | Credential kept in `sessionStorage` and sent as a bearer header, for synthetic V1 only | 7.1 | Joint approval of the participant-side policy before Batch 7 is authorized | A local storage helper behind one module |
| XD-7, JD-3 | Runtime mounts `ChatPanel`, which takes only `activityId` | 10.2 | Contract approval before Batch 10 is authorized | The stub component |
| XD-8 | Chat request that overlaps the end of an activity | 10.1 | Tests of both orderings before the chat path is implemented. Analysis treatment with the supervisors before the real study | Runtime's side: `activity_active` turns false when the confirmation commits |
| I-1, I-3, I-7, U-5, U-6 | Typed content, presentation requirements and the contract change for typed content | 3.2, 9.1, 9.2 | Contract approval before Batch 9 is authorized | `plain_text` path |
| U-9 | Empty-tab wording and fixed Hebrew tab labels, needing research confirmation because they are participant-visible | 9.1 | Before the demo. Proposed wording is used until confirmed | |
| XD-5 | Whether a content-render failure after a start is a technical interruption for analysis | 9.2 | Research approval before the real study | State and `started_at` stay untouched |
| PD-2 | Release of Requirements 12 to 15 | None | Not planned | Not applicable |
| AD-1, XD-14 | Time-limit enforcement deferred to V2, stated in `docs/release-scope.md` | 5.2 | Already stated in the release scope | Not applicable |

Concrete stimulus wording and the participant-visible Hebrew text of tabs and messages need research approval before real use.

## Tasks

- [ ] 1. Batch 1: Runtime schema, constraints and migration
  - Deliverable: the persistent model for participation, activity progress, submissions and submission interruptions with the constraints that enforce state, timing and uniqueness rules, plus the Alembic migration and the DTOs and fakes the next batches use. This is the module's part of the coordinated shared-foundation initial-models batch.
  - Prerequisites: foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. Joint approval of the identifier type. Contract-conforming fakes for `participants` and `experiments`.
  - Verification: raw-SQL constraint tests on real PostgreSQL, migration apply with one head.
  - Completion: each invalid raw insert or update is rejected by the database, and the module imports no other module's tables.
  - Stop point: report and wait for approval. Peer review is mandatory (schema, migration, research data persistence, time measurement).
  - [ ] 1.1 Define the models and migration
    - Tables: `participation` (`participant_id` unique, `experiment_id`, `path_id`, `definition_ref` from the lock result, `locked_at`, nullable `session_finished_at`), `activity_progress` (`activity_id` and `position` unique per participation, `task_id`, `task_variant_id`, `condition_id`, `ai_access_allowed`, `state`, `started_at`, `ended_at`, `duration_ms`, placeholder `partial_output` columns), `submission` (unique link to the activity row, unique `(participant_id, activity_id)` pair, `raw_output`, `submitted_at`, `idempotency_key`, `content_sha256`) and `submission_interruption` (no answer content). Timestamps are `timestamptz` UTC and durations are whole milliseconds in `_ms` fields. Only `participant_id` identifies a participant. Registered in `db_models.py` with one migration head.
    - _Requirements: 1.9, 3.4, 4.7, 6.12, 11.1, 11.4, 11.5_
    - _Design: Data Models, Representation of experienced configuration, PA-1_
  - [ ] 1.2 Add the state and timing constraints and test them with raw SQL
    - `CHECK` on the six states. `in_progress` and later states require `started_at`. `completed` requires `ended_at` and `duration_ms`. `duration_ms` is not negative, `ended_at` is not before `started_at`, and `session_finished_at` is not before `locked_at`. Absent end values stay null and are never defaulted.
    - Tests: each violating insert and update is rejected. A second submission for the same participant and activity is rejected. The at-most-one `in_progress` invariant is verified at service level in Batch 3. Whether a partial unique index backs it is decided in the Batch 1 peer review (design, Activity lifecycle) and this plan does not require one. A `completed` row without a submission, and the reverse, cannot be committed through the module's own functions (tested in Batch 4).
    - _Requirements: 3.14, 6.12, 7.7_
    - _Design: Data Models, Check constraints, Persistence obligations_
  - [ ] 1.3 Provide the DTOs and the contract-conforming fakes
    - DTOs in `schemas.py` for the cross-module functions and the participant API. Fakes for `participants` and `experiments` use the real DTO shapes and named errors from the contracts, including `NoAssignment`, `ParticipantNotFound`, `InvalidCredential`, `PathNotFound`, `DefinitionRefNotFound` and `TaskVariantNotFound`. The injected-collaborator seam (database session, clock, two gateways) is in place.
    - Test: contract tests check DTO fields and error names, so the fakes cannot drift from the contracts.
    - _Design: Injected collaborators, Cross-module service functions_

- [ ] 2. Batch 2: Entry, credential handling and session state
  - Deliverable: participant entry by code, per-request identification, and the session state endpoint that restores the position after a refresh, with no lock and no activity row yet.
  - Prerequisites: Batch 1 merged. Spec 02, Batch 4 or its fake. Joint approval of the credential assumption (PA-4, XD-2) before the batch is authorized.
  - Verification: integration tests with the fakes for each entry outcome and for restoration.
  - Completion: each entry outcome is told apart, entry requests no lock and creates no row, and a refresh restores the same state.
  - Stop point: report and wait for approval. Peer review is mandatory (participant identification and progression).
  - [ ] 2.1 Implement `POST /entry` and per-request identification
    - Entry calls `resolve_entry` and returns the credential and the session state. An unknown or malformed code is rejected with no session. `NoAssignment` returns the distinct no-path-assigned error with no credential. An assignment that exists and is not locked is a valid state. Entry does not request the lock, creates no Runtime row and does not store the entry result's `definition_ref`. A repeated entry returns the same session state. Every later protected request calls `identify_participant` before anything else and denies on `InvalidCredential`. Runtime stores only the participant id as identity.
    - Tests: unknown code, `NoAssignment` with no credential, unlocked assignment accepted, no `lock_assignment` call at entry (call counted on the fake), repeated entry returns the same state, an invalid credential denies every protected route. The cancellation clause is not exercised because cancellation is not built.
    - _Requirements: 1.1, 1.2, 1.3, 1.8, 1.9, 1.10_
    - _Design: Participant flow step 1, Participant HTTP API_
  - [ ] 2.2 Implement `GET /session` and the stage model
    - The response carries `stage` (`ready_to_start`, `in_progress`, `finished`, `blocked`), the current activity id (null until the participation exists), position, total and the activity state, and never task content or anything about another activity. The bootstrap state is returned only when no participation exists. `finished` is derived from `session_finished_at` and never from a count of submissions. The position is derived from persisted states in `position` order and never from client input.
    - Tests: restoration after a simulated refresh returns the same state without resetting any measurement. A `ready_to_start` session starts no clock. No response carries another activity's output or content.
    - _Requirements: 2.1, 2.9, 2.11_
    - _Design: Participant HTTP API, Client key retention and session restoration_

- [ ] 3. Batch 3: Lock, path loading and activity start with condition data
  - Deliverable: the first-start sequence that locks the assignment, loads the path and creates the participation, and the start and resume of the current activity, with task content delivered unchanged and the start time recorded after content retrieval.
  - Prerequisites: Batch 2 merged. Spec 01, Batch 6 or its fake. Contract approval of the lock transaction boundary before the batch is authorized.
  - Verification: integration tests on real PostgreSQL with the fakes, including failure injection and concurrency with threads and a barrier.
  - Completion: a refresh, retry or double start never resets `started_at`, a content failure starts nothing, and an acknowledged lock survives any later failure.
  - Stop point: report and wait for approval. Peer review is mandatory (time measurement, execution-path progression, AI condition data).
  - [ ] 3.1 Implement the first start: lock, load the path and create the rows
    - `POST /activities/current/start` with no reference and no participation: call `lock_assignment` first, then `get_execution_path` with the locked `assigned_path_id` and `definition_ref`, then in one local transaction insert the participation and one `not_started` row per activity, copying the experienced-configuration ids and `ai_access_allowed` from the path and storing the `locked_at` returned by the lock unchanged. The values come only from the lock result and never from the earlier entry result, so a reassignment applied before the lock is used. Runtime holds no local row lock while it calls the lock and never generates its own lock time. `NoAssignment` from the lock returns the same no-path-assigned error. Two cases are kept apart. An unacknowledged or unknown lock outcome (an error or timeout from `lock_assignment`, whose commit may or may not have happened) returns 503, starts nothing and claims nothing about whether the assignment is locked. A path failure, an empty path or a path of another experiment after an acknowledged lock returns 503 and starts nothing, and only then is the lock guaranteed to persist. The retry repeats the idempotent lock and uses its returned values and the original `locked_at`. A concurrent first call blocks on the unique participant index and reads the existing rows.
    - Tests: path failure after an acknowledged lock leaves the lock (checked through the fake and a second session), creates no row, and a retry returns the same values and the same `locked_at`, which the participation row stores. A lock call that raises an unknown outcome returns 503, creates no row and makes no claim about the lock, and the retry stores the values and `locked_at` the idempotent lock returns, whether or not the first lock had committed. Reassignment before the lock is reflected. Parallel first calls create one participation. The lock is called only here.
    - _Requirements: 1.4, 1.5, 1.6, 1.7, 4.8, 11.1, 11.2_
    - _Design: Start sequence steps 1 to 2, Transaction boundary of the lock, PA-2_
  - [ ] 3.2 Implement the start and resume of the current activity with stale-request protection
    - Determine the candidate (lowest position not `completed`), validate `expected_activity_id` (absent only for position 1, not on the path gives 403, not the candidate gives 409 `activity_changed` with the session state and no content), lock the activity row `FOR UPDATE` and branch. `in_progress` resumes and writes nothing. `not_started` fetches the typed content with `get_task_variant_content`, and only then sets `in_progress` and `started_at` from the clock in the same transaction. Any content failure (`TaskVariantNotFound` or `DefinitionRefNotFound`, an unsupported `task_type` or `schema_version`, or any other technical failure of the read, with no dependency on an error name that the contract does not list) rolls back, records no start, advances nothing, substitutes nothing and returns 503 `content_unavailable`. A resume with a content failure leaves state and `started_at` unchanged. Content is returned unmodified for the one current activity only. The client cannot skip, navigate during `in_progress` or reach another activity by id or position. Nothing advances past a non-completed terminal activity, and the server never reopens one.
    - Tests: no skipping and no navigation while in progress, direct API requests included. A delayed request addressed to a completed activity gets `activity_changed`, no content and no write, and leaves the next activity `not_started`. A reference that skips ahead and one that is not on the path. Two parallel starts give one start and one resume with the same `started_at`. A start overlapping a submission returns before it or `activity_changed`, and never content from a `completed` state. Each content failure leaves `not_started` and no `started_at`. A retry after recovery starts normally and a resume failure keeps the original `started_at`. A `plain_text` and a `mobile_plan` response pass through unchanged. A stopped path returns `blocked` and no content. After every step of these tests and under parallel starts that address different activities, at most one activity of the participation is `in_progress`, and a start addressed to a later activity while the candidate is `in_progress` returns 409 `activity_changed` and writes nothing. A generic exception from the content fake, including one named `StoredContentInvalid`, gives 503 `content_unavailable` like every other content failure.
    - _Requirements: 2.2, 2.3, 2.4, 2.7, 2.10, 2.11, 3.1, 3.5, 3.7, 3.9, 3.18, 3.19, 3.20, 3.21, 5.1, 5.2, 5.3, 5.4, 5.5, 7.8_
    - _Design: Start sequence steps 3 to 6, Content failures, A1, DA-1_
  - [ ] 3.3 Expose the condition data in the activity payload by release scope
    - `ai_access_allowed` is read from the stored row that came from the locked path, never from client input or the latest definition. In Minimum V1 the activity payload omits it, so no AI element can render, and the backend exposes no chat endpoint. The mechanism follows the shared `release_scope` setting.
    - Tests: with `release_scope` set to `minimum` the payload has no AI field and no chat route exists. With `full` the field follows the stored row for both values. A changed latest definition never changes a locked participant's condition. The stored row, not the request, decides.
    - _Requirements: 4.1, 4.2, 4.8_
    - _Design: Chat hosting, Availability rule, Minimum V1 and Full V1_

- [ ] 4. Batch 4: Submission confirmation, idempotency and session finish
  - Deliverable: the atomic confirmation of a submission with server-side timing, idempotent retries, race safety and the session-finished fact, tested on real PostgreSQL.
  - Prerequisites: Batch 3 merged. The concurrency tests of 4.4 must pass before this batch merges (PA-3, B5). Batch 4 may merge as an intermediate increment only if an uncertain commit outcome fails closed and no message or record claims that an unconfirmed attempt persisted nothing. The complete submission flow is not accepted as ready, and is not shown in any demo, until Batch 5 (Task 5.1) passes.
  - Verification: unit tests for the idempotency classification and duration, integration tests with threads and a barrier, and fault injection between statements.
  - Completion: a confirmed submission always has its start, end and duration and a `completed` activity, a retry never creates a second one, and no state shows one without the other. Until Batch 5 passes, the batch is an intermediate increment and its uncertain outcomes fail closed.
  - Stop point: report and wait for approval. Peer review is mandatory (submission persistence, time measurement, evaluation of data integrity).
  - [ ] 4.1 Implement the idempotency classification and the submission request handling
    - A pure function maps (state, stored key, stored hash, request key, request hash) to confirm, replay, `idempotency_key_reuse`, `already_submitted`, not current or closed. The route captures `received_at` from the clock before anything else, requires the `Idempotency-Key` header, identifies the participant, checks that the activity is on the path and, for a new submission, that it is the current `in_progress` activity, and computes the SHA-256 of the text as received. Only a confirmed submission stores a key, so a key from an attempt that did not confirm can be reused.
    - Tests: every row of the classification table, including same key with the same text, same key with different text, and a different key after confirmation. A submission for a `not_started` activity or one not on the path is rejected.
    - _Requirements: 2.8, 6.1, 6.4, 6.5, 6.9_
    - _Design: Submit sequence steps 1 to 4, PA-3_
  - [ ] 4.2 Implement the all-or-nothing confirmation with timing and the session finish
    - Under the activity row lock, insert the submission with its key and hash, set the activity `completed`, set `ended_at` to the captured receipt time and `duration_ms` as the whole-millisecond difference from `started_at` (including AI waiting time and any earlier failed interval), copy the experienced-configuration ids from the activity row without re-resolving them, and, for the last activity, set `session_finished_at` in the same transaction. Commit once. Raw output is stored as received and never overwritten. No separate AI waiting metric is computed. The next activity is not started automatically.
    - Tests: a forced failure between the insert and the state update persists neither. A forced failure between the confirmation and the finish value persists neither. Four locks, or four of four submissions without the last confirmation, do not finish the session. A replay never changes the finish value. Duration arithmetic includes an earlier failed attempt. The stored record carries every id of the experienced configuration and the position.
    - _Requirements: 2.5, 2.6, 2.12, 3.2, 3.3, 3.10, 3.11, 3.12, 3.15, 3.22, 6.2, 6.3, 6.8, 11.3, 11.4, 11.6_
    - _Design: Submit sequence step 4, A2, PA-8_
  - [ ] 4.3 Implement idempotent retry and lost-response handling
    - A retry with the same key and text returns the original confirmed result, including when the confirmation response never reached the client, without a second record, without restarting the activity and without changing the stored end, duration or state. The retained submission and the `completed` state stay unchanged after a failure to deliver the response.
    - Fail-closed rule until Batch 5: when a commit or its acknowledgement raises, the route returns `submission_outcome_unknown` with no interruption record and no claim that nothing was saved, and a retry with the same key and text goes through the same row-locked classification. The verified `submission_not_confirmed` result is added by Task 5.1.
    - Tests: lost-response retry returns the original result and writes nothing. The original submission, end timestamp and `duration_ms` are unchanged after the retry. A forced commit failure returns `submission_outcome_unknown`, never `submission_not_confirmed`, and a retry then returns the original or confirms once.
    - _Requirements: 3.24, 6.4, 6.10, 7.11_
    - _Design: Submit sequence step 8_
  - [ ] 4.4 Prove the concurrency outcomes on PostgreSQL
    - Threads with a barrier: parallel requests with the same key and text give one confirmation and one replay, and with different keys give one confirmation and one rejection. A failing concurrent request never undoes or invalidates another request's confirmation. If every concurrent request fails technically, zero confirmed submissions is valid. At most one confirmed submission exists for one participant and activity, and the database constraint rejects a second. A scan at a consistent point checks that an activity is `completed` if and only if exactly one confirmed submission exists.
    - _Requirements: 6.6, 6.11, 6.12, 8.9_
    - _Design: Submit sequence step 5, Results consistency, Testing Strategy_

- [ ] 5. Batch 5: Failed confirmations, interruption record and the dormant terminal states
  - Deliverable: the verified handling of an uncertain commit, the technical-interruption record, and the single `transition()` function with the retained-output write path that makes the non-completed terminal states safe to reach later, without any V1 transition reaching them.
  - Prerequisites: Batch 4 merged. Research approval of A3 to A6 is not required, because the batch implements the provisional baseline behind single points.
  - Verification: service-level tests, PostgreSQL concurrency and fault-injection tests with a second connection holding the row lock.
  - Completion: the system claims "not saved" only after a rollback or a verification that held the row lock, and a terminal activity retains received output without ever becoming a confirmed submission. Passing Task 5.1 on PostgreSQL is the mandatory gate for accepting the complete submission flow, marking it ready or demonstrating it (Batches 7, 8 and 11 show the flow only after it).
  - Stop point: report and wait for approval. Peer review is mandatory (submission persistence, time measurement, data integrity).
  - [ ] 5.1 Implement verified resolution of a failed or uncertain confirmation
    - A failure before the commit followed by a confirmed rollback returns 503 `submission_not_confirmed` and writes one interruption record with the attempt's receipt time and no answer content. A lost connection, a commit that raised or a rollback that cannot be confirmed leaves the outcome uncertain. The verification runs in a new session with a short `lock_timeout`, locks the activity row `FOR UPDATE`, then reads the confirmed submission and compares key and hash. Results: same key and hash returns the original with no record, same key and different hash is `idempotency_key_reuse`, a different key is `already_submitted`, a still `in_progress` activity with no submission is `submission_not_confirmed` with a record, and an ungranted lock or failed verification is `submission_outcome_unknown` with no record. A plain read is never used to conclude that nothing was saved.
    - Tests (PostgreSQL, fault injection): a second connection holding an uncommitted submission stands for the unresolved original transaction. The verification times out and returns unknown, and after that connection commits a retry returns the original. A commit during the wait returns the original confirmation, and a rollback during the wait returns not confirmed with one record. A dropped client connection ends in unknown. A regression check shows a plain lookup misses the held-lock scenario. A match on key, participant or activity alone is never a confirmation.
    - _Requirements: 3.23, 6.7, 7.3, 10.20_
    - _Design: Submit sequence step 7, DA-2, PA-9_
  - [ ] 5.2 Implement the single `transition()` function and the timing obligations of every state
    - One function owns every state change and checks the allowed pairs. Only `not_started` to `in_progress` and `in_progress` to `completed` are reachable from the participant flow. The functions for `failed`, `incomplete` and `timed_out` exist, are never called by V1 code, and apply the same rules: record the end timestamp and `duration_ms` only when the event time is reliably determinable and otherwise leave them absent, never fabricate a start for a failure before the start, never create a confirmed submission, and keep the three states distinct from each other. No scheduler, no time-limit enforcement and no automatic abandonment detection exist, and nothing prevents adding enforcement in V2. A refresh, closure or disconnection never changes a state. Only Runtime transitions an activity.
    - Tests: the transition table for allowed and rejected pairs including the dormant ones. A static check that no V1 code path calls the dormant transitions. Absent end values for an indeterminate event. A failure before the start gives no `started_at` and no `duration_ms`. A refresh does not change a state.
    - _Requirements: 3.6, 3.8, 3.13, 3.16, 3.17, 3.25, 7.1, 7.2, 7.3, 7.4, 7.5, 7.10, 7.14, 7.15, 7.16_
    - _Design: Activity lifecycle, A3, A4, AD-1, PD-1_
  - [ ] 5.3 Implement the retained-output write path and late-submission rejection
    - A write function retains output received for an activity that ended `timed_out`, `incomplete` or `failed`, separately from confirmed submissions, never as a submission and never changing the state, and reports it as persisted only after the write succeeded, logging a failure without research content. A new submission request for an activity in a non-completed terminal state is rejected, creates no confirmed submission, changes no state, and then tries to retain the received text. Retained output never overwrites a confirmed submission. Retention is not narrowed to the latest version in the contract, and the placeholder columns are documented as such.
    - Tests: the write function against an activity set directly to a terminal state. Late submissions are rejected for each terminal state, with retention attempted. A failing write is never reported as retained. An authorized idempotent retry of a confirmed submission is unaffected. A test marked as conditional on A6 states that latest-only storage is not claimed to satisfy a per-version obligation.
    - _Requirements: 6.9, 7.6, 7.7, 7.9, 7.12, 7.13, 7.17, 7.18, 7.19_
    - _Design: Persistence obligations, partial output, A5, A6, PA-10_

- [ ] 6. Batch 6: Results interface for Monitoring
  - Deliverable: `list_submissions` and `get_progress` as read-only cross-module functions that return DTOs, with the provisional completeness, known-participant and measurement-indicator behavior.
  - Prerequisites: Batch 4 merged. Contract approval of `runtime-results-access` (XD-4) before Spec 05 depends on the provisional shape. Spec 02, Batch 4 or its fake for the known-participant check.
  - Verification: contract-shape tests, the known-participant outcomes, and consistency scans on real PostgreSQL.
  - Completion: Monitoring can read every confirmed submission and every started activity, and a failed read is never an empty result.
  - Stop point: report and wait for approval. Peer review is mandatory (shared contract).
  - [ ] 6.1 Implement `list_submissions`
    - Optional filters `experiment_id` and `participant_id`. Each result carries the experienced-configuration ids, `participant_id`, `activity_id`, `submission_id`, `submitted_at`, `duration_ms` and raw output, ordered by `submitted_at` and then `submission_id`. An empty list is valid and also stands for ids Runtime does not hold. Confirmed submissions only, including those of participants who have not finished, and never partial output. The function takes the caller's `Session` first, never commits, rolls back or closes it, and returns only DTOs.
    - Tests: DTO shape against the contract, empty results, a mixed participant returns only the confirmed activities, no non-confirmed state appears, no modification of any data, and no ORM object leaves the module.
    - _Requirements: 8.1, 8.2, 8.3, 8.5, 8.8_
    - _Design: Cross-module service functions_
  - [ ] 6.2 Implement `get_progress` with the known-participant check and the measurement indicator
    - Calls `get_assignment` first. An assignment or `NoAssignment` means known, `ParticipantNotFound` raises, and any technical failure propagates and is never an empty result. Returns one row per started activity with the experienced-configuration ids, `state`, `started_at`, `ended_at`, `duration_ms` when recorded, the indicator (`measured`, `in_progress` or `unavailable` with its documented cause), `partial_output` when present, and `session_finished_at` only after the finish. Unstarted activities and a plan copy are never returned and no experienced configuration is invented. A stored zero duration is a value, and a stored value is never recomputed. `pre_start_failures` is absent and the interruption record is never returned or counted. Partial output is returned separately and never counted as a submission. The unstarted-row omission and the known-participant check live in one test module because they follow provisional decisions.
    - Tests: each `get_assignment` outcome, empty results for a known participant with no rows and no finish, the three indicator values, a zero duration returned as a value, absent end values for an unreliable event, the finish value only after the last confirmation, no interruption record in any result, and a repeated read that differs by a confirmation between the reads is read skew while a persistent contradiction fails the test.
    - _Requirements: 8.4, 8.6, 8.7, 8.10, 8.11, 8.12, 11.5_
    - _Design: Known-participant check, Measurement indicator, Planned versus experienced configuration_

- [ ] 7. Batch 7: Participant interface
  - Deliverable: the Hebrew right-to-left participant screens: entry, activity with a common free-text answer editor, submission handling with a safe retry key, stale-response protection, the finished and blocked pages, with no AI element in Minimum V1.
  - Prerequisites: Batches 2, 3 and 4 merged. Shared API layer, theme and `app/` routing. Joint approval of the credential storage policy (PA-4) before the batch is authorized.
  - Verification: Vitest and React Testing Library for the key helper, the stale-response guard and the message mapping, plus the manual end-to-end checks named below.
  - Completion: a participant can enter, complete every activity in order, and always sees an accurate message about whether a submission was saved.
  - Stop point: report and wait for approval.
  - [ ] 7.1 Build the entry page, the credential storage and the session hook
    - The entry page sends the code only in the request body. The credential is kept in the participant tab's `sessionStorage` in one module owned by Runtime and the shared API layer, and sent as a bearer header. `useRuntimeSession` keeps the expected activity id, a generation counter and a mode, applies a start response only when it is the latest generation and matches the expected id, and applies the bootstrap exception only for the first start with position 1 while still in bootstrap mode. Only one start request is in flight. After a confirmation it discards older pending responses, reads the session and never infers the next id. On `activity_changed` it replaces its state with the response and does not retry with the old id.
    - Tests: a late start response for activity N after its confirmation does not replace the current view. An older generation is ignored. Every bootstrap case (applied, and discarded for an older generation, for a position other than 1, after leaving bootstrap mode, for a finished session with a null id, and when the request carried an id). A double click sends one request. The credential never appears in a URL or in `localStorage`.
    - _Requirements: 1.1, 1.2, 1.3, 2.2, 2.9_
    - _Design: Client key retention and session restoration, Frontend stale-response protection (DA-1), PA-4_
  - [ ] 7.2 Build the activity page, answer editor and submission handling
    - One multiline plain-text answer editor for every variant, identical in all conditions and never disabled by any chat state. Task text is rendered as plain text with line breaks preserved and no HTML or Markdown, instructions at 18px and body at 16px. A visible loading state shows while content is fetched and the activity is not shown ready until it is retrieved. The idempotency key is a random UUID created at the first press of submit, kept per activity in `sessionStorage`, removed after confirmation and after `already_submitted`, `idempotency_key_reuse` or `activity_changed`, kept after `submission_not_confirmed` and `submission_outcome_unknown`, and no answer text is ever stored in the browser. The button is disabled and a progress indicator shows during a request. Messages: saved (shown before the next activity), not confirmed with retry, not known whether saved with retry, and no message claims a state it does not know. No message contains an internal id or research content. A continue button, never an automatic start, begins the next activity. Another activity's output or content never appears. The Hebrew messages come from one central map by error code.
    - Tests: key helper behavior (one key per activity, reuse after a reload, removal and retention cases, no answer text in storage), mapping of `submission_not_confirmed` and `submission_outcome_unknown` to different messages, retry stays available after both, no response message exposes internal data, the editor and the layout are identical in every condition, and no AI element renders in Minimum V1.
    - _Requirements: 5.2, 5.4, 10.1, 10.2, 10.3, 10.4, 10.7, 10.8, 10.9, 10.14, 10.15, 10.17, 10.18, 10.19, 10.20, 10.26_
    - _Design: Frontend, Client key retention, Interface decisions I-4_
  - [ ] 7.3 Build the finished and blocked pages and the completion message
    - After the server confirms the last submission, a Hebrew message states that all assigned activities are complete. The blocked page shows a neutral Hebrew message for a stopped path with no content and no advance. The finished state comes from the persisted finish value.
    - Tests: the finished stage appears only when the finish value is set, and the blocked stage shows no content.
    - _Requirements: 2.6, 10.10, 10.19_
    - _Design: Participant flow step 6_
  - [ ] 7.4 Record the manual checks for this batch
    - Manual: keyboard-only pass over entry, activity and submission with a visible focus indicator, screen-reader pass, 200 percent zoom without loss of content, contrast of text and essential indicators, and the refresh, retry, double-click and stale second-tab cases. Add the results to the Spec 03 part of the demo checklist and state anything not verified. Do not claim accessibility compliance.
    - _Requirements: 10.11, 10.12, 10.13_
    - _Design: Testing Strategy, Frontend_

- [ ] 8. Batch 8: Minimum V1 integration checkpoint
  - Deliverable: the Minimum V1 end-to-end flow with the real `participants` and `experiments` modules instead of the fakes, and the evidence for the V1 verification list items that belong to Runtime.
  - Prerequisites: Batches 1 to 7 merged, including Batch 5 with Task 5.1 passed, so the complete submission flow may be accepted and shown. Spec 01, Batch 6 and Spec 02, Batch 4 merged. Shared CI jobs for tests, drift check and migration head.
  - Verification: the contract-conformance suite run against the real modules, the full backend and frontend suites, and a manual end-to-end run with synthetic data.
  - Completion: enter, lock, complete every activity with confirmed submissions, and read the results through `list_submissions` and `get_progress`, with no AI element anywhere.
  - Stop point: report and wait for approval. The developer approves this checkpoint before Full V1 starts. Peer review is mandatory (integration of shared contracts).
  - [ ] 8.1 Replace the fakes and run the contract conformance suite
    - Run every contract test module against the real `participants` and `experiments` and fix drift in the fakes or the contract text through the contract change process, never by bypassing a boundary. Confirm the lock-survives-path-failure and reassignment-before-lock cases against the real Spec 02 lock.
    - _Requirements: 1.4, 1.5, 1.7_
    - _Design: Testing Strategy, Contract conformance, Delivery order step 6_
  - [ ] 8.2 Run the Minimum V1 end-to-end flow and the module checks
    - Run Ruff, pytest, ESLint, Prettier, TypeScript and Vitest, the migration single-head check and the `gen:api` drift check, then the written manual flow for condition enforcement, submission persistence and result visibility with the Minimum V1 setting, confirming that no chat endpoint or AI element exists. Write the Minimum V1 section of the demo checklist (enter with a code, start the first activity, refresh without resetting the start, submit with and without a simulated lost response, finish the path and read the results) and its known gaps. This task needs only Batches 1 to 7 and no Full V1 batch. Report every command and result honestly and list unrun checks as unrun.
    - _Requirements: 4.2, 10.4_
    - _Design: Minimum V1 and Full V1, Testing Strategy_

- [ ] 9. Batch 9: Interactive mobile-plan task presentation (mandatory Full V1)
  - Deliverable: the participant view for the `mobile_plan` task type: two offer cards, a details dialog per offer with four tabs, local state only, no tracking, identical in every condition.
  - Prerequisites: Batch 8 merged. Spec 01, Batch 9 or its fake with the typed content DTO. Contract approval of typed content and the presentation requirements (I-1, I-3, I-7) before the batch is authorized.
  - Verification: Vitest and React Testing Library for the view and its keyboard behavior, plus the manual checks named below.
  - Completion: a participant can open each offer's details and read every tab by keyboard or pointer, with nothing recorded about which was opened.
  - Stop point: report and wait for approval. Under time pressure the polish of this view is trimmed before the task itself, and the mocked chat of Batch 10 keeps priority.
  - [ ] 9.1 Build `PlanCatalogView` and the type-selected content view
    - `TaskContentView` selects a view from the typed content's `task_type`, never from the condition, task id or variant id. `PlanCatalogView` shows exactly two cards in stored order (company, marketing text, plan name, data allowance, advertised price and one button that implies no purchase), one dialog per offer titled with the plan name, four tabs in the fixed order and with fixed Hebrew labels, a scrollable countries list without search, filter or letter-range control, and one fixed neutral Hebrew line for an empty tab. All content text is selectable and no copy event is intercepted. No structured answer or selection control exists. The same free-text editor is used.
    - Tests: stored offer order is preserved, the tab order and labels are fixed, no search control exists, the empty-tab line shows for an empty tab, the same content renders identically with and without AI access, and the view is keyed by `activity_id` so its state is discarded when the activity changes.
    - _Requirements: 16.1, 16.2, 16.4_
    - _Design: Participant presentation, Condition parity_
  - [ ] 9.2 Keep the dialog local, accessible and failure-safe
    - Dialog and tab state live in React state only: no request, no server write, no storage, no restoration after a refresh, and no tab, dialog or clipboard event collected. The dialog is modal with a focus trap, focus moves in on open and returns to the opening button on close, Escape closes it, the accessible name is the plan title, tabs follow the tablist pattern with arrow keys that respect right-to-left direction and a visible focus indicator, and the country list is keyboard reachable. Malformed content, or a `task_type` or `schema_version` without a presentation, starts no activity and returns the content-unavailable error with nothing substituted. A rendering failure after a successful start leaves the persisted state and `started_at` untouched and offers a retry that resumes.
    - Tests: opening a dialog and switching a tab send no request and write no storage. Focus enters and returns. Arrow keys move between tabs in right-to-left order. Text is selectable. A malformed or unsupported type returns `content_unavailable` and starts nothing. A render failure after a start changes no persisted value and the retry resumes with the original `started_at`.
    - _Requirements: 16.3, 16.5, 16.6, 5.4_
    - _Design: Participant presentation, Content failures, I-6_
  - [ ] 9.3 Record the manual checks for this batch
    - Manual: read both offers by keyboard only, screen-reader pass over the dialog and tabs, 200 percent zoom, mixed Hebrew and Latin text direction, and a check that the participant text can be selected and copied while no control transfers it anywhere. Record results and gaps. Do not claim accessibility compliance.
    - _Requirements: 16.5_
    - _Design: Participant presentation, Accessibility and RTL_

- [ ] 10. Batch 10: Chat availability, activity context and chat hosting (Full V1)
  - Deliverable: the authoritative activity context that AI Interaction queries, and the activity-view region that mounts the chat component only where chat is available. The batch merges with a stub component, and the real component replaces it at the joint checkpoint Spec 04, Batch 7.
  - Prerequisites: Batch 8 merged. Contract approval of `runtime-activity-context` and `shared-conventions` decision 10 before the batch is authorized. Tests of both orderings of a chat request that overlaps the end of an activity before the chat path is implemented (XD-8). The real component is not a prerequisite for merging Batch 10, which merges with the stub. The real mount is demonstrated at the joint checkpoint Spec 04, Batch 7, which requires this batch, and Full V1 acceptance (Batch 11) requires that checkpoint.
  - Verification: service-level and PostgreSQL tests for the context values and ordering, Vitest for the host region with a stub component.
  - Completion: chat is available exactly when the assignment allows it and the activity is in progress, the label appears once, and no chat request leaves the view otherwise.
  - Stop point: report and wait for approval. Peer review is mandatory (AI condition enforcement, shared contract).
  - [ ] 10.1 Implement `get_activity_context`
    - Under Full V1 only, read-only, taking the caller's `Session` first. `ai_access_allowed` comes from the stored activity row copied from the locked path and never from client input or the latest definition. `activity_active` is true only while the activity is `in_progress` and turns false when the confirming transaction commits. All four combinations occur independently. `NotAssigned` when the participant has no locked assignment, `ActivityNotFound` when the activity is not on the participant's locked path. With no participation row, `get_assignment` decides: unassigned, unlocked or unknown gives `NotAssigned`. For a locked assignment, `get_execution_path` with the caller's `Session` and the `assigned_path_id` and `definition_ref` of that result gives `ActivityNotFound` for an activity not on the path, and otherwise the path's `ai_access_allowed` with `activity_active` false, without creating any row. Any other failure of either read propagates as a technical failure. The result holds no task content, output or chat content. Runtime imports nothing from `ai_interaction`. Both orderings of a chat request overlapping the end of an activity are tested.
    - Tests: the four combinations, both errors, the no-row cases (unassigned, unlocked and unknown give `NotAssigned`; locked with the activity on the path gives its path `ai_access_allowed` and `activity_active` false and writes no row; locked with the activity not on the path gives `ActivityNotFound`; a failing `get_assignment` or `get_execution_path` propagates as a technical failure), at most one activity with `activity_active` true per participant, no content in the result, no write, `activity_active` false from the commit onward, a static check for no import of `ai_interaction`, and the XD-8 ordering tests with a stub caller that reads context before and after the confirmation commits. The message timestamp is not treated as proof of authorization. The authorization decision point is the committed-state read, not the receipt time of a chat request (Spec 04 R1 to R3), and the fake caller exposes the commit instant to prove both orderings.
    - _Requirements: 4.5, 4.6, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 9.9, 9.10_
    - _Design: Cross-module service functions, Chat hosting, XD-8_
  - [ ] 10.2 Build `ChatHost` and the availability rule
    - Mount the `ai_interaction` chat component, which takes only `activityId`, only when Full V1 is on, the current activity has `ai_access_allowed` true and the activity is `in_progress`. Unmount it when the activity is confirmed, make no history or content request from the view otherwise, render no element that reveals a chat feature when access is false, draw no label of its own because the component draws the single mock label, keep the right-to-left layout, keyboard operation and focus indicators of the host region, and show only the current activity's chat. The editor and submit button stay usable while the component reports a pending request. The credential reaches the component through the shared API layer.
    - Tests with a stub component: nothing renders when Full V1 is off, when access is false or when the activity is not in progress. It mounts when all three hold and unmounts after the confirmation. No chat request is made when any condition fails. The editor and submit stay enabled during a pending chat request, including a request pending in another tab (the stale second-tab window before that tab learns of the completion is Spec 04 R7 and test F-9, and Runtime adds no cross-tab mechanism). Exactly one mock label is present in an eligible activity and none in Minimum V1 or without access. Only the current activity's chat is shown.
    - _Requirements: 4.3, 4.4, 10.5, 10.6, 10.16, 10.21, 10.22, 10.23, 10.24, 10.25_
    - _Design: Chat hosting, Availability rule, Label_
  - [ ] 10.3 Check layout parity and condition equivalence
    - Confirm that, apart from the chat region, the order, text and controls of the content and the editor are identical in every condition, and review with a research reader whether the chat region's width change counts as a condition difference. Record the finding. A layout change that would remove the difference is a Batch 10 change, and one that needs a research decision is reported as a gap.
    - Tests: a rendering test that compares the non-chat elements across conditions. Manual: side-by-side review of both conditions.
    - _Requirements: 10.3_
    - _Design: Chat hosting, Layout parity_

- [ ] 11. Batch 11: Spec 03 verification and demo readiness
  - Deliverable: the evidence that the module meets its acceptance criteria and its part of the V1 verification list, its section of the manual end-to-end demo checklist and its known gaps, including the entry-limiting gate.
  - Prerequisites: Batches 1 to 10 merged. The shared CI jobs. For the Full V1 manual acceptance (Task 11.1 Full V1 run and Task 11.2 Full V1 steps) two joint checkpoints must have passed: Spec 04, Batch 7 (the real `ChatPanel` mounted by this module's host, replacing the stub) and Spec 05, Batch 8 with Task 8.2 (real Monitoring history read from the real Spec 04 provider, not a fake and not Spec 04, Batch 4 alone). The Minimum V1 checkpoint (Batch 8) never waits for them. Neither checkpoint requires Batch 11, so the graph has no cycle: Spec 04, Batch 7 needs Batch 10, and Spec 05, Task 8.2 needs Spec 04, Batch 7.
  - Verification: the full backend and frontend suites, lint, type checks, the migration and generation checks, and the Full V1 run with the real chat component and the real Monitoring history.
  - Completion: results are reported with actual commands, failures and skipped checks, and the demo checklist covers the participant steps of this module.
  - Stop point: report and wait for approval.
  - [ ] 11.1 Run the module checks for Full V1
    - Run Ruff, pytest (unit and integration against real PostgreSQL), ESLint, Prettier, TypeScript and Vitest, the migration single-head check and the `gen:api` drift check, then the Full V1 flow with both conditions and a mobile-plan activity. Run the Minimum V1 setting again to show that the fallback holds. The Full V1 acceptance uses the real `ChatPanel` of Spec 04, Batch 7 and the real Monitoring history of Spec 05, Task 8.2 on data produced by real participant and chat flows, and any "no chat was attempted" conclusion from an empty history is not drawn. Report every command and result honestly, and list unrun checks as unrun.
    - _Requirements: 4.2, 10.3, 16.4_
    - _Design: Testing Strategy, Minimum V1 and Full V1_
  - [ ] 11.2 Write the module's demo checklist section and known gaps
    - Add the Full V1 steps to the section written in Task 8.2: confirm that the AI condition shows the chat and the no-AI condition shows nothing, complete a mobile-plan activity, and read the results and the history in Monitoring. Known gaps to add to those of Task 8.2: provisional timing semantics (A1 to A6), the stopped-path dead end, no abandonment detection or time-limit enforcement, no consent or withdrawal screens, no autosave, and the gate that limiting entry attempts by code is mandatory before any real participant and is not built.
    - _Design: Testing Strategy, Items disclosed, Implementation Blockers_
