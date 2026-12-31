# Implementation Plan: Spec 04, AI Interaction

**Status:** Draft task plan for Full V1, written by Maor on Yehli's behalf as a working draft. The repository cannot verify a delegation of authority, so Yehli's review of this plan is the check (`docs/open-decisions.md`). Provisional. It authorizes no implementation. Nothing here is marked done, and no check listed here has been run. Yehli, who owns the implementation of this spec, reviews the plan in the pull request.

Implementation owner: Yehli. Source documents: `requirements.md` and `design.md` of this spec, `docs/release-scope.md`, `docs/open-decisions.md` and the contracts `ai-interaction-records-access`, `runtime-activity-context`, `participant-entry-and-assignment` and `shared-conventions`. Criterion numbers in `_Requirements:_` lines are the local numbers of this spec's `requirements.md`. `_Design:_` lines cite sections, joint decisions (JD-n), local decisions (LD-n) and tests (U-n, I-n, F-n, M-n) of this spec's `design.md`.

## How to read this plan

- Each numbered parent task is one batch. The batch number is stable, so the integration plan can cite it as "Spec 04, Batch 3".
- A batch is implemented only after the developer authorizes it, and work stops at the end of the batch for developer approval (`development-workflow.md`). Subtasks are the steps inside one batch.
- Every subtask names its checks. A batch is complete only when all its subtasks pass those checks, the common gates below hold and the batch's completion criteria are observed. Do not tick a task without that evidence.
- All of this module is Full V1. Under Minimum V1 the module registers no router and creates no record.

## Common gates for every batch

- **Authorization.** `python scripts/contract_sync.py check --require-agreed` must report this spec as synchronized with every tracked contract `Agreed` before a batch is authorized for implementation. The tracked contracts are now `Agreed` (2026-12-22), but no `contract-state.json` hash is recorded yet, so the spec is not synchronized and no batch is authorized yet. The tracked contracts are `ai-interaction-records-access`, `participant-entry-and-assignment`, `runtime-activity-context` and `shared-conventions`.
- **Retry mechanism gate.** The retry-identification mechanism (OD-4, the client request key with an exact-text comparison) had to be approved before the chat path of Batch 3 is implemented. It is decided, with the persistence and recovery rules, in the design's "Decided mechanism (DG-10 and DG-12)". The concurrency and uncertain-outcome tests of Task 3.5 are still a gate before that batch is merged.
- **Checks.** Backend: Ruff, pytest against real PostgreSQL with synthetic fixtures and the injectable clock, no live LLM call and no network call from the mock source. Frontend: ESLint, Prettier, the TypeScript compiler, and Vitest and React Testing Library for the logic the batch lists. Report actual commands and results, and never report an unrun check as passed.
- **Schema and API artifacts.** A batch that changes models or migrations proves a clean apply and a single Alembic head. A batch that changes the HTTP API regenerates the TypeScript types with the shared `gen:api` command in the same change, using the `full` schema, and passes the drift check.
- **Review.** Mandatory peer review applies to Batches 1 to 4 (schema and migrations, AI condition enforcement, persistence of interaction records, shared contracts, evaluation of data integrity) to Batch 6 (retry and failure semantics visible to the participant) and to Batch 7 (integration of shared contracts, as its stop point states and as `docs/integration-plan.md` requires for `S04-B07`). Batch 5 follows the independent-merge rule only when it stays inside this module and no uncertainty remains.
- **Documentation.** Update affected documentation, run `npm run lint:md` on changed Markdown files, and record known gaps and actual test results.
- **Data.** Synthetic data only. The mock source uses invented content and no network. Message content, credentials and personal data never appear in operational logs.
- **Fakes.** Until the real providers exist, `participants` and `runtime` are replaced by contract-conforming fakes that use the same DTOs and named errors.

## Shared foundation prerequisites

These are provided once by the coordinated shared-foundation batch that the future integration plan schedules. Spec 04 adopts them and does not build them.

| Capability | Needed by | Note |
| --- | --- | --- |
| Backend skeleton: `main.py`, `core/config` with the shared `release_scope` setting (default `minimum`), injectable clock `core/clock`, `db_models.py` | Batch 1 onward | The router is registered only for `full` (JD-4) |
| Alembic with a single-head check in CI | Batch 1 | Spec 04's initial migration is merged inside the coordinated initial-models batch |
| Shared `Session` dependency, shared error shape and the one application-level registration point for exception handlers (FND-4) | Batch 2 | `docs/integration-plan.md` lists FND-4 as a prerequisite of `S04-B02`. FND-4 provides the registration point. Which mechanism registers the sanitizer (LD-15) stays the open decision JD-8 below |
| Shared UUID alias (Spec 01 U-16) | Batch 1 | |
| pytest fixtures for real PostgreSQL, synthetic data and the clock | Batch 1 onward | |
| Shared API access layer in `frontend/src/shared/api`, generated types for the `full` schema, the bearer credential header and the shared error handling | Batch 5 onward | The component makes its own requests through this layer (JD-3, JD-5) |
| MUI theme with Hebrew RTL and Heebo, shared components | Batch 5 onward | |
| Runtime activity view that mounts `ChatPanel` | Batch 7 | Provided by Spec 03, Batch 10 |
| Shared seed and reset commands | None | This module has no seed. Records are created only by the chat turn |

