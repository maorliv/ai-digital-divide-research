# Requirements Document

**Status:** Provisional planning baseline. Not approved for final design or implementation. The open decisions listed under "Open Decisions" remain unresolved, the tracked contracts are provisional, and the research decisions referenced here have not received final approval.

## Introduction

The Experiment Runtime module (`runtime`) manages the active participation session for a research participant. It governs everything that happens between the moment a participant enters the experiment and the moment their last submission is confirmed: locking the assignment, sequencing activities in the assigned execution path, enforcing the experimental condition, capturing submissions with server-side timestamps, and persisting measurement data for researcher review.

This spec covers Spec 03 as defined in `docs/release-scope.md` and is owned by Yehli. It targets both the Minimum V1 scope (no AI chat interface, full condition enforcement and submission persistence) and the Full V1 scope (mocked chat interface with condition-dependent availability). **V1 uses synthetic and demo data only; no real participant involvement is authorized in V1** (see `research-guardrails.md` and `docs/release-scope.md`). The module depends on contracts with `participants` (`participant-entry-and-assignment.md`), `experiments` (`experiment-definition-access.md`), `ai_interaction` (`runtime-activity-context.md`), and `monitoring` (`runtime-results-access.md`).

All interfaces and behaviors described here must remain consistent with those contracts. Contract details are assumed as background context and are not repeated.

## Glossary

| Term | Definition |
| --- | --- |
| **Participant** | A research subject enrolled in a study, identified by a pseudonymous participant code. |
| **Participant Session** | The authenticated context a participant holds after successfully entering the experiment. Lifetime is bounded by V1 access-control scope (see `release-scope.md`). |
| **Assignment** | The pairing of a participant to an execution path, created by a researcher and stored by the `participants` module. |
| **Locked Assignment** | An assignment that has been committed for participation and cannot be changed. The runtime module locks it before the first activity starts. |
| **Definition Ref** | An opaque reference issued by `experiments` that identifies the exact definition state a participant was assigned. It is stored with the locked assignment and is never re-resolved to the latest definition. |
| **Execution Path** | An ordered sequence of activities assigned to a participant, retrieved from `experiments` using the locked `definition_ref`. Linear in V1. |
| **Activity** | One step on an execution path: a specific task variant performed under a specific condition. Identified by `activity_id`. |
| **Condition** | The experimental condition applied to an activity (e.g. AI access or no-AI access). The condition identifier (`condition_id`) is carried by the activity entry in the execution path, not directly by the locked assignment. It is enforced server-side. |
| **AI Access** | Whether the participant's assigned condition for the current activity permits use of the AI chat interface. Authoritative value is `ai_access_allowed` from the locked assignment's execution path; never derived from client input. |
| **Task Variant** | A specific version of a research task, retrieved from `experiments` using the locked `definition_ref`. |
| **Submission** | A participant's confirmed output for a completed activity. A submission is durable once confirmed. |
| **Unsaved Client-Side Content** | Content a participant has entered in the client that has not reached the server. The server cannot retain it. |
| **Received Output** | Content that has reached the server for an activity. The precise meaning and scope of "received" (timing relative to a terminal transition, recoverably failed attempts, late submissions, multiple outputs) is an open decision (A6). |
| **Persisted Partial Output** | Received output that the server has successfully written to durable storage as retained output for an activity that did not end in a confirmed submission, and returns as `partial_output`. Output is not persisted partial output until the write has succeeded. |
| **Partial Output** | Output retained under Requirement 7.6 for an activity that ended in `timed_out`, `incomplete`, or `failed`, and distinguishable from submissions. It is never a confirmed submission. Retention of content is distinct from acceptance as a confirmed submission. |
| **Activity State** | The lifecycle state of an activity for a participant: `not_started`, `in_progress`, `completed` (confirmed submission), `timed_out`, `incomplete`, or `failed`. Exact semantics defined per requirement. |
| **Duration** | Elapsed time between the server-recorded start and end events for an activity, stored in milliseconds (`duration_ms`). The research protocol (section 2.4.2) defines total task execution time as the time from task presentation until output submission, including normal AI response waiting time. Which server-side events represent task presentation and output submission is unresolved (A1, A2). |
| **AI Waiting Time** | Time a participant waits for an AI response. It is part of total task execution time. Its separate measurement as a complementary research metric is not a `runtime` responsibility (see Requirement 3.11 and D4). |
| **Server-side Timestamp** | A `timestamptz` UTC timestamp recorded by the server at the moment an event occurs. Client-supplied times are not authoritative for research measurement. |
| **Planned Configuration** | The task variant, condition, and AI-access values that the locked execution path defines for an activity. They are known before the activity starts and are not evidence of what the participant experienced. |
| **Experienced Configuration** | The configuration values captured at activity start under Requirement 11.1. They exist only for an activity that has started. How planned and experienced configuration are represented and exposed to `monitoring` for activities that have not started is open (B8). |
| **Idempotency Key** | A client-supplied token that prevents duplicate submissions on retry or refresh. Mechanism to be resolved during design (open decision in `shared-conventions.md`). |
| **Mocked Chat Interface** | A simulated AI chat UI for the Full V1 AI condition, backed by `ai_interaction`; no real LLM calls in V1. |
| **Researcher** | A platform user who configures experiments and monitors results. |
| **Runtime Module** | The `runtime` backend module and its corresponding frontend feature, which together implement participant-facing activity execution. |

## Requirements

---

### Requirement 1: Participant Entry and Assignment Locking

**User Story:** As a participant, I want to enter the experiment using my participant code so that the system can identify me and prepare my assigned activities.

#### Acceptance Criteria

1.1 WHEN a participant submits a valid participant code, THE Runtime Module SHALL call `resolve_entry` on the `participants` module, obtain a session credential, and return that credential to the participant's client.

1.2 IF a participant submits an unknown or malformed participant code, THEN THE Runtime Module SHALL reject the entry request and return an error response without creating a session.

1.3 IF `resolve_entry` returns a result with no `assigned_path_id` (no assignment exists for the participant), THEN THE Runtime Module SHALL reject the entry request with a distinct error indicating no path is assigned, and SHALL NOT proceed toward locking or activity presentation. An assignment that exists but is not yet locked (`locked: false`) is a valid pre-participation state and SHALL NOT be treated as a missing assignment. IF `resolve_entry` raises `NoAssignment` as a named domain error (per `participant-entry-and-assignment.md`), THE Runtime Module SHALL treat it identically: reject the entry request with a no-path-assigned error and SHALL NOT proceed.

