# Implementation Plan: Spec 02, Participants

**Status:** Draft task plan for Full V1, written by Maor. Provisional. It authorizes no implementation. Nothing here is marked done, and no check listed here has been run.

Implementation owner: Maor. Source documents: `requirements.md` and `design.md` of this spec, `docs/release-scope.md`, `docs/open-decisions.md` and the contracts `participant-entry-and-assignment`, `experiment-definition-access` and `shared-conventions`. Criterion numbers in `_Requirements:_` lines are the local numbers of this spec's `requirements.md`. `_Design:_` lines cite sections, shared decisions (DD-n) and correctness properties (P-n) of this spec's `design.md`.

## How to read this plan

- Each numbered parent task is one batch. The batch number is stable, so the integration plan can cite it as "Spec 02, Batch 4".
- A batch is implemented only after the developer authorizes it, and work stops at the end of the batch for developer approval (`development-workflow.md`). Subtasks are the steps inside one batch.
- Every subtask names its checks. A batch is complete only when all its subtasks pass those checks, the common gates below hold and the batch's completion criteria are observed. Do not tick a task without that evidence.

## Common gates for every batch

- **Authorization.** `python scripts/contract_sync.py check --require-agreed` must report this spec as synchronized with every tracked contract `Agreed` before a batch is authorized for implementation. When this plan was drafted all contracts were Provisional. They are now `Agreed` (2026-12-22). No batch is authorized until a developer records the reviewed hashes and the check reports this spec as synchronized. The tracked contracts are `experiment-definition-access`, `participant-entry-and-assignment` and `shared-conventions`.
- **Checks.** Backend: Ruff, pytest against real PostgreSQL with synthetic fixtures and the injectable clock, no live LLM. Frontend: ESLint, Prettier, the TypeScript compiler, and Vitest and React Testing Library only where the batch lists them. Report actual commands and results, and never report an unrun check as passed.
- **Schema and API artifacts.** A batch that changes models or migrations proves a clean apply and a single Alembic head. A batch that changes the HTTP API regenerates the TypeScript types with the shared `gen:api` command in the same change and passes the drift check.
- **Review.** Mandatory peer review applies to Batches 1 to 4 (schema and migrations, assignment persistence, the freeze transaction, participant identification, the lock, shared contracts). Batches 5 to 9 follow the independent-merge rule only when they stay inside this module and no uncertainty remains. Batch 7 touches the retry and storage policy and also goes to peer review.
- **Documentation.** Update affected documentation, run `npm run lint:md` on changed Markdown files, and record known gaps and actual test results.
- **Data.** Synthetic data only. Participant codes are demonstration labels. No real participant data and no mapping of codes to real persons.

## Shared foundation prerequisites

These are provided once by the coordinated shared-foundation batch that the future integration plan schedules. Spec 02 adopts them and does not build them.

| Capability | Needed by | Note |
| --- | --- | --- |
| Backend skeleton: `main.py`, `core/config`, `core/database`, injectable clock, `db_models.py` | Batch 1 onward | The clock is used for every timestamp and for credential expiry (criterion 15.3) |
| Alembic with a single-head check in CI | Batch 1 | Spec 02's initial migration is merged inside the coordinated initial-models batch |
| Shared UUID alias (Spec 01 U-16) | Batch 1 | Approval of the identifier type gates the schema merge |
| pytest fixtures for real PostgreSQL, synthetic data and the clock | Batch 1 onward | |
| Configuration for `PARTICIPANT_CREDENTIAL_SECRET` (at least 32 bytes, required outside tests) | Batch 4 | Provided through `core/config` and `.env.example` placeholders |
| Researcher route area `/api/v1/researcher/...` and the shared error shape (XD-13, Spec 01 U-12) | Batch 2 onward | |
| Shared API access layer, generated types and the `gen:api` drift check | Batch 5 onward | Features do not implement their own request or error handling |
| MUI theme with Hebrew RTL and the shared components | Batch 5 onward | |
| Experiment shell with child-route `handle` tabs and the loader that the feature revalidates | Batch 5 onward | Provided by Spec 01, Batch 7 |
| Shared seed and reset commands with a fixed module order (DD-10) | Batch 9 | Spec 02's seed runs after the Experiments seed |
| Shared `release_scope` setting, default `minimum` | None | Spec 02 behaves identically in Minimum and Full V1 |

## Scope and fallback

- **Target:** Full V1. Batches 1 to 7 and Tasks 9.1 to 9.3 (Minimum V1 parts) deliver the Minimum V1 spine (design tier P0): creation, assignment, reassignment, unassignment, the freeze warning, entry, identification, locking, listing and the core researcher screens. This set is the official Minimum V1 fallback.
- **Mandatory Full V1 additions:** Batch 8 (design tier P1: copy button, search by code, summary filters, path filter, create-another, filters in the URL). These are mandatory for Full V1 and are the first items trimmed under time pressure, in the order the design gives. The mocked chat and its history keep priority over them (`docs/release-scope.md`).
- **Deferred, with source:** researcher cancellation (Requirement 9, and the cancellation parts of 10.5, 11.7, 12.8 and 13.2) and bulk creation (Requirement 3) are not built. The source is Spec 02 DD-4, the recommendation of Yehli in PR #8, PR #10 and PR #13, `docs/open-decisions.md` XD-12, and the fact that `docs/release-scope.md` lists neither. Criterion 6.8 and the cancellation clauses of 7.3 and 7.6 are excluded for the same reason, because no participant can be cancelled. Assignment history is also not built (DD-4). Its lack is a known gap, and operational logs are not a substitute. Automatic allocation and a researcher-chosen research identifier (OD-12) are not built.
- **Not planned here:** allocation bars and Monitoring deep links (design tier P2). They have no requirement text, and the deep link needs a Spec 05 decision (DD-7).
- **Limiting entry attempts by code** belongs to Runtime's entry route (Spec 03). It is absent in synthetic V1 and mandatory before any real participant. This spec only validates the code format.
- **Known gaps to report, not close:** six-digit codes can be guessed (DD-5). A signed credential cannot be revoked before it expires (DD-3). No researcher authorization (XD-13). No assignment history.