## Scope and fallback

- **Target:** Full V1. The mocked chat, its persisted history and the records access for Monitoring are committed Full V1 targets and keep priority under time pressure (`docs/release-scope.md`, XD-12).
- **Minimum V1 fallback:** this module adds nothing. With `release_scope` set to `minimum` the router is not registered, no endpoint exists, no record is created, the component is bundled but never mounted, and Monitoring does not call the records operation. Batch 2 tests that composition.
- **Priority within Full V1 (design tiers):** Batches 1 to 5 are the core (P0) and are not cut. Batch 6 and the concurrency tests of Batch 3 are hardening (P1) that stays mandatory. If time runs out the design's order of trimming applies: simulated latency, the Discard action, the randomized invariant scan, then the breadth of the frontend tests. Never cut: per-request enforcement, atomic persistence, the request key, exact storage, isolation by participant and activity.
- **Not built, with source:** a real model or provider, prepared prompts and the rental-contract scenario (FR-10), provenance and response-time fields, failure markers, retained unanswered prompts (a failed turn leaves no record, JD-1), records of refused attempts (OD-6, RD-4), pagination and size limits, rate limiting, production access control, retention and correction procedures, general relevance detection, and a separate AI waiting-time measure (OD-10, A-7). Real LLM work is V2.
- **Known gaps to report, not close:** a failed turn loses its prompt (acceptable for synthetic data only, RD-2). The analysis treatment of a request that overlaps the end of an activity is open (RD-1). Retention of unrelated questions is open (RD-3). A demo with the mock is not pilot-ready.

## External dependencies

| Dependency | Provider and contract | Needed by | Work that can proceed alone |
| --- | --- | --- | --- |
| `identify_participant(credential)`, which verifies the credential and returns only the participant id | Spec 02, Batch 4, contract `participant-entry-and-assignment` | Real integration at Batch 7 | A fake `participants` that matches the contract |
| `get_activity_context(db, participant_id, activity_id)`, with `ai_access_allowed` and `activity_active` and the errors `NotAssigned` and `ActivityNotFound` | Spec 03, Batch 10, contract `runtime-activity-context` | Real integration at Batch 7 | A fake `runtime` with all four combinations and both errors |
| Activity view that mounts `ChatPanel` (with only `activityId`), decides availability, draws no label, and supplies the ordering tests of a request that overlaps the end of an activity | Spec 03, Batch 10 (`ChatHost`), `structure.md`, `shared-conventions` decision 10 | Batch 7 | A stub host in Batch 5 and Batch 6 |
| Reader of `list_interactions` and its fallbacks | Spec 05, Batch 7 (`monitoring`), contract `ai-interaction-records-access` | Spec 05, Batch 7 may merge against a contract-conforming reader after Batch 4. Full V1 acceptance (Spec 05, Task 8.2) uses this module's real provider and needs Batch 7 of this spec | The operation is tested against the contract with a contract-conforming reader |
| Identifier uniqueness and linkage guarantees (`participant_id` unique across experiments, one confirmed submission per participant and activity) | Spec 02 (Batch 1) and Spec 03 (Batch 1 and Batch 4), contracts `participant-entry-and-assignment` and `runtime-results-access` | Spec 05's join of records to results | Not needed to build the module. This module stores only the two ids |
| Shared `release_scope`, bearer header, `gen:api` | Shared foundation | Batches 2, 5 | Local settings and a local OpenAPI export |

## Decisions and approvals that affect these tasks