1.4 WHEN a participant requests to begin their first activity, THE Runtime Module SHALL call `lock_assignment` on the `participants` module regardless of whether the assignment is already locked, and SHALL use exclusively the `experiment_id`, `assigned_path_id`, and `definition_ref` values returned by that call for all subsequent processing.

1.5 WHEN `lock_assignment` returns successfully, THE Runtime Module SHALL retrieve the full execution path from `experiments` by calling `get_execution_path` with the `assigned_path_id` and `definition_ref` returned by `lock_assignment`, and store the resulting activity list as the authoritative sequence for the session.

1.6 IF `lock_assignment` raises an error, THEN THE Runtime Module SHALL return an error to the client and SHALL NOT start any activity or store any assignment values from before the failed call. If `lock_assignment` raises `NoAssignment` (the participant exists but no longer has an assigned path at the time of locking), THE Runtime Module SHALL treat this as a distinct entry-blocking condition and return a clear error to the participant without starting any activity.

1.7 IF `get_execution_path` raises an error after a successful `lock_assignment`, THEN THE Runtime Module SHALL return an error to the client and SHALL NOT start any activity.

1.8 WHEN a participant makes a subsequent protected request after entry (any request other than the initial entry), THE Runtime Module SHALL call `identify_participant` on the `participants` module to authenticate the request using the session credential before performing any action.

1.9 THE Runtime Module SHALL persist only `participant_id` as the participant-identifying value. Required assignment references (`experiment_id`, `assigned_path_id`, `definition_ref`) and execution-path configuration SHALL also be retained as they are necessary for session continuity and research traceability, but no other identifying information from `participants` SHALL be stored or queried by this module.

---

### Requirement 2: Activity Sequencing and Navigation

**User Story:** As a participant, I want to follow the activities assigned to me in order so that I complete the experiment as configured by the researcher.

#### Acceptance Criteria

2.1 WHEN the Runtime Module determines which activity a participant should perform next, THE Runtime Module SHALL derive that determination from the persisted activity states stored server-side, using the `position` order from the locked execution path, and SHALL NOT rely on client-supplied position or progression signals as authoritative.

2.2 WHILE a participant has an activity in state `in_progress`, THE Runtime Module SHALL prevent the participant from navigating to a different activity.

2.3 THE Runtime Module SHALL NOT permit a participant to skip an activity or access a future activity before the preceding activity has reached a terminal state (`completed`, `timed_out`, `incomplete`, or `failed`).

2.4 IF a participant's client requests an activity that is not the participant's current activity as determined by server-side state, THEN THE Runtime Module SHALL reject the request, regardless of whether the request arrives via the UI or directly through the API. This criterion governs activity navigation and progression; it does not apply to idempotent submission retries for a confirmed activity, which are governed by Requirement 6.4.

2.5 WHEN a participant completes an activity (confirmed submission), THE Runtime Module SHALL advance to the next activity in the path if one exists, based on the persisted `completed` state of that activity.

2.6 WHEN a participant completes the last activity in the path, THE Runtime Module SHALL mark the session as finished and present a completion state to the participant.

2.7 IF a participant attempts to access an activity by position or id that is not on their locked execution path, THEN THE Runtime Module SHALL reject the request with an authorization error.

2.8 THE Runtime Module SHALL NOT permit a participant to make a new, distinct submission for a previously completed activity. This criterion does not apply to idempotent retries of an already-confirmed submission, which are governed by Requirement 6.4 and must return the original confirmed result without restarting the activity.

2.9 WHEN a participant's client reconnects or the page is refreshed, THE Runtime Module SHALL restore the participant's current position and activity state from persisted server-side state, and SHALL NOT reset progression or treat the reconnection as a new session.

2.10 IF an activity ends in `timed_out`, `incomplete`, or `failed` state, THEN whether and how the participant may progress to the next activity is an unresolved research-protocol decision; THE Runtime Module SHALL NOT automatically advance past such an activity without an explicit protocol decision recorded in a future requirements update.

2.11 THE Runtime Module SHALL NOT include the raw output, retained partial output, or task content of any activity other than the participant's current activity in any participant-facing response. An idempotent submission retry (Requirement 6.4) MAY return the original confirmed submission acknowledgement and relevant confirmation metadata, but SHALL NOT expose the raw output, partial output, or task content of a previous activity. This criterion does not change the idempotency guarantee of Requirement 6.4, does not define a response schema, and does not restrict authorized monitoring access under Requirement 8. Preventing access to previous AI conversations is a shared responsibility with Spec 04 (see Requirements 9.10 and 10.16, and D5).

---

### Requirement 3: Activity Lifecycle and Server-Side Timing

**User Story:** As a researcher, I want activity start and end events recorded with server-side timestamps so that elapsed time is authoritative and cannot be manipulated by the client.

#### Acceptance Criteria

3.1 WHEN an activity transitions to `in_progress`, THE Runtime Module SHALL record a server-side UTC timestamp as the activity start time atomically with that state transition, so that no activity record exists in `in_progress` without a start time. The research protocol (section 2.4.2) measures total task execution time from task presentation. The server-side event that represents task presentation is an unresolved decision (A1) and SHALL be defined before design is finalized. No mechanism SHALL be assumed to represent actual task presentation exactly until that decision is confirmed.

3.2 WHEN an activity transitions to any terminal state (`completed`, `timed_out`, `incomplete`, or `failed`), THE Runtime Module SHALL record a server-side UTC timestamp as the activity end time when the event time is reliably determinable. When it is not reliably determinable, the end timestamp SHALL remain absent and SHALL NOT be fabricated. For `completed`, the research protocol (section 2.4.2) ends total task execution time at output submission; the server-side event that represents output submission is an unresolved decision (A2). The end event for `timed_out`, `incomplete`, and `failed` is also unresolved (A2). Both SHALL be defined before design is finalized.

3.3 WHEN an activity has both a reliably recorded start timestamp and a reliably recorded end timestamp, THE Runtime Module SHALL compute and store `duration_ms` as the integer difference in milliseconds between the end and start server-side timestamps. IF either timestamp is absent because it was not reliably determinable, `duration_ms` SHALL remain absent and SHALL NOT be fabricated. For confirmed submissions, both timestamps are always present and `duration_ms` is always computed. This criterion defines only the calculation (end minus start); which server-side events supply the start and end timestamps is unresolved (A1, A2, and see Requirement 3.12).