## External dependencies

| Dependency | Provider and contract | Needed by | Work that can proceed alone |
| --- | --- | --- | --- |
| `get_assignment_preview` and `commit_assignment`, with the consistent snapshot, `path_name`, the path order, `ExperimentBusy` and the composite-key target `UNIQUE(id, experiment_id)` on `execution_paths` | Spec 01, Batch 5 (and Batch 1 for the constraint), contract `experiment-definition-access` | Batches 2, 3, 6 and 7 for real integration | A fake `experiments.service` that matches the contract is used until Spec 01, Batch 5 is merged. The fake is a test double only, never a module boundary bypass |
| Experiment shell, tab `handle` metadata and the loader to revalidate | Spec 01, Batch 7 | Batch 5 | The tab can be built and tested with a stub router and a stub loader |
| Entry route that calls `resolve_entry`, `get_assignment` and `lock_assignment`, six-digit validation, credential storage in the participant tab and the bearer header | Spec 03, Batches 2 and 3 (entry, session state, first start with the lock) and Batch 8 for the integration checkpoint (`runtime`), contract `participant-entry-and-assignment` | Real integration at Spec 03, Batch 8, after Batch 4 | Batch 4 is tested against the contract with stub callers. A Runtime stub that holds no local row lock is the test double for the lock |
| `identify_participant` consumer | Spec 04, Batches 2 and 7 (`ai_interaction`) | Real integration at Spec 04, Batch 7, after Batch 4 | Contract-level tests only |
| `list_participants` consumer and the fallbacks | Spec 05, Batches 1 and 8 (`monitoring`), contract `participant-entry-and-assignment` (extended listing, XD-3) | Real integration at Spec 05, Batch 8, after Batch 4 | The listing is tested against the contract. Spec 05 keeps its fallbacks for a failed read |
| Shared seed command, reset command and `gen:api` | Shared foundation | Batch 9 for the seed, every API batch for `gen:api` | Local fixtures and a local OpenAPI export stand in |

## Decisions and approvals that affect these tasks

| ID | Decision | Affected tasks | Needed before | What can proceed meanwhile |
| --- | --- | --- | --- | --- |
| XD-1, DD-1 | Atomic assignment commit, the per-operation transaction boundary, and the lock committing its own transaction | 2.2, 2.3, 4.3 | Carried by the Agreed contracts (2026-12-22) | Batch 1, and the fake Experiments service |
| DD-2, U-21 | Warning and confirmation from one consistent preview, and the retryable `ExperimentBusy` | 2.1, 6.1, 6.2 | Carried by the Agreed contracts (2026-12-22) | |
| DD-3, XD-2 | Signed 24-hour identity-only credential, bearer transport, participant-side `sessionStorage` policy | 4.1, 4.2 | Interface carried by the Agreed contract (open decision 1). The signed credential form is reviewed in Batch 4. Synthetic V1 only | Everything outside Batch 4 |
| DD-4, XD-12 | Deferral of cancellation, bulk creation and assignment history | Scope section | Already decided for V1. Edits to the requirements text are a separate joint PR | Not applicable |
| DD-5, C-6 | Six-digit codes and the entry-attempt limit owned by Runtime | 1.2, 4.1 | The limit before any real participant | Synthetic V1 without a limit |
| DD-11 | Request identifier lifecycle and the three-field `sessionStorage` metadata | 3.1, 7.1, 7.2 | Joint review of the storage proposal before Batch 7 is authorized | The server side (Batch 3) and the page-memory fallback |
| DD-16 | Expected-path precondition with three states | 2.2, 6.2 | Peer review in Batch 2 | |
| XD-3, CG-7 | Extended `list_participants` for Monitoring | 4.5 | Carried by the Agreed contract (2026-12-22) | The operation itself |
| XD-10 | Identifier uniqueness and linkage guarantees | 1.1 | Carried by the Agreed contracts (2026-12-22) | |
| XD-13, D6 | Researcher route area without login | 2.4 | Batch 2 is authorized | |
| DD-8, C-9 | Shared location of Hebrew reason messages | 6.1 | Batch 6 is authorized | A local copy until a shared home exists |
| DD-7, C-8 | Monitoring deep link parameter | None | Not planned | Not applicable |
| OD-12, OD-16 | Research identifier and assignment history | None | Research and joint decision, not V1 | Not applicable |

## Tasks