| ID | Decision | Affected tasks | Needed before | What can proceed meanwhile |
| --- | --- | --- | --- | --- |
| JD-1, XD-9 | One transaction per turn. A failed turn leaves no record. The pairing guarantee enters the records contract | 1.1, 3.3 | Carried by the Agreed `ai-interaction-records-access.md`. Research approval of lost failed prompts (RD-2) before real participants | Batches 1 and 2 |
| JD-2, XD-8 | A request authorized by a committed-state activity-context read is stored, the receipt time is not the decision point, and nothing is served after authorization fails. Client suppression holds only after the client learns of the end, so a stale second tab can show an already-authorized response (R7) | 3.3, 3.5, 5.3, 7.1 | Carried by the Agreed `runtime-activity-context.md` (open decision 3). Decided 2026-12-29 (DG-10, DG-12). The analysis treatment (RD-1) before the real study | Batches 1, 2 and 4 |
| OD-4 | Request key per logical request and exact-text replay comparison | 3.3, 3.4 | Decided 2026-12-29 (DG-12), with the persistence and recovery rules of the design | Batches 1, 2 and 4 |
| JD-3, XD-7 | `ChatPanel` is the only export and takes `activityId`. The history endpoint is `GET /api/v1/ai-interaction/activities/{activity_id}/messages` | 4.1, 5.1 | Carried by the Agreed `shared-conventions.md` decision 10. The endpoint path is a design decision of this spec | Backend work against the endpoint |
| JD-4, C2 | Shared `release_scope`, default `minimum` | 2.1 | Foundation. Carried by the Agreed `shared-conventions.md` decision 10 | Local setting |
| JD-5, OD-14 | Bearer credential through `shared/api`, synthetic V1 only | 2.2, 5.2 | Carried by the Agreed `participant-entry-and-assignment.md` (open decision 1) for synthetic V1. A production decision before the real study | Fakes |
| JD-8 | Where the validation sanitizer (LD-15) is registered. FastAPI exception handlers belong to the application and `APIRouter` has none. Decided (DG-15): the application-level handler that `main.py` registers through `backend/app/core/errors.py` | 2.3 | Decided 2026-12-24. The I-16 gate still applies | The sanitizer function and its unit tests |
| JD-6 | The component draws the single mock label and Runtime draws none | 6.3 | Decided and carried by the Agreed `runtime-activity-context.md` (Spec 03 criterion 10.25 is aligned). | Not applicable |
| JD-7 | Records contract wording: `created_at` meaning, order across activities, `InteractionStoreError`, the session parameter | 4.2 | Carried by the Agreed `ai-interaction-records-access.md` | |
| OD-6, OD-8, RD-4 | Research recording of refused and failed attempts | None | Not built. Research decision before the real study | Not applicable |
| OD-16, XD-11, RD-3 | Retention and analysis of unrelated questions and redirects. For V1 they are ordinary records with no extra field | 3.2, 3.3 | Supervisors before the real study | Not applicable |
| OD-12 | Ordering across activities and pagination. V1 has none and the consumer reads the whole list | 4.2 | Research and contract decision for real data | |
| C1, LD-6, LD-12 | Maximum 10,000 characters per message and the advisory-lock timeout of 3 seconds | 3.3, 3.5 | Peer review of the values | Defaults from the design |

Concrete mock replies and the Hebrew texts of the chat are written and reviewed by the developer, and any wording meant for real participants needs research approval.

## Tasks

- [x] 1. Batch 1: Interaction record schema, constraints and migration
  - Deliverable: the `interaction_record` table with the constraints that enforce ordering, pairing, uniqueness and exact storage, and its migration. This is the module's part of the coordinated shared-foundation initial-models batch.
  - Prerequisites: foundation items for the backend skeleton, Alembic, UUID alias and PostgreSQL fixtures. Contract approval of the pairing guarantee (JD-1).
  - Verification: raw-SQL constraint tests on real PostgreSQL, migration apply with one head.
  - Completion: each invalid raw insert is rejected by the database, and nothing in the schema states or implies that a message was received or read.
  - Stop point: report and wait for approval. Peer review is mandatory (schema, migration, research data persistence).
  - [x] 1.1 Define the model, constraints and migration
    - Columns: `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender`, `content`, `created_at` (no database default, set from the injectable clock) and the internal `request_key`. Constraints: unique `(participant_id, activity_id, sequence)`, unique `(participant_id, activity_id, request_key, sender)`, sender in the two values, odd sequence for participant rows and even for assistant rows (dropped only if the pairing decision reverses), and non-empty content. No foreign key to another module's table, no stored condition or assigned access, no experiment id, no submission reference and no delivered, displayed or read field. Only the authorized participant id identifies a participant, with no name, contact or device data and no attribute derived from message content. No update or delete path exists. Registered in `db_models.py` with one migration head.
    - Tests on real PostgreSQL with raw SQL: a duplicate sequence, a duplicate key and sender, a wrong sender, a parity violation and empty content are each rejected. Content with Hebrew text, surrounding whitespace and line breaks round-trips unchanged. The migration applies with exactly one head.
    - _Requirements: 7.2, 7.3, 7.4, 7.5, 7.8, 13.2, 13.3, 13.4, 15.1, 15.2_
    - _Design: Data Models, Constraints, Timestamp semantics (LD-3), Not stored, LD-8, LD-9_
  - [x] 1.2 Provide the errors, gateways and contract-conforming fakes
    - `errors.py` with `Refusal`, `TechnicalFailure`, `RequestKeyReuse` and `InteractionStoreError`. A `ParticipantsGateway` and a `RuntimeGateway` default to the public service functions of the other modules, convert `InvalidCredential`, `NotAssigned` and `ActivityNotFound` to a Refusal and any other exception to a technical failure, and are replaced by fakes that use the contract's DTOs and error names. The module imports nothing from another module except through these gateways.
    - Tests: gateway mapping for every named error and for an unexpected exception (U-5), and a static check that no table of another module is read or written (13.1).
    - _Requirements: 13.1_
    - _Design: Interfaces consumed, Domain exceptions, U-5_

