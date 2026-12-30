# Design Document

**Status:** Provisional design for review. Not approved. It documents a simple path to the V1 prototype and keeps every unresolved research and shared-contract decision visible. It does not authorize implementation. This revision aligns the design with the cross-spec alignment baseline (PR #10, commit `b0f1fc0`), which is a provisional working baseline and not a formal approval of any shared contract or open decision. See "Revision for the Alignment Baseline (PR #10)". The local design amendments DA-1 (server-validated activity reference) and DA-2 (verified outcome of an uncertain commit) are applied and are approved by the Spec 03 developer. That does not approve research decisions, the submission approach review (B5) or any shared contract change. Final design approval needs the research and joint decisions listed under "Unresolved Decisions".

## Overview

The `runtime` module runs the participant session. A participant enters with a personal code, the module locks the assignment, loads the assigned execution path, presents one activity at a time, records server-side timing, and stores one confirmed submission per activity. It also exposes read-only results to `monitoring` and, in Full V1, the activity context to `ai_interaction`.

Design priorities, in order:

1. Minimum V1 end to end: entry, sequencing, task presentation, free-text submission, timing, restoration after refresh, results access. No chat.
2. Reliability of research data: server timestamps, one confirmed submission per activity, no duplicates on retry or race, no fabricated values.
3. Full V1 seam: the activity context operation and the chat host region in the activity view. No real LLM.
4. Proposed Requirements 12 to 15 and every V2 capability stay out of the build. Only seams that cost nothing are kept.

Schedule and workflow: `docs/release-scope.md` sets the prototype target to 24 December 2026 and the V1 demonstration to 7 January 2027. Both are project milestones and not proof of completion. Minimum V1 is the fallback and Full V1 is the target (XD-12). The workflow below follows the latest developer agreement and does not authorize implementation:

1. Yehli completes the designs of Specs 03 and 04, and Maor completes the designs of Specs 01, 02 and 05.
2. Maor coordinates the cross-spec design alignment, and both developers resolve the relevant shared decisions.
3. Only after design alignment, each developer updates or creates the task lists of their own specs.
4. Maor prepares the shared integration plan and dependency graph.
5. Implementation is coordinated centrally from that approved plan.

The existing `tasks.md` of this spec is a local draft. It predates PR #10 and is not part of the Spec 03 Design PR. Differences between this workflow and the shared documents, such as `development-workflow.md`, are for a separate joint update.

The design uses one table set, one transaction per state change, and no background workers, so that it stays simple enough for a short implementation window.

### Amendments applied: DA-1 and DA-2

- **DA-1, stale and delayed request protection.** The start request may carry an `expected_activity_id` that the server validates against the current activity from persisted state. The server stays authoritative. A request without a reference is accepted only for the first activity. The frontend discards stale responses, with an explicit bootstrap exception for the first start response, which has no expected id to compare. See "Start sequence", "Client key retention and session restoration" and "Frontend stale-response protection".
- **DA-2, verified outcome of an uncertain commit.** After an uncertain commit the server verifies by participant, activity, idempotency key and content hash, in a new session that first takes the activity row lock with a short timeout, so that a plain read cannot report "nothing found" while the original transaction is unresolved. A definitive "not confirmed" exists only after a successful rollback or after the verification held the lock and found nothing. An unresolved or unavailable check is an unknown outcome and has its own error code. See step 7 of the "Submit sequence".
- **Scope of the approval.** Both are local to Runtime and change no shared contract. They do not approve A1 to A6, the duplicate-prevention approach (B5), which is a working engineering decision supported in Yehli's PR #16 and PR #17 reviews, with formal approval pending (see "Cross-Spec Decision Status"), or any other joint decision. The error code names are provisional.

### Revision for the Alignment Baseline (PR #10)

The first version of this design was written against requirements commit `18eed86`. This revision starts from PR #10 (`b0f1fc0`) and edits the existing design in place. Valid earlier work (the architecture, the start and submit sequences, DA-1, DA-2, the persistence obligations and the delivery order) is kept.

| Area | Change in this revision |
| --- | --- |
| Entry and lock | `NoAssignment` at entry and at the lock, optional `ParticipantCancelled`, lock requested only at the first start, assignment values taken only from the `lock_assignment` result (1.3, 1.6, 1.7, 1.10) |
| Session completion | `session_finished_at` is written atomically with the last confirmation, and `finished` is derived from it (2.6, 2.12) |
| Results | `get_progress` follows the drafted shape: started rows only, measurement indicator, `session_finished_at`, a known-participant check through `get_assignment` (8.4 to 8.12) |
| Identifiers | A database constraint now enforces at most one confirmed submission per `participant_id` and `activity_id` (6.12) |
| Chat | `ChatSlot` becomes a host region for the component that `ai_interaction` provides. Runtime decides availability and mounting. The component draws the one mock label (Spec 04 14.23, final alignment). Runtime never calls `ai_interaction` from its backend (4.4, 10.5, 10.16, 10.21 to 10.26) |
| Answer entry | One common free-text editor is now backed by criterion 10.26 |
| Interactive mobile-plan task | Aligned with the Spec 01 Design (PR #11): typed content with `task_type`, two offers, a details dialog with four tabs, and no tracking. Still provisional and not approved. Malformed interactive content is a content failure and is never replaced by plain text. See "Interactive Mobile-Plan Task Presentation". |
| Spec 01 Design alignment (PR #11) | Shared infrastructure assumptions U-1, U-2 and U-16 are referenced, the freeze and the participant lock are distinguished, `PA-2` stays open for the transaction boundary, and I-1 to I-9 record the actual Spec 01 status. See "Shared Infrastructure Assumptions". |
| Delivery priority | Both the interactive mobile-plan task and the mocked chat with its history are committed Full V1 deliverables (I-9 resolved, `docs/release-scope.md`). Under time pressure the chat and history keep priority. |
| Agreement status | New section "Cross-Spec Decision Status" separates established agreements, conditional ones and unresolved ones |
| Release scope | Minimum V1 and Full V1 are separated in one table, and the milestone dates follow `docs/release-scope.md` |

### Sources read

| Source | Version and limits |
| --- | --- |
| `requirements.md` of this spec | Working tree at `b0f1fc0` (PR #10 revision). The diff against `18eed86` was read in full. Earlier text was read in the preceding tasks. Requirements 3.18 to 3.25, 7.14 to 7.19, 2.12 and 8.4 to 8.7 are provisional proposals. |
| `tasks.md` of this spec | Local draft, not part of the Design PR. It predates PR #10 and is not changed here. |
| Specs 01, 02, 04 and 05 requirements | Read from the working tree at `b0f1fc0`. Read for this revision: Spec 01 Requirements 5, 6 and 13 (task content), Spec 04 responsibility split, OD-1, OD-9, OD-11 and A-4 to A-8, and the Spec 02 and Spec 05 entries in `docs/open-decisions.md`. The remaining text of those specs was not re-read line by line. |
| Contracts | All six contracts and `shared-conventions.md` at `b0f1fc0`. All were Provisional then and are now `Agreed` (2026-12-22). `contract-state.json` holds only `null` hashes until a developer records the reviewed hashes. |
| `docs/open-decisions.md`, `docs/release-scope.md`, steering, `AGENTS.md` | Read in full. |
| Research planning documents in Google Drive | Not read. No Drive connection was available in this session, so the protocol sections cited by the requirements (2.3.3, 2.3.4, 2.4, 2.5.1, 2.10.1 and the extended draft section 5.5) were taken from the repository text only and not checked against the originals. |
| Spec 01 Design, PR #11 | Read in full from `refs/pull/11/head` at `ac4620bff771788e42c9cfac1cdc678a055a5fa3`, the reviewed commit (fetched read-only into `FETCH_HEAD`, no branch switched). The document is provisional and its decisions are Maor-approved recommendations pending joint approval. |
| Peer review of PR #11 and its comments | Not retrieved directly by Kiro in this work: the GitHub MCP connection was not available and the pull request page could not be fetched. The review comments (`discussion_r4994659099`, `discussion_r4994745924`, `discussion_r4994745927`) and the review (`pullrequestreview-6432195438`) were retrieved and reviewed by an external peer reviewer, and their findings were supplied to this design as an instruction. This attribution rests on that supplied verification and not on a direct reading here. |
| Pelephone page | Not fetched. It is inspiration only (see the mobile-plan section), and no requirement depends on its content. |
| Backend and frontend code | None exists yet. There is no `backend/` directory. |

The branch was not changed or merged, and nothing was staged or committed.

### Approval classes used in this document

The developers agreed to reduce routine peer review while keeping joint approval for shared contract changes and research-critical decisions. They also agreed that implementation will be coordinated centrally from one computer according to the approved integration graph. Both agreements are stated by the developers and are not yet reflected in `development-workflow.md`, which still lists mandatory peer review categories and a parallel implementation sequence. This design therefore labels each open item:

- **Joint:** a shared contract or cross-spec change. Both developers approve.
- **Research:** a research measurement or protocol choice. The research supervisor approves.
- **Local:** an internal choice of this module. The Spec 03 developer decides.

Separately from the class, each input carries an agreement status, taken from `docs/open-decisions.md` and not re-derived here: **established** (both developers support it), **conditional** (it depends on a stated condition or a pending joint decision) or **unresolved**. A provisional contract text from PR #10 is never treated as agreed. Where the design depends on a conditional or unresolved item, it states the fallback. The full list is under "Cross-Spec Decision Status".

## Architecture

### Module placement

```text
backend/app/modules/runtime/
  router.py      participant HTTP API, error mapping
  service.py     RuntimeService (flow) and the public cross-module functions
  models.py      SQLAlchemy models
  schemas.py     request and response schemas, cross-module DTOs
  errors.py      named domain errors
frontend/src/features/runtime/
  routes.tsx, pages, AnswerEditor, runtimeApi, useRuntimeSession
```

`backend/app/db_models.py` registers the models for Alembic. Runtime reads other modules only through their service interfaces (`participants`, `experiments`) and never queries their tables. `ai_interaction` and `monitoring` call Runtime service functions. Runtime never imports `ai_interaction`.

### Dependencies

| Direction | Operation | Use |
| --- | --- | --- |
| `runtime` to `participants` | `resolve_entry`, `identify_participant`, `lock_assignment`, `get_assignment` | Entry, per-request identification, assignment lock, the known-participant check of `get_progress` (8.6, provisional B1), and the no-row case of `get_activity_context` (9.6, 9.7) |
| `runtime` to `experiments` | `get_execution_path`, `get_task_variant_content` | Ordered activities and task content under the locked `definition_ref`, and the locked path in the no-row case of `get_activity_context` (9.7) |
| `ai_interaction` to `runtime` | `get_activity_context` | Full V1 only |
| `monitoring` to `runtime` | `list_submissions`, `get_progress` | Results, read-only |

All four directions are already allowed by `shared-conventions.md`. Runtime does not use `get_assignment` for sequencing. It uses it for the known-participant check and, in `get_activity_context`, only when no participation row exists, and it does not call `ai_interaction`. This revision adds no new direction and no new operation.

### Injected collaborators

`RuntimeService` takes a database session, a clock (`core/clock.py`), a participants gateway and an experiments gateway. The gateways default to the real service functions and are replaced by contract-conforming fakes in tests and while the other modules are unfinished. Fakes use the same DTO shapes and named errors as the contracts, so module boundaries are not bypassed.

### Shared Infrastructure Assumptions

These items come from the Spec 01 Design (PR #11). Each is a Maor-approved recommendation pending joint approval, and none is formally agreed. Runtime's own mechanisms do not depend on any of them being decided in a particular way.

| Spec 01 item | Proposal | Effect on Runtime |
| --- | --- | --- |
| U-1 | `definition_ref` is a nullable unique UUID on the experiment, generated at the first successful assignment and immutable afterwards | Runtime treats `definition_ref` as opaque. It stores and passes back only the value returned by `lock_assignment` and never generates, compares, parses or re-resolves one. A change of mechanism changes only the stored type (PA-1). |
| U-2 | `participants` owns and commits the transaction in which the assignment is written and the experiment is frozen. `experiments` only locks, validates and writes inside it and never commits or rolls back. | Applies to the researcher's assignment write. Runtime does not call `commit_assignment`. |
| U-16 | Identifiers are UUIDs behind one shared type alias | PA-1. Runtime uses the shared alias once it exists. |

**Two different facts.** The experiment-definition freeze and the participant assignment lock are separate.

| | Experiment-definition freeze | Participant assignment lock |
| --- | --- | --- |
| Scope | The whole experiment | One participant |
| Happens | At the first successful assignment, together with the stored assignment (`commit_assignment` inside `participants`) | When the participant asks to start the first activity (`lock_assignment`, called by Runtime) |
| Reversible | Not in V1 | Not in V1. Idempotent. |
| Purpose | Later edits cannot change the meaning of collected data | The participant's path and `definition_ref` can no longer be reassigned |
| Evidence of an activity start | None | None. A lock does not show that an activity started. |

**Transaction boundary of the lock.** Boundaries are stated per operation (Spec 01 U-2, Spec 02 DD-1 and `shared-conventions.md`, decision 9). `lock_assignment(participant_id)` takes no session from Runtime. `participants` runs it in its own short `Session` and commits before it returns, so the result is durable before Runtime reads the path, and nothing in Runtime can undo it. Runtime holds no local row lock when it calls it, uses only the returned locked assignment to call `get_execution_path`, and opens its own local write transaction afterwards. If `get_execution_path` or the Runtime insert then fails, the assignment stays locked (Requirement 1.7), nothing starts, and a retry repeats the idempotent lock and returns the same values and the same `locked_at`. Runtime has no lock-order obligation, because it holds no row lock of its own when it calls `participants` and the content and path reads of `experiments` take no lock. The convention that provider read functions take the caller's `Session` first applies to Runtime's own cross-module reads (`resolve_entry`, `get_assignment`, `get_execution_path`, `get_task_variant_content`) and is not applied to `lock_assignment`. The contract text is proposed in this alignment and stays Provisional until both developers approve it.

**Reads under a reference.** `get_execution_path` and `get_task_variant_content` are separate calls. Runtime relies on the contract invariant that every read under one `definition_ref` returns the same data, so it needs no snapshot isolation or shared transaction across the two calls. The consistent-snapshot finding of the external peer review of Spec 01 concerns multi-query reads of mutable, not yet frozen definitions under READ COMMITTED, where concurrent authoring could make the preview issues, the confirmation and the freeze status describe different states. Runtime reads only immutable definitions under the locked `definition_ref`, so, according to that review as supplied, the finding needs no change to Runtime architecture or isolation level. This holds only while the immutable-reference contract stays intact. If a change to the contract or to Spec 01 weakens the invariant, the effect on Runtime has to be assessed again.

**Execution-path DTO.** Runtime needs each activity of `get_execution_path` to carry an explicit `position` and a stable `activity_id` that identifies one occurrence of one path, together with `task_id`, `task_variant_id`, `condition_id` and `ai_access_allowed`. The contract table lists `position` and `activity_id`. The function table of the Spec 01 Design describes the activities as "by `position`" and its field list names `activity_id`, `task_id`, `task_variant_id`, `condition_id` and `ai_access_allowed` without naming `position` as a field. Runtime cannot assume the position from array order alone, because it stores and returns it (2.x, 3.x). The explicit field is to be confirmed with Maor.

**Revalidation against Spec 02 during cross-spec design alignment.** The Spec 02 Design is being developed in parallel. This design records no assumption about Spec 02's implementation decisions. These Runtime-relevant items must be revalidated against it, and against the contracts as they are then approved, during the cross-spec design alignment:

- The transaction boundary of `lock_assignment` and of the assignment write. The per-operation boundary above is the aligned working text (PA-2, B4). It needs the joint approval of the contracts.
- The credential mechanism: form, lifetime, guessing protection and the behavior of `identify_participant` (PA-4, XD-2).
- The identifier conventions: type and alias, and the uniqueness and non-reuse of `participant_id` (PA-1, XD-10).
- The assignment-lock behavior: idempotence, serialization against reassignment, unassignment and cancellation, and the errors `NoAssignment` and `ParticipantCancelled` (Requirements 1.3, 1.6, 1.10).

### Activity lifecycle

```mermaid
stateDiagram-v2
    [*] --> not_started
    not_started --> in_progress: start, records started_at
    in_progress --> completed: confirmed submission, records end and duration
    in_progress --> failed: dormant in V1
    in_progress --> incomplete: dormant in V1
    in_progress --> timed_out: dormant in V1, V2 enforcement
```

The six-state set is stored and constrained in the database (A3 proposal: state set preserved). In V1 only the two solid transitions are implemented. Nothing in V1 can reach `failed`, `incomplete` or `timed_out`: time-limit enforcement is deferred (AD-1), automatic abandonment detection is a pending proposal (PD-1), and the recoverable-versus-terminal failure boundary is open (C2). A single `transition()` function owns every state change and checks the allowed pairs, so a V2 scheduler can be added without a schema change.

**Invariant: at most one `in_progress` activity per participant (`runtime-activity-context.md`, Behavior and invariants; Requirement 2.2).** It follows from the start sequence below. Only the candidate (the lowest-position activity that is not `completed`) can start. A candidate that is `in_progress` is resumed and never replaced, an activity in a non-completed terminal state is never skipped, and the row lock of step 5 orders concurrent starts. The start function applies `transition()` to the candidate only. `ai_interaction` relies on this invariant for per-request enforcement, and the overlap analysis relies on it. **Batch 1 peer review decision (PR #35, 2026-12-22):** a partial unique index `uq_activity_progress_single_in_progress` on `activity_progress (participation_id)` where `state = 'in_progress'` backs the invariant in the database, because AI access enforcement and timing depend on it. Maor recommended it and Yehli approved it. Because `participation.participant_id` is unique, one index entry per participation is one per participant. The index is a backstop and does not replace the start sequence: the start sequence keeps the invariant, and the service-level invariant and concurrent-start tests stay required (see "Integration tests").

### Participant flow

1. **Entry.** `POST entry` calls `resolve_entry`. The module returns the credential and the session state. No Runtime row is created and no lock is requested (1.1 to 1.3, 1.10). `NoAssignment` returns the distinct no-path-assigned error and no credential. Where researcher cancellation is in the release, `ParticipantCancelled` returns the distinct entry-refused error. `locked: false` is a valid state. The `definition_ref` in the entry result is not stored, because a reassignment may still change it before the lock.
2. **Begin and start.** `POST activities/current/start` runs the start sequence below. The server decides the current activity from persisted state. The client sends the activity id it expects, as issued earlier by the server, so that a delayed request cannot start a later activity (DA-1). On the first call there is no id yet. The server then locks the assignment, loads the path and creates the participation rows. The lock is requested here and nowhere else (1.10).
3. **Work.** The participant reads the instructions and writes the answer in the common answer editor.
4. **Submit.** `POST activities/{activity_id}/submission` runs the submit sequence below. The `activity_id` comes from the start response and is validated against the server's current activity.
5. **Continue.** After the saved message (10.8) the participant presses a continue button, which starts the next activity. The next activity never starts automatically, so a pause between activities is not measured.
6. **Finish.** The confirmation of the last activity also sets `session_finished_at` in the same transaction. The session state is `finished` exactly when that value is set, and the completion message is shown (2.6, 2.12, 10.10). The value is independent of the lock and of any count of submissions. Monitoring receives it through `get_progress`.

### Start sequence (provisional A1, with DA-1)

`POST activities/current/start` means "start the current activity if it has not started, or resume it if it is in progress". The server decides which activity is current from persisted state. The body may carry `expected_activity_id`, a reference that the server issued earlier through `GET /session` or a start response. The server validates it and never treats it as an authority. This protects against delayed, stale and duplicated requests.

1. Identify the participant with `identify_participant` (1.8).
2. If no participation exists: a request that carries `expected_activity_id` returns 409 `activity_changed`, because no id could have been issued. Otherwise call `lock_assignment`, then `get_execution_path(assigned_path_id, definition_ref)`, then in one local transaction insert the participation row and one `not_started` activity row per activity. The path, the `experiment_id` and the `definition_ref` come only from the `lock_assignment` result, never from the earlier entry result, because a reassignment applied before the lock is reflected in the lock result. A concurrent first call blocks on the unique participant index and then reads the existing rows (1.4, 1.5, 1.7). The failures map as follows:
   - `NoAssignment` from the lock: 409 `no_path_assigned`, nothing started (1.6). `ParticipantCancelled`, only where cancellation is in the release: entry-refused error (1.6).
   - Any other lock failure (the outcome of the lock is then unknown to Runtime and a retry repeats the idempotent lock), or a failure of `get_execution_path` after an acknowledged lock: 503 `session_unavailable`, nothing started. After an acknowledged lock the assignment stays locked and the retry returns the same values. The lock is not evidence that an activity started (1.7).
   - An empty path, or a path whose `experiment_id` differs from the lock result: nothing is created and 503 `session_unavailable` is returned.
3. Determine the candidate activity from persisted state: the lowest-position activity that is not `completed`. If there is none (every activity is confirmed) or the candidate is in a non-completed terminal state, nothing can be started. Return 409 `activity_changed` with the session state (`stage` is `finished` or `blocked`) and no content, and do not advance (2.10, A4).
4. Validate the reference against the candidate:
   - `expected_activity_id` present and not on the participant''s path: 403 `activity_not_on_path` (2.7).
   - `expected_activity_id` present, on the path, and not the candidate (for example an activity that was just completed, or a later one): 409 `activity_changed` with the session state, no content and no write.
   - `expected_activity_id` absent: accepted only when the candidate is the first activity (position 1). For any later position the server returns 409 `activity_changed`. The first start has nothing to reference, because activities do not exist before the lock. A stale first-start request cannot start a later activity, and a lost-response retry of the first start is a harmless resume.
5. Open a local transaction, lock the candidate row with `FOR UPDATE`, and re-read its state.
   - `completed`: a submission for this activity committed while the request waited. Roll back, return 409 `activity_changed` with the current session state, and return no content. The request does not start the next activity, because it was addressed to the earlier one.
   - `in_progress`: resume. Fetch the content, return it, and write nothing. `started_at` is unchanged (2.9, 3.9, 3.20). If the content read fails or the returned `task_type` or `schema_version` has no presentation in Runtime, return 503 `content_unavailable` with no content, partial or substitute. The activity stays `in_progress` with its `started_at` and state unchanged, nothing is written and nothing is advanced. The client may retry the same request, which resumes without restarting the activity. Time until a retry succeeds stays inside the measured duration (3.19). Whether such an episode is a technical interruption for analysis is open (A3, XD-5).
   - `not_started`: fetch the content with `get_task_variant_content` (5.1). On any content failure (a named error, any other failure of the read, or a `task_type` or `schema_version` that Runtime has no presentation for) roll back and return a content-unavailable error, with no start recorded, no advance and nothing substituted (5.4, 3.20, "Content failures"). Otherwise set the state to `in_progress` and `started_at` from the clock in the same transaction, then commit.
6. Return the content of this one activity together with its `activity_id`, `position` and `total`. The first start response is the only place where the client learns the id of the first activity. `started_at` is committed before the response leaves and is not sent to the client.

The row lock is held while the content is fetched, which is an in-process read and takes milliseconds. Two concurrent start requests for a not-started activity therefore resolve to one start and one resume. A start request and a submission for the same activity are ordered by the lock: either the submission commits first and the start returns `activity_changed`, or the start returns first and the submission then confirms. The server guarantees the following for what it decides and persists: it authorizes every request against persisted state, it generates a start response containing content only from a state read under the row lock in which the activity was not `completed`, and a request addressed to an earlier activity never starts the next one. The server cannot prevent a response that it already generated from arriving at the client after the activity was completed, for example after a network delay, a retry or a second tab. Such a late response is a delivery matter. It exposes content that the participant was already authorized to receive for that activity, and it changes no server state. The frontend stale-response protection (DA-1) is what keeps a late response from replacing the current view.

Retrieval happens before the start (A1). The start is a proxy for presentation, not proof of viewing.

### Submit sequence (provisional A2)

1. A first route dependency captures `received_at` from the clock. This is the end-boundary candidate. Persistence completion time is not used.
2. Identify the participant, then load the participation and the activity row. An activity not on the path returns an authorization error (2.7). The request carries an `Idempotency-Key` header. The server computes a SHA-256 hash of the submitted text as received.
3. Start a local transaction and select the activity row with `FOR UPDATE`. This serializes concurrent requests for the same activity (6.6).
4. Branch on the locked state and on the stored key and hash of the confirmed submission, if any:

   | Situation | Result |
   | --- | --- |
   | `in_progress` | Insert the submission with the key and hash, set the activity to `completed`, set `ended_at` to `received_at` and set `duration_ms`. When this is the last activity of the path (`position` equals `total`), also set `participation.session_finished_at` from the clock. Commit once (6.2, 6.3, 3.22, 2.12). |
   | `completed`, same key, same hash | Idempotent retry. Return the original confirmed result with no writes (6.4, 3.24). |
   | `completed`, same key, different hash | Reject with 409 `idempotency_key_reuse`. The original submission is unchanged. |
   | `completed`, different key | A new attempt after confirmation. Reject with 409 `already_submitted`, whatever the text (6.5, 2.8). |
   | `not_started` | Reject as not current (2.4). |
   | Non-completed terminal state | Reject, then try to retain the received text (7.17, 7.18). |

   The session-finished value is written only by the first confirmation of the last activity. It belongs to the same transaction as the submission, so there is no state with a confirmed last submission and no finished session, or the reverse. A replay returns the original result and writes nothing, so the value is never overwritten. It is read from the clock after the submission insert and is not the same value as `submitted_at`. Its exact time source is provisional with Requirement 2.12.
5. A request that waited on the row lock sees the committed state of the winner. Two parallel requests with the same key and text give one confirmation and one replay. Two parallel requests with different keys give one confirmation and one rejection (6.6, 6.11).
6. Only a confirmed submission stores a key. A key that was used by an attempt that did not confirm is not remembered, so the same key may be used again with new text. The only conflict that can arise is after a confirmation, and then the confirmed submission wins.
7. Resolving the outcome of a failed confirmation (DA-2, refined). The mechanism below is part of the submission approach (G9, B5), a working decision whose formal joint review is pending. Its verification by PostgreSQL tests is a mandatory gate for the complete submission flow (see "Testing Strategy").
   - A failure before the commit call, followed by a successful rollback, is a known non-confirmation. It needs no verification. The server returns 503 `submission_not_confirmed` and records the interruption (provisional, PA-9).
   - A lost connection, a commit call that raised, or a rollback that could not be confirmed leaves the outcome uncertain. The original transaction may still be unresolved on the database server. A plain read in a new session sees only committed data, so it could report that nothing exists and the original transaction could commit afterwards. A plain read is therefore never used to conclude that a submission was not saved.
   - The verification runs in a new session. It sets a short `lock_timeout` (a configuration value) and locks the activity row with `FOR UPDATE`. PostgreSQL keeps the row lock of the original transaction until that transaction commits or rolls back, so the lock is granted only after the original outcome is resolved. Once the lock is held, a separate statement reads the confirmed submission of this activity for the authenticated participant. Under READ COMMITTED, the PostgreSQL default, that statement sees everything committed so far. The server then compares the idempotency key and the content hash.
   - If the lock is not granted within the timeout, or any step of the verification fails, the outcome is unknown.

   | Verification result | Response | Interruption record |
   | --- | --- | --- |
   | The lock was granted and a confirmed submission for this participant and activity has the same key and hash | 200 with the original confirmation | No |
   | The lock was granted and the stored submission has the same key and a different hash | 409 `idempotency_key_reuse`. The original is unchanged. | No |
   | The lock was granted and a confirmed submission exists under a different key | 409 `already_submitted` | No |
   | The lock was granted, the activity is still `in_progress` and no confirmed submission exists | 503 `submission_not_confirmed`, a definitive non-confirmation, retry allowed | Yes, separate best-effort transaction with the attempt's `received_at` (3.23, provisional PA-9) |
   | The lock was not granted within the timeout, or the verification failed or could not run | 503 `submission_outcome_unknown`. Persistence is neither confirmed nor denied. The client keeps the same key and may retry. | No |

   A match on the key alone, the participant alone or the activity alone never counts as a confirmation. A definitive non-confirmation therefore exists only after a successful rollback or after a verification that held the row lock. The server states that a submission was not saved on no other basis. A still-open original transaction only makes the lock wait or time out, which ends in `submission_outcome_unknown`. The lock is held for the lookup only and is released when the verification ends. The interruption record stores no answer content, and a failure to write it is logged without content and does not affect the retry. Whether an interruption is recorded at all stays provisional (A2, PA-9).
8. Lost confirmation response: the data is committed. A retry with the same key and text returns the original result (6.10). A retry after an unknown outcome follows the same branches in step 4.

`duration_ms` is the whole-millisecond difference between `ended_at` and `started_at` and includes AI waiting time and the interval of earlier failed attempts (3.10, 3.23).

### Client key retention and session restoration

The idempotency key is a random UUID created when the participant first presses submit for an activity. The client keeps only the UUID in `sessionStorage` under a per-activity name, so it survives a refresh and a reconnection in the same tab. It is removed after a confirmed response and when the server reports `already_submitted`, `idempotency_key_reuse` or `activity_changed`. It is kept after `submission_not_confirmed` and `submission_outcome_unknown`, so that a retry stays idempotent. The answer text is never stored in the browser or sent anywhere before submission, so this adds no autosave. After a refresh the editor is empty, and the unsaved client-only text is outside the retention obligation (7.6, NFR-08 deferred).

The session credential is also kept in `sessionStorage`. Decided 2026-12-27 (DG-06): approved for synthetic V1 only (PA-4). If it is lost, the participant enters the code again. `POST entry` is idempotent and returns the same session state.

Restoring the current activity after a refresh or reconnection:

1. The client calls `GET /session`. The response carries `stage`, the current activity id (null until the participation exists), position and total, and the activity state. It carries no task content and nothing about other activities.
2. If `stage` is `in_progress`, the client calls `POST activities/current/start` with `expected_activity_id` set to the id from the session response. The server finds the activity already `in_progress` and returns its content without a write, so `started_at` is not reset.
3. If `stage` is `ready_to_start`, the client shows the continue button and does not start the activity itself. A refresh therefore never starts the clock and never counts a pause. The continue button sends the id from the session response, or no id when the session reports none (the first start).
4. If `stage` is `finished` or `blocked`, no content is requested.

Only the current activity's content is ever returned. Outputs and content of earlier activities are not sent in any response (2.11, 10.15).

### Frontend stale-response protection (DA-1)

The server rejects stale requests. The frontend adds a second layer so that a late response never replaces the view of the current activity.

- `useRuntimeSession` keeps `expectedActivityId`, a generation counter and a mode. The counter increases whenever the hook sends a session or start request, receives a confirmation, or changes the current activity.
- **Bootstrap mode** is the state in which the last applied session state has `stage` `ready_to_start` and a null `current_activity_id`. The server produces that combination only when no participation exists. A finished session has `stage` `finished` and is not bootstrap mode, although its id is also null.
- **Normal rule.** A start response is applied only if its generation is the latest and its `activity_id` equals `expectedActivityId`. Otherwise it is discarded without touching state or storage.
- **Bootstrap exception.** The first start request is sent without a reference, because the first activity id does not exist yet. Its response is applied only if all of the following hold: the request was sent in bootstrap mode, its generation is the latest, the hook is still in bootstrap mode when the response arrives (no session or start response has been applied since), and the response carries an `activity_id` with `position` 1. When applied, the hook stores that `activity_id` as `expectedActivityId` and leaves bootstrap mode. A first-start response that fails any condition is discarded.
- A first-start response that arrives after the hook already has an expected id falls under the normal rule. It is discarded unless the ids are equal, and the server rejects a stale first start in any case.
- Only one start request is in flight at a time. A double click sends one request.
- After a confirmed submission the hook discards pending start and session responses that were issued before the confirmation. It then reads `GET /session` and uses the activity id returned there. It never infers the next id.
- On 409 `activity_changed` the hook replaces its state with the session state in the response, requests no content, and does not retry with the old id.

## Components and Interfaces

### Participant HTTP API (provisional names)

Base path `/api/v1/runtime`, JSON, snake_case. The session credential is sent as a bearer token. The Runtime backend does not persist or log it. The participant client keeps it in `sessionStorage` for synthetic V1 (PA-4).

| Method and path | Purpose | Main outcomes |
| --- | --- | --- |
| `POST /entry` | Enter with a participant code | 200 with credential and session state. 404 unknown code. 409 `no_path_assigned` (`NoAssignment`, no credential). 403 `entry_refused` (`ParticipantCancelled`, only where cancellation is in the release). |
| `GET /session` | Restore state after refresh or reconnect (2.9). No task content. | 200 with `stage`, `current_activity_id`, position, total and state. `stage` `ready_to_start` with a null `current_activity_id` is returned only when no participation exists (the bootstrap state). A finished session has `stage` `finished`, derived from `session_finished_at` and not from a count of submissions. |
| `POST /activities/current/start` | Start the current activity, or resume it if in progress. Body: optional `expected_activity_id` (DA-1). | 200 with the task content of that one activity, including its `activity_id`, `position` and `total`. 403 `activity_not_on_path`. 409 `activity_changed` with the session state when the reference does not match, the activity was completed concurrently, a later activity is requested without a reference, or nothing can be started (`finished`, `blocked`). 503 content unavailable. |
| `POST /activities/{activity_id}/submission` | Submit the answer. Header `Idempotency-Key`. | 200 with confirmation or the original confirmation on a replay. 409 `already_submitted`, `idempotency_key_reuse` or not current. 403 not on the path. 422 validation. 503 `submission_not_confirmed` (known) or `submission_outcome_unknown` (DA-2). |

`stage` is one of `ready_to_start`, `in_progress`, `finished`, `blocked`. `blocked` is the dormant stop state for a non-completed terminal activity (A4: no automatic advance). Responses never include another activity's output or content (2.11).

The OpenAPI schema is authoritative for field names. Generated TypeScript types come from it and are not edited by hand.

### Cross-module service functions

| Function | Caller | Behavior |
| --- | --- | --- |
| `get_activity_context(db, participant_id, activity_id)` | `ai_interaction`, Full V1 | Read-only. Returns `ai_access_allowed` from the stored activity row (copied from the locked `definition_ref`, never from client input or the latest definition) and `activity_active` true only for `in_progress`. The two values are independent and all four combinations occur. Raises `NotAssigned` when the participant has no locked assignment, and `ActivityNotFound` when the activity is not on the participant's locked path. A missing participation row is not by itself a missing locked assignment, because the row exists only after the first-start sequence has locked the assignment and loaded the path. When no row exists, the function calls `participants.get_assignment` with the caller's `Session`. An unassigned, unlocked or unknown participant gives `NotAssigned`. For a locked assignment with no row (the lock was acknowledged and the path load has not completed), the function calls `experiments.get_execution_path` with the caller's `Session` and the `assigned_path_id` and `definition_ref` of the `get_assignment` result. An activity that is not on that path gives `ActivityNotFound`. An activity on that path returns the `ai_access_allowed` of its path entry and `activity_active` false, because it has not started, so `ai_interaction` refuses the request. The function writes nothing and creates no participation or activity row. Any other failure of `get_assignment`, and any failure of `get_execution_path` (including `PathNotFound` and `DefinitionRefNotFound`), propagates as a technical failure and is never reported as `NotAssigned` or `ActivityNotFound`. The extra calls happen only in the no-row case. It returns no task content, output or chat content. No HTTP route (9.1 to 9.10). |
| `list_submissions(db, experiment_id?, participant_id?)` | `monitoring` | Read-only. Confirmed submissions only, with the experienced-configuration ids, `submission_id`, `submitted_at`, `duration_ms` and raw output. An empty list is valid and also stands for ids Runtime does not hold, so the caller verifies existence through the owner module (8.1 to 8.3, 8.8). |
| `get_progress(db, participant_id)` | `monitoring` | Read-only. Provisional shape of Requirements 8.4 to 8.7, pending joint approval (XD-4). Returns `participant_id`, `activities` with one row per started activity, and `session_finished_at` only after the session finished. A row carries the experienced-configuration ids, `state`, `started_at`, `ended_at`, `duration_ms` when recorded, a measurement indicator and `partial_output` when present. `pre_start_failures` is absent, because V1 records no failure before the start. The known-participant check is described below. |

All three take the caller's `Session` first, never commit, roll back or close it, and pass it on to the `participants` call of `get_progress` (`shared-conventions.md`, decision 9). This lets `monitoring` read all providers in one snapshot (Spec 05 MA-4) and lets `ai_interaction` call `get_activity_context` in the same convention as the other modules (Spec 04 CS-8). All three return DTOs from `schemas.py`, never ORM objects. In V1 there is no pagination, and `list_submissions` orders by `submitted_at` then `submission_id` (provisional, contract open decision 1).

**Known-participant check of `get_progress` (provisional B1, Requirement 8.6).** The function calls `participants.get_assignment(participant_id)` before it reads Runtime tables.

| `get_assignment` outcome | Result of `get_progress` |
| --- | --- |
| Returns an assignment, or raises `NoAssignment` | Known participant. Returns the rows that exist. With no rows, a successful result with empty `activities` and no `session_finished_at`. |
| Raises `ParticipantNotFound` | Raises `ParticipantNotFound` |
| Raises `ParticipantCancelled` (only where cancellation is in the release) | Known and cancelled. Returns the rows that exist, normally none. |
| Any technical failure | The failure propagates. It is never turned into an empty result. |

No assignment and no earlier entry is needed for a participant to count as known. A failed read is an error and never an empty result (`shared-conventions.md`, decision 7).

**Measurement indicator (provisional B2, Requirement 8.7).** The indicator is derived from the stored row at read time and adds no column. `completed` with a stored `duration_ms` is `measured`. `in_progress` is `in_progress`, with no end and no duration. A terminal non-completed row without a reliable end is `unavailable`, with the cause when one is documented. A stored `duration_ms` of zero is returned as a value, and the stored value is never recomputed (8.7).

**Results consistency (Requirements 6.12, 8.9 and 8.10).** At most one confirmed submission exists for one `participant_id` and `activity_id` (database constraint, see `submission`). An activity is `completed` if and only if exactly one confirmed submission exists for it. The confirmation transaction keeps both facts together. A test scans for the invariant at a consistent point. A difference between two separate reads that a confirmation between them explains is read skew. A difference that persists in a repeated read is a defect.

**Technical interruptions and partial output.** The `submission_interruption` rows of Requirement 3.23 stay internal and are not returned by either function (8.12). `partial_output` is returned separately from confirmed submissions and is never counted as a submission (8.11). An interruption record documents that a submission attempt failed technically. It holds no answer content and is a different thing from retained partial output, which is received content of an activity that did not complete. Neither is derived from the other. The retention scope of partial output is open (A6) and is described in the `activity_progress` section.

### Frontend

- Pages: `EntryPage`, `ActivityPage`, `FinishedPage`, `BlockedPage`. Local React state only, no Redux.
- `AnswerEditor`: one common multiline plain-text field for every activity, backed by Requirement 10.26. It is the same in every condition. It is never disabled or hidden by the state of any chat request.
- `TaskContentView`: renders the content of the current activity and selects a view from the `task_type` of the typed content (U-5), never from the condition, task id or variant id. The `plain_text` view renders `instructions`, `scenario` and `source_materials` as plain text with line breaks preserved, with no HTML or Markdown rendering. The `mobile_plan` view is the proposed `PlanCatalogView` described under "Interactive Mobile-Plan Task Presentation". A content type without a view is a content failure and is not rendered as another type.
- `runtimeApi` uses the shared API access layer. Errors are mapped centrally to Hebrew messages by error `code`. Messages contain no internal ids (10.9, 10.17).
- Session state: `useRuntimeSession` applies the stale-response protection described under "Frontend stale-response protection (DA-1)". Start requests carry `expected_activity_id` from the last session response.
- Submit handling: the idempotency key is kept as described under "Client key retention and session restoration". The button is disabled during a request (10.7). `submission_outcome_unknown` and a missing response show the "not known whether saved" message (10.20) and keep retry available. `submission_not_confirmed` shows the "not confirmed, try again" message (10.9) and keeps retry available. On `already_submitted`, `idempotency_key_reuse` or `activity_changed` the UI reloads the session state and does not claim that its own text was saved.
- `ChatHost`: the region of the activity view in which Runtime hosts the chat component that `ai_interaction` provides (4.4, 10.5). Runtime decides availability and the component enforces nothing itself. The details are under "Chat hosting".
- All screens are Hebrew, right-to-left, light theme from the shared MUI theme, identical for a given variant across conditions apart from the chat host region (10.1 to 10.3, 10.11 to 10.14).

### Chat hosting

Responsibility split (XD-7, established, pending formal approval of the contract text): Runtime owns the activity view, activity state and the determination that chat is available. `ai_interaction` owns the chat component, the synthetic response source, history retrieval and the enforcement of every send, history and retry request. Runtime never calls `ai_interaction` from its backend.

- **Availability rule.** `ChatHost` renders the chat component only when all three hold: Full V1 is enabled, the current activity has `ai_access_allowed` true, and the activity is `in_progress` (4.4, 10.5, 10.16, 10.23). In Minimum V1 the backend omits `ai_access_allowed` from the activity payload, so no AI element can render (4.2, 10.4, 10.6). When the activity is confirmed, `ChatHost` unmounts the component, and no history or content request comes from the activity view after that (10.23).
- **Label.** The chat component owns the single visible Hebrew label that marks the chat as mocked and synthetic (Spec 04 14.23, 10.25). Runtime controls only mounting and draws no label of its own, so no duplicate label exists and the label never appears in an unavailable state. Runtime keeps the host region accessible. In an activity with `ai_access_allowed` false, neither the label nor any chat element is rendered. An integration test checks that exactly one disclosure is present in an eligible Full V1 activity and none in Minimum V1 or in an activity without AI access.
- **Hosting mechanism (working decision JD-3, formal approval of the shared steering and contracts pending).** `ai_interaction` owns `ChatPanel` and Runtime mounts it. The `ai_interaction` frontend feature exports one component through its public `index.ts`. The component takes the `activity_id` and nothing else from Runtime, and it makes its own requests through the shared API access layer. `ChatHost` imports only that export. This adds one frontend import from `runtime` to `ai_interaction`, which `structure.md` now records as the only permitted cross-feature component export (that steering change in PR #16 still needs both developers' approval). `ChatHost` renders a stub with the same props until the real `ChatPanel` exists, and no backend interface is assumed.
- **Credential.** The component reaches the server with the same session credential. Where the credential is read from (the shared API layer or a prop) is part of the same unresolved mechanism and of the credential form (XD-2, PA-4).
- **No coupling of pending state.** The chat component keeps its own request state. Runtime does not read it, does not wait for it, and shows no page-level loading state because of it. The editor and the submit button remain usable while any chat request is pending (Spec 04 criteria 10.1 and 10.3). A submission does not wait for a chat request. A request that overlaps the end of the activity is Spec 04's concern (XD-8). Runtime's contribution is that `get_activity_context` reports `activity_active` false from the moment the confirmation commits. The editor view unmounts the chat after the confirmation, and a second tab that has not learned of it yet is the documented limitation of Spec 04 R7.
- **Layout parity.** The chat region is additive. The content of a given variant and the editor keep the same order, text and controls whatever the condition (10.3). Whether the chat region changes the width available to the task content, which a research reviewer may regard as a condition difference, is a layout decision to check at integration. The design reserves no space for it.

## Interactive Mobile-Plan Task Presentation

**Status: provisional direction, aligned with the Spec 01 Design (PR #11, commit `ac4620b`). DG-08 (2026-12-30) decides the typed content, the completeness rule and the failure handling (I-1, I-3, I-7). The rest is not approved.** The Spec 01 Design is itself provisional, and its decisions U-1 to U-20 are Maor-approved recommendations pending joint approval with Yehli. Spec 01 records that the mobile-plan content was agreed verbally in principle (U-5), which is not a formal approval. The scope is now stated: `docs/release-scope.md` lists the interactive mobile-plan task as a mandatory Full V1 deliverable (a working engineering decision that Yehli's PR #16 review supports as engineering direction), Spec 03 Requirement 16 and Spec 01 Requirement 19 define it, and the typed-content contract text stays Provisional. What is agreed scope is the task as a Full V1 target. The `PlanCatalogView` layout, the typed content shape and the tab structure below are proposed implementation details, and nothing in this section authorizes implementation. Option B (structured content rendered by Runtime) remains the proposed direction.

### Intent and boundaries

The mobile-plan task shows a controlled, synthetic landing page: two fictional plan offers, and a details dialog for each. The public Pelephone page and the screenshots in Spec 01 are used only for information hierarchy. The design does not integrate with that site and reproduces no brand, wording, price or offer. All content is invented.

The interaction is part of reading the task. Opening a dialog or switching a tab is a view change in the browser. It is not a submission, does not change the activity state, and does not start, stop or pause any timing.

### Content representation (proposed by Spec 01, referenced and not redefined here)

Spec 01 owns the schema, and this design does not maintain an independent one. The authoritative proposal is the `TaskVariantContent` DTO of the Spec 01 Design ("Task content DTO"), summarized only so that Runtime's obligations are clear:

- A Task has a `task_type`, fixed at creation (U-5).
- The variant content is Pydantic-validated JSONB owned by `experiments`.
- The returned DTO has common `instructions`, an optional `scenario`, and a discriminated `content` union keyed by `task_type`, with `schema_version`.
- `plain_text` and `mobile_plan` are the two V1 types. `source_materials` belongs to `plain_text` only.
- A `mobile_plan` variant has exactly two fictional offers in stored order. Each offer has display-text fields (company, plan name, advertised price, data allowance, marketing text) and four tabs: plan details, domestic browsing, clarifications and countries (a list of names).
- Price and allowance are display text. Runtime does not parse, compare or compute with them.
- This replaces the earlier proposal of an optional structured part next to the plain-text fields, which this document no longer describes.

Runtime consumes the typed DTO through the public interface of `experiments` and presents it without semantic modification (5.2). Choosing a presentation component by `task_type` is rendering and not a modification, as Spec 01 states. Runtime does not query `experiments` tables, does not reproduce its business validation (completeness, limits, offer count) and does not edit or reorder content. The stored offer order is preserved, because it is part of the stimulus.

### Options considered

| Option | Assessment |
| --- | --- |
| A. Plain text only | Needs no contract change. Valid for any variant of `plain_text` type. It does not provide the intended interaction, so it is a different task and not an equivalent of the interactive one. |
| B. Typed content, Runtime renderer | Keeps authoring and validation in `experiments` and presentation in `runtime`. Needs the typed contract change (I-7). This is the proposed direction. |
| C. Task-specific component keyed by variant id | Rejected. Study content in application logic breaks "configurable, not hardcoded". The type fixes structure and the content stays data. |
| D. Embed or proxy a real website | Rejected. Out of scope, and it breaks isolation, condition parity and the synthetic-data rule. |

### Task types and their roles

| Case | Meaning | Runtime behavior |
| --- | --- | --- |
| A. Valid `plain_text` variant | A supported task type. It is also a possible synthetic-demo fallback configuration if the researchers decide to assign `plain_text` tasks instead of the interactive one. | Rendered by the plain-text view. This is a configuration choice made in `experiments`, not a Runtime substitution. |
| B. Valid `mobile_plan` variant | The interactive task. | Rendered by `PlanCatalogView`. |
| C. Malformed, unsupported or unavailable interactive content | For example an unknown `task_type` or `schema_version`, a missing content record, or a content read that fails. | Handled as a content failure, see "Content failures". It is never rendered as partial data and never replaced by different plain-text content. |

`plain_text` is not an automatically interchangeable representation of a malformed interactive stimulus. Whether and when a `plain_text` configuration is an acceptable research substitute for the interactive task is open (I-8) and is a research decision.

### Content failures

**Before the start.** The content is fetched in the start transaction, after the activity row is locked and before the transition (start sequence, step 5). If any of the following occurs, the transaction rolls back, the activity stays `not_started`, `started_at` is not recorded, the position does not advance, and the participant receives 503 `content_unavailable` (5.4, 3.20):

- `get_task_variant_content` raises `TaskVariantNotFound` or `DefinitionRefNotFound`, the two content errors that `experiment-definition-access.md` lists.
- Any other technical failure of the content read. Runtime fails closed and does not depend on the name or type of such a failure (see below).
- The returned `task_type` or `schema_version` is not in Runtime's supported presentation set. This is a capability check against Runtime's own component mapping and not business validation.

The Agreed contract lists no other content-read error. The Spec 01 Design names a further error, `StoredContentInvalid`, that the contract does not list. Runtime declares no dependency on it, imports no such name and does not branch on it (`shared-conventions.md`, decision 3: a consumer acts only on the errors that a contract names). If the provider raises it or any other undeclared failure, it reaches Runtime as a technical failure of the read. The start route has one boundary around the content read. The transaction rolls back, and the route returns 503 `content_unavailable` for a named error, for Runtime's own unsupported-content check and for any other technical failure alike. That boundary maps the failure to a fail-closed response. It does not recover, substitute content or choose a behavior by the type of the failure. The failure is logged by exception class only (5.5). The participant message contains no internal ids and no research content. A retry repeats the whole start and may succeed after the cause is fixed.

Spec 01 proposes to prevent such content from reaching a participant by widening `VARIANT_CONTENT_INCOMPLETE`, so that an incomplete `mobile_plan` variant is not assignable. That rule is decided (U-6, DG-08). Runtime does not rely on it as its only guard.

**After a successful start.** If the browser fails to render the content, the persisted activity state and `started_at` are not touched. The client does not restart the activity, does not reset timing, does not advance, and Runtime introduces no terminal transition. The client shows a Hebrew error with a retry. A retry calls the start request, which finds the activity `in_progress` and returns the same content without a write (resume). The time until the content renders stays inside the measured duration, in line with 3.19. Whether such an episode is a technical interruption that analysis should exclude or flag, and any recovery or terminal policy for an activity whose content never renders, is unresolved (A3, A6, XD-5, XD-6) and needs joint and research approval. This design does not decide it.

### Participant presentation (`PlanCatalogView`, proposed)

`TaskContentView` stays the single entry point for the content of the current activity and selects a view from the `task_type` of the returned content. It does not select by task id, variant id or condition. The plain-text view renders `instructions`, `scenario` and `source_materials` as plain text with line breaks preserved, with no HTML or Markdown rendering. `PlanCatalogView` renders the `mobile_plan` content:

- **Cards.** Exactly two offer cards in the stored order, each showing the company, marketing text, plan name, data allowance and advertised price, and one button that opens the details of that offer. The button implies no selection, purchase or joining.
- **Details dialog.** One dialog per offer, titled with the plan name, with exactly four tabs in a fixed order: plan details, domestic browsing, clarifications and countries. The tab labels are fixed Hebrew interface text owned by Runtime. Their wording is to be confirmed with Spec 01 and the researchers.
- **Countries tab.** A scrollable list of country names with no search, no filter and no letter-range control.
- **Empty tabs (provisional, Spec 01 U-9).** The tab stays visible and shows one fixed neutral Hebrew line. The wording and the rule need research confirmation, since the text is participant-visible. It is the same in every condition.
- **Text.** All content text is selectable and copyable. Runtime does not block selection, does not intercept copy events and adds no copy button. Nothing is transferred to chat or any other module.
- **Local state only.** Whether a dialog is open and which tab is selected is React state inside the component. It sends no request and writes nothing to the server, `sessionStorage` or `localStorage`. It is not restored after a refresh. All offer content arrives in the single start response, so these interactions do not reach the server.
- **No tracking.** No tab-navigation event, dialog event or clipboard event is collected, stored or sent (I-6). The system therefore cannot show which details a participant read or whether text was copied. `started_at` remains a proxy for presentation and not evidence of viewing (3.19).
- **No structured answer.** The answer is one common free-text editor for every variant (10.26). The view has no plan-selection, purchase, compare or order control.
- **Accessibility and RTL (targets, not verified compliance).** The dialog is a modal with a focus trap. Focus moves into it on open and returns to the opening button on close. Escape closes it. The dialog has an accessible name from the plan title. The tabs follow the tablist pattern with arrow-key navigation that respects right-to-left direction and with a visible focus indicator. The scrollable country list is keyboard-reachable and labeled. Meaning does not rely on color alone. The layout reflows at 200% text enlargement. Mixed Hebrew and Latin or numeric text keeps its direction. The view uses MUI components, theme tokens and the bundled Heebo font, with no external CDN, image or script at runtime (`ui-ux-guidelines.md`). The 18px instruction size of 10.1 applies to the task text.
- **Isolation.** The view is rendered only for the current activity and is keyed by `activity_id`, so its state is discarded when the activity changes. The response contains the content of that one activity only (2.11, 10.15). Nothing is shared between participants.
- **Lifecycle and timing.** Opening a dialog or switching a tab changes no activity state and no measurement boundary. `started_at`, submission, idempotency and the end boundary are unchanged.

**Condition parity.** For one variant, the content, the presentation rules and the controls are the same whatever the AI availability of the activity. AI availability does not select the content type or change the view. Different research variants may legitimately contain different stimulus content. Counterbalancing variants against conditions is a matter of the experiment definition and the assignment, which belong to `experiments` and `participants`, and Runtime adds no assignment-generation responsibility. The final study configuration must support appropriate variant-to-condition counterbalancing. The two-path synthetic V1 demonstration is not evidence of full research counterbalancing. The chat host is the only condition-dependent region (10.3). The mobile-plan task is independent of AI availability, so it can run with or without chat. See "Chat hosting" for the layout caveat.

**Chat coexistence.** The task view and the chat component are independent subtrees. A pending chat request does not block opening dialogs, switching tabs, editing or submitting. Runtime does not give the chat component access to the task content or the view state, and nothing in the task content is transferred automatically to AI Interaction. If the mock chat is meant to discuss the plans, the plan facts in the mock source (owned by `ai_interaction`, A-4) and in the task content (owned by `experiments`) are two separate copies. Keeping them consistent is a coordination issue for the authors of Spec 04 and Spec 01. It is not solved by a transfer in Runtime.

### Ownership

| Concern | Owner |
| --- | --- |
| Task authoring, validation, persistence and synthetic seed content | `experiments`. Spec 01 proposes a dedicated researcher authoring form and not only seed fixtures. |
| Typed content DTO and the task-type registry | `experiments` (Spec 01 Design) |
| Participant presentation, activity lifecycle, timing and submission | `runtime` |
| Chat component and mock response source | `ai_interaction` |

The widened meaning of `VARIANT_CONTENT_INCOMPLETE` (U-6: for a `mobile_plan` variant it also requires the scenario, exactly two offers, and in each offer the company, plan name, price, allowance and plan details) is decided by DG-08 (2026-12-30). It changes which paths Participants may assign, but it does not change Runtime code.

### Interface decisions with Spec 01 (I-1 to I-9)

The identifiers are kept from the earlier version. The status column records what the Spec 01 Design actually says. DG-08 (2026-12-30) decides I-1, I-3 and I-7 as their rows state. The other rows keep their status.

| ID | Decision | Spec 01 reference and actual status | Runtime position |
| --- | --- | --- | --- |
| I-1 | Task content representation | Proposed: typed content with `task_type`, `plain_text` and `mobile_plan` (U-5, U-7). **Decided (DG-08, 2026-12-30)** | Consume the typed DTO and select a view by `task_type` |
| I-2 | Mobile-plan data structure | Proposed: two offers, display-text fields, four tabs, schema in the Spec 01 DTO. Limits are provisional (U-15) | Reference the Spec 01 DTO. Keep no independent schema. |
| I-3 | Presentation requirements and error handling | Partly addressed: Spec 01 fixes the structure (two cards, dialog, four tabs, scrollable list) and the empty-tab proposal (U-9, research confirmation pending). **Decided (DG-08, 2026-12-30):** this structure and the "Content failures" handling above. The wording of the empty-tab line stays open (U-9) | Presentation and "Content failures" above |
| I-4 | Participant output | Common free text. Spec 01 stores no response type (6.7), and Runtime provides one editor (10.26) | One free-text editor. No structured plan selection. |
| I-5 | Authoring, validation and persistence | Proposed: Experiments owns them, with a dedicated researcher authoring form and an idempotent synthetic seed (U-5, U-20). Seed and form are Spec 01 tiers P0 and P1 | Runtime does not validate or author |
| I-6 | Interaction-event collection | None in the proposed V1 baseline: no tab tracking, no clipboard tracking (Spec 01 research notes). A change would need a requirement and research approval | Nothing collected |
| I-7 | Contract change for typed content | Proposed: `get_task_variant_content` returns the typed union, `VARIANT_CONTENT_INCOMPLETE` widens (U-6), `Session` argument convention. The Agreed `experiment-definition-access.md` carries the typed union and the widened reason code, and `shared-conventions.md` decision 9 carries the `Session` convention. The contract does not list `StoredContentInvalid`, and Runtime does not depend on it (see "Content failures"). **Decided (DG-08, 2026-12-30)** | No contract change is proposed here. No hash is recorded. |
| I-8 | Equivalent content and fallback policy | Unresolved. Spec 01 offers `plain_text` as the P1 fallback (U-7), without deciding whether it is an acceptable research substitute | No automatic substitution. A `plain_text` task is a configuration choice only. |
| I-9 | Cross-spec delivery priority | Resolved by Maor as a working engineering decision: the task is a mandatory Full V1 deliverable (configurable offers, interactive details, polished presentation), the mocked chat and history keep priority under time pressure, and both stay committed targets. | See "Delivery sequence" |

### Delivery sequence (I-9 resolved)

Maor recorded I-9 as a working engineering decision. Maor states that Yehli delegated engineering decisions to him, and the repository cannot verify that. `docs/release-scope.md` now lists the task and the chat with its history as Full V1 targets. Yehli's PR #16 review supports the engineering direction. It does not approve a contract or confirm a delegation.

1. Reliable Minimum V1 end-to-end flow and mandatory persistence.
2. The interactive mobile-plan presentation, mandatory for Full V1.
3. Full V1: the mocked chat and persisted chat history. Build order follows dependencies. If time pressure forces a trade-off, the chat and history keep priority, the polish of the catalog is trimmed first, and the task itself stays mandatory.
4. Optional enhancements only if time permits.

The prototype target is 24 December 2026 and the V1 demonstration is 7 January 2027, as `docs/release-scope.md` states. The task statement for this revision names 24 December as the hackathon date. Both dates are kept, and the wording of `docs/release-scope.md` is used in this document. The Spec 01 decisions (I-1, I-2, I-5, I-7, U-6, U-9) are now needed for the Full V1 path. The plain-text view stays available in every case, and it is never used to hide a missing or failed interactive task. An unavailable interactive task is reported as a gap in the demo checklist and the known-gaps list.

### Proposed follow-ups (not applied)

**Spec 03 requirements** (a follow-up, `requirements.md` is not changed here):

- Requirement 5: delivery of typed content, the supported-type check, and the failure cases of "Content failures", including that nothing is substituted.
- Requirement 10: the presentation criteria listed above (two cards, dialog, fixed tab order and labels, scrollable list without search, selectable text, keyboard and focus, RTL, no tracking, parity), the empty-tab behavior after U-9, and the layout caveat for the chat region.
- Requirement 3 or 5: that a rendering failure after a successful start leaves the persisted state unchanged, if the researchers want this stated.

**Contracts** (now carried by the Agreed contracts of 2026-12-22, except `StoredContentInvalid`, on which Runtime does not depend):

- `experiment-definition-access.md`: the typed content, the widened `VARIANT_CONTENT_INCOMPLETE`, the `Session` convention, the `definition_ref` mechanism (U-1), and the path name in the preview (U-4).
- `shared-conventions.md`: open decision 2 (U-2) and open decision 1 (U-16).

### What this section does not add

No clickstream or clipboard logging, no autosave, no restoration of dialog or tab state, no generic task builder, no external website integration, no real LLM call, no structured answer, no new endpoint, no new table and no new cross-module call.

## Data Models

Owned by `runtime`, created by Alembic migrations, registered in `db_models.py`. Timestamps are `timestamptz` UTC. Durations are `duration_ms`. Identifier type is provisional UUID (PA-1).

### `participation`

| Column | Notes |
| --- | --- |
| `id` | Primary key |
| `participant_id` | Unique. The only identifying value stored (1.9) |
| `experiment_id`, `path_id`, `definition_ref` | From the `lock_assignment` result. Never re-resolved (4.8, 5.3, 11.1) |
| `locked_at` | The `locked_at` of the `lock_assignment` result, stored unchanged. Runtime does not generate it, so a retry after a failed insert stores the original lock time |
| `session_finished_at` | Nullable `timestamptz`. Set once, in the transaction that confirms the last activity (2.12). It is not derived from `locked_at` or from a count of submissions. A check constraint requires that it is not before `locked_at`. |

### `activity_progress`

| Column | Notes |
| --- | --- |
| `id`, `participation_id` | Primary key and foreign key |
| `activity_id`, `position` | Unique per participation, both |
| `task_id`, `task_variant_id`, `condition_id`, `ai_access_allowed` | Copied from `get_execution_path` when the participation is created. The path cannot change under a locked `definition_ref`. |
| `state` | Check constraint on the six values |
| `started_at`, `ended_at`, `duration_ms` | Nullable. Check constraints below |
| `partial_output`, `partial_output_received_at` | Nullable. Provisional placeholder holding at most the latest retained text (PA-10). It is not shown to satisfy the retention obligation, see below. |

Check constraints: `in_progress` and later states require `started_at`. `completed` requires `ended_at` and `duration_ms`. `duration_ms` is not negative. `ended_at` is not before `started_at`. Absent end values stay `NULL` and are never filled with defaults (3.14, 7.7).

Partial unique index: `uq_activity_progress_single_in_progress` on `participation_id` where `state = 'in_progress'`, so the database rejects a second `in_progress` activity in one participation (see "Activity lifecycle").

**Retention of partial output is not settled by these columns.** `runtime-results-access.md` and Requirement 8.11 say retention is not narrowed to the latest version, and A6 leaves open whether every received version must be kept and exposed. One pair of columns holds only the latest text, so it cannot satisfy that obligation if every version must be kept. It is therefore a placeholder that makes the `partial_output` field of the `get_progress` DTO exist. The final mechanism (latest text only, or an append-only record of received versions) is conditional on joint and research approval of A6. This design adds no versioned storage and approves no policy. If every version is required, the change is one additional table owned by `runtime` and a migration, and the DTO and the write function keep their shape. No V1 path populates the field, because no reachable transition ends an activity in a non-completed state (PA-11).

### `submission`

| Column | Notes |
| --- | --- |
| `id`, `submission_id` | Internal key and public identifier |
| `activity_progress_id` | Unique foreign key. At most one confirmed submission per activity (6.5, 6.6) |
| `participant_id`, `activity_id` | Copied from the activity row. A unique constraint on the pair enforces at most one confirmed submission for one participant and activity, which `runtime-results-access.md` states and `monitoring` and `ai_interaction` records rely on for joins (6.12, XD-10). The participant identifier is unique across experiments and never reused (`participant-entry-and-assignment.md`), and each `activity_id` identifies one occurrence of one path (`experiment-definition-access.md`). Runtime relies on both guarantees and does not create them. |
| `raw_output` | Stored as received. Never overwritten (6.8) |
| `submitted_at` | Equals the activity `ended_at`. Both come from the same captured `received_at` (PA-8) |
| `idempotency_key`, `content_sha256` | Key and SHA-256 of the text of the confirming request. They separate an identical retry from key reuse with different text. |

The submission insert and the activity update happen in one local transaction (6.2).

### `submission_interruption`

`id`, `activity_progress_id`, `attempt_received_at`, `created_at`. Written in a separate transaction when the server observed a recoverable submission failure (3.23). It stores no answer content.

### Representation of experienced configuration

`experiment_id`, `path_id` and `definition_ref` are stored once on `participation`. `task_variant_id`, `condition_id` and `activity_id` are stored on the activity row. Both are immutable after creation. DTOs assemble the full experienced-configuration set by a join inside the module (6.3, 8.1, 11.2 to 11.5). This reads "stored with every record" as "linked to an immutable record". If reviewers require a physical copy on each record, only the migration changes (PA-6).

### Planned versus experienced configuration (B8, provisional)

Rows exist for every activity from the lock, because sequencing and `ai_access_allowed` need them. The values copied onto a not-started row come from the immutable definition under the locked `definition_ref`. They are a plan copy and are never reported as experienced. `get_progress` returns only activities whose state is not `not_started`, as the drafted contract and Requirement 8.4 propose, so that no record claims experienced configuration for an activity that did not start. A row becomes experienced configuration when the activity starts, and nothing re-resolves it afterwards (`runtime-results-access.md`). This is the provisional B8 shape and is not an approved contract decision (XD-4). The tests for this behavior are kept in one module so that they change with the decision.

How Monitoring tells planned from experienced activities under this proposal:

- **Experienced:** the rows returned by `get_progress`. Each carries `path_id` and `definition_ref`. The absence of a row is evidence that the activity did not start, only for a participant the call verified as known (8.4, 8.6).
- **Planned:** `get_execution_path(path_id, definition_ref)` from `experiments` and the roster from `participants`. The drafted `list_participants` carries the stored `definition_ref` for an assigned participant, so a participant who locked the assignment but started nothing is covered. That depends on two proposals that are not agreed: Monitoring's use of `get_execution_path` and the extended `list_participants` (XD-3, Spec 05 fallback applies until then). The earlier open question about a participant without any returned row is therefore reduced to those two joint approvals, and Runtime needs no schema change for either outcome.
- **Not recorded:** `pre_start_failures` is absent in V1 because Runtime records no failure before an activity starts. Whether it is ever recorded is open (A3, XD-4).

When a participation exists but no activity has started, `get_progress` returns an empty `activities` list and no `session_finished_at`. When no participation exists, the result still depends on the known-participant check (provisional B1), not on the absence of Runtime rows.

## Error Handling

HTTP errors use the FastAPI `detail` shape. Domain errors use `detail` as an object with a stable `code`. Messages shown to participants come from the frontend by `code`. Participant-facing responses contain no internal ids or research content.

| Condition | Status and `code` | Requirement |
| --- | --- | --- |
| Unknown or malformed code | 404 `unknown_code` | 1.2 |
| No assigned path (`NoAssignment` at entry or at the lock) | 409 `no_path_assigned`, no credential at entry | 1.3, 1.6 |
| Participant cancelled (`ParticipantCancelled`, only where cancellation is in the release) | 403 `entry_refused` | 1.3, 1.6 |
| Invalid credential | 401 `invalid_credential` | 1.8 |
| Lock or path retrieval fails, empty path, or an experiment id that differs from the lock result. After an acknowledged lock the assignment stays locked (1.7). | 503 `session_unavailable` | 1.6, 1.7 |
| Activity not on path | 403 `activity_not_on_path` | 2.7 |
| Activity not current | 409 `activity_not_current` | 2.3, 2.4 |
| Task content unavailable before the start: `TaskVariantNotFound`, `DefinitionRefNotFound`, any other technical failure of the content read (including an undeclared error name), or an unsupported `task_type` or `schema_version`. Nothing is started, advanced or substituted. The same failure during a resume of an `in_progress` activity returns the same error, keeps the state and `started_at`, writes nothing and allows a retry. | 503 `content_unavailable` | 5.4, 3.20 |
| Already confirmed with another key | 409 `already_submitted` | 6.5 |
| Same key reused with different text after confirmation | 409 `idempotency_key_reuse` | 6.5 |
| Stale or mismatched activity reference, activity completed while a start request waited, or nothing startable (`finished`, `blocked`) | 409 `activity_changed` with the session state, no content | 2.3, 2.4, 2.11 |
| Submission known not to be confirmed (a successful rollback, or a verification that held the activity row lock and found nothing) | 503 `submission_not_confirmed`, retry allowed | 6.7, 7.3 |
| Submission outcome unknown (the verification could not get the row lock within the timeout, failed or could not run) | 503 `submission_outcome_unknown`, retry with the same key allowed. No claim about persistence. | 6.7, 6.10, 10.20 |
| Submission to non-completed terminal activity | 409 `activity_closed` | 7.17 |
| Invalid input | 422 | tech standard |

Operational logs carry error codes and a request correlation id only. They never carry answer text, task content, credentials or participant identifiers (5.5, 7.13, `tech.md`). A failed retention or interruption write is logged and never reported as success (7.13, 7.19).

## Testing Strategy

Tests use real PostgreSQL, synthetic fixtures, an injected clock and no live LLM, as `tech.md` requires.

### Unit tests (pytest, no database where possible)

- State transition table: allowed and rejected pairs, including the dormant states.
- Duration calculation in whole milliseconds, including a failed attempt before the confirmed one (3.3, 3.22, 3.23).
- Start ordering: content retrieval failure leaves no `started_at` (3.20, 5.4).
- Idempotency classification: a pure function maps (state, stored key, stored hash, request key, request hash) to confirm, replay, `idempotency_key_reuse`, `already_submitted`, not current or closed.
- Error mapping from domain errors to status and `code`.

### Integration tests (pytest, PostgreSQL, fakes for `participants` and `experiments`)

- Entry and lock: unknown code, `NoAssignment` at entry (no credential), `NoAssignment` at the lock after a reassignment or unassignment, lock failure, path failure after an acknowledged lock (the test makes `get_execution_path` fail, verifies from a second session that the assignment is locked and that no participation or activity row exists, then retries and asserts the same values and the same stored `locked_at`), idempotent lock, no lock call at entry, and `ParticipantCancelled` in a separate test module that applies only if cancellation is in the release (Requirement 1). A reassignment applied before the lock is used: the stored `definition_ref` is the lock result and not the earlier entry result.
- Sequencing: no skipping, no navigation while `in_progress`, restore after refresh without resetting `started_at` (Requirements 2, 3.9).
- Start and progression: the first `current/start` call carries no activity reference and starts the first activity. After a confirmation, a `current/start` call with the id from `GET /session` starts the next one. When every activity is confirmed, `current/start` returns 409 `activity_changed` with `stage` `finished` and no content.
- Start concurrency: two parallel `current/start` calls on a not-started activity give one start and one resume with the same `started_at`. A `current/start` call that overlaps the submission of the same activity either returns before the submission or returns 409 `activity_changed`. The server never generates a response with content from a state in which the activity was already `completed`, and the overlapping call does not start the next activity. These tests assert persisted state and the response that the server generates. They do not assert when a generated response is delivered. Late delivery is covered by the frontend stale-response tests. Invariant test: after every step of the start, resume, submit and replay tests, and under parallel starts that address different activities, a scan finds at most one `in_progress` activity per participation, and a start addressed to a later activity while the candidate is `in_progress` returns 409 `activity_changed` and writes nothing.
- Stale and delayed requests (DA-1): a delayed request with the reference of activity N after N is `completed` returns `activity_changed`, no content, no write, and leaves N+1 `not_started`. A request without a reference after the first activity is completed is rejected. A reference that skips ahead returns `activity_changed`, and a reference that is not on the path returns 403. A request with a reference while no participation exists returns `activity_changed` and does not call `lock_assignment`. A lost-response retry of the first start, without a reference, while activity 1 is `in_progress` resumes with an unchanged `started_at`. A start request when everything is confirmed returns `activity_changed` with `stage` `finished` and no content.
- Submission: confirm, second distinct submission rejected, lost-response retry (6.2 to 6.5, 6.10).
- Idempotency, one test per case: same key with identical text returns the original result and writes nothing. Same key with different text after confirmation returns `idempotency_key_reuse` and leaves the original unchanged. A different key after confirmation returns `already_submitted`. Reuse of a key whose earlier attempt did not confirm is accepted as a new attempt.
- Uncertain outcome (DA-2), service level: a failure injected after a successful commit, with a working verification, returns the original result and writes no interruption row. A failure before the commit with a successful rollback returns `submission_not_confirmed` without a verification query, leaves nothing confirmed, writes one interruption row and allows a retry. A verification that fails or cannot run returns `submission_outcome_unknown` and writes no interruption row. The verification does not count a match on the key only, the participant only, the activity only or a different hash as a confirmation. The different-hash and different-key cases return `idempotency_key_reuse` and `already_submitted`. A retry with the same key and text after a lost response returns the original result.
- Uncertain outcome (DA-2), PostgreSQL concurrency and fault injection, a mandatory gate for the complete submission flow (G9, B5). An intermediate increment may merge before it only if an uncertain outcome fails closed with no claim of non-persistence. The test: a second connection holds the activity row lock with an uncommitted submission insert and state update, which stands for the unresolved original transaction. The verification with a short `lock_timeout` returns `submission_outcome_unknown` and writes no interruption row, and after the second connection commits, a retry with the same key and text returns the original result. If the second connection commits while the verification waits within the timeout, the verification returns the original confirmation. If it rolls back while the verification waits, the verification returns `submission_not_confirmed` and writes one interruption row. A dropped client connection whose server-side transaction stays open ends in `submission_outcome_unknown`. A regression check shows that a plain lookup without the row lock reports "nothing found" in the held-lock scenario, so the test fails if the verification omits the lock.
- Restoration: after a simulated refresh, `GET /session` returns no content and `current/start` with the session's activity id on an in-progress activity returns the same content with an unchanged `started_at`. A `ready_to_start` session does not start the clock. A re-entry with the code returns the same state.
- Submission concurrency: parallel requests with the same key and text give one confirmation and one replay. Parallel requests with different keys give one confirmation and one rejection. No failure undoes a confirmation (6.6, 6.11). Parallel first-start requests create one participation.
- Atomicity: force a failure between the submission insert and the state update. Neither persists (6.2).
- Interruption: a forced recoverable failure leaves a `submission_interruption` row and the duration includes the interval (3.23).
- Condition enforcement: `get_activity_context` values for all four combinations, `NotAssigned` (unassigned, unlocked and unknown participants), `ActivityNotFound` (an activity not on the locked path, with and without a participation row), a locked assignment with no participation row and an activity on the path (its path value of `ai_access_allowed`, `activity_active` false, no row written, never `NotAssigned`), a technical failure of `get_assignment` or `get_execution_path` propagating unchanged and never reported as either error, `activity_active` false from the moment the confirmation commits, no task content, output or chat content in the result. The value is read from the stored row and not from client input. In Minimum V1 the activity payload omits `ai_access_allowed` (Requirements 4, 9).
- Isolation: no response includes another activity's output or content (2.11).
- Session completion: the confirmation of the last activity sets `session_finished_at` in the same transaction. A forced failure between the insert and the finish value persists neither. Four locks or four of four submissions without the last confirmation do not finish the session. A replay does not change the value. `GET /session` returns `finished` only when the value is set (2.6, 2.12).
- Results: `list_submissions` and `get_progress` DTO shape against `runtime-results-access.md`, empty results, the known-participant check (assignment returned, `NoAssignment`, `ParticipantNotFound`, a technical failure that propagates and is never an empty result), the measurement indicator for measured, in-progress and unavailable rows, a stored zero duration returned as a value, `session_finished_at` present only after finish, no `pre_start_failures`, no interruption record in any result (8.12). The omission of unstarted activities and the known-participant check are tested in a separate module because they follow the provisional PA-5 and B1 and change with the decision.
- Consistency: at a consistent point an activity is `completed` if and only if exactly one confirmed submission exists for the participant and activity. The unique pair constraint rejects a second confirmed submission for the same pair (6.12, 8.9). Two reads that differ because a confirmation happened between them are not treated as a defect, and a difference that persists in a repeated read fails the test (8.10).
- Partial output (placeholder, conditional on A6): a service-level test writes retained output to an activity set directly to a terminal state and checks that `get_progress` returns it separately from confirmed submissions and never counts it (8.11). The test does not claim that the latest-only storage satisfies the retention obligation. If A6 requires every received version, a test that two successive writes are both retained is added with the approved mechanism, and it fails against the placeholder.

**Contract conformance:** one test module per consumed or provided contract checks DTO fields and error names. When the real `participants` and `experiments` modules exist, the same tests run against them at the integration checkpoint.

**Frontend:** a written manual end-to-end checklist for the release-scope items (condition enforcement, submission persistence, result visibility) and the refresh, retry, double-click and stale second-tab cases. Vitest tests cover the key helper (one key per activity, reuse after a simulated reload, removal after confirmation, `already_submitted`, `idempotency_key_reuse` and `activity_changed`, kept after `submission_not_confirmed` and `submission_outcome_unknown`, never any answer text in storage), the stale-response guard (a late start response for activity N after its confirmation does not replace the current activity, a response with an older generation is ignored, one start request in flight), the bootstrap exception (a first-start response with position 1, the latest generation and bootstrap mode still active is applied and sets the expected id; it is discarded when its generation is older, when its position is not 1, when the hook has left bootstrap mode, when the session is finished with a null id, or when the request was sent with an id), and the mapping of `submission_not_confirmed` and `submission_outcome_unknown` to different messages.

**Chat host (frontend, Full V1):** `ChatHost` renders nothing when Full V1 is off, when `ai_access_allowed` is false or when the activity is not `in_progress`. It mounts the component, which draws the one mock label (10.25), only when all three hold, and unmounts it after the confirmation. The editor and the submit button stay enabled while the hosted component reports a pending request, using a stub component. No chat request is made from the activity view when any condition fails (10.23). Until the hosting mechanism is agreed, the stub stands for the `ai_interaction` component.

**Content failures (backend, Minimum V1 and Full V1):** with fakes for `experiments`, each of `TaskVariantNotFound`, `DefinitionRefNotFound`, an unexpected failure (a generic exception raised by the fake, including one named `StoredContentInvalid` that the contract does not list) and an unsupported `task_type` or `schema_version` returns 503 `content_unavailable`, leaves the activity `not_started`, records no `started_at`, does not advance, and returns no content of any other variant. A retry after the fake recovers starts the activity normally. For an activity already `in_progress`, each of the same failures on a resume request returns 503 `content_unavailable` with no content, leaves the state and `started_at` unchanged, writes nothing, and a retry after recovery resumes with the original `started_at`. A valid `plain_text` and a valid `mobile_plan` response pass through unchanged. The tests use fakes that follow the DTO of the Agreed contract. The field-level content schema stays an implementation decision of Spec 01.

**Interactive mobile-plan task (only if the cross-spec direction is agreed):** `TaskContentView` selects the view by `task_type` and not by condition, so the same content renders identically with and without AI access. `PlanCatalogView` renders two cards in stored order, opens one dialog per offer with four tabs in fixed order, shows the scrollable countries list without a search control, and shows the fixed empty-tab line (provisional, U-9). Opening a dialog and switching tabs send no request and write no storage. Focus moves into the dialog and returns to the opening button. Arrow keys move between tabs in right-to-left order. Text is selectable and no copy event is intercepted. Dialog and tab state do not survive a change of activity. A rendering failure after a successful start leaves the persisted state untouched and shows a retry, and the retry resumes without changing `started_at`. No plain-text content replaces a failed interactive view. These tests are not written until I-1 to I-3 are decided.

**Not tested in V1:** time-limit enforcement, autosave, researcher intervention, interaction-event collection, Requirements 12 to 15.

## Requirements Traceability

| Requirement | Design elements | Status |
| --- | --- | --- |
| 1 Entry and locking | Participant flow steps 1 and 2, start sequence step 2 (lock errors, values from the lock result), `participation`, API `entry`, error table | Baseline. 1.10 and the cancellation clauses are alignment edits. B6 credential form is provisional (PA-4). |
| 2 Sequencing | Start sequence steps 3 to 5 (DA-1), restoration section, stale-response protection, `GET session`, `stage` | Baseline |
| 3.1 to 3.17 | Lifecycle, `transition()`, constraints, no client times | Baseline, with open A1 and A2 text |
| 3.18 to 3.25 | Start and submit sequences, `submission_interruption` | Provisional proposals A1 and A2, not research-approved |
| 4 Condition enforcement | `ai_access_allowed` on the activity row, `get_activity_context`, payload omission, `ChatHost` and "Chat hosting" | Baseline for Minimum V1. Full V1 depends on Spec 04. 4.4 follows the XD-7 split. Hosting is the working decision JD-3 (`ChatPanel` mounted by Runtime), pending formal approval. |
| 5 Task content | Start sequence step 5, plain-text rendering | Baseline. Content shape follows Spec 01 D4, provisional. |
| 6 Submission | Submit sequence and its case table, uncertain-outcome verification (DA-2), `submission` constraints (including the participant and activity pair of 6.12), key and hash | Baseline. Mechanism is B5, provisional (PA-3). |
| 7.1 to 7.13 | State set, `partial_output`, dormant transitions, persistence obligations table | Baseline. Retention obligations are kept. Their triggers are not reachable in V1 (see Persistence Obligations). |
| 7.14 to 7.19 | State set check, `blocked` stage, rejection and retention paths | Provisional proposals A3 to A6 |
| 8 Results | `list_submissions`, `get_progress`, known-participant check, measurement indicator, consistency and partial-output rules (8.4 to 8.12) | Provisional drafts of B1, B2 and B8 follow PR #10 and need joint approval (XD-4) |
| 9 Activity context | `get_activity_context` | Full V1 only |
| 10 UI | Frontend section, "Chat hosting", `AnswerEditor` (10.26) | Baseline. 10.5, 10.16 and 10.21 to 10.25 follow the XD-7 split. Hosting and the history endpoint follow the working decision JD-3 (OD-11, D5), pending formal approval. |
| 11 Traceability | Data models | Baseline, with the interpretation in PA-6 |
| 12 to 15 | None built. Seam described below. 15.9: the base completion message does not depend on them. | Proposed Full V1 additions, not approved (PD-2). First to be postponed under time pressure (XD-12). |
| Interactive mobile-plan task | "Interactive Mobile-Plan Task Presentation", "Content failures" | Proposed cross-spec direction (Spec 01 U-5 to U-9). No Spec 03 requirement covers it, and it needs Spec 01 and joint agreement. Requirements 5.1, 5.2, 5.4, 10.3 and 10.26 are affected, and follow-ups are listed in that section and not applied. A `plain_text` task is a supported type and not a substitute for a failed interactive one. |

## Seams for Proposed Requirements 12 to 15

Nothing for Requirements 12 to 15 is built. The design keeps these seams only:

- `participation` can gain nullable consent and withdrawal columns without touching `activity_progress`.
- `GET session` derives `stage` from persisted state, so extra stages can be added.
- Starting an activity is a separate participant action, so a welcome and consent step can precede the first start without changing the timing boundary (3.21).

### Conflicts with Spec 01 that this design does not resolve

- Requirements 12.3, 13.2 and 15.4 and PD-3 say `experiments` owns the welcome, consent and closing content. Spec 01 lists researcher-configurable welcome and closing content as deferred to V2 and leaves consent and withdrawal undecided (D10). It says any fixed screens belong to Runtime. If the screens are built for Full V1, either the content is fixed text in Runtime (contradicting 12.3 as written) or Spec 01 scope grows. This is a joint decision under PD-2, PD-3 and D6.
- PD-4 (content shown before the lock may differ from the locked definition) relates to Spec 01's rule that the freeze does not lock the participant's assignment, so reassignment stays possible until `lock_assignment`.

## Provisional Assumptions

| ID | Assumption | Class | Depends on |
| --- | --- | --- | --- |
| PA-1 | Identifiers are UUIDs behind one shared alias, as Spec 01 U-16 proposes. | Joint | B3, U-16 |
| PA-2 | Runtime uses its own local transactions. `lock_assignment` commits its own short transaction in `participants` before it returns, so the lock is durable before Runtime proceeds and is not rolled back by a later Runtime failure. The participation insert is idempotent after a lock. Spec 01 U-2 and Spec 02 DD-1 state the same per-operation boundary, and it is the aligned working text of `shared-conventions.md` (Provisional). | Joint | B4, U-2, `shared-conventions.md` decision 9 |
| PA-3 | Duplicate prevention uses a client idempotency key with a content hash, `SELECT ... FOR UPDATE` on the activity row, a unique constraint on the submission, and a verified check after an uncertain commit (DA-2). | Joint. Approach taken as a working engineering decision (formal approval pending). The PostgreSQL concurrency and fault-injection tests are a mandatory gate for the complete flow. | B5 |
| PA-4 | The credential is an opaque bearer token validated by `identify_participant` on each request. It identifies the participant and grants no activity access, which Runtime decides per request from its own participation and activity rows (contract text, not agreed). Reassignment and a later entry do not invalidate it. The client keeps it in `sessionStorage` (decided 2026-12-27, DG-06, synthetic V1 only), never in `localStorage`, and a participant who loses it enters the code again. A new storage decision is required before any real participant. Form, lifetime and guessing protection stay open (XD-2). | Joint | B6, XD-2 |
| PA-5 | Provisional working assumption that matches the PR #10 draft but is not an approved contract decision: `get_progress` returns started activities only, adds a measurement indicator and `session_finished_at`, and checks the participant through `get_assignment`. | Joint | B8, B2, B1, XD-3, XD-4 |
| PA-6 | Experienced configuration is stored once on immutable linked rows and joined in DTOs. | Local | 6.3, 11.x wording |
| PA-7 | An activity starts only when the participant requests it. The next activity never starts automatically. | Research | A1 |
| PA-8 | `received_at` is captured by the first route dependency. `submitted_at` equals `ended_at`. | Research | A2 |
| PA-9 | Provisional. The interruption record is written in a separate best-effort transaction for an interruption the server observed and resolved as a definitive non-confirmation (a successful rollback, or a verification that held the row lock and found nothing). It is not written when the outcome is unknown. | Research and Joint | A2, contract extension |
| PA-10 | Provisional placeholder. The `partial_output` columns hold at most the latest retained text. They are not claimed to satisfy the retention obligation, which is not narrowed to the latest version (8.11) and stays in force. The final mechanism depends on joint and research approval of A6. | Research and Joint | A6 |
| PA-11 | Provisional. Only `not_started`, `in_progress` and `completed` are reachable in V1. | Research | A3, A4, PD-1, C2 |
| PA-12 | One common free-text answer editor serves all activities. | Joint | Spec 01 cross-spec note |
| PA-13 | The shared `release_scope` setting (default `minimum`, Spec 04 JD-4) selects Minimum or Full V1 for the payload and the chat host. Accepted by Maor as a working engineering decision. | Joint, accepted | Spec 04 C2 |
| PA-14 | One backend instance, so one application clock is the time source. | Local | none |
| PA-15 | Answers are limited to 10,000 characters. Blank answers are allowed unless reviewers decide otherwise. | Local | none |
| PA-16 | `list_submissions` and `get_progress` are in-process functions with no researcher HTTP route. Monitoring owns researcher endpoints and access control. | Joint | Spec 05, D6 of Spec 01 |
| PA-17 | The idempotency key is a UUID kept in `sessionStorage` per activity. No answer text is stored in the browser. | Local | B5 |
| PA-18 | The start request carries an optional `expected_activity_id` that the server validates (DA-1). The reference is absent only for the first activity, and the frontend applies a first-start response without an expected id only under the bootstrap exception. Developer-approved local amendment. | Local | none |
| PA-19 | The outcome of an uncertain commit is verified in a new session that takes the activity row lock with a short timeout, then compares participant, activity, key and hash. A lock that is not granted, or a failed check, returns `submission_outcome_unknown` (DA-2). Runtime uses the PostgreSQL default isolation level READ COMMITTED. The code names and the mechanism are provisional with the submission approach. Developer-approved local amendment. | Local, with the joint review of B5 | B5, G9 |
| PA-20 | `session_finished_at` is a nullable column on `participation`, set from the clock in the transaction of the last confirmation. `stage` `finished` is derived from it. | Joint | Requirement 2.12, XD-4 |
| PA-21 | The `ChatHost` region imports one exported component from the `ai_interaction` frontend feature and passes only `activity_id`. Working engineering decision (JD-3), supported as engineering direction in Yehli's PR #16 review, formal approval pending: Runtime mounts `ChatPanel`, owned by `ai_interaction`, and `structure.md` records the export. A stub is used until it exists. | Joint with Spec 04, accepted | OD-11, XD-7 |
| PA-22 | Committed Full V1 deliverable (working engineering decision, Maor). The contract text stays Provisional: the mobile-plan task uses the typed content that Spec 01 proposes (`task_type`, `plain_text` and `mobile_plan`, two offers, four tabs). Runtime passes it through unchanged and renders it with one generic `PlanCatalogView` that has local-only dialog and tab state. It fails closed before the start on invalid or unsupported content and substitutes nothing. `plain_text` is a supported type and a configuration choice, and not an automatic fallback. No interaction events are collected. The delivery priority is decided (I-9). | Joint with Spec 01, Research for I-6, I-8 | I-1 to I-9, U-5 to U-9 |

## Cross-Spec Decision Status

Taken from `docs/open-decisions.md` at PR #10, so the status column is a snapshot. The six contracts are now `Agreed` (2026-12-22), and the contract text prevails where it differs. Nothing here approves a contract, and the Runtime design stays workable under the fallback of each row.

| ID | Status | Effect on this design | Fallback if not agreed |
| --- | --- | --- | --- |
| XD-1 | Freeze at first assignment is established. The atomic commit (`commit_assignment`, proposed in the PR #10 contract draft and not formally agreed) is a working assumption. Preview, confirmation and the `definition_ref` mechanism (Spec 01 U-1) are proposals. | Runtime stores only the `definition_ref` returned by `lock_assignment`, treats it as opaque and never re-resolves it. It does not call `commit_assignment`, the preview or the check. | None needed. If the reference mechanism changes, only the value type changes (PA-1). |
| XD-2 | Partly established: an unassigned participant cannot start, the lock is requested at the first start, idempotent and one-way, and the lock is not evidence of a start. The credential form is a working assumption. | Entry, lock error mapping, PA-4, identity-only credential, per-request authorization from Runtime rows. | The opaque bearer token of PA-4 |
| XD-3 | No agreement on the proposal | Runtime needs no change. The planned versus experienced section depends on it. | Monitoring shows labels and Runtime-recorded facts only (Spec 05 fallback) |
| XD-4 | Session-finished fact and server timestamps are established in principle. The drafted shape needs joint approval. | `session_finished_at`, started rows only, measurement indicator, known-participant check | Until the contract is approved, Spec 05 applies its own fallbacks (Runtime-recorded facts only). Runtime still stores the finish value and the started rows, which costs nothing, and exposes the new fields only after approval. |
| XD-5 | AD-1 is established. A1 to A6 are conditional on research approval. | Start and end capture points, state set, no active time-limit enforcement (AD-1). The states, including `timed_out`, stay. | Capture points are single and behind the clock and `transition()` |
| XD-6 | Mostly open. Nothing is skipped or reopened automatically (established). | No reachable terminal non-completed state in V1, no researcher action, the known dead end stays visible | Accept the dead end as a known gap, or add a researcher action only after joint and research approval |
| XD-7 | Ownership split is established, pending formal approval of the contract text. Hosting (`ChatPanel` mounted by Runtime) and the history endpoint are a working engineering decision (JD-3) that Yehli's PR #16 review supports as engineering direction. Formal approval is pending. | `ChatHost`, availability rule, no backend call to `ai_interaction`, `get_activity_context` | A stub component. Minimum V1 has no chat. |
| XD-8 | Partly established: chat never blocks editing or submission, and normal AI waiting stays in the duration. The overlap is open. | The chat state is independent. `activity_active` turns false at the commit. `ended_at` is available as a hint only. A stale second tab can show an already-authorized response before it learns of the end (Spec 04 R7). | Spec 04 decides recording. Runtime changes nothing. |
| XD-10 | Conditional on Runtime's guarantee, which no approved contract states yet | Unique participant and activity pair on `submission`, one occurrence per `activity_id`, stated in 6.12 | Monitoring withholds ambiguous joins (contract text) |
| XD-12 | Minimum V1 is the fallback and Full V1 the target (established). The mobile-plan task and the mocked chat with its history are both committed Full V1 deliverables, and the chat and history keep priority under time pressure (working engineering decision, Maor). | Delivery order. Requirements 12 to 15 are postponed first. | Minimum V1 only |
| XD-14 | AD-1 is established. The release-scope clause is a proposal. PD-1 is open. | No abandonment detection and no time-limit enforcement | The clause is not applied here |

XD-9 and XD-11 concern chat persistence and retention. They do not change Runtime. XD-13 concerns researcher access and does not change the participant flow.

### Minimum V1 and Full V1

| Capability | Minimum V1 (fallback) | Full V1 (target) |
| --- | --- | --- |
| Entry, lock, sequencing, restoration | Yes | Yes |
| Server-side timing and the confirmed submission with idempotency | Yes | Yes |
| `session_finished_at` and the completion message | Yes | Yes |
| Free-text answer editor and plain-text task content | Yes | Yes |
| `list_submissions` and `get_progress` for Monitoring | Yes | Yes |
| `ai_access_allowed` stored on the activity row | Yes, never sent to the client | Yes, sent only when the Full V1 flag is on |
| `get_activity_context` | Not required | Yes |
| `ChatHost` and the chat region with its mock label | No AI element can render | Yes, only for `ai_access_allowed` true and `in_progress` |
| Interactive mobile-plan presentation | Mandatory, built after the Minimum V1 spine. It does not depend on AI availability. `plain_text` tasks are supported. A missing interactive task is reported as a gap and not hidden. | Same. Independent of the chat. |
| Requirements 12 to 15 and every V2 capability | No | No (proposals only, first to be postponed) |

## Unresolved Decisions

**Research approval (supervisor):** A1 and A2 boundaries, A3 state definitions, A4 progression policy, A5 late submissions, A6 retention policy, PD-1 abandonment detection, PD-10 withdrawal retention, consent content for real participants.

**Joint approval:**

- B1, B2 and B8 on `get_progress`, now drafted in PR #10 (known-participant check, measurement indicator, started rows only) and `session_finished_at` (Requirement 2.12). The drafts need joint approval of `runtime-results-access.md` (XD-4).
- The origin of `partial_output` in `runtime-results-access.md` (how output reaches Runtime before the end), together with the A6 retention scope. Technical interruption records are not part of this item: they stay internal to Runtime (Requirement 8.12, and `runtime-results-access.md` excludes them from V1 results). Exposing them would be a separate, later, jointly approved contract change that nothing in V1 depends on.
- B3 to B6, which are the shared foundation items.
- PD-2 (release of Requirements 12 to 15), PD-3 (content ownership) and PD-5 (participation status owner).
- AD-1 and FR-23, FR-25, FR-31 alignment in `docs/release-scope.md`.
- Alignment of `development-workflow.md` and the integration document with the agreed workflow. The differences are for the joint update named in the Overview. `docs/release-scope.md` now lists 24 December 2026 for the prototype and 7 January 2027 for the demonstration, and this design follows it.
- The mobile-plan interface decisions I-1 to I-8 and the typed-content contract change I-7, with the Spec 01 decisions U-1, U-2, U-5 to U-9 and U-16 (see "Interactive Mobile-Plan Task Presentation" and "Shared Infrastructure Assumptions"). The delivery priority (I-9) is decided. The contract changes await the approval of both leads.

**Joint with Spec 04:**

- OD-11 and D5: who composes the chat in the activity view and who serves participant history. Requirements 4.4, 10.5 and 10.16 now follow the established split (XD-7): Runtime owns the activity view and availability, and `ai_interaction` owns the component, history and enforcement. The hosting mechanism, the history endpoint and the credential hand-over follow the working decisions JD-3 and JD-5, and their formal approval is pending. The text under "Chat hosting" is not a contract approval.
- OD-1 (XD-8): an AI request that overlaps the end of an activity. Runtime reports `activity_active` false once the confirming submission commits and keeps `ended_at` (a receipt time) as a hint for reading a record's `created_at`, not as proof of authorization or delivery. A request is authorized by Spec 04's committed-state context read, not by its receipt time. The recording of an exchange authorized by that read is not decided here.
- Where the chat discusses the mobile plans, the consistency between the mock source and the task content (see the mobile-plan section).
- The mechanism that selects Minimum or Full V1 (Spec 04 C2).

**Requirements gaps found while designing (requirements.md was not changed):**

- None for the free-text answer editor, which Requirement 10.26 now states. The interactive mobile-plan presentation and the typed content have no Spec 03 requirement (see the mobile-plan section). If they are agreed, requirement follow-ups for Requirements 5 and 10 are needed (proposed, not applied).
- Requirement 4.2 requires Runtime not to expose an AI chat backend endpoint, but endpoints belong to Spec 04. Spec 04 Requirement 1.1 covers the same obligation.
- Requirements 2.10 and 7.8 leave open how a participant stopped at a non-completed terminal activity continues (A4). See the dead end under Integration Risks.

## Integration Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| The PR #10 contract draft contains `commit_assignment` as a proposed operation, and it is not formally agreed. Spec 01 U-1 and U-2 propose its mechanism. | Participants may store a different `definition_ref` than the one Runtime reads, or the commit semantics may change | Runtime only uses the value from `lock_assignment` and treats it as opaque. Follow the contract approval in cross-spec review. |
| `get_execution_path` and `get_task_variant_content` are not implemented yet | Runtime cannot be tested end to end | Contract-conforming fakes with synthetic data, then replace at the integration checkpoint |
| The Spec 01 typed content shape (U-5 to U-7, limits U-15) is provisional | The DTO, the supported-type check and the rendering change | One `TaskContentView` with a view per `task_type`. Fakes follow the Spec 01 DTO and change with it. |
| The working decision on chat hosting and the history endpoint (OD-11, JD-3) is not formally approved | Rework of the activity view | Only the `ChatHost` region and a stub are built, with the interface limited to `activity_id` |
| V1 dead end: with no progression past a non-completed terminal activity and no researcher intervention, a stopped participant cannot finish | The demo path ends for that participant | Not reachable in V1 transitions. Decide before enabling any path to `failed`. |
| Timing proposals A1 and A2 may change | Rework of the start and end capture points | Both are single capture points behind the clock and `transition()` |
| Short schedule. The prototype target is 24 December 2026 and the V1 demonstration is 7 January 2027, and the specifications are written in parallel. | Lower-priority work competes with the core path | Sequence: the Minimum V1 spine with all mandatory persistence and its integration checkpoint, then the interactive mobile-plan presentation, then the Full V1 mocked chat and history (activity context and chat host), then optional enhancements. Both Full V1 features are committed. Under time pressure the chat and history keep priority. |
| The interactive mobile-plan presentation needs a Spec 01 change that is not yet agreed | A late content-shape change reworks the renderer and may enlarge Spec 01 scope | A `plain_text` task is a supported type and is not a silent substitute for the intended interactive task. The renderer is built only after I-1 to I-3, I-5 and I-7 are decided. Its priority is open (I-9) and must be coordinated with Maor, especially if the catalog is needed on the 24 December path. |
| Condition parity: the chat region may change the layout of the task area | A reviewer may see a non-chat difference between conditions | Check at integration. The content of a given variant and the editor keep the same order and controls in every condition (10.3). |
| Central coordination from one computer, according to an integration graph that does not exist yet | Spec 03 batches may be ordered differently from this plan | The Spec 03 task list, written after design alignment, states its internal order and stop points as an input to the integration graph, and lists the cross-spec prerequisites as interface availability or completed implementation |

## Implementation Blockers

1. The shared foundation does not exist: no backend skeleton, `core/clock.py`, Alembic setup or `db_models.py`. B3 (identifier type, Spec 01 U-16) and B4 (transactions, Spec 01 U-2) must be settled jointly before the first migration.
2. The tracked contracts are `Agreed` (2026-12-22), but `contract-state.json` holds only `null` hashes, so `contract_sync.py check --require-agreed` cannot pass until the hashes are recorded. They are recorded only after a review, by a developer.
3. The submission path (PA-3, B5) is taken as designed as a working engineering decision. Yehli's PR #16 review supports the engineering direction, and the approach stays pending formal approval. The PostgreSQL concurrency and fault-injection tests are a mandatory gate for accepting the complete submission flow, marking it ready or showing it in a demo. An intermediate increment may merge before the gate only if an uncertain outcome fails closed (returns `submission_outcome_unknown`) and nothing claims that a failed attempt persisted nothing.
4. The `participants` and `experiments` service interfaces (signatures, DTOs and named errors) must be available as contract-conforming fakes or stubs for isolated work. The real implementations are needed only for the Minimum V1 integration checkpoint.
5. A1 and A2 are not research-approved. Implementation may follow the provisional design only as an explicit assumption.
6. AD-1 and its deferral clause are stated in `docs/release-scope.md` as a working decision. Formal approval of the shared document by both developers remains.
7. The shared integration document and the cross-spec dependency graph (prepared by Maor after design alignment and after both developers have updated or created their task lists) do not exist yet, and implementation is to be coordinated from them. No batch starts before they are approved.

## Persistence Obligations and Delivery Order

### Persistence obligations

Research-data persistence is not optional work. The table separates what reachable V1 scenarios require from mechanisms that are deferred and from policies that are unresolved. No existing retention obligation in `requirements.md` or `runtime-results-access.md` is removed or narrowed, and the placeholder columns are not presented as meeting it.

| Obligation | Reachable in V1 | Status in this design |
| --- | --- | --- |
| Atomic confirmation of a submission and the `completed` state (6.2) | Yes | Mandatory. Built with the submission path. |
| No duplicate or conflicting submission on retry or race (6.4 to 6.6, 6.11) | Yes | Mandatory. Built with the submission path. |
| Persisted `started_at`, end timestamp and `duration_ms`, never fabricated (3.x) | Yes | Mandatory. The timing definitions themselves are provisional (A1, A2). |
| Persisted progress and restoration after refresh (2.9, 7.11) | Yes | Mandatory. |
| `session_finished_at` written atomically with the last confirmation (2.12) | Yes | Mandatory with the submission path. The exposure through `get_progress` is provisional (XD-4). |
| One confirmed submission per participant and activity, enforced by a constraint (6.12) | Yes | Mandatory in the first migration. |
| Raw output stored as received and never overwritten (6.8) | Yes | Mandatory. |
| Interruption record for an observed recoverable submission failure (3.23) | Yes, after a definitive non-confirmation (a successful rollback, or a verification that held the row lock and found nothing). Not written when the outcome is unknown. | Provisional (A2, PA-9). Built in the same batch as the submission path, because the scenario can occur in the demo. If A2 is rejected the table is removed, and nothing else depends on it. |
| `partial_output` placeholder columns and the `partial_output` field of the `get_progress` DTO | Not populated in V1 | The columns are created in the first migration so that the contract field exists. They are a placeholder for the latest text only and do not satisfy the obligation if A6 requires every version. A later migration may be needed. |
| Write of retained output for an activity that ends `timed_out`, `incomplete` or `failed` (7.6, 7.12, 7.13) | No. No V1 transition reaches those states (PA-11). | Obligation unchanged. It becomes mandatory in the same change that makes any such transition reachable. Until then a service-level test exercises the write function with an activity set to a terminal state directly. |
| Retention of text from a rejected late submission (A5, A6 case c) | No, same reason | Provisional (A5, A6, PA-10). Built with the write function above, with the storage form conditional on A6. |
| Retention of text from a failed recoverable attempt (A6 case b) | Yes, but the activity stays `in_progress` and no terminal state exists | Provisional and unresolved (A6). Best effort in a separate transaction only if approved. Not required for V1 correctness. |
| Retention and deletion after withdrawal (PD-10) | No. Withdrawal is not built. | Unresolved research policy. |
| Autosave and advanced recovery (FR-27 autosave, FR-31, NFR-08) | Not built | Deferred to V2. |

A3 to A6 and PA-9 to PA-11 remain provisional. Nothing here approves them.

### Delivery order

This is an ordering aid and not a task list. The local draft `tasks.md` is not part of the Design PR and is not updated by this revision. The Spec 03 task list is updated or created after design alignment, using this order as input.

1. Shared foundation (owned elsewhere), then models and the first migration for `participation`, `activity_progress` (including the `partial_output` columns), `submission` (with the participant and activity unique pair) and `submission_interruption`, `participation.session_finished_at`, the DTOs and the contract-conforming fakes.
2. Entry, lock, session restore and `current/start` with the activity reference, with the start concurrency, stale-request and restoration tests.
3. The submission path with all mandatory persistence rows above: atomic confirmation, the idempotency case tests, the verified uncertain-outcome handling with its PostgreSQL concurrency tests, the interruption record, and the retained-output write function with its service-level test. The write function targets the placeholder columns until A6 is approved, and its storage form may change. It exists so that a write path and its test are ready before any terminal transition is added.
4. Frontend entry, activity page, answer editor, key helper, the stale-response guard with the bootstrap exception, and the finished page.
5. `list_submissions` and `get_progress` with the known-participant check, the measurement indicator and `session_finished_at`, then the integration checkpoint with Monitoring (a real consumer or a contract-conforming fake).
6. The Minimum V1 integration checkpoint: replace the fakes with the real `participants` and `experiments` modules, add the demo checklist, run the shared checks and update the known-gaps list. The developer approves this checkpoint before Full V1 starts.
7. The interactive mobile-plan presentation (`TaskContentView` with `PlanCatalogView`), after I-1 to I-3, I-5 and I-7 are agreed. It is independent of AI availability. The task is a committed Full V1 target in `docs/release-scope.md` (I-9, a working decision whose approval of the shared document is pending). This order is a build sequence, and under time pressure the chat and history keep priority over the polish of this task. The Spec 01 decisions U-5 to U-7 are blockers for this step.
8. Full V1: `get_activity_context`, the payload flag and `ChatHost` with its stub, then the checkpoint with Spec 04 (including the hosting mechanism of the working decision JD-3) and the Full V1 demo path.
9. Optional enhancements only if time permits. None is defined in this design.