- [x] 1. Batch 1: Participant schema, constraints and code generation
  - Deliverable: the participant table with its constraints and migration, and server-side generation of unique six-digit codes. This is the module's part of the coordinated shared-foundation initial-models batch.
  - Prerequisites: foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. Spec 01, Batch 1 merged for the foreign-key targets. The identifier type and the uniqueness guarantees are carried by the Agreed contracts.
  - Verification: raw-SQL constraint tests on real PostgreSQL, unit tests for code generation, migration apply with one head.
  - Completion: each invalid raw insert is rejected by the database, and concurrent creations never share a code.
  - Stop point: report and wait for approval. Peer review is mandatory (schema, migration, identifier guarantees).
  - [x] 1.1 Define the participant model, constraints and migration
    - Columns: `id`, `experiment_id`, `code`, `assigned_path_id`, `definition_ref`, `assigned_at`, `locked_at`, `creation_request_id`, `creation_requested_path_id`, `created_at`, `updated_at`. Time values are `timestamptz` UTC from the injectable clock. The model holds no name, contact data or free text, and no consent, withdrawal, progress, submission or interaction data. No row is ever deleted, so identifiers are never reused.
    - Constraints: unique `code` with a six-to-twelve-digit `CHECK`, composite foreign key `(assigned_path_id, experiment_id)` to `execution_paths(id, experiment_id)`, path, reference and assignment time all null or all set, a lock requires an assignment, and `UNIQUE(experiment_id, creation_request_id)`. `experiment_id` is not null and no code updates it. `definition_ref` has no foreign key.
    - Tests on real PostgreSQL with raw SQL: duplicate code, non-digit code, path without reference, lock without path, null `experiment_id`, and a path of another experiment are each rejected. A second row for the same experiment and request identifier is rejected, and the same identifier in another experiment is accepted. The model has one current assignment per participant by construction. Migration applies with exactly one head.
    - _Requirements: 1.3, 1.4, 1.13, 4.7, 6.6, 15.2, 15.3, 15.8, 16.5_
    - _Design: Data models, Constraints, Time, P18_
  - [x] 1.2 Implement server-side code generation
    - `codes.py` draws six digits with `secrets.randbelow` and a replaceable randomness source for tests. Each insert attempt runs inside a savepoint, only a violation of the code constraint triggers a new draw, and ten collisions raise `CodeSpaceExhausted`. The code is never derived from the identifier, from researcher text or from personal data, and no researcher input supplies it. No replacement or regeneration exists.
    - Tests: format and zero padding. A forced collision succeeds on the next draw. Ten collisions raise `CodeSpaceExhausted`. Concurrent inserts from threads with a barrier yield distinct codes and no failure from a collision alone (P1).
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.6_
    - _Design: Code generation, P1_