- [x] 2. Batch 2: Release-scoped composition and per-request enforcement
  - Deliverable: the router composition that exists only in Full V1, and the authorizer that identifies the participant and obtains a fresh activity context for every request before anything else happens.
  - Prerequisites: Batch 1 merged. Contract approval of `runtime-activity-context` and the credential assumption before the batch is authorized.
  - Verification: the authorization matrix and the end-to-end refusal tests on real PostgreSQL with fakes.
  - Completion: a request is served only when identification and a fresh context both succeed and show access allowed and the activity active, and every other outcome serves nothing and writes nothing.
  - Stop point: report and wait for approval. Peer review is mandatory (AI condition enforcement).
  - [x] 2.1 Compose the router by release scope
    - `main.py` includes this module's router only when the shared `release_scope` equals `full`, read once at composition. Under `minimum` no path of this module exists in the routes or in OpenAPI and a request returns 404, no record can be created, and the API type generation and its drift check use the `full` schema.
    - Tests: an application built with `minimum` has no `/ai-interaction` path and returns 404 (U-8, I-12). Under `full` the two routes exist. No chat endpoint exists in Minimum V1 regardless of assigned access.
    - _Requirements: 1.1, 1.2_
    - _Design: Release scope composition (C2), JD-4, U-8, I-12_
  - [x] 2.2 Implement `ActivityAuthorizer` as a route dependency
    - Order: read the bearer credential, call `identify_participant` through the gateway, then call `get_activity_context` for the identified participant and the requested activity, fresh on every request, and serve only when `ai_access_allowed` and `activity_active` are both true. Authorization runs before body validation. A missing or invalid credential, `ai_access_allowed` false, `activity_active` false, `NotAssigned` and `ActivityNotFound` are Refusals. A technical failure of either step serves nothing and is reported as a technical failure that the client can tell from a Refusal. No client-supplied participant id, permission or state is used, and no cached or earlier result, and no retry-recognition result replaces the fresh context. An unserved request calls no mock source, returns no conversation content, writes no record and exposes no internal id or research content, and a Refusal differs from a validation error and from a technical failure.
    - Tests: the full matrix of identification outcomes crossed with the four context combinations and each error, each giving a served request, a Refusal or a technical failure with no source call and no write, and exactly one context fetch per request (U-1). A request with an invalid credential and an invalid body gets 401, not 422, and a refusal carries no activity data even when the body also has validation errors (I-3). A client-supplied participant id in the body is rejected.
    - _Requirements: 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10, 3.11, 3.12, 5.5_
    - _Design: Per-request enforcement, LD-5, U-1, I-3_
  - [x] 2.3 Implement error mapping, the technical-failure response and operational logging
    - One mapping from each exception to a status and a stable `code` with no internal identifiers, stack traces or other participants' content. A technical failure writes one operational log entry holding a reason code, an exception class name and a correlation id only. Message content, credentials and personal data never reach a log. The validation sanitizer, registered at application level in `main.py` or through a `route_class` on this module's router as chosen with the shared API owner (JD-8, never assumed on `APIRouter`), keeps the standard 422 shape, replaces `msg` with a fixed text per type, drops `input` and `ctx`, rebuilds `loc` so that an untrusted field name becomes a fixed placeholder, and logs only the sanitized `loc`, `type` and correlation id.
    - Tests: every exception maps to its status and code with no internals (U-4). A log entry for each technical failure contains no content, credential, identifier or exception text (U-6). Sentinel strings placed in the content, a malformed key, a malformed activity id, an unknown field name and the credential appear in no body and no log line, through the application composed by the real `main.py` so that the chosen registration mechanism is exercised, with no row created and no source call (U-9, U-10, I-16). I-16 is a core privacy gate and fails if the sanitizer is not active on this module's routes.
    - _Requirements: 3.10, 5.3, 8.4, 8.5, 8.6, 15.3_
    - _Design: Error Handling, Validation, LD-4, LD-14, LD-15, U-4, U-6, U-9, U-10, I-16_