3.4 THE Runtime Module SHALL store all timestamps as timezone-aware UTC (`timestamptz`) and all durations as integer milliseconds in fields named with the `_ms` suffix.

3.5 THE Runtime Module SHALL NOT use client-supplied timestamps for any research measurement, including duration calculation.

3.6 IF an activity's start timestamp has been recorded and an interrupting technical failure causes the activity to transition to `failed`, THEN THE Runtime Module SHALL record an end timestamp and compute `duration_ms` from the recorded start when the interruption time is reliably determinable, treating it as an interrupted measurement distinct from a successfully completed duration. When the interruption time cannot be reliably determined (for example, when the failure is only detected on a later reconnect), the end timestamp and `duration_ms` SHALL remain absent rather than be fabricated. How the Runtime Module should handle this case is an open decision to be resolved during design.

3.7 IF a technical failure occurs before an activity's start timestamp has been recorded, THEN THE Runtime Module SHALL NOT fabricate a start timestamp or a `duration_ms` value; both SHALL remain absent for that activity record.

3.8 THE Runtime Module SHALL be the authoritative determiner of the activity state, including whether an activity has timed out; no other module SHALL transition an activity to `timed_out`. THE Runtime Module SHALL NOT assume any specific task time limit or research protocol rule. WHERE an approved research input configures a time limit for an activity, the detection and triggering mechanism is deferred to design, subject to Requirement 3.13.

3.9 WHEN a retry, page refresh, or duplicate request is received for an activity whose start timestamp is already recorded, THE Runtime Module SHALL NOT overwrite or reset the existing start timestamp or any other recorded timing measurement for that activity.

3.10 THE Runtime Module SHALL NOT subtract normal AI response waiting time from `duration_ms`. Total task execution time includes it, consistent with the research protocol (section 2.4.2).

3.11 THE Runtime Module SHALL NOT measure AI waiting time separately. Its measurement as a complementary research metric, and the source of that measurement, are coordinated with Spec 04 (`ai_interaction`) and tracked as D4.

3.12 The treatment of elapsed time between a recoverable submission failure (Requirement 6.7) and a successful retry in `duration_ms` is an unresolved decision (A2). THE Runtime Module SHALL NOT assume that this time is included in or excluded from `duration_ms` until the decision is recorded in a future requirements update.

3.13 Active timeout detection, scheduled timeout evaluation, and automatic abandonment detection are not approved V1 implementation commitments. FR-24 (time-limit enforcement) is assigned to V2 in the submitted academic document, and `docs/release-scope.md` does not settle the question. Their release scope remains subject to joint developer confirmation (B7). This criterion does not remove any activity state, and every obligation in Requirements 3, 7, 8, and 9 that applies when a state is reached remains in force.

---

### Requirement 4: Condition Enforcement

**User Story:** As a researcher, I want the system to enforce each participant's assigned experimental condition server-side so that no participant receives unauthorized AI access or unintended cross-condition differences.

#### Acceptance Criteria

4.1 WHEN the Runtime Module serves an activity to a participant, THE Runtime Module SHALL determine `ai_access_allowed` from the `ai_access_allowed` field of the locked execution path entry for that activity, and SHALL NOT derive it from any client-supplied value.

4.2 WHILE operating in Minimum V1 scope, THE Runtime Module SHALL NOT expose any AI chat interface or AI-related UI element to any participant, and SHALL NOT expose any AI chat backend endpoint or service, regardless of the `ai_access_allowed` value in their assigned condition.

4.3 WHILE operating in Full V1 scope and a participant is performing an activity where `ai_access_allowed` is false, THE Runtime Module SHALL NOT expose an AI chat interface or any AI-related UI element to that participant.

4.4 WHILE operating in Full V1 scope and a participant is performing an activity where `ai_access_allowed` is true, THE Runtime Module SHALL expose the mocked AI chat interface for that activity. The `ai_interaction` module is responsible for validating and enforcing each chat request by calling `get_activity_context`; the Runtime Module's role is to provide authoritative activity context when queried.

4.5 IF `ai_interaction` requests activity context via `get_activity_context` for an activity that is not in `in_progress` state, THEN THE Runtime Module SHALL return `activity_active: false`, as defined in Requirement 9.3.

4.6 IF `ai_interaction` requests activity context via `get_activity_context` for a participant with no locked assignment, THEN THE Runtime Module SHALL raise `NotAssigned`, as defined in Requirement 9.6.

4.7 THE Runtime Module SHALL persist `condition_id` as part of the activity progress record so that the assigned experimental condition is captured as research execution data and remains distinguishable from actual AI interaction records produced by `ai_interaction`. Whether and how the condition of an activity that has not started is represented in progress records and exposed to `monitoring` is open decision B8; this criterion does not decide between planned and experienced representations.

4.8 THE Runtime Module SHALL enforce condition rules using data from the locked assignment and stored `definition_ref`, and SHALL NOT re-resolve the participant's condition from the latest experiment definition.

---

### Requirement 5: Task Content Delivery

**User Story:** As a participant, I want to see the instructions and content of my assigned task so that I know what to do.

#### Acceptance Criteria

5.1 WHEN a participant begins an activity, THE Runtime Module SHALL retrieve task variant content from `experiments` using `get_task_variant_content` with the `task_variant_id` from the activity entry in the locked execution path and the `definition_ref` from the locked assignment.

5.2 THE Runtime Module SHALL deliver the retrieved task content to the participant's client without semantic modification. Appropriate UI rendering and RTL formatting applied by the frontend do not constitute modification of research task content.

5.3 THE Runtime Module SHALL NOT substitute a different task variant or a later definition version for a participant whose assignment is locked.

5.4 IF `get_task_variant_content` returns `DefinitionRefNotFound` or `TaskVariantNotFound`, THEN THE Runtime Module SHALL surface an understandable error message to the participant in Hebrew, SHALL NOT expose internal identifiers or raw research content in that message, and SHALL NOT start or advance the activity.

5.5 IF `get_task_variant_content` returns an error, THEN THE Runtime Module SHALL log the failure for operator investigation without including raw research content or internal identifiers in the operational log entry.

---

### Requirement 6: Submission Persistence

**User Story:** As a participant, I want my submitted output to be saved reliably so that my work is not lost on retry or page refresh.

#### Acceptance Criteria