- [x] 2. Batch 2: Researcher assignment writer, preview endpoint and overview
  - Deliverable: the researcher API to assign, reassign and unassign a path before the lock, with the freeze applied inside the same transaction through the Experiments commit, and the endpoints that give the researcher interface its preview and its roster overview.
  - Prerequisites: Batch 1 merged. XD-1, DD-1, DD-2 and U-21 are carried by the Agreed contracts. A fake `experiments.service` that matches the contract until Spec 01, Batch 5 is merged.
  - Verification: integration tests on real PostgreSQL for atomicity, the precondition and every outcome class, including lost connections. Concurrency tests with threads and a barrier.
  - Completion: a new session sees the assignment together with its freeze or neither, and no refused or unknown write overwrites another researcher's change.
  - Stop point: report and wait for approval. Peer review is mandatory (assignment persistence, the freeze transaction, execution-path allocation).
  - [x] 2.1 Define errors, the preview endpoint and the Experiments call seam
    - `errors.py` with the named exceptions and the single HTTP mapping from the design (`PATH_NOT_ASSIGNABLE` with its reason code, `CONFIRMATION_REQUIRED`, `CONFIRMATION_STALE`, `ASSIGNMENT_LOCKED`, `ASSIGNMENT_CHANGED`, `ASSIGNMENT_NOT_SAVED`, `ASSIGNMENT_NOT_CONFIRMED`, `EXPERIMENT_BUSY`, not-found errors). The assignment-preview endpoint relays the Experiments preview, including the confirmation, and is the only response from which a freeze warning is built. `ExperimentBusy` is propagated as a retryable error with no partial data. `participants` imports only `experiments.service` and its DTOs.
    - Tests: every exception has exactly one mapping. A busy preview returns 409 `EXPERIMENT_BUSY` with no data (P24). A static check shows no import of another module and no table read of another module (P17).
    - _Requirements: 4.4, 4.9, 4.10, 16.2, 16.3_
    - _Design: Researcher HTTP resources, Error handling, DD-2, P17, P24_
  - [x] 2.2 Implement the single assignment writer with the three-state precondition
    - One row-locked function that assigns one participant per request and never several at once: lock the participant row, refuse a lock with `AssignmentLocked`, treat an already-current unlocked target as a success without a write and without calling Experiments, check `expected_path_id` (omitted means none, null means unassigned, a path means that path) and answer `AssignmentChanged` on a mismatch, then call `commit_assignment` with the same `Session`, store the requested path with only the returned `definition_ref` and `experiment_id`, set `assigned_at` and commit once. Success is sent only after that commit. A rejection from Experiments rolls back and is never swallowed. Presence of `expected_path_id` is read from the parsed body so an omitted field differs from a null.
    - Tests: first assignment freezes, a rejected commit leaves the previous assignment and the freeze state, a reassignment replaces the reference and never keeps the old one, a same-path repeat writes nothing (P16), a path of another experiment is refused by the service and by raw SQL. Omitted, null and path-valued preconditions over HTTP, with a stale expected value still succeeding when the requested state already holds, and a locked participant giving `ASSIGNMENT_LOCKED` before the precondition is read (P20). The wrapper on the Experiments service shows that it is called exactly once per real write and zero times for a no-op.
    - _Requirements: 4.4, 4.5, 4.6, 4.7, 6.1, 6.2, 6.3, 6.4, 6.5, 6.7, 6.9, 6.10, 6.11, 6.12, 6.13, 7.1, 7.2, 7.4, 7.5, 12.4, 12.5, 15.5_
    - _Design: Transaction ownership, Assign or reassign, DD-1, DD-16, P4, P5, P6, P16, P20_
  - [x] 2.3 Classify write outcomes and test lost connections
    - Distinguish a confirmed rollback, another writer's change, an uncertain commit and a confirmed success. A server-raised error for a statement is a confirmed rollback. A broken connection, a timeout or a missing reply is `ASSIGNMENT_NOT_CONFIRMED` with outcome `unknown`, never "not saved" and never "unassigned". After a response the state read is labeled as an observation.
    - Tests on the real connection, from a new session each time: terminating the backend before `COMMIT` stores nothing. A wrapper that lets `COMMIT` run and loses the reply stores the assignment and any freeze together. Both report `unknown`. Run for assign, reassign and unassign, on a frozen and on a not frozen experiment. An explicit retry with the original expected state succeeds without a write when the target is current, assigns when nothing was stored, and gives `ASSIGNMENT_CHANGED` or `ASSIGNMENT_LOCKED` after a competing change. A change to B and back to A between reads is documented as undetected (DD-16 limit).
    - _Requirements: 6.3, 6.11, 7.4, 8.3, 15.5_
    - _Design: Outcomes of a write, P4, P19, P21_
  - [x] 2.4 Implement unassignment, the overview endpoint and the route area
    - Unassignment removes the assignment before the lock, keeps the record, code and experiment membership, never changes the freeze, is a success no-op for an unassigned participant, and uses the same writer and precondition. The overview returns the roster with the derived status (`unassigned`, `assigned`, `locked`), `assigned_path_id`, `created_at`, `assigned_at`, the frozen flag and per-path facts, and no confirmation and no `locked_at`. All researcher endpoints sit under the distinct researcher route area, and every endpoint validates identifiers, request identifiers and text length on the server.
    - Tests: removing the last assignment leaves the experiment frozen. Assigning after an unassignment follows the normal path. A locked participant refuses removal. Status derivation for every field combination. The overview contains no `locked_at`, no confirmation and no field that calls a locked participant started.
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 11.3, 12.1, 13.6, 15.1, 15.7_
    - _Design: Derived status and its transitions, Researcher HTTP resources, P14_
  - [x] 2.5 Prove the concurrent assignment races
    - Threads with a barrier: two researcher writes to one participant end in one order. Two assignments of different participants of one experiment serialize on the experiment row with one freeze and no deadlock, because the participant row is always locked first. Each case checks that no acknowledged result contradicts the final state.
    - _Requirements: 12.1, 12.5_
    - _Design: Concurrency and the lock, P8_

- [x] 3. Batch 3: Participant creation with a request identifier and optional assignment
  - Deliverable: creation of one participant in an experiment, with or without a path, that is safe to retry and reports the creation outcome apart from the assignment outcome.
  - Prerequisites: Batch 2 merged.
  - Verification: integration tests on real PostgreSQL for replay, mismatch, concurrent duplicates and uncertain commits.
  - Completion: a confirmed creation is never lost or duplicated by a retry, and a replay can never change an assignment or a lock.
  - Stop point: report and wait for approval. Peer review is mandatory (research data persistence, retry safety).
  - [x] 3.1 Implement creation with the experiment-scoped request identifier
    - Transaction 1 inserts with `ON CONFLICT (experiment_id, creation_request_id) DO NOTHING` and stores the requested path or null. A replay with the same path returns 200 with the current state and runs no assignment step and no `commit_assignment`. The same identifier with another path gives `REQUEST_ID_MISMATCH` and writes nothing. The same identifier in another experiment is an unrelated request. A creation whose commit is lost or unanswered returns 503 `CREATION_NOT_CONFIRMED`, asserts no record or code and starts no assignment. An unknown experiment gives `ExperimentNotFound` and persists nothing. Creation does not freeze an experiment, and a frozen experiment still accepts creation.
    - Tests (P2): two threads with one identifier create one row and both receive it. A forced rollback of the winner lets the other create it. A replay after a reassignment, after an unassignment and after the lock returns the current state with zero Experiments calls. The two uncertain-commit hooks leave no row or one row, and the same request reconciles to one row either way (P3, P22).
    - _Requirements: 1.1, 1.5, 1.6, 1.7, 2.2_
    - _Design: Create participant with an optional assignment, DD-11, P2, P3, P22_
  - [x] 3.2 Implement the optional assignment step of a combined creation
    - After a confirmed creation commit, run the assignment through the Batch 2 writer in a second transaction with an explicit expected null. The response separates the creation outcome from the assignment outcome (`none`, `assigned`, `refused` with its code, `unknown`), always names the created participant and code, and reports an observed current state labeled as such. A refused or unknown assignment keeps the record, identifier and code, and leaves the freeze as a confirmed rollback left it. The retry is the explicit assignment action for the same record, never a creation replay.
    - Tests: a rejected commit gives 201 with the participant and `refused`. A forced write failure gives `ASSIGNMENT_NOT_SAVED`. With a barrier between the two transactions, another session's different assignment gives `ASSIGNMENT_CHANGED`, a lock in between gives `ASSIGNMENT_LOCKED`, the same path in between gives `assigned` with no write, and assign then unassign in between proceeds. In every case the created participant stays and nothing set by the other session is overwritten (P19, P20).
    - _Requirements: 1.2, 1.8, 1.9, 1.11_
    - _Design: Assign or reassign, DD-12, P3, P19, P20, P21_