- [x] 3. Batch 3: Chat turn, mock response source and duplicate-safe persistence
  - Deliverable: the send path that validates a message, obtains a synthetic reply from the replaceable mock source, and persists the participant message and the answer atomically, with safe replay and no duplicate under retries or races.
  - Prerequisites: Batch 2 merged. Approval of the retry mechanism (OD-4) and contract approval of the pairing guarantee (JD-1) and of the committed-state authorization direction (JD-2) before the batch is authorized. These approvals are recorded by DG-12, DG-11 and DG-10.
  - Verification: unit tests for the source, validation and turn construction, integration tests on real PostgreSQL for atomicity, replay, concurrency and uncertain outcomes.
  - Completion: one logical request yields at most one participant record and one answer record, a failed turn leaves nothing, and the stored text equals the returned text.
  - Stop point: report and wait for approval. Peer review is mandatory (persistence of interaction records, AI condition enforcement, research data integrity).
  - [x] 3.1 Implement the `MockResponseSource` interface and the scripted source
    - A source separate from authorization, conversation handling and persistence, that receives only the current message text (no ids, no history, no task content), is deterministic, uses no network and no real provider, and produces only invented content. Predefined scenarios cover directly related, indirectly related, clearly unrelated and unmatched messages. A clearly unrelated question gets the fixed Hebrew redirect text and a message that no scenario designates as unrelated never does. Matching runs on a normalized copy, so stored content is never changed. There is no relevance classifier, no external call and no additional service. A failure of the source raises a source error. Nothing fabricates content or substitutes another source. An optional configured delay exists only to show the pending state in a demo.
    - Tests: related, indirectly related, unrelated and unmatched messages, the redirect only for the designated scenarios, determinism, no network client import, input limited to the message text (U-3). A failing source never yields substituted content.
    - _Requirements: 4.6, 4.7, 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7_
    - _Design: Mock Response Source, LD-7, U-3_
  - [x] 3.2 Implement request validation for the send route
    - Reject blank or whitespace-only content (Unicode whitespace included), content over 10,000 characters, a missing or malformed request key, an unknown field and a wrong type, using the standard shape with stable type codes. A rejected request calls no source and writes nothing. Content that is unrelated to the activity is never rejected, and the stored text is never trimmed or normalized.
    - Tests: boundary tests at 10,000 and 10,001 characters, blank and Unicode whitespace content, a missing key, a malformed key, an unknown field such as `participant_id`, Hebrew text and line breaks preserved, and unrelated content accepted (U-2).
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.6_
    - _Design: Validation, C1, LD-6, U-2_
  - [x] 3.3 Implement the atomic chat turn and replay
    - `send_message` captures the receipt time before identification, looks up a committed turn for the key and ends that read before calling the source, calls the source outside any transaction, then in one transaction takes the per-conversation advisory lock with a configured lock timeout, re-checks the key, assigns the next odd sequence and inserts both rows. The participant message carries the receipt time, the assistant message the time the response existed, and the exact text is stored. The successful response returns exactly what was persisted, in conversation order, appended after existing messages, and only after both rows are durable. A failure of the source or of persistence returns a technical failure, never a successful response, never a saved claim, and leaves no record. A failure after persistence deletes or changes nothing. A redirect is an ordinary persisted turn, never a Refusal, validation error or technical failure, the participant can keep chatting after it, and unrelated questions are persisted like any other. The module modifies no Runtime state, submission or timing and does not adjust duration for waiting. A replay with the same key and text returns the stored turn with no source call and no write, the same key with other text is a 409 `request_key_reuse`, and the same text under a new key is a new turn.
    - Tests: successful turn with sequences 1 and 2, content equal to the response, receipt-time semantics with a fake clock (I-1). Failure of the gateway, the source and the second insert leaves no row and one log entry (I-4). Replay cases (I-5). An authorized request that is stored although the activity ended before the commit, with every later send, retry and history request refused and no Runtime write called (I-9, JD-2). Authorization ordering with a fake Runtime that exposes its commit instant: a context read before the commit authorizes the turn whatever its receipt time is against `ended_at`, and a read after the commit is a Refusal with no row and no source call (I-17). Redirect and unmatched cases are ordinary turns, and the module has no Runtime write path.
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.8, 4.9, 7.1, 7.2, 7.3, 7.7, 7.9, 8.1, 8.2, 8.3, 9.1, 9.5, 9.6, 10.4, 10.5_
    - _Design: Chat turn, Successful chat turn, Request that overlaps activity completion, LD-1, LD-2, LD-3, LD-13, I-1, I-4, I-5, I-9_
  - [x] 3.4 Enforce authorization and exact behavior on retries
    - Every retry passes the same identification and fresh authorization as any request before any content is returned or any record is created. A retry that fails either step gets a Refusal or a technical failure, returns no original response and creates nothing. A retry after a technical failure or an uncertain outcome never assumes the original was not persisted and never creates a second record for a message that is already stored. Repeated history requests, including from a refresh, create nothing. The module never requires a participant or another module to send a message.
    - Tests: a replay after the activity ended is a Refusal with no content (I-5), a retry after a lost acknowledgement returns the original, and a retry after a commit that did not happen stores one turn (I-8).
    - _Requirements: 1.6, 9.2, 9.3, 9.4, 9.7, 9.8_
    - _Design: Retries, duplicates and concurrency, I-5, I-8_
  - [x] 3.5 Prove concurrency and uncertain outcomes on PostgreSQL
    - Threads with separate sessions and a source that blocks until every request has arrived. Eight parallel requests with the same key produce exactly two rows and identical responses equal to the first committed turn, with several source calls allowed and no stored content differing from the winner's reply, and a later sequential replay makes no source call (I-6). Eight parallel requests with different keys produce sequences 1 to 16 as adjacent pairs (I-7). A commit acknowledgement lost after the commit, a commit that did not happen, and an advisory lock held beyond the timeout (503 and no row, then a later retry succeeds, confirming that the lock timeout applies to advisory locks on the pinned PostgreSQL version) are covered (I-8). A randomized mixed workload ends with a scan showing the structural invariants hold (I-15).
    - _Requirements: 7.4, 9.1, 9.7_
    - _Design: Retries, duplicates and concurrency, Ordering of chat authorization against the Runtime end boundary, I-6, I-7, I-8, I-15_