6.1 WHEN a participant submits output for an activity, THE Runtime Module SHALL verify that the request comes from an authenticated participant and that the activity belongs to that participant's locked execution path before processing the request. For new submissions (the activity is not yet confirmed), THE Runtime Module SHALL additionally verify that the activity is the participant's current authorized activity and is in `in_progress` state. For idempotent retries of an already-confirmed submission, these additional checks do not apply; such requests are handled by Requirement 6.4. Whether a new submission for an activity in `timed_out` or `incomplete` state is accepted as a confirmed submission is not decided by this criterion; it is governed by Requirement 6.9 and A5. Until the relevant research decisions are approved, no new confirmed submission SHALL be created for an activity in any terminal state (`completed`, `timed_out`, `incomplete`, or `failed`). This does not affect authentication, authorization, idempotent retries (Requirement 6.4), or retention of received output (Requirement 7.6 and A6).

6.2 WHEN a new submission passes the prerequisites in 6.1 (the activity is not already confirmed), THE Runtime Module SHALL record the submission, assign it a unique `submission_id`, and transition the activity state to `completed` in a single atomic database transaction. This criterion applies to new submissions only; idempotent retries of an already-confirmed submission are handled by Requirement 6.4 and do not create a new record or transaction.

6.3 WHEN a submission is confirmed, THE Runtime Module SHALL store the full experienced-configuration context using the values captured at activity start: `experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`, `participant_id`, `activity_id`, `submission_id`, `submitted_at` (server-side UTC), `duration_ms`, and raw output. These values SHALL NOT be re-resolved from the current experiment definition at submission time.

6.4 WHEN a submission request is received for an activity that already has a confirmed submission and the request is an idempotent retry of that confirmed submission, THE Runtime Module SHALL return the original confirmed result without creating a second submission record or restarting the activity.

6.5 IF a submission request is received for an activity that already has a confirmed submission and the request is NOT an idempotent retry (it is a new, distinct submission attempt), THEN THE Runtime Module SHALL reject the request. This criterion applies to new submission attempts; idempotent retries are governed by 6.4.

6.6 THE Runtime Module SHALL prevent concurrent duplicate submission requests for the same activity from both succeeding. When two requests race, at most one SHALL result in a confirmed submission; the other SHALL receive either the confirmed result (if treated as an idempotent retry per 6.4) or a rejection. If all concurrent requests fail for technical reasons, zero confirmed submissions is a valid outcome. The mechanism for achieving mutual exclusion is deferred to design and requires peer review per `development-workflow.md`.

6.7 IF a submission transaction fails due to a recoverable technical error, THEN THE Runtime Module SHALL return an error to the client without marking the activity as `completed`, leaving the participant able to retry. The boundary between recoverable and terminal failure, and the corresponding retry and recovery policy, is an open decision to be coordinated with Requirement 7 during design. Whether the server retains content received in a recoverably failed attempt is part of open decision A6 and is not resolved by this criterion.

6.8 WHEN a submission is confirmed, THE Runtime Module SHALL NOT overwrite or discard the raw output with a derived or evaluated value.

6.9 Whether a submission received after a timeout or incomplete-state transition is accepted as a confirmed submission or rejected is an unresolved policy decision (A5); THE Runtime Module SHALL NOT silently accept or silently discard such a submission without an explicit decision recorded in a future requirements update. Whether the content of such a submission is retained is a separate question governed by Requirement 7.6 and open decision A6, and is independent of whether the submission is accepted.

---

### Requirement 7: Incomplete, Timeout, and Failure States

**User Story:** As a researcher, I want to distinguish between participants who completed an activity, those who timed out, those who abandoned participation, and those who encountered a technical failure, so that the data remains interpretable.

#### Acceptance Criteria

7.1 THE Runtime Module SHALL distinguish the activity states `completed`, `timed_out`, `incomplete`, and `failed` and SHALL NOT conflate or silently promote one to another. `incomplete` represents a participant who ceased participation before completing the activity without a detected timeout or technical failure (for example, closing the session without submitting); `timed_out` represents a server-determined timeout (per Requirement 3.8); `failed` represents a terminal technical failure from which the activity cannot be retried. The exact protocol-level definition of each non-completed terminal state is an unresolved research-protocol decision to be resolved before design is finalized. A decision under A5 that would allow an activity to leave a terminal state, or would record a late submission without changing the state, requires an explicit state-transition decision in a future requirements update.

7.2 IF an activity reaches `timed_out` state, THE Runtime Module SHALL record the server-side end timestamp when the timeout event time is reliably determinable, compute `duration_ms` from the recorded start timestamp, and SHALL NOT create a confirmed submission record. The server determines that a timeout has occurred (per Requirement 3.8), but the precise timestamp at which it fires may not always be reliably known (for example if detection is deferred). When the timeout event time is not reliably determinable, end timestamp and `duration_ms` SHALL remain absent and SHALL NOT be fabricated, consistent with Requirement 3.2. IF a timeout fires before the activity's start timestamp has been recorded, THEN end timestamp and `duration_ms` SHALL remain absent, consistent with Requirement 3.7. Whether the research protocol permits a timeout to fire before an activity has started is an unresolved research-protocol decision; this requirement does not assume it is permitted. This criterion governs the transition to `timed_out` only; whether a later submission can be accepted as a confirmed submission is governed by Requirement 6.9 and A5.

7.3 WHEN a technical error occurs during an activity, THE Runtime Module SHALL distinguish recoverable errors from terminal failures. IF the error is recoverable, THE Runtime Module SHALL return an error to the client without changing the activity state, leaving the participant able to retry, consistent with Requirement 6.7. IF the error is terminal, THEN THE Runtime Module SHALL transition the activity to `failed` state. The boundary between recoverable and terminal failure is an open decision to be resolved during design in coordination with Requirement 6.7.

7.4 WHEN an activity transitions to `failed` state, THE Runtime Module SHALL record the end timestamp and `duration_ms` when the interruption time is reliably determinable, consistent with Requirement 3.6. When the interruption time cannot be reliably determined, end timestamp and `duration_ms` SHALL remain absent and SHALL NOT be fabricated.

7.5 WHEN an activity transitions to `incomplete` state, THE Runtime Module SHALL record the end timestamp and `duration_ms` when the event time is reliably determinable. When it is not reliably determinable, end timestamp and `duration_ms` SHALL remain absent and SHALL NOT be fabricated.