- [x] 4. Batch 4: Entry, credential, identification, lock and listing (cross-module service interface)
  - Deliverable: the service functions that Runtime, AI Interaction and Monitoring call: entry by code, identification by credential, assignment read, the idempotent lock in its own transaction, and the roster listing.
  - Prerequisites: Batches 1 and 2 merged. The three contracts are Agreed. The signed credential form (DD-3, XD-2) is reviewed in this batch (contract open decision 1). The configured credential secret.
  - Verification: contract-shape tests, credential tampering tests, lock and concurrency tests on real PostgreSQL with a stub Runtime caller.
  - Completion: each entry case is told apart, the lock survives a later caller failure, and nothing here reports a locked participant as started.
  - Stop point: report and wait for approval. Peer review is mandatory (participant identification, shared contracts, the lock).
  - [x] 4.1 Implement the credential
    - `credentials.py`: HMAC-SHA256 token with version, participant id, issue and expiry from the injectable clock, valid for 24 hours, constant-time comparison, secret of at least 32 bytes and a refusal to start without it outside tests. The credential carries identity only. Any failed check raises `InvalidCredential` without saying which. It is never logged.
    - Tests: round trip, tampering at each of the three parts, truncation, wrong version, expiry at the boundary on the injectable clock, a signature from another secret, a short secret rejected at startup. A reassignment or unassignment does not invalidate a credential, and a later entry does not invalidate an earlier one.
    - _Requirements: 10.6, 10.7, 10.13, 10.15, 10.18, 15.4_
    - _Design: Credential, P12, P23_
  - [x] 4.2 Implement `resolve_entry`, `identify_participant` and `get_assignment`
    - `resolve_entry` normalizes the code (trim, six ASCII digits) and returns the participant id, a credential and the current assignment with `locked`, only for an assigned participant. A malformed or unknown code raises `UnknownParticipantCode` with no hint of which. An unassigned participant raises `NoAssignment` with no credential and is never reported as ready. An assigned unlocked participant is valid with `locked` false. A locked participant gets the locked values unchanged on re-entry. `identify_participant` returns only the participant id and takes no session. `get_assignment` returns the current values, raises `ParticipantNotFound` for an unknown id and `NoAssignment` for an unassigned one. None of them changes assignment or lock state, none returns personal data, progress or timing, and an unassigned participant cannot start.
    - Tests: each entry outcome (P10), repeated reads return the same values for unchanged state (P11), a removed assignment is never returned, a reassignment is reflected at once, contract tests that every function returns DTOs and no ORM object and leaves `updated_at` unchanged, and no field in any result expresses progress or completion.
    - _Requirements: 1.10, 2.7, 7.3, 7.6, 10.1, 10.2, 10.3, 10.4, 10.8, 10.9, 10.10, 10.11, 10.12, 10.14, 10.16, 10.17, 12.7, 16.1, 16.4_
    - _Design: Cross-module service interface, Entry and lock, P10, P11, P12_
  - [x] 4.3 Implement `lock_assignment` in its own transaction
    - The function takes no session. It opens its own short `Session`, locks the participant row, stores `locked_at` once and commits before returning `experiment_id`, `assigned_path_id` and `definition_ref` as current at that moment. A repeat returns the same values and the same stored lock time without a write. An unknown participant raises `ParticipantNotFound`, an unassigned one raises `NoAssignment` and locks nothing. No operation releases a lock. The lock is never reported as an activity that started.
    - Tests (P6, P7, P9): a stub Runtime caller that holds no local row lock calls the lock, then raises. A new session sees the lock and the original time, and a retry returns the same values. A forced failure in `get_execution_path` after the lock leaves the lock. When the commit is lost before the server processes it, nothing is stored and a retry locks. When the commit ran and the reply is lost, a retry returns the same values.
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.8, 11.9, 11.10, 11.11, 11.12, 12.6_
    - _Design: Entry and lock, Transaction ownership, DD-1, P6, P7, P9_
  - [x] 4.4 Prove the lock against competing researcher actions
    - Threads with a barrier: lock against reassignment (the reassignment first gives the lock the reassigned values), lock against unassignment (the unassignment first makes the lock raise `NoAssignment` and blocks the start), and the lock first (the competing change fails with `AssignmentLocked` and the locked assignment is unchanged). The unassignment-then-lock and reassignment-then-lock orders return what the final state holds, and no acknowledged result contradicts it.
    - _Requirements: 11.4, 11.5, 11.12, 12.1, 12.2, 12.3, 12.4, 12.6_
    - _Design: Concurrency and the lock, P8_
  - [x] 4.5 Implement `list_participants`
    - Returns for each participant the id, code and, only for an assigned participant, the assigned path id together with the stored `definition_ref`, ordered by creation time and then id. It has no lock field, no status field and no cancellation indicator. An experiment with no participants returns an empty list. An unknown experiment raises `ExperimentNotFound` (established through the Experiments preview), and `ExperimentBusy` is propagated and never turned into an empty list. Monitoring may not call any other operation of this module.
    - Tests: order is stable, path and reference are present together or absent together, the DTO has no lock or status field (P13), unknown differs from empty, a busy preview propagates, and no operation other than the listing is permitted for `monitoring` (documented allowed callers).
    - _Requirements: 13.1, 13.3, 13.4, 13.5, 13.6, 13.10, 13.11, 13.12_
    - _Design: Cross-module service interface, DD-6, P13_