- [x] 4. Batch 4: Activity history and records access for Monitoring
  - Deliverable: the participant history read for the current activity and the read-only `list_interactions` operation for Monitoring.
  - Prerequisites: Batch 3 merged. Contract approval of `ai-interaction-records-access` (JD-1, JD-7) and of the history endpoint (JD-3) before the batch is authorized.
  - Verification: integration tests on real PostgreSQL for scoping, ordering, emptiness and failure semantics, and a no-modification check.
  - Completion: a participant sees only the conversation of the current authorized activity, and Monitoring can read recorded history that is independent of the current activity state and never confuses a failed read with an empty one.
  - Stop point: report and wait for approval. Peer review is mandatory (shared contract, participant isolation).
  - [x] 4.1 Implement `GET /activities/{activity_id}/messages`
    - Under the same authorizer, returns the messages of the identified participant and the requested activity ordered by `sequence`, an empty list for an activity with no messages, and nothing for another activity or another participant, including when a request names a substituted `activity_id`. No other activity's or participant's message is ever supplied to the mock source. A new activity shows no earlier messages. The route creates no record and the module exposes no operation that updates or deletes a record.
    - Tests (I-2, I-14): empty, ordered, scoped to participant and activity, a substituted activity id, another participant, and no write. The module's routes are `GET` and `POST` only, and no service function updates or deletes. The source receives no message from another conversation.
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 7.6_
    - _Design: Participant HTTP API, History retrieval and refusal, I-2, I-14_
  - [x] 4.2 Implement `list_interactions` for `monitoring`
    - Takes the caller's `Session` first and a participant id with an optional activity id, returns DTOs only with `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender`, `content` and `created_at`, ordered by activity and then sequence, with content exactly as persisted. An unknown id or a participant or activity with no messages returns an empty list. It changes no data, calls no Runtime function and checks no assigned access, so recorded history stays readable after the activity ends. A technical failure raises `InteractionStoreError` and is never an empty list. It is not reachable by any participant route, and the module imports nothing from `monitoring`.
    - Tests (I-10): order by activity then sequence, filter by activity, empty for unknown ids, `InteractionStoreError` on a forced failure, DTOs only with no ORM object, row counts unchanged, no route exposes the operation to a participant, and a static check that `monitoring` is not imported.
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6, 12.7, 12.8, 12.9, 12.10, 12.11_
    - _Design: Interface provided to monitoring, I-10, JD-7_