7.6 THE Runtime Module SHALL retain output received by the server for an activity that ends in `timed_out`, `incomplete`, or `failed` state, and SHALL return it as `partial_output`, as required by `runtime-results-access.md`. The precise meaning and scope of "received" (timing relative to the terminal transition, content from recoverably failed attempts, late submissions, and multiple outputs for one activity) is an open decision (A6); this criterion SHALL NOT be read as resolving it. Unsaved client-side content that has not reached the server is outside this obligation. Autosave and full recovery mechanisms are outside the V1 scope defined in `release-scope.md`.

7.7 THE Runtime Module SHALL NOT present retained partial output as a confirmed submission, and SHALL NOT fabricate or complete missing values for activities that did not end with a confirmed submission, including missing timing measurements.

7.8 Whether and how a participant may recover from, abandon, or be progressed past an activity in `timed_out`, `incomplete`, or `failed` state is an unresolved research-protocol and product decision; THE Runtime Module SHALL NOT automatically advance past such an activity without an explicit decision recorded in a future requirements update, consistent with Requirement 2.10.

7.9 Whether a late submission received after an activity has transitioned to `timed_out` or `incomplete` state is accepted as a confirmed submission or rejected is an unresolved policy decision (A5) to be coordinated with Requirement 6.9; THE Runtime Module SHALL NOT silently accept or discard such a submission without that explicit decision. Retention of its content is governed separately by Requirement 7.6 and A6.

7.10 WHEN an activity is in `timed_out`, `incomplete`, or `failed` state, however reached, Requirements 7.1 to 7.9, 7.12, and 7.13 apply. The release scope of the mechanisms that cause these states is governed by Requirement 3.13.

7.11 The capabilities in Requirements 2.1, 2.9, 6.2, and 6.4 to 6.6 (persisted-state restoration, submission durability, and idempotency) are required V1 baseline and are not deferred by Requirement 3.13. Advanced autosave and full recovery remain outside the V1 scope defined in `release-scope.md`.

7.12 Retention of received output is distinct from acceptance as a confirmed submission. THE Runtime Module SHALL NOT, by retaining output, create a submission record or transition an activity to `completed`. Presentation and listing of retained output are governed by Requirements 7.7 and 8.5.

7.13 IF the operation that persists retained output fails, THEN THE Runtime Module SHALL NOT report or treat that output as retained, SHALL report the failure to the client where a response is returned, and SHALL log the failure without raw research content. Output SHALL be reported as persisted partial output only after the write has succeeded.

---

### Requirement 8: Runtime Results Interface

**User Story:** As the monitoring module, I want to retrieve submission and progress data from runtime so that researchers can view collected results.

#### Acceptance Criteria

8.1 THE Runtime Module SHALL expose a `list_submissions` operation matching the interface in `runtime-results-access.md`, accepting optional filters for `experiment_id` and `participant_id`, and returning per confirmed submission: experienced-configuration ids (`experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`), `participant_id`, `activity_id`, `submission_id`, `submitted_at`, `duration_ms`, and raw output.

8.2 WHEN `list_submissions` is called with filters that match no confirmed submissions, THE Runtime Module SHALL return an empty list. An empty list is a valid result and SHALL NOT be treated as an error.

8.3 THE Runtime Module SHALL return all confirmed submissions matching the supplied filters in `list_submissions`, including submissions from participants who have not completed all activities in their path.

8.4 THE Runtime Module SHALL expose a `get_progress` operation matching the interface in `runtime-results-access.md`, returning per activity the experienced-configuration ids, `state`, start and end timestamps, `duration_ms` when recorded, and `partial_output` when present. The representation of an activity that has no experienced configuration (for example `not_started`) is open decision B8.

8.5 `list_submissions` returns confirmed submission records. `get_progress` returns per-activity progress records. For a participant with a mix of confirmed and non-confirmed activities, `list_submissions` returns only the confirmed activities and `get_progress` returns all activities including those in progress or ended without a confirmed submission. THE Runtime Module SHALL NOT include non-confirmed activity states in `list_submissions` results. Whether and how `get_progress` returns activities in `not_started` state is open decision B8.

8.6 IF `get_progress` is called with a `participant_id` for which no progress records exist, THEN THE Runtime Module SHALL raise `ParticipantNotFound` in accordance with `runtime-results-access.md`. Whether this error should distinguish an unknown participant from a known participant with no recorded progress yet is an ambiguity in the current contract definition that requires joint clarification with the `participants` module before design is finalized; this spec does not independently resolve it.

8.7 For activities that transitioned to a terminal state before the interruption time was reliably determinable (per Requirement 3.6 and 7.4–7.5), end timestamp and `duration_ms` will be absent in `get_progress` results. The `runtime-results-access.md` contract states `duration_ms` is returned "when ended" but does not currently distinguish absent-because-unreliable from absent-because-not-yet-ended. This is a contract compatibility issue that requires cross-spec review before design is finalized; this spec does not independently change the contract.

8.8 `list_submissions` and `get_progress` are read-only operations. THE Runtime Module SHALL NOT modify any participant progress or submission data when these operations are called, SHALL return only DTOs, and SHALL NOT grant `monitoring` direct access to its database tables or ORM objects.

---

### Requirement 9: Activity Context Interface for AI Interaction

**User Story:** As the AI interaction module, I want to query whether AI access is permitted and whether a participant's activity is currently active, so that chat requests can be validated and enforced correctly.

#### Acceptance Criteria

9.1 WHERE operating in Full V1 scope, THE Runtime Module SHALL expose a `get_activity_context` operation matching the interface in `runtime-activity-context.md`, accepting `participant_id` and `activity_id` and returning `ai_access_allowed` and `activity_active`. This operation is not required in Minimum V1, consistent with Requirement 4.2.

9.2 WHEN `get_activity_context` is called, THE Runtime Module SHALL derive `ai_access_allowed` from the `ai_access_allowed` field of the locked execution path entry for the given `activity_id`, and SHALL NOT derive it from client input or the latest experiment definition.

9.3 WHEN `get_activity_context` is called, THE Runtime Module SHALL derive `activity_active` from the server-side activity state: `activity_active` is `true` if and only if the participant's activity identified by `activity_id` is currently in `in_progress` state; it is `false` for all other states including `not_started`, `completed`, `timed_out`, `incomplete`, and `failed`.

9.4 THE Runtime Module SHALL return all four combinations of `ai_access_allowed` and `activity_active` as independent values. Neither value is derived from the other.

9.5 `get_activity_context` is a read-only operation. THE Runtime Module SHALL NOT modify participant progress, activity state, or any other persisted data when this operation is called.