- [x] 5. Batch 5: Participants tab, roster and status display
  - Deliverable: the Hebrew right-to-left Participants tab inside the experiment shell, with the roster, the status chips, counts, locked-row presentation and shell revalidation.
  - Prerequisites: Batch 2 merged. Shared API layer, theme and `app/` routing. Spec 01, Batch 7 for the shell, or a stub shell for tests.
  - Verification: Vitest and React Testing Library for the roster model and the revalidation, and the manual checks named below.
  - Completion: a researcher sees every participant with code and status, and never sees a locked participant described as started.
  - Stop point: report and wait for approval.
  - [x] 5.1 Register the tab route and build the roster
    - The feature exports its route with the tab `handle` metadata and imports nothing from the experiments feature. A table shows code, status chip (icon and text, never color alone), path name, creation time and actions in the server order. A locked row disables its actions and states "נעול, לא ניתן לשינוי". A note explains that a lock does not show that the participant started. Empty experiment and empty filter states have explanations. All text is Hebrew with RTL layout, from the shared theme and shared components. Every control is keyboard operable with a visible focus indicator. The feature provides no participant entry screen.
    - Tests: status mapping to chip text, no wording says a locked participant started or is in progress (P14), counts are computed over the whole experiment, and the roster model never orders by fill level.
    - _Requirements: 2.5, 13.7, 13.8, 13.9, 14.1, 14.7, 14.9, 14.10_
    - _Design: Frontend structure, Roster and summary, P14_
  - [x] 5.2 Add the API wrappers, Hebrew messages and shell revalidation
    - Wrappers over `shared/api` only. A central Hebrew message map per status and per error code. After any successful create, assign, reassign or unassign, and after a failure that reveals changed state, the feature calls the router's revalidation so the shell header changes without a reload. A refusal with `ASSIGNMENT_LOCKED` refreshes the overview. A failed save keeps the entered data.
    - Tests: after a successful assignment the shell loader is revalidated. `ASSIGNMENT_LOCKED` refreshes the displayed state. Every error code has a Hebrew message.
    - _Requirements: 14.5, 14.6, 14.11_
    - _Design: Shell revalidation and deep links, Error handling_
  - [x] 5.3 Record the manual checks for this batch
    - Manual: keyboard-only pass over the roster, screen-reader pass over the status chips, 200 percent zoom, contrast of the chips, and confirmation that no text says a locked participant started. Add the results to the Spec 02 part of the demo checklist and state anything not verified. Do not claim accessibility compliance.
    - _Requirements: 13.9, 14.7_
    - _Design: Manual checklist items_

- [x] 6. Batch 6: Assignment dialogs and the freeze warning
  - Deliverable: the reassign, assign and unassign dialogs, with the freeze warning built from one preview, disabled path choices with reasons, and correct handling of rejections, stale confirmations, busy previews and unknown outcomes.
  - Prerequisites: Batches 2 and 5 merged. Spec 01, Batch 5 for real integration. A shared location for the Hebrew reason messages, or a local copy (DD-8).
  - Verification: Vitest and React Testing Library for the warning flow and the path choice list, and the manual checks named below.
  - Completion: the warning, the issues, the path names, the eligibility of each choice and the confirmation always describe one state, and an assignment is never sent without a confirmation that came from the latest preview.
  - Stop point: report and wait for approval.
  - [x] 6.1 Build the path choice list and the preview fetch
    - Every path of the participant's experiment and no other. Not assignable paths are disabled with every issue written as Hebrew text under the choice. At least one assignable path stays selectable. Each choice shows its name, the number of participants on it and how many are locked, taken from the roster as information only, in the preview's order. No choice is preselected, highlighted or recommended, and the current path is marked. The eligibility rules of Spec 01 are not duplicated. A busy preview shows a retry message with no warning, no issue from older data, a disabled confirmation and no request.
    - Tests: no preselected choice and no recommended label, disabled choices carry text reasons, counts never reorder the list, a busy preview disables confirmation and sends nothing (P15, P24).
    - _Requirements: 4.1, 4.2, 4.3, 4.9_
    - _Design: Allocation, Dialogs, DD-2, DD-15, P15, P24_
  - [x] 6.2 Build the freeze warning and the confirmation flow
    - Before the first assignment of an experiment that is not frozen, even when every path is assignable, show a Hebrew warning that lists every path that is not assignable with every reason, states that editing the definition and adding paths become unavailable, and offers cancel or confirm. Cancel changes nothing and sends no request. Confirm passes the confirmation unchanged. A frozen preview shows no warning and sends no confirmation. A rejection (not assignable, not found, wrong experiment, missing or stale confirmation) refetches the preview, re-renders the choices with the current reasons, clears a selection that is no longer assignable and drops the old confirmation, and a changed definition shows a refreshed warning that needs a new confirmation. Identical content frozen meanwhile proceeds without a new warning. The state shown after a standalone `ASSIGNMENT_NOT_CONFIRMED` is an observation, with a retry that keeps the original expected state. Dialogs trap focus and return it, and the unassign confirmation uses the destructive color of the theme. Assignment and unassignment requests always send `expected_path_id`.
    - Tests: the warning is built from the preview response only. Stale-confirmation and not-assignable rejections trigger a new preview. A refused or unknown outcome is described as such. The request always carries `expected_path_id`, including an explicit null.
    - _Requirements: 4.8, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 5.9, 5.10, 5.11, 5.12, 5.13, 5.14_
    - _Design: Dialogs, Freeze warning, One source for the warning, Refresh after a rejection, P15_
  - [x] 6.3 Record the manual checks for this batch
    - Manual: keyboard-only pass over both dialogs, screen-reader pass over the warning and the disabled reasons, 200 percent zoom, and an end-to-end check that assignment shows the header read-only without a reload once Spec 01, Batch 7 is available. Record results and gaps.
    - _Requirements: 14.7_
    - _Design: Manual checklist items_