- [x] 5. Batch 5: Chat panel core
  - Deliverable: the exported `ChatPanel` component with history, sending, the pending state, validation and refusal handling, and the single mock label, working against a stub host and the real endpoints.
  - Prerequisites: Batches 3 and 4 merged. Shared API layer, generated types for the `full` schema, theme and the bearer header. Contract approval of the hosting mechanism (JD-3).
  - Verification: Vitest and React Testing Library for the reducer, the discard of late responses, validation, refusal and the independence from the editor, with a stub host.
  - Completion: a participant can send a message, see the answer once in order, reload and see the same conversation, and a refused or unavailable chat shows no input and no conversation.
  - Stop point: report and wait for approval.
  - [x] 5.1 Build the component shell, history load and message list
    - `index.ts` exports `ChatPanel` only, and it takes only `activityId`. The component loads the persisted conversation of that activity only through the shared API layer, renders messages as plain text with line breaks preserved, merges history and responses by `interaction_id` so each persisted message shows at most once and in conversation order, and shows an assistant message only after the server returned a successful response. It follows the shared theme, Hebrew right-to-left layout and component standards. The chat interface and conversation content appear only while chat is available for the activity.
    - Tests: the reducer merges history and responses by `interaction_id`, shows each message once and sorts by sequence (F-1). Message text is rendered literally with line breaks (F-7).
    - _Requirements: 14.1, 14.2, 14.7, 14.8, 14.16_
    - _Design: Participant-Facing Chat Interface, Hosting and ownership, F-1, F-7_
  - [x] 5.2 Implement sending, the pending state and validation handling
    - The composer applies the same two rules as the server before sending. A message is not shown as sent or answered before the server confirms. A pending state shows until the response or an error arrives. A validation error shows a Hebrew message that says what to correct, keeps the entered text in the client only and shows no sent message, and the corrected message goes out as a new message. The panel never disables the Runtime editor or submit controls while a request is pending, and does not read or write Runtime state.
    - Tests: a validation error keeps the text and shows no sent message (F-3). With a fake Runtime editor beside the panel, a pending request does not disable the editor or the submit control (F-6).
    - _Requirements: 14.5, 14.6, 14.9, 14.17, 14.18, 10.1, 10.2, 10.3_
    - _Design: States, Behavior rules, F-3, F-6_
  - [x] 5.3 Implement refusal handling and availability states
    - A refusal disables the input for that activity, hides the conversation, shows a Hebrew message that chat access is unavailable, and offers no retry that bypasses authorization. When the activity is not active, no input and no conversation content show. A response that arrives after the participant moved to another activity, after unmount or after the panel learned that access is no longer authorized is discarded and its content never displayed. No difference between conditions is introduced other than the presence of the chat interface, and no sensitive information, internal identifier or technical detail appears in any message.
    - Tests: a refusal disables input, hides the conversation and offers no retry (F-4). A response after an activity change, unmount or refusal is discarded (F-2). A response that arrives after chat became unavailable never re-enables the input. Two-tab test with two panel instances against one fake server and one fake Runtime, in both orderings (F-9): tab B sends before tab A's submission commits and its response reaches tab B before tab B learns of the end, so the turn is stored and tab B may display it (the documented limitation, no cross-tab mechanism); the submission commits first and tab B then gets a Refusal and shows no content and no enabled input. After tab B has learned of the end, a late response is discarded. In every ordering the submit control of tab A works while tab B has a pending request, and submission never waits for chat.
    - _Requirements: 14.3, 14.4, 14.10, 14.13, 14.14, 14.15, 14.19, 14.21_
    - _Design: States, Behavior rules, F-2, F-4, F-9, R5, R7_