9.6 IF `get_activity_context` is called for a `participant_id` with no locked assignment, THEN THE Runtime Module SHALL raise `NotAssigned` in accordance with `runtime-activity-context.md`.

9.7 IF `get_activity_context` is called for an `activity_id` that is not on the participant's locked execution path, THEN THE Runtime Module SHALL raise `ActivityNotFound` in accordance with `runtime-activity-context.md`.

9.8 THE Runtime Module provides authoritative activity context through `get_activity_context`; the `ai_interaction` module is responsible for calling this operation on every chat request and for refusing requests when `ai_access_allowed` is false or `activity_active` is false, as defined in Requirement 4.4.

9.9 THE Runtime Module SHALL NOT import or call `ai_interaction` module functions. The dependency direction is `ai_interaction` to `runtime` only, as defined in `shared-conventions.md`.

9.10 THE Runtime Module SHALL NOT include task content, raw output, or any other activity content in the `get_activity_context` result. The result is limited to `ai_access_allowed` and `activity_active` for the requested activity. Scoping of AI conversation history to an activity is a Spec 04 responsibility (D5).

---

### Requirement 10: Participant-Facing UI

**User Story:** As a participant, I want a clear, accessible Hebrew RTL interface that guides me through the experiment activities so that I can focus on the tasks without confusion.

#### Acceptance Criteria

10.1 THE Runtime Module SHALL provide a participant-facing frontend feature that presents the activity sequence, task content, and submission interface in Hebrew using the shared MUI theme and the Heebo font, with body text at 16px and task instructions at 18px (1.125rem), consistent with `ui-ux-guidelines.md`.

10.2 THE Runtime Module SHALL support right-to-left (RTL) layout throughout the participant interface, consistent with `tech.md` and `ui-ux-guidelines.md`.

10.3 THE Runtime Module SHALL present a structurally equivalent participant experience across all experimental conditions, except for the approved condition-dependent difference in chat interface availability defined in Requirement 4. No other aspect of the interface SHALL differ between conditions.

10.4 WHILE operating in Minimum V1 scope, THE Runtime Module SHALL NOT render any AI chat interface or AI-related UI element to any participant, consistent with Requirement 4.2.

10.5 WHILE operating in Full V1 scope and a participant's assigned condition for the current activity has `ai_access_allowed` true, THE Runtime Module SHALL render the mocked AI chat interface as part of the activity view, visually accessible and clearly scoped to the current activity, consistent with Requirement 4.4.

10.6 WHILE operating in Full V1 scope and a participant's assigned condition for the current activity has `ai_access_allowed` false, THE Runtime Module SHALL NOT render the chat interface or any visual element that reveals the existence of an AI chat feature to that participant, consistent with Requirement 4.3.

10.7 WHILE a submission request is in progress, THE Runtime Module SHALL display a loading or pending state to the participant and SHALL NOT indicate submission success before receiving server confirmation.

10.8 WHEN the server confirms a submission, THE Runtime Module SHALL display a clear success state to the participant before advancing to the next activity.

10.9 IF the server returns a recoverable error for a submission attempt, THE Runtime Module SHALL display an understandable Hebrew error message to the participant without exposing internal identifiers, raw research content, or technical details, and SHALL leave the participant able to retry, consistent with Requirement 6.7. IF the error is terminal and the activity transitions to `failed` state, the participant-facing behavior is governed by Requirement 7.3 and the unresolved recovery policy in open decision A4.

10.10 WHEN a participant completes the last activity in the path and the server confirms the final submission, THE Runtime Module SHALL present a clear completion state to the participant, consistent with Requirement 2.6.

10.11 THE Runtime Module SHALL support keyboard navigation with visible focus indicators throughout the participant interface. The implementation targets WCAG 2.2 AA as referenced in `ui-ux-guidelines.md`; compliance has not been verified.

10.12 THE Runtime Module SHALL target text contrast of at least 4.5:1 for normal text and 3:1 for large text (as defined by WCAG) against adjacent background colors, and at least 3:1 for essential non-text UI indicators, throughout the participant interface, consistent with `ui-ux-guidelines.md`. These are implementation targets; compliance has not been verified.

10.13 THE Runtime Module SHALL support text enlargement to 200% throughout the participant interface without loss of content or functionality, consistent with `ui-ux-guidelines.md`.

10.14 WHILE task content is being fetched from `experiments`, THE Runtime Module SHALL display a loading state to the participant and SHALL NOT present a blank or partial activity view as the final state.

10.15 WHEN the participant-facing interface presents an activity, THE Runtime Module SHALL NOT display the raw output, retained partial output, or task content of any other activity, consistent with Requirement 2.11.

10.16 WHILE operating in Full V1 scope, the current activity has `ai_access_allowed` true, and the current activity is in `in_progress` state, THE Runtime Module SHALL request and display participant-facing AI chat history and content for the current activity only and SHALL NOT display AI conversations from any other activity. IF any of these three conditions does not hold, THEN THE Runtime Module SHALL NOT request or display AI chat history or content. What the `ai_interaction` module returns for an activity is a Spec 04 responsibility (D5).

---

### Requirement 11: Data Integrity and Research Traceability

**User Story:** As a researcher, I want every submission and progress record to carry the full configuration context experienced by the participant so that collected data remains interpretable if definitions change.

#### Acceptance Criteria

11.1 WHEN an activity starts, THE Runtime Module SHALL capture and store the following experienced-configuration values for that activity record: `experiment_id`, `assigned_path_id` (stored as `path_id`), and `definition_ref` from the locked assignment returned by `lock_assignment`; and `activity_id`, `task_variant_id`, and `condition_id` from the activity entry in the locked execution path returned by `get_execution_path`. Experienced configuration exists only for an activity that has started; the representation of configuration for activities that have not started, or that failed before start (Requirement 3.7), is open decision B8.

11.2 THE Runtime Module SHALL record the experienced-configuration values captured at activity start with every submission and every activity progress record for that activity, and SHALL NOT update those values if the experiment definition changes after the assignment is locked. For activities without experienced configuration, see B8.

11.3 WHEN a confirmed submission is stored, THE Runtime Module SHALL reuse the experienced-configuration values captured at activity start and stored per 11.1–11.2, and SHALL NOT re-resolve any of those values from the current experiment definition or current assignment state at submission time, consistent with Requirement 6.3.