- [ ] 7. Batch 7: Creation dialog and the request lifecycle
  - Deliverable: the creation dialog that creates a participant, shows the code, and recovers safely from lost replies and reloads, with creation and assignment outcomes shown separately.
  - Prerequisites: Batches 3 and 6 merged. Joint review of the three-field `sessionStorage` metadata (DD-11) before the batch is authorized. If review rejects it, the page-memory fallback is built and the storage tasks are dropped by decision.
  - Verification: Vitest and React Testing Library with a fake `sessionStorage` and a real server for the replay cases.
  - Completion: one logical submission never creates two participants, a reload never sends a request by itself, and no code or credential reaches any browser storage.
  - Stop point: report and wait for approval. Peer review is mandatory (retry safety and storage policy).
  - [ ] 7.1 Build the creation dialog and its submission lifecycle
    - One `request_id` per logical submission, frozen with the requested path at the first send and reused by every retry. While the outcome is `unknown`, the path choice, the confirmation step, create-another and a new creation are disabled, and the only action is the explicit same-request retry. A fresh identifier is used only after a confirmed or definitely rejected outcome. With a path and a not frozen experiment the freeze warning comes first, and cancelling creates no record. On a confirmed creation the dialog shows the new code, and a refused or unknown assignment still shows the participant and code, says why or that the outcome is unknown, shows the observed state, and offers the explicit assignment action for the same record and never a creation retry. A 201 is described as created now and a 200 as already existing, never as each other. `REQUEST_ID_MISMATCH` shows a conflict message, sends no request, allocates no identifier and creates nothing.
    - Tests (P22): identifier generation is spied, so a timeout, close, reopen and path edit allocate none. Retry sends the same identifier and path. Replay is shown as the current state with no assignment outcome. Cancelling the warning sends no creation request.
    - _Requirements: 1.2, 1.9, 1.11, 1.12, 14.2, 14.3, 14.4, 14.12_
    - _Design: Dialogs, Submission lifecycle, DD-11, DD-12, P22_
  - [ ] 7.2 Add the pending-creation metadata and its fallback
    - Before the first send, store exactly the experiment id, `request_id` and requested path id (or null) under the per-experiment `sessionStorage` key. Restore only validates and shows the entry in the `unknown` state, never sends a request, and keeps new creation unavailable until the request returns 201, a 200 replay or a definite error. Clear after those outcomes and on `REQUEST_ID_MISMATCH`, keep after `CREATION_NOT_CONFIRMED`, a network error, a timeout and a 5xx answer. Unavailable or throwing storage falls back to page memory with a Hebrew notice and never blocks creation. Malformed, foreign or oversized values are removed with a notice. The researcher feature persists no code, credential, confirmation token, participant record or search text anywhere else, and none appears in a URL, router state or history state.
    - Tests: write precedes the first request, the value has exactly three keys, reload sends zero requests until the retry is activated, and one per activation. The retry returns 201 after a lost commit and 200 after a lost reply. After a 201 the storage holds no code or record. Storage that throws leaves creation working. A static check finds no write of a code, credential, confirmation, participant record or search text to browser storage (P18).
    - _Requirements: 15.4_
    - _Design: Pending creation metadata, Where the code and the credential may travel and rest, DD-11, P18, P22_
  - [ ] 7.3 Record the manual checks for this batch
    - Manual: reload during an unresolved submission and reconcile it, keyboard-only pass over the dialog, screen-reader pass over the outcome messages, and a check that the roster shows a duplicate if a tab was closed mid-submission. Record results, and the accepted limit that a closed tab loses the metadata.
    - _Requirements: 14.7_
    - _Design: Manual checklist items_