- [ ] 6. Batch 6: Failure, retry and accessibility behavior of the panel
  - Deliverable: the participant-facing failure handling that never claims more than is known, the safe retry and discard behavior, the redirect presentation, the mock label and the accessibility pass.
  - Prerequisites: Batch 5 merged. Approval of the retry mechanism and the recovery rules (OD-1 to OD-4), recorded by DG-12. The Discard action stays deferrable under the trim order of "Scope and fallback".
  - Verification: Vitest and React Testing Library for the retry and discard flows, plus the manual checks named below.
  - Completion: after any failure the participant sees a message that does not state what is unknown, a retry never creates a duplicate, and the label appears exactly where chat is available.
  - Stop point: report and wait for approval. Peer review is mandatory (retry and failure semantics visible to the participant). Under time pressure the Discard action is trimmed before the retry.
  - [ ] 6.1 Implement retry with the same key and the unknown-outcome message
    - One request is in flight. The request key and text stay in memory only and a retry reuses the key and sends the same logical request, never a new message. A technical failure or an unknown outcome (a client timeout of 30 seconds counts) shows a Hebrew message that the operation failed or could not be confirmed, offers a retry of the same message only while chat access remains authorized and the recovery rules allow it, and never states or implies guaranteed recovery. The original messages returned through an authorized retry display once.
    - Tests: a failure offers Retry with the same key and text, and after a simulated refresh no Retry is offered (F-5). A retry that returns the original turn shows each message once (F-1).
    - _Requirements: 14.11, 14.16, 14.20_
    - _Design: Behavior rules, LD-10, F-5_
  - [ ] 6.2 Implement Discard and the redirect presentation
    - Discard asks for confirmation, drops the key and text, reloads the history, never refills the composer and never resends, so a turn that commits after a Discard appears once. A redirect response is shown as an ordinary assistant message, never as an error or Refusal, and keeps the input enabled only while chat remains available. A redirect that arrives after chat became unavailable shows no content and does not re-enable the input.
    - Tests: Discard behavior including a turn that commits afterwards (F-5). A redirect displays as an assistant message and never as an error. A late redirect is discarded.
    - _Requirements: 14.22, 14.14, 14.15_
    - _Design: Behavior rules, LD-10, F-5_
  - [ ] 6.3 Add the mock label, the Hebrew text catalog and the accessibility pass
    - The component draws the single visible Hebrew label that marks the chat as mocked and synthetic, shows it only while chat is available, and never shows it or any chat element where chat is unavailable. All Hebrew messages come from one catalog by error code. The panel keeps Hebrew right-to-left layout, keyboard operation, visible focus indicators, contrast targets and 200 percent text size, with no claim of verified compliance.
    - Tests: the label and the input exist only in the available states (F-8). Manual: keyboard use, right-to-left layout and 200 percent text size (M-5), and a screen-reader pass over the message list and the status announcements. Record results and gaps.
    - _Requirements: 14.12, 14.23_
    - _Design: Hebrew text catalog, Accessibility and RTL, F-8, M-5_

- [ ] 7. Batch 7: Integration with Runtime, Participants and Monitoring and Full V1 verification
  - Deliverable: the chat running inside the real activity view with the real identification and activity context, the records read by Monitoring, and the module's evidence and demo checklist section.
  - Prerequisites: Batches 1 to 6 merged. Spec 02, Batch 4 and Spec 03, Batch 10 merged. Spec 05's records reader or a contract-conforming reader. Shared CI jobs for tests, drift check and migration head.
  - Verification: the contract-conformance suite run against the real modules, the full backend and frontend suites, and the Full V1 manual run with synthetic data.
  - Joint checkpoint: this batch needs Spec 03, Batch 10 and Spec 02, Batch 4 and not Spec 05, Batch 8 or Spec 03, Batch 11, which both wait for this batch, so the dependency graph has no cycle.
  - Completion: an AI-condition activity shows the chat and persists its history, a no-AI activity shows nothing and a direct request is refused, and the history is readable by Monitoring.
  - Stop point: report and wait for approval. Peer review is mandatory (integration of shared contracts).
  - [ ] 7.1 Replace the fakes and run the contract conformance suite
    - Run the gateway tests against the real `identify_participant` and `get_activity_context`, fix drift through the contract change process and never by bypassing a boundary, confirm that the real Runtime host mounts the component with only `activityId` and unmounts it when the activity is confirmed, and that exactly one mock label shows in an eligible activity and none otherwise. Confirm the ordering of authorization against the end of an activity with both orderings (I-17 against the real Runtime commit) and run the two-tab check of F-9 against the real host, recording the stale-tab window before the second tab learns of the completion.
    - _Requirements: 3.1, 14.3, 14.23_
    - _Design: Ordering of chat authorization against the Runtime end boundary, Testing Strategy_
  - [ ] 7.2 Run the module checks and the Full V1 verification
    - Run Ruff, pytest (unit and integration against real PostgreSQL), ESLint, Prettier, TypeScript and Vitest, the migration single-head check and the `gen:api` drift check with the `full` schema, an invariant scan on a mixed workload, and the manual items: an AI activity with send, reload and no duplicates, a no-AI activity with no chat element and a refused direct request, a submission while a chat request is pending, a Minimum V1 build with no chat and no endpoint, keyboard and zoom checks, and a backend stop during a send followed by a retry with no duplicate (M-1 to M-6). Report every command and result honestly and list unrun checks as unrun.
    - _Requirements: 1.1, 10.1, 13.4_
    - _Design: Testing Strategy, Manual checklist items_
  - [ ] 7.3 Write the module's demo checklist section and known gaps
    - Steps as the manual items above. Known gaps to list: a failed turn loses its prompt, the analysis treatment of a request that overlaps the end of an activity, the stale second-tab display window before the tab learns of the completion, retention of unrelated questions, no recording of refused attempts, no pagination or rate limit, no production access control, and a mock that is not pilot-ready.
    - _Design: Manual checklist items, Items for pull request disclosure_