11.4 THE Runtime Module SHALL ensure that every confirmed submission record links to: the `participant_id`, the `activity_id` and its `position` in the path, the `submission_id`, the full experienced-configuration ids in 11.1, and the raw output. This linkage must be sufficient to reconstruct which participant performed which task variant under which condition as part of which execution path at which point in the experiment, without querying any other module's tables.

11.5 THE Runtime Module SHALL ensure that every activity progress record links to: the `participant_id`, the `activity_id` and its `position` in the path, the `state`, the full experienced-configuration ids in 11.1 (subject to B8 for activities without experienced configuration), and timing fields where recorded. This linkage must be sufficient to determine participation progress per activity without querying any other module's tables.

11.6 Raw submission output immutability and atomic submission persistence are governed by Requirements 6.8 and 6.2 respectively; this requirement does not duplicate those constraints.

---

## Open Decisions

The decisions below must be resolved before the stated stage. They are grouped by responsible party. None are independently resolved by this spec.

**Provisional exploratory design may proceed before all decisions are confirmed**, provided assumptions are explicitly identified and documented, per `development-workflow.md`. Final design approval requires all Category A and B blockers marked "Before final design approval" to be resolved.

### Category A — Research-Protocol Decisions

Require confirmation from the research supervisor or research team.

| ID | Decision | Affected Requirements | Stage |
| --- | --- | --- | --- |
| A1 | Which server-side event represents task presentation (e.g. page load, first interaction, explicit start action, content delivery). Established: the protocol (section 2.4.2) measures total task execution time from task presentation. Unresolved: the server event that represents it and the acceptable offset from actual presentation. | 3.1, 11.1 | Before final design approval |
| A2 | (a) Which server-side event represents output submission for `completed` (e.g. request receipt, processing, commit). (b) The end event for `timed_out`, `incomplete`, and `failed`. (c) The treatment of elapsed time between a recoverable submission failure and a successful retry. Established: the protocol ends total task execution time at output submission and includes normal AI response waiting time. | 3.2, 3.12, 7.1 | Before final design approval |
| A3 | Protocol-level definitions of `timed_out`, `incomplete`, and `failed` states: when each applies, whether the protocol permits a timeout before an activity has started, and whether a technical failure may be recorded for an activity that has not started (Requirement 3.7). | 3.7, 7.1, 7.2 | Before final design approval |
| A4 | Whether and how a participant may recover from, abandon, or be progressed past an activity in `timed_out`, `incomplete`, or `failed` state. | 2.10, 7.8, 10.9 | Before final design approval |
| A5 | Whether a late submission received after an activity transitions to `timed_out` or `incomplete` is accepted as a confirmed submission, rejected, or treated differently depending on state. This covers acceptance only; retention of its content is covered by A6. If late submissions can be accepted, the decision must also state whether any transition out of a terminal state is permitted, how a late flag or timing is recorded (`runtime-results-access.md` open decision 4), and how Requirements 6.1, 7.1, and 7.2 are amended. | 6.9, 7.9 | Before final design approval |
| A6 | Retention of received output (research and contract decision; any change to `runtime-results-access.md` also needs joint developer approval). To be decided: (a) the precise meaning and scope of "received output"; (b) content from recoverably failed submission attempts; (c) late submissions after terminal transitions; (d) handling of multiple received outputs for one activity; (e) failure of the retention write itself. Retention of content is distinct from acceptance as a confirmed submission. The retention obligation in `runtime-results-access.md` stays in force and is not narrowed or widened here. | 6.7, 6.9, 7.6, 7.7, 7.9, 7.12, 7.13 | Before final design approval |

### Category B — Cross-Module Contract Decisions

Require joint developer approval and, where applicable, an update to the relevant contract. Changes to shared contracts, timing measurement, submission persistence, and shared foundation require mandatory peer review per `development-workflow.md`.

| ID | Decision | Affected Requirements | Relevant Contract | Stage |
| --- | --- | --- | --- | --- |
| B1 | Whether `ParticipantNotFound` from `get_progress` distinguishes an unknown participant from a known participant with no recorded progress. Requires a contract update if the distinction is added. | 8.6 | `runtime-results-access.md` | Before final design approval |
| B2 | Whether `duration_ms` in `get_progress` results should distinguish absent-because-unreliable from absent-because-not-yet-ended. Requires a contract update if the distinction is added. | 8.7 | `runtime-results-access.md` | Before final design approval |
| B3 | Identifier type and format (UUID or integer) for `participant_id`, `activity_id`, `submission_id`, and related ids. Requires peer review; must be resolved before the shared foundation batch. | 1, 6, 8, 11 | `shared-conventions.md` (open decision 1) | Before shared foundation |
| B4 | Whether cross-module service calls share the caller's database transaction or use their own (affects `lock_assignment` atomicity and submission transaction). Requires peer review. | 1.4, 6.2 | `shared-conventions.md` (open decision 2) | Before shared foundation |
| B5 | Idempotency and concurrency mechanism for submission: how retried client writes avoid duplicates and how concurrent duplicate requests are prevented from both producing a confirmed submission. The idempotency key mechanism and the race-prevention mechanism are a single coordinated design decision. Requires peer review per `development-workflow.md`. | 6.4, 6.6 | `shared-conventions.md` (open decision 3) | Provisional design may proceed with explicit assumptions. Peer review required before final design approval and before implementation of the submission path |
| B6 | Form and lifetime of the participant session credential. This involves `participants` (which issues the credential and owns `identify_participant`) and `runtime` (which uses it for protected requests). Bounded by V1 access-control scope in `release-scope.md`. | 1.1, 1.8 | `participant-entry-and-assignment.md` (open decision 1) | Before provisional design; may proceed with explicit assumption |
| B7 | Release scope of active timeout detection, scheduled timeout evaluation, and automatic abandonment detection. The academic document assigns FR-24 to V2; `docs/release-scope.md` does not settle it. Requires joint developer confirmation and, if `release-scope.md` is updated, a shared-document change under `development-workflow.md`. | 3.8, 3.13, 7.10 | `release-scope.md` | Before final design approval |
| B8 | How planned configuration and experienced configuration are represented for activities that have not started (`not_started`) or that failed before start, and how those records are exposed to `monitoring` through `get_progress` (design issue DC1). Not decided here: nullable experienced-configuration fields, separate planned-configuration fields, omission of such records, or another representation. Requires joint developer approval and, if the contract changes, a shared-contract change under `development-workflow.md`. Related to B2. | 4.7, 8.4, 8.5, 11.1, 11.2, 11.5 | `runtime-results-access.md` | Before final design approval |