- [ ] 8. Batch 8: Participants tab usability for Full V1
  - Deliverable: the roster usability features of the design's P1 tier. They are mandatory for Full V1 and are trimmed first under time pressure, in the order given below.
  - Prerequisites: Batches 5 and 6 merged.
  - Verification: Vitest and React Testing Library for the roster model and the URL state.
  - Completion: a researcher can find a participant by code, filter by status and path, copy a code and create several participants in a row without a default path.
  - Stop point: report and wait for approval. Cut order if time runs out: path filter, filters in the URL, clickable summary, create-another, search by code. Plain counts and the roster remain.
  - [ ] 8.1 Add the code copy button, code search and clickable summary
    - A copy button on each code uses the clipboard API and, on an insecure address, selects the text and asks the researcher to copy, with a polite live region announcement. Search is a labeled field that filters a substring of the code in the browser only, and its text is never sent, stored, put in a URL or logged. The summary shows all, unassigned, assigned and changeable, and locked counts as toggle buttons with `aria-pressed` that filter the roster and clear on a second activation.
    - Tests: the filter combination, counts over the whole experiment, search text reaches no request, URL, storage or log call (static check, P18), and the toggle semantics.
    - _Design: Roster and summary, DD-17, P18_
  - [ ] 8.2 Add the path filter, URL-held filters and create-another
    - A path select (all, each path by name, no path). Status and path filters live in the URL search parameters and hold only an enumerated value and a path id. Create-another resets the form, drops the finished submission, generates a new `request_id` and never remembers the previous path.
    - Tests: filter round trip through the URL holds only `status` and `path`, create-another is available only after a confirmed or definitely rejected outcome, and no path is ever preselected.
    - _Design: Roster and summary, Dialogs, DD-15, DD-17_

- [ ] 9. Batch 9: Seed, module verification and demo readiness
  - Deliverable: the synthetic participant seed, the evidence that the module meets its acceptance criteria and its part of the V1 verification list, and its section of the manual end-to-end demo checklist.
  - Prerequisites: Minimum V1 (Tasks 9.1 to 9.3 apart from the Full V1 additions): Batches 1 to 7 merged, with no dependency on Batch 8. Full V1 additions: Batch 8 merged as well, and the Full V1 Experiments seed profile (Spec 01, Task 9.4) for the Full V1 participant set. The Experiments seed. Shared CI jobs for tests, drift check and migration head.
  - Verification: Minimum V1: the full backend and frontend suites, lint, type checks, the migration and generation checks, and the researcher flow without the Batch 8 features. Full V1 adds: the Batch 8 tests and the checks over the Batch 8 features.
  - Completion: Minimum V1: results are reported with actual commands, failures and skipped checks, and the demo checklist covers the core researcher steps. Full V1 adds: the same reporting for Batch 8 and its checklist steps. Minimum V1 completion never waits for Batch 8.
  - Stop point: report and wait for approval.
  - [ ] 9.1 Provide the idempotent synthetic seed
    - `seed.py` builds participants through the service functions after the Experiments seed, with fixed request identifiers per experiment so a rerun finds its own rows as replays, and fixed demonstration codes inserted by the seed only. The set is built per Experiments seed profile: the Minimum V1 set (one unassigned participant, two assigned participants on different paths and one locked participant) uses the Minimum experiment, and the Full V1 set uses only the separate Full V1 experiment of Spec 01, Task 9.4, which was created complete before any assignment because assignment freezes a definition. The seed never extends or edits an experiment that already has assignments, and the Full V1 profile has its own fixed request identifiers and codes. A separate reset command limited to development and test databases removes them. No real person or personal data.
    - Test: running each profile twice leaves one set per profile, the replay never touches an assignment set by a later step, the Full V1 set assigns only after its experiment is complete, and the Minimum V1 experiment is not changed by the Full V1 seed. The seed order (Experiments profile, then Participants profile, per profile) is recorded for the integration plan.
    - _Requirements: 15.6_
    - _Design: Migration and seed, DD-10_
  - [ ] 9.2 Run the module checks and the Minimum V1 fallback
    - Run Ruff, pytest (unit and integration against real PostgreSQL), ESLint, Prettier, TypeScript and Vitest, the migration single-head check and the `gen:api` drift check. Then run the researcher flow without the Batch 8 features to show that the fallback holds. This part needs only Batches 1 to 7. Once Batch 8 is merged, repeat the checks and run the Batch 8 features as the Full V1 addition. Report every command and result honestly, and list unrun checks as unrun.
    - _Requirements: 15.1, 15.3, 15.4_
    - _Design: Testing strategy_
  - [ ] 9.3 Write the module's demo checklist section and known gaps
    - Minimum V1 steps (Batches 1 to 7): create a participant without a path and read the code, assign a path, see the freeze warning, confirm, and see the header change to read-only without a reload. Enter the code in Runtime, reassign before the lock, start the first activity, and confirm that the row shows locked and that reassign and unassign are unavailable. Confirm that no text says a locked participant started.
    - Known gaps to list: guessable six-digit codes and no entry-attempt limit, no credential revocation, no authorization, no assignment history, no cancellation or bulk creation, and integration depends on Specs 01, 03, 04 and 05.
    - Full V1 additions (after Batch 8): copy the code with the copy button, find a participant by code search, filter by status and path, and create several participants with create-another, confirming that no path is preselected.
    - _Design: Manual checklist items, Items for pull request disclosure_