### Category C — Implementation Decisions Deferred to Design

Do not require external approval but must be resolved before implementation begins.

| ID | Decision | Affected Requirements |
| --- | --- | --- |
| C1 | Mechanism for server-side timeout detection and triggering (no assumed time limit or research protocol rule). Applies only to the extent B7 places timeout detection in the release being implemented. | 3.8, 3.13, 7.2 |
| C2 | Boundary between recoverable and terminal technical failure, and the corresponding retry and recovery policy. Coordinate with open decisions A3 and A4. | 6.7, 7.3 |
| C3 | How the Runtime Module handles an unknown or deferred interruption time for `timed_out`, `failed`, and `incomplete` activities (e.g. event detected on reconnect). | 3.2, 3.6, 7.2, 7.4, 7.5 |

### Tracked External Dependencies

Decisions owned by other modules that affect this spec's implementation but are not this spec's decisions to make. This spec tracks them to identify what must be resolved before dependent implementation begins.

| ID | Decision | Owned By | Relevant Contract | Impact on This Spec |
| --- | --- | --- | --- | --- |
| D1 | Mechanism behind `definition_ref` (immutable versions, immutability after first assignment, or another). | `experiments` | `experiment-definition-access.md` (open decision 1) | Must be resolved before the shared foundation batch; determines whether the locked-definition guarantee in Requirements 5.3 and 11.2 can be enforced at the data layer. |
| D2 | Shape of task variant content returned by `get_task_variant_content`. | `experiments` | `experiment-definition-access.md` (open decision 3) | Determines how `runtime` delivers content in Requirement 5. |
| D3 | Whether mock chat responses for the AI condition are configured per variant in `experiments` or fixed inside `ai_interaction`. | `experiments` / `ai_interaction` | `experiment-definition-access.md` (open decision 4) | Affects Full V1 chat delivery in Requirements 4 and 9. |
| D4 | Separate measurement of AI waiting time as a complementary research metric in the full research system: its source, owner, and storage. | `ai_interaction` (Spec 04) | `ai-interaction-records-access.md` | The contract defines message timestamps (`created_at`) only. It does not define AI waiting-time measurement, and this metric is not claimed to be supported by it. `runtime` does not measure it (Requirement 3.11). Coordinate with Spec 04 so that `duration_ms` and any future AI waiting-time record stay consistent. |
| D5 | Participant-facing AI conversation history scoped to the current activity, so that a new activity shows no previous conversation. | `ai_interaction` (Spec 04) | `runtime-activity-context.md`; no contract defines participant-facing chat-history retrieval | `runtime` requests and displays chat content for the current activity only (Requirements 9.10, 10.16). Scoping of what is returned is a Spec 04 responsibility. |

---

## Research Sources and Traceability

### Sources

The developer provided the following sources. An external reviewer directly checked the relevant passages in them. Kiro did not retrieve these documents, and statements about them in this document come from the developer's description. The research decisions referenced here have not received final approval.

- Research protocol: [Google document](https://docs.google.com/document/d/1n4kTdmb1PyIYDz2f5mcpGSJffrZ2f7SX88iaIGGWAPc/edit)
- Extended requirements draft: [Google document](https://docs.google.com/document/d/1gTI_1iPGR83H8NAHPTfr0rQYwz9cHD5L6GELOgia3WQ/edit)
- Submitted academic document: [Google document](https://docs.google.com/document/d/18ZaAVA6_HQRMBGYXsH_HMAMuZvjaZc_TF_hP1S2en6k/edit)
- V1 scope and responsibility planning: [Google document](https://docs.google.com/document/d/1Z3KU7QbZ99jTNlQ6EQYIvfEQdB2T5QQeGSbRWC74BO4/edit)

Research semantics taken from the protocol (section 2.4.2) as described by the developer: total task execution time runs from task presentation until output submission, normal AI response waiting time is included, and AI waiting time is intended to be measured separately in the full research system.

### Initial mapping (provisional)

This is an initial developer-provided mapping. It is not proof of complete coverage.

| Research requirement | Spec 03 requirement | Note |
| --- | --- | --- |
| FR-19, execution-path progression | 2 | Assigned a basic V1 implementation in the academic document |
| FR-22, task presentation and submission | 5, 6, 10 | Assigned a basic V1 implementation in the academic document |
| FR-23, condition-dependent AI access | 4, 9, 10 | Assigned to V2 in the academic document (section 2.10.1). V1 planning establishes partial coverage in Full V1 through mocked, condition-dependent AI chat. |
| FR-24, time-limit enforcement | 3, 7 | Assigned to V2 in the academic document. Requirements 3 and 7 define states and measurement semantics, not an approved V1 enforcement commitment (3.13, B7). |
| FR-25, prevention of access to previous outputs and conversations | 2.4, 2.11, 4, 9.10, 10.15, 10.16 | Assigned to V2 in the academic document (section 2.10.1). V1 baseline is activity isolation only, without advanced recovery or additional research features. Conversation-history scoping belongs to Spec 04 (D5). Further review needed. |
| FR-27, output persistence | 6, 7 | Assigned a basic V1 implementation in the academic document |
| FR-28, execution-time measurement | 3 | Assigned a basic V1 implementation in the academic document. Mechanisms open (A1, A2). |
| FR-31, restoration after interruption | 2.9, 3.9 | Assigned to V2 in the academic document (section 2.10.1). V1 planning establishes partial coverage: persisted-state restoration without resetting progression or timing (7.11). Advanced recovery and autosave remain deferred. |
| FR-32, research data traceability | 11 | Assigned a basic V1 implementation in the academic document |

### Flagged inconsistencies (not resolved here)

- `docs/release-scope.md` does not mention time-limit enforcement, while the academic document assigns FR-24 to V2 (B7).
- The academic document (section 2.10.1) assigns FR-23, FR-25, and FR-31 to V2, while subsequent V1 planning establishes partial V1 coverage of each. `docs/release-scope.md` does not list these requirements by number. The partial-coverage scope needs joint confirmation and, if needed, a `release-scope.md` update.
- FR-31 is mapped to Requirements 2.9 and 3.9, while `docs/release-scope.md` lists robust recovery and autosave for V2. Only persisted-state restoration is claimed as V1 baseline.
- No contract defines participant-facing AI chat-history retrieval (D5).
