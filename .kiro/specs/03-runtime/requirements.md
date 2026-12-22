# Requirements Document

**Status:** Provisional planning baseline. Not approved for final design or implementation. Revised for the cross-spec alignment PR. [Maor's PR 4 comment](https://github.com/maorliv/ai-digital-divide-research/pull/4#issuecomment-7865005872) supports this baseline and the exploratory B5 under explicit assumptions, and commit `18eed86` addressed atomic behavior, testability and confirmation wording. No formal approving review of PR 4 was found. Edits marked as alignment edits are provisional drafts made under a one-time joint exception for that PR and are not approvals. The open decisions listed under "Open Decisions" remain unresolved, the tracked contracts are `Agreed` (2026-12-22) but their hashes are not yet recorded in `contract-state.json`, and the research decisions referenced here have not received final approval. Where a criterion below still reads "provisional" or "pending joint approval" for a point that an Agreed contract states, the Agreed contract text prevails.

## Introduction

The Experiment Runtime module (`runtime`) manages the active participation session for a research participant. It governs everything that happens between the moment a participant enters the experiment and the moment their last submission is confirmed: locking the assignment, sequencing activities in the assigned execution path, enforcing the experimental condition, capturing submissions with server-side timestamps, and persisting measurement data for researcher review.

This spec covers Spec 03 as defined in `docs/release-scope.md` and is owned by Yehli. It targets both the Minimum V1 scope (no AI chat interface, full condition enforcement and submission persistence) and the Full V1 scope (mocked chat interface with condition-dependent availability). **V1 uses synthetic and demo data only; no real participant involvement is authorized in V1** (see `research-guardrails.md` and `docs/release-scope.md`). The module depends on contracts with `participants` (`participant-entry-and-assignment.md`), `experiments` (`experiment-definition-access.md`), `ai_interaction` (`runtime-activity-context.md`), and `monitoring` (`runtime-results-access.md`).

All interfaces and behaviors described here must remain consistent with those contracts. Contract details are assumed as background context and are not repeated.

**Accepted requirements and proposed additions.** Requirements 1 to 11 are the provisional baseline. Requirements 12 to 15 (welcome screen, informed consent, explicit withdrawal and closing screen) are **proposed Full V1 additions** suggested by Yehli. They are not accepted requirements and are not approved release commitments until Maor approves them (PD-2). Minimum V1 is unchanged by them. They depend on proposed decisions and cross-module contract extensions listed under "Proposed Decisions" and "Cross-Module Impact of Proposed Additions", and no contract has been changed.

**Provisional timing baselines.** Requirements 3.18 to 3.25 record developer-approved proposals for the activity start boundary (A1) and the activity end boundary (A2). They are provisional proposals documented for review. They are not research-protocol approvals and they do not authorize implementation. A1 and A2 stay unresolved under Category A until the approvals listed in "A1 and A2: Author Proposals (Provisional)" are recorded. Requirements 7.14 to 7.19 record developer-approved proposals for A3 to A6 under the same conditions, listed in "A3 to A6: Author Proposals (Provisional)".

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
| **Activity State** | The lifecycle state of an activity for a participant: `not_started`, `in_progress`, `completed` (confirmed submission), `timed_out`, `incomplete`, or `failed`. Exact semantics defined per requirement. All states are retained, including `timed_out`, although V1 does not enforce time limits (Accepted Decision AD-1). |
| **Time-Limit Enforcement** | Active enforcement of a task time limit, including scheduled evaluation of time limits, that would end or time out an activity. Deferred to V2 (AD-1). It is distinct from measuring execution time with server-side timestamps, which V1 does. |
| **Duration** | Elapsed time between the server-recorded start and end events for an activity, stored in milliseconds (`duration_ms`). The research protocol (section 2.4.2) defines total task execution time as the time from task presentation until output submission, including normal AI response waiting time. Which server-side events represent task presentation and output submission is unresolved (A1, A2). Provisional developer-approved proposals are recorded in Requirements 3.18 to 3.25. |
| **AI Waiting Time** | Time a participant waits for an AI response. It is part of total task execution time. Its separate measurement as a complementary research metric is not a `runtime` responsibility (see Requirement 3.11 and D4). |
| **Server-side Timestamp** | A `timestamptz` UTC timestamp recorded by the server at the moment an event occurs. Client-supplied times are not authoritative for research measurement. |
| **Start Timestamp (`started_at`)** | Provisional (A1). The server-side UTC timestamp recorded during the transition of an activity to `in_progress`, after task-content retrieval and before task content is returned to the participant. It is a consistent server-side proxy for task presentation and is not evidence that the participant viewed the content. |
| **Submission Receipt Timestamp** | Provisional (A2). The server-side UTC timestamp at which the server received the valid submission request that ultimately resulted in a durably confirmed submission. It is distinct from the time persistence completed and from the time a confirmation response reached the client. |
| **Planned Configuration** | The task variant, condition, and AI-access values that the locked execution path defines for an activity. They are known before the activity starts and are not evidence of what the participant experienced. |
| **Experienced Configuration** | The configuration values captured at activity start under Requirement 11.1. They exist only for an activity that has started. How planned and experienced configuration are represented and exposed to `monitoring` for activities that have not started is open (B8). |
| **Idempotency Key** | A client-supplied token that prevents duplicate submissions on retry or refresh. Mechanism to be resolved during design (open decision in `shared-conventions.md`). |
| **Mocked Chat Interface** | A simulated AI chat UI for the Full V1 AI condition, backed by `ai_interaction`; no real LLM calls in V1. |
| **Researcher** | A platform user who configures experiments and monitors results. |
| **Runtime Module** | The `runtime` backend module and its corresponding frontend feature, which together implement participant-facing activity execution. |
| **Proposed Participation Screens** | The welcome screen, informed consent step, explicit withdrawal and closing screen described in Requirements 12 to 15. Proposed for Full V1 only and not approved (PD-2). |
| **Welcome Screen** | A screen shown after successful participant entry and before the first activity, presenting researcher-configured content. Proposed (Requirement 12). |
| **Informed Consent** | An explicit participant action, recorded by the server, that is a prerequisite for starting the first activity. In V1 its content and records are synthetic or demo only. Proposed (Requirement 13). |
| **Explicit Withdrawal** | A participant's deliberate request to stop participating, durably recorded by the server at participation level. It is not inferred from disconnection, inactivity, timeout, incomplete activity or technical failure. Proposed (Requirement 14). |
| **Closing Screen** | A screen shown after all assigned activities have confirmed submissions, presenting a thank-you message, confirmation of completion and any researcher-configured next steps. Proposed (Requirement 15). |
| **Participation Stage** | The participant's position in the participation flow, for example welcome screen, consent, activities, completed or withdrawn. It is derived from persisted server-side state. The value set is a design matter. |
| **Participation Status** | The participation-level record of consent, completion and withdrawal for a participant. It is distinct from the per-activity Activity State. Owned by `runtime` under the proposal PD-5. |
| **Session Finished Indication** | The server-side UTC timestamp (`session_finished_at`) recorded atomically with the confirmed submission of the last activity of the path, when the session is marked finished (Requirements 2.6 and 10.10). It is independent of the assignment lock and of any count of confirmed submissions, and it is exposed read-only to `monitoring` (Requirement 2.12). |

## Requirements

---

### Requirement 1: Participant Entry and Assignment Locking

**User Story:** As a participant, I want to enter the experiment using my participant code so that the system can identify me and prepare my assigned activities.

#### Acceptance Criteria

1.1 WHEN a participant submits a valid participant code, THE Runtime Module SHALL call `resolve_entry` on the `participants` module, obtain a session credential, and return that credential to the participant's client.

1.2 IF a participant submits an unknown or malformed participant code, THEN THE Runtime Module SHALL reject the entry request and return an error response without creating a session.

1.3 IF `resolve_entry` raises `NoAssignment` (the participant exists, is not cancelled and has no assigned path), THEN THE Runtime Module SHALL reject the entry request with a distinct no-path-assigned error, SHALL hold no credential for that participant and SHALL NOT proceed toward locking or activity presentation. The contract never returns an entry result without `assigned_path_id`. An assignment that exists but is not yet locked (`locked: false`) is a valid pre-participation state and SHALL NOT be treated as a missing assignment. WHERE researcher cancellation is included in the release, IF `resolve_entry` raises `ParticipantCancelled`, THEN THE Runtime Module SHALL reject the entry request with a distinct entry-refused error and SHALL NOT proceed (alignment edit).

1.4 WHEN a participant requests to begin their first activity, THE Runtime Module SHALL call `lock_assignment` on the `participants` module regardless of whether the assignment is already locked, and SHALL use exclusively the `experiment_id`, `assigned_path_id`, and `definition_ref` values returned by that call for all subsequent processing. Runtime SHALL store the returned `locked_at` as it is and SHALL NOT generate its own lock time.

1.5 WHEN `lock_assignment` returns successfully, THE Runtime Module SHALL retrieve the full execution path from `experiments` by calling `get_execution_path` with the `assigned_path_id` and `definition_ref` returned by `lock_assignment`, and store the resulting activity list as the authoritative sequence for the session.

1.6 IF `lock_assignment` raises an error, THEN THE Runtime Module SHALL return an error to the client and SHALL NOT start any activity or store any assignment values from before the failed call. If `lock_assignment` raises `NoAssignment` (the participant exists but no longer has an assigned path at the time of locking), THE Runtime Module SHALL treat this as a distinct entry-blocking condition and return the same distinct no-path-assigned error as in Requirement 1.3 to the participant without starting any activity. WHERE researcher cancellation is included in the release, IF `lock_assignment` raises `ParticipantCancelled`, THE Runtime Module SHALL block the start with the entry-refused error of Requirement 1.3.

1.7 IF `get_execution_path` raises an error after a successful `lock_assignment`, THEN THE Runtime Module SHALL return an error to the client and SHALL NOT start any activity. The assignment stays locked, and the lock does not show that an activity started.

1.8 WHEN a participant makes a subsequent protected request after entry (any request other than the initial entry), THE Runtime Module SHALL call `identify_participant` on the `participants` module to authenticate the request using the session credential before performing any action.

1.9 THE Runtime Module SHALL persist only `participant_id` as the participant-identifying value. Required assignment references (`experiment_id`, `assigned_path_id`, `definition_ref`) and execution-path configuration SHALL also be retained as they are necessary for session continuity and research traceability, but no other identifying information from `participants` SHALL be stored or queried by this module.

1.10 THE Runtime Module SHALL request the lock only when the participant asks to start the first activity, SHALL NOT request it at entry, and SHALL treat repeated lock requests as idempotent (alignment edit).

---

### Requirement 2: Activity Sequencing and Navigation

**User Story:** As a participant, I want to follow the activities assigned to me in order so that I complete the experiment as configured by the researcher.

#### Acceptance Criteria

2.1 WHEN the Runtime Module determines which activity a participant should perform next, THE Runtime Module SHALL derive that determination from the persisted activity states stored server-side, using the `position` order from the locked execution path, and SHALL NOT rely on client-supplied position or progression signals as authoritative.

2.2 WHILE a participant has an activity in state `in_progress`, THE Runtime Module SHALL prevent the participant from navigating to a different activity. THE Runtime Module SHALL keep at most one activity of a participant in `in_progress` state at any time (`runtime-activity-context.md`, Behavior and invariants). It SHALL start only the current activity determined under Requirement 2.1, and SHALL NOT start an activity while another activity of the same participant is `in_progress`, including under concurrent start requests.

2.3 THE Runtime Module SHALL NOT permit a participant to skip an activity or access a future activity before the preceding activity has reached a terminal state (`completed`, `timed_out`, `incomplete`, or `failed`).

2.4 IF a participant's client requests an activity that is not the participant's current activity as determined by server-side state, THEN THE Runtime Module SHALL reject the request, regardless of whether the request arrives via the UI or directly through the API. This criterion governs activity navigation and progression; it does not apply to idempotent submission retries for a confirmed activity, which are governed by Requirement 6.4.

2.5 WHEN a participant completes an activity (confirmed submission), THE Runtime Module SHALL advance to the next activity in the path if one exists, based on the persisted `completed` state of that activity.

2.6 WHEN a participant completes the last activity in the path, THE Runtime Module SHALL mark the session as finished and display the completion message defined in Requirement 10.10 to the participant.

2.7 IF a participant attempts to access an activity by position or id that is not on their locked execution path, THEN THE Runtime Module SHALL reject the request with an authorization error.

2.8 THE Runtime Module SHALL NOT permit a participant to make a new, distinct submission for a previously completed activity. This criterion does not apply to idempotent retries of an already-confirmed submission, which are governed by Requirement 6.4 and must return the original confirmed result without restarting the activity.

2.9 WHEN a participant's client reconnects or the page is refreshed, THE Runtime Module SHALL restore the participant's current position and activity state from persisted server-side state, and SHALL NOT reset progression or treat the reconnection as a new session.

2.10 IF an activity ends in `timed_out`, `incomplete`, or `failed` state, THEN whether and how the participant may progress to the next activity is an unresolved research-protocol decision; THE Runtime Module SHALL NOT automatically advance past such an activity without an explicit protocol decision recorded in a future requirements update.

2.11 THE Runtime Module SHALL NOT include the raw output, retained partial output, or task content of any activity other than the participant's current activity in any participant-facing response. An idempotent submission retry (Requirement 6.4) MAY return the original confirmed submission acknowledgement and relevant confirmation metadata, but SHALL NOT expose the raw output, partial output, or task content of a previous activity. This criterion does not change the idempotency guarantee of Requirement 6.4, does not define a response schema, and does not restrict authorized monitoring access under Requirement 8. Preventing access to previous AI conversations is a shared responsibility with Spec 04 (see Requirements 9.10, 10.16 and 10.21 to 10.24, and D5).

2.12 WHEN the session is marked finished under Requirement 2.6, THE Runtime Module SHALL record a server-side UTC timestamp (`session_finished_at`) atomically with the confirmation of the last submission, SHALL expose it read-only through `get_progress` (Requirement 8), and SHALL NOT derive it from the assignment lock or from a count of confirmed submissions. This is a provisional alignment proposal (Spec 05, CG-5) and needs joint approval.

---

### Requirement 3: Activity Lifecycle and Server-Side Timing

**User Story:** As a researcher, I want activity start and end events recorded with server-side timestamps so that elapsed time is authoritative and cannot be manipulated by the client.

#### Acceptance Criteria

3.1 WHEN an activity transitions to `in_progress`, THE Runtime Module SHALL record a server-side UTC timestamp as the activity start time atomically with that state transition, so that no activity record exists in `in_progress` without a start time. The research protocol (section 2.4.2) measures total task execution time from task presentation. The server-side event that represents task presentation remains an unresolved research decision (A1) and SHALL be confirmed before design is finalized. A provisional, developer-approved proposal is recorded in Requirements 3.18 to 3.21 and is not research-approved. No mechanism SHALL be assumed to represent actual task presentation exactly.

3.2 WHEN an activity transitions to any terminal state (`completed`, `timed_out`, `incomplete`, or `failed`), THE Runtime Module SHALL record a server-side UTC timestamp as the activity end time when the event time is reliably determinable. When it is not reliably determinable, the end timestamp SHALL remain absent and SHALL NOT be fabricated. For `completed`, the research protocol (section 2.4.2) ends total task execution time at output submission; the server-side event that represents output submission is an unresolved decision (A2). The end event for `timed_out`, `incomplete`, and `failed` is also unresolved (A2). Both SHALL be defined before design is finalized. Provisional, developer-approved proposals are recorded in Requirements 3.22 to 3.25. For the non-completed terminal states they propose only the principle of not fabricating values, and the end events remain with A3 to A6.

3.3 WHEN an activity has both a reliably recorded start timestamp and a reliably recorded end timestamp, THE Runtime Module SHALL compute and store `duration_ms` as the integer difference in milliseconds between the end and start server-side timestamps. This criterion defines only the calculation (end minus start); which server-side events supply the start and end timestamps is unresolved (A1, A2, provisional proposals in Requirements 3.18 to 3.25, and see Requirement 3.12). Absent timestamps are governed by Requirement 3.14 and confirmed submissions by Requirement 3.15.

3.4 THE Runtime Module SHALL store all timestamps as timezone-aware UTC (`timestamptz`) and all durations as integer milliseconds in fields named with the `_ms` suffix.

3.5 THE Runtime Module SHALL NOT use client-supplied timestamps for any research measurement, including duration calculation.

3.6 IF an activity's start timestamp has been recorded and an interrupting technical failure causes the activity to transition to `failed`, THEN THE Runtime Module SHALL record an end timestamp and compute `duration_ms` from the recorded start when the interruption time is reliably determinable, treating it as an interrupted measurement distinct from a successfully completed duration. When the interruption time cannot be reliably determined (for example, when the failure is only detected on a later reconnect), the end timestamp and `duration_ms` SHALL remain absent rather than be fabricated. How the Runtime Module should handle this case is an open decision to be resolved during design.

3.7 IF a technical failure occurs before an activity's start timestamp has been recorded, THEN THE Runtime Module SHALL NOT fabricate a start timestamp or a `duration_ms` value; both SHALL remain absent for that activity record.

3.8 THE Runtime Module SHALL be the authoritative determiner of the activity state, including whether an activity has timed out; no other module SHALL transition an activity to `timed_out`. THE Runtime Module SHALL NOT assume any specific task time limit or research protocol rule. The detection and triggering of time-limit-driven timeouts is not part of V1 and is deferred to V2 under Requirement 3.13.

3.9 WHEN a retry, page refresh, or duplicate request is received for an activity whose start timestamp is already recorded, THE Runtime Module SHALL NOT overwrite or reset the existing start timestamp or any other recorded timing measurement for that activity.

3.10 THE Runtime Module SHALL NOT subtract normal AI response waiting time from `duration_ms`. Total task execution time includes it, consistent with the research protocol (section 2.4.2).

3.11 THE Runtime Module SHALL NOT measure AI waiting time separately. Its measurement as a complementary research metric, and the source of that measurement, are coordinated with Spec 04 (`ai_interaction`) and tracked as D4.

3.12 The treatment of elapsed time between a recoverable submission failure (Requirement 6.7) and a successful retry in `duration_ms` remains an unresolved research decision (A2). A provisional, developer-approved proposal to include that time and to record the interruption is set out in Requirement 3.23. THE Runtime Module SHALL NOT treat that proposal as approved until the decision is recorded in a future requirements update.

3.13 THE Runtime Module SHALL NOT, in V1, enforce task time limits or evaluate time limits on a schedule. V1 measures activity execution time using authoritative server-side timestamps (Requirements 3.1 to 3.5). Time-limit enforcement, including FR-24, is deferred to V2 by Accepted Decision AD-1. This criterion does not remove any activity state, including `timed_out`, and every obligation in Requirements 3, 7, 8, and 9 that applies when a state is reached remains in force.

3.14 IF the start timestamp or the end timestamp of an activity is absent because it was not reliably determinable, THEN THE Runtime Module SHALL leave `duration_ms` absent and SHALL NOT fabricate a `duration_ms` value.

3.15 THE Runtime Module SHALL record both a start timestamp and an end timestamp, and SHALL compute `duration_ms`, for every confirmed submission.

3.16 THE Runtime Module SHALL NOT be specified or designed in a way that prevents time-limit enforcement from being added in V2. This criterion does not require implementing time-limit enforcement in V1.

3.17 Whether automatic abandonment detection is implemented in V1 is unresolved. Its deferral beyond V1 is a proposed decision awaiting Maor's confirmation (PD-1). Until that confirmation is recorded in a future requirements update, automatic abandonment detection is not an approved V1 implementation commitment, and the obligations of Requirement 7 for the `incomplete` state remain in force.

Requirements 3.18 to 3.25 record developer-approved proposals for the activity start boundary (A1) and the activity end boundary (A2). Each is provisional, is not a research-protocol approval, and awaits the approvals listed under "A1 and A2: Author Proposals (Provisional)". They document the baseline for review and do not authorize implementation.

3.18 **Provisional (A1).** WHEN an activity transitions to `in_progress`, THE Runtime Module SHALL record the start timestamp (`started_at`) as a server-side UTC timestamp during that transition. The transition SHALL occur after successful authorization of the request, validation of the prerequisites for starting the activity (Requirements 1.4, 1.5 and 2.1 to 2.4) and successful retrieval of the task content (Requirement 5.1), and before the task content is returned to the participant.

3.19 **Provisional (A1).** THE Runtime Module SHALL treat `started_at` as a consistent server-side proxy for task presentation and SHALL NOT treat it as evidence that the participant has viewed the content. Time the participant spends reading task-specific instructions after `started_at` SHALL be included in the activity duration. Time before `started_at`, including any general experiment introduction, informed consent and the retrieval of task content, SHALL NOT be included.

3.20 **Provisional (A1).** IF task-content retrieval or any prerequisite validation fails before the transition to `in_progress`, THEN THE Runtime Module SHALL NOT record a successful activity start or `started_at`, consistent with Requirements 3.7 and 5.4. A refresh, repeated request or retry for an activity that is already `in_progress` SHALL NOT reset or overwrite `started_at`, consistent with Requirement 3.9.

3.21 **Provisional (A1).** THE Runtime Module SHALL apply the start boundary in Requirements 3.18 to 3.20, including the distinction between the general introduction and task-specific instructions, independently of whether proposed Requirements 12 to 15 are approved for Full V1. Requirements 13.8 and 13.9 restate this boundary for the proposed participation screens and do not extend it.

3.22 **Provisional (A2).** WHEN a new submission is durably confirmed under Requirement 6.2, THE Runtime Module SHALL use as the activity end timestamp the server-side receipt timestamp of the valid submission request (a request that passes the checks in Requirement 6.1) that resulted in that confirmation. THE Runtime Module SHALL NOT use the time at which persistence completed, or the time at which the confirmation response was delivered, as the end timestamp. THE Runtime Module SHALL compute `duration_ms` from that end timestamp and the `started_at` of the same activity, consistent with Requirement 3.3, and the duration SHALL include AI waiting time, consistent with Requirement 3.10.

3.23 **Provisional (A2).** IF an earlier submission attempt for an activity was not durably confirmed and a subsequent valid attempt is durably confirmed, THEN THE Runtime Module SHALL use the receipt timestamp of the subsequent confirmed attempt as the end timestamp and SHALL include the elapsed interval associated with the earlier failure in `duration_ms`. THE Runtime Module SHALL also record that a technical interruption of the submission occurred for that activity, together with the server-side timestamp of the interrupted attempt where the server observed it, so that the interruption can be distinguished from participant behavior in research analysis. An interruption the server did not observe, for example a request that never reached it, cannot be recorded. This criterion does not decide how analysts treat the interval, whether content from the failed attempt is retained (A6), or how the record is exposed to `monitoring`.

3.24 **Provisional (A2).** IF a submission has been durably confirmed under Requirement 6.2 and the confirmation response did not reach the client, THEN WHEN an authorized idempotent retry of that submission is received (Requirement 6.4), THE Runtime Module SHALL return the original confirmed result and SHALL preserve the original submission, end timestamp and `duration_ms` unchanged, consistent with Requirements 3.9 and 6.10.

3.25 **Provisional (A2).** For an activity that ends without a confirmed submission, THE Runtime Module SHALL record an end timestamp and `duration_ms` only when the end event time is reliably determinable and SHALL NOT fabricate either value, consistent with Requirements 3.2, 3.6 and 3.14. THE Runtime Module SHALL keep the states `incomplete`, `failed` and `timed_out` distinguishable from each other, and, if proposed Requirement 14 is approved, from explicit withdrawal. This criterion does not define the end event for those states, does not decide the retention of partial output, and does not introduce automatic abandonment detection (Requirement 3.17, PD-1) or time-limit enforcement (Requirement 3.13, AD-1). Explicit withdrawal remains conditional on approval of Requirement 14 (PD-2). The end events and classification remain open under A3 to A6.

---

### Requirement 4: Condition Enforcement

**User Story:** As a researcher, I want the system to enforce each participant's assigned experimental condition server-side so that no participant receives unauthorized AI access or unintended cross-condition differences.

#### Acceptance Criteria

4.1 WHEN the Runtime Module serves an activity to a participant, THE Runtime Module SHALL determine `ai_access_allowed` from the `ai_access_allowed` field of the locked execution path entry for that activity, and SHALL NOT derive it from any client-supplied value.

4.2 WHILE operating in Minimum V1 scope, THE Runtime Module SHALL NOT expose any AI chat interface or AI-related UI element to any participant, and SHALL NOT expose any AI chat backend endpoint or service, regardless of the `ai_access_allowed` value in their assigned condition.

4.3 WHILE operating in Full V1 scope and a participant is performing an activity where `ai_access_allowed` is false, THE Runtime Module SHALL NOT expose an AI chat interface or any AI-related UI element to that participant.

4.4 WHILE operating in Full V1 scope and a participant is performing an activity where `ai_access_allowed` is true and the activity is `in_progress`, THE Runtime Module SHALL determine that chat is available in the activity view and SHALL host the chat component that the `ai_interaction` module provides in that view. The `ai_interaction` module owns the chat component, the replaceable synthetic response source, history retrieval and the enforcement of every send, history and retry request. For each request it identifies the participant through the `participants` module, obtains a fresh `get_activity_context` result, and denies the request on any failure. The Runtime Module provides authoritative activity context when queried and does not call `ai_interaction` from its backend (alignment edit, Spec 04 A-4 and A-5).

4.5 IF `ai_interaction` requests activity context via `get_activity_context` for an activity that is not in `in_progress` state, THEN THE Runtime Module SHALL return `activity_active: false`, as defined in Requirement 9.3.

4.6 IF `ai_interaction` requests activity context via `get_activity_context` for a participant with no locked assignment, THEN THE Runtime Module SHALL raise `NotAssigned`, as defined in Requirement 9.6.

4.7 THE Runtime Module SHALL persist `condition_id` as part of the activity progress record so that the assigned experimental condition is captured as research execution data and remains distinguishable from actual AI interaction records produced by `ai_interaction`. Whether and how the condition of an activity that has not started is represented in progress records and exposed to `monitoring` is open decision B8; this criterion does not decide between planned and experienced representations.

4.8 THE Runtime Module SHALL enforce condition rules using data from the locked assignment and stored `definition_ref`, and SHALL NOT re-resolve the participant's condition from the latest experiment definition.

---

### Requirement 5: Task Content Delivery

**User Story:** As a participant, I want to see the instructions and content of my assigned task so that I know what to do.

#### Acceptance Criteria

5.1 WHEN a participant begins an activity, THE Runtime Module SHALL retrieve task variant content from `experiments` using `get_task_variant_content` with the `task_variant_id` from the activity entry in the locked execution path and the `definition_ref` from the locked assignment. The ordering of this retrieval relative to the activity start timestamp is governed by the provisional A1 proposal in Requirements 3.18 and 3.20.

5.2 THE Runtime Module SHALL deliver the retrieved task content to the participant's client without semantic modification. Appropriate UI rendering and RTL formatting applied by the frontend do not constitute modification of research task content.

5.3 THE Runtime Module SHALL NOT substitute a different task variant or a later definition version for a participant whose assignment is locked.

5.4 IF `get_task_variant_content` returns `DefinitionRefNotFound` or `TaskVariantNotFound`, THEN THE Runtime Module SHALL display a Hebrew error message to the participant stating that the task content could not be displayed, SHALL NOT expose internal identifiers or raw research content in that message, and SHALL NOT start or advance the activity. THE Runtime Module SHALL treat any other technical failure of the content read, and any `task_type` or `schema_version` that it has no presentation for, in the same way, and SHALL fail closed without depending on an error name that `experiment-definition-access.md` does not list.

5.5 IF `get_task_variant_content` returns an error, THEN THE Runtime Module SHALL log the failure for operator investigation without including raw research content or internal identifiers in the operational log entry.

---

### Requirement 6: Submission Persistence

**User Story:** As a participant, I want my submitted output to be saved reliably so that my work is not lost on retry or page refresh.

#### Acceptance Criteria

6.1 WHEN a participant submits output for an activity, THE Runtime Module SHALL verify that the request comes from an authenticated participant and that the activity belongs to that participant's locked execution path before processing the request. For new submissions (the activity is not yet confirmed), THE Runtime Module SHALL additionally verify that the activity is the participant's current authorized activity and is in `in_progress` state. For idempotent retries of an already-confirmed submission, these additional checks do not apply; such requests are handled by Requirement 6.4. Whether a new submission for an activity in `timed_out` or `incomplete` state is accepted as a confirmed submission is not decided by this criterion; it is governed by Requirement 6.9 and A5. Until the relevant research decisions are approved, no new confirmed submission SHALL be created for an activity in any terminal state (`completed`, `timed_out`, `incomplete`, or `failed`). This does not affect authentication, authorization, idempotent retries (Requirement 6.4), or retention of received output (Requirement 7.6 and A6).

6.2 WHEN a new submission passes the prerequisites in 6.1 (the activity is not already confirmed), THE Runtime Module SHALL confirm it with an all-or-nothing outcome: either the submission is durably persisted with a unique `submission_id` and the activity state is `completed`, or no confirmed submission exists for that attempt and the activity state has not become `completed`. THE Runtime Module SHALL NOT make an inconsistent state visible to the participant, to `monitoring` or to any other module, that is, a confirmed submission for an activity that is not `completed`, or a `completed` activity without a confirmed submission. Output retained under Requirement 7.6 is not a confirmed submission and does not satisfy or alter this criterion. This criterion applies to new submissions only; idempotent retries of an already-confirmed submission are handled by Requirement 6.4 and do not create a new submission record. This criterion concerns the confirmation step; a failure that prevents delivery of the response for an already confirmed submission is governed by Requirement 6.10. The mechanism that achieves this outcome is a design decision (B4, B5).

6.3 WHEN a submission is confirmed, THE Runtime Module SHALL store the full experienced-configuration context using the values captured at activity start: `experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`, `participant_id`, `activity_id`, `submission_id`, `submitted_at` (server-side UTC), `duration_ms`, and raw output. These values SHALL NOT be re-resolved from the current experiment definition at submission time. Under the provisional A2 proposal (Requirement 3.22), `submitted_at` is the server-side receipt timestamp of the confirmed request. That proposal is not research-approved.

6.4 WHEN a submission request that passes the authentication and authorization checks in Requirement 6.1 is received for an activity that already has a confirmed submission and the request is an idempotent retry of that confirmed submission, THE Runtime Module SHALL return the original confirmed result, including when the original confirmation response was not delivered, without creating a second submission record or restarting the activity.

6.5 IF a submission request is received for an activity that already has a confirmed submission and the request is NOT an idempotent retry (it is a new, distinct submission attempt), THEN THE Runtime Module SHALL reject the request. This criterion applies to new submission attempts; idempotent retries are governed by 6.4.

6.6 THE Runtime Module SHALL prevent concurrent duplicate submission requests for the same activity from both succeeding. When two requests race, at most one SHALL result in a confirmed submission; the other SHALL receive either the confirmed result (if treated as an idempotent retry per 6.4) or a rejection. If all concurrent requests fail for technical reasons, zero confirmed submissions is a valid outcome. The mechanism for achieving mutual exclusion is deferred to design and requires peer review per `development-workflow.md`.

6.7 IF a submission attempt fails due to a recoverable technical error before the submission has been durably confirmed under Requirement 6.2, THEN THE Runtime Module SHALL return an error to the client, SHALL NOT mark the activity as `completed` and SHALL NOT make a confirmed submission for that attempt visible, leaving the participant able to retry. A failure to deliver the response for an already confirmed submission is governed by Requirement 6.10, and a subsequent retry is governed by Requirements 6.2 and 6.4. The boundary between recoverable and terminal failure, and the corresponding retry and recovery policy, is an open decision to be coordinated with Requirement 7 during design. Whether the server retains content received in a recoverably failed attempt is part of open decision A6 and is not resolved by this criterion.

6.8 WHEN a submission is confirmed, THE Runtime Module SHALL NOT overwrite or discard the raw output with a derived or evaluated value.

6.9 Whether a submission received after a timeout or incomplete-state transition is accepted as a confirmed submission or rejected is an unresolved policy decision (A5); THE Runtime Module SHALL NOT silently accept or silently discard such a submission without an explicit decision recorded in a future requirements update. Whether the content of such a submission is retained is a separate question governed by Requirement 7.6 and open decision A6, and is independent of whether the submission is accepted.

6.10 IF a failure after a submission has been durably confirmed under Requirement 6.2 prevents the confirmation response from reaching the client, THEN THE Runtime Module SHALL retain the confirmed submission and the `completed` activity state unchanged.

6.11 IF a concurrent submission request for an activity fails, THEN THE Runtime Module SHALL NOT undo, modify or invalidate a confirmation that another request for the same activity has made.

6.12 THE Runtime Module SHALL ensure that at most one confirmed submission exists for one `participant_id` and `activity_id`, and that each `activity_id` identifies one occurrence on the participant's locked execution path. This guarantee is stated in `runtime-results-access.md` so that `monitoring` can join records by these identifiers (Spec 04, OD-7). This is an alignment edit.

---

### Requirement 7: Incomplete, Timeout, and Failure States

**User Story:** As a researcher, I want to distinguish between participants who completed an activity, those who timed out, those who abandoned participation, and those who encountered a technical failure, so that the data remains interpretable.

#### Acceptance Criteria

7.1 THE Runtime Module SHALL distinguish the activity states `completed`, `timed_out`, `incomplete`, and `failed` and SHALL NOT conflate or silently promote one to another. `incomplete` represents a participant who ceased participation before completing the activity without a detected timeout or technical failure (for example, closing the session without submitting); `timed_out` represents a server-determined timeout (per Requirement 3.8); `failed` represents a terminal technical failure from which the activity cannot be retried. The exact protocol-level definition of each non-completed terminal state is an unresolved research-protocol decision to be resolved before design is finalized. A decision under A5 that would allow an activity to leave a terminal state, or would record a late submission without changing the state, requires an explicit state-transition decision in a future requirements update.

7.2 IF an activity reaches `timed_out` state, THE Runtime Module SHALL record the server-side end timestamp when the timeout event time is reliably determinable, compute `duration_ms` from the recorded start timestamp, and SHALL NOT create a confirmed submission record. The server determines that a timeout has occurred (per Requirement 3.8), but the precise timestamp at which it fires may not always be reliably known (for example if detection is deferred). When the timeout event time is not reliably determinable, end timestamp and `duration_ms` SHALL remain absent and SHALL NOT be fabricated, consistent with Requirement 3.2. IF a timeout fires before the activity's start timestamp has been recorded, THEN end timestamp and `duration_ms` SHALL remain absent, consistent with Requirement 3.7. Whether the research protocol permits a timeout to fire before an activity has started is an unresolved research-protocol decision; this requirement does not assume it is permitted. Time-limit enforcement that would cause this transition is deferred to V2 (Requirement 3.13); this criterion applies whenever the state is reached. This criterion governs the transition to `timed_out` only; whether a later submission can be accepted as a confirmed submission is governed by Requirement 6.9 and A5.

7.3 WHEN a technical error occurs during an activity, THE Runtime Module SHALL distinguish recoverable errors from terminal failures. IF the error is recoverable, THE Runtime Module SHALL return an error to the client without changing the activity state, leaving the participant able to retry, consistent with Requirement 6.7. IF the error is terminal, THEN THE Runtime Module SHALL transition the activity to `failed` state. The boundary between recoverable and terminal failure is an open decision to be resolved during design in coordination with Requirement 6.7.

7.4 WHEN an activity transitions to `failed` state, THE Runtime Module SHALL record the end timestamp and `duration_ms` when the interruption time is reliably determinable, consistent with Requirement 3.6. When the interruption time cannot be reliably determined, end timestamp and `duration_ms` SHALL remain absent and SHALL NOT be fabricated.

7.5 WHEN an activity transitions to `incomplete` state, THE Runtime Module SHALL record the end timestamp and `duration_ms` when the event time is reliably determinable. When it is not reliably determinable, end timestamp and `duration_ms` SHALL remain absent and SHALL NOT be fabricated.

7.6 THE Runtime Module SHALL retain output received by the server for an activity that ends in `timed_out`, `incomplete`, or `failed` state, and SHALL return it as `partial_output`, as required by `runtime-results-access.md`. The precise meaning and scope of "received" (timing relative to the terminal transition, content from recoverably failed attempts, late submissions, and multiple outputs for one activity) is an open decision (A6); this criterion SHALL NOT be read as resolving it. Unsaved client-side content that has not reached the server is outside this obligation. Autosave and full recovery mechanisms are outside the V1 scope defined in `release-scope.md`.

7.7 THE Runtime Module SHALL NOT present retained partial output as a confirmed submission, and SHALL NOT fabricate or complete missing values for activities that did not end with a confirmed submission, including missing timing measurements.

7.8 Whether and how a participant may recover from, abandon, or be progressed past an activity in `timed_out`, `incomplete`, or `failed` state is an unresolved research-protocol and product decision; THE Runtime Module SHALL NOT automatically advance past such an activity without an explicit decision recorded in a future requirements update, consistent with Requirement 2.10.

7.9 Whether a late submission received after an activity has transitioned to `timed_out` or `incomplete` state is accepted as a confirmed submission or rejected is an unresolved policy decision (A5) to be coordinated with Requirement 6.9; THE Runtime Module SHALL NOT silently accept or discard such a submission without that explicit decision. Retention of its content is governed separately by Requirement 7.6 and A6.

7.10 WHEN an activity is in `timed_out`, `incomplete`, or `failed` state, however reached, Requirements 7.1 to 7.9, 7.12, and 7.13 apply. The release scope of time-limit enforcement, which could cause `timed_out`, is governed by Requirement 3.13, and the release scope of automatic abandonment detection, which could cause `incomplete`, is governed by Requirement 3.17.

7.11 The capabilities in Requirements 2.1, 2.9, 6.2, 6.4 to 6.6, 6.10, and 6.11 (persisted-state restoration, submission durability, and idempotency) are required V1 baseline and are not deferred by Requirement 3.13. Advanced autosave and full recovery remain outside the V1 scope defined in `release-scope.md`.

7.12 Retention of received output is distinct from acceptance as a confirmed submission. THE Runtime Module SHALL NOT, by retaining output, create a submission record or transition an activity to `completed`. Presentation and listing of retained output are governed by Requirements 7.7 and 8.5.

7.13 IF the operation that persists retained output fails, THEN THE Runtime Module SHALL NOT report or treat that output as retained, SHALL report the failure to the client where a response is returned, and SHALL log the failure without raw research content. Output SHALL be reported as persisted partial output only after the write has succeeded.

Requirements 7.14 to 7.19 record developer-approved proposals for the activity states (A3), recovery and progression (A4), late submissions (A5) and partial-output retention (A6). Each is provisional, is not a research-protocol approval, and awaits the approvals listed under "A3 to A6: Author Proposals (Provisional)". They document a baseline for review, do not authorize implementation, and do not replace Requirements 6.9, 7.1 to 7.13 or the open items A3 to A6 until approved.

7.14 **Provisional (A3).** THE Runtime Module SHALL keep the activity state set (`not_started`, `in_progress`, `completed`, `timed_out`, `incomplete` and `failed`) unchanged. A page refresh, browser closure or temporary disconnection SHALL NOT by itself transition an activity to `incomplete` or record explicit withdrawal. THE Runtime Module SHALL keep recoverable errors distinct from terminal technical failures, consistent with Requirements 6.7 and 7.3.

7.15 **Provisional (A3).** THE Runtime Module SHALL apply `timed_out` only to an activity whose start timestamp has been recorded. Enforcement of time limits remains deferred to V2 (AD-1, Requirement 3.13). A failure before the activity start SHALL NOT produce a start timestamp or `duration_ms` (Requirement 3.7). Whether a terminal failure before the start is recorded as a state is not decided here. Explicit withdrawal remains a participation-level concept that is separate from the activity states and is conditional on PD-2 and PD-8.

7.16 **Provisional (A4).** THE Runtime Module SHALL restore persisted progress after a refresh or temporary disconnection (Requirement 2.9). THE Runtime Module SHALL allow a retry after a recoverable error without resetting recorded timing or discarding previously saved data (Requirements 3.9, 3.23 and 6.7). THE Runtime Module SHALL NOT automatically advance past an activity in `timed_out`, `incomplete` or `failed` state and SHALL NOT reopen it (Requirements 2.10 and 7.8). Advanced recovery and researcher-intervention mechanisms are deferred to V2. The research-specific intervention and progression policy remains subject to research approval.

7.17 **Provisional (A5).** IF a new submission request is received for an activity in `timed_out`, `incomplete` or `failed` state, THEN THE Runtime Module SHALL reject it, SHALL NOT create a confirmed submission and SHALL NOT change the activity state. An authorized idempotent retry of an already-confirmed submission remains governed by Requirement 6.4. Retention of the late output is governed separately by Requirement 7.18. Race handling between a submission and a terminal transition, and between concurrent terminal transitions, is not decided here and is left for coordinated design and approval.

7.18 **Provisional (A6).** THE Runtime Module SHALL retain output that the server has received from an authenticated and authorized participant for an activity that ends in `timed_out`, `incomplete` or `failed` state, including output from a failed or late submission attempt, separately from confirmed submissions, consistent with Requirements 7.6 and 7.12. Content that exists only in the client and has not reached the server is outside this obligation. Where more than one version of the output has been received, the latest valid version is preferred. Both the retention of output from failed and late attempts and the preference for the latest valid version are subject to retention-policy approval and to joint contract and research approval. Until then, the obligation in `runtime-results-access.md` to retain received output is not narrowed.

7.19 **Provisional (A6).** THE Runtime Module SHALL NOT overwrite a confirmed submission with retained output and SHALL NOT report a failed persistence of retained output as successful (Requirement 7.13). Retention or deletion of data after explicit withdrawal remains subject to PD-10. This proposal does not introduce autosave or advanced recovery into V1 (Requirement 7.11).

---

### Requirement 8: Runtime Results Interface

**User Story:** As the monitoring module, I want to retrieve submission and progress data from runtime so that researchers can view collected results.

#### Acceptance Criteria

8.1 THE Runtime Module SHALL expose a `list_submissions` operation matching the interface in `runtime-results-access.md`, accepting optional filters for `experiment_id` and `participant_id`, and returning per confirmed submission: experienced-configuration ids (`experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`), `participant_id`, `activity_id`, `submission_id`, `submitted_at`, `duration_ms`, and raw output.

8.2 WHEN `list_submissions` is called with filters that match no confirmed submissions, THE Runtime Module SHALL return an empty list. An empty list is a valid result and SHALL NOT be treated as an error.

8.3 THE Runtime Module SHALL return all confirmed submissions matching the supplied filters in `list_submissions`, including submissions from participants who have not completed all activities in their path.

8.4 THE Runtime Module SHALL expose a `get_progress` operation matching the interface in `runtime-results-access.md`, returning one row per started activity (the experienced-configuration ids, `state`, start and end timestamps, `duration_ms` when recorded, a measurement indicator and `partial_output` when present) and the `session_finished_at` of Requirement 2.12 when present. **Provisional (B8).** A successful call returns a row for every started activity, so the absence of a row is evidence that the activity did not start. THE Runtime Module SHALL NOT return rows for activities that have not started and SHALL NOT invent experienced configuration for them. A failure before the start, if it is recorded at all (A3), is returned separately from the started rows.

8.5 `list_submissions` returns confirmed submission records. `get_progress` returns per-activity progress records. For a participant with a mix of confirmed and non-confirmed activities, `list_submissions` returns only the confirmed activities and `get_progress` returns all activities including those in progress or ended without a confirmed submission. THE Runtime Module SHALL NOT include non-confirmed activity states in `list_submissions` results. Under the provisional proposal for B8, `get_progress` does not return activities in `not_started` state.

8.6 **Provisional (B1).** WHEN `get_progress` is called, THE Runtime Module SHALL verify that the participant is known by calling `get_assignment` on the `participants` module. IF `get_assignment` returns an assignment or raises `NoAssignment`, THEN THE Runtime Module SHALL treat the participant as known and, when no progress records exist, return a successful result with no rows and no `session_finished_at`. IF it raises `ParticipantNotFound`, THEN THE Runtime Module SHALL raise `ParticipantNotFound`. WHERE researcher cancellation is included in the release, IF it raises `ParticipantCancelled`, THEN THE Runtime Module SHALL treat the participant as known and cancelled and return the rows that exist, normally none. IF the verification fails technically, THEN THE Runtime Module SHALL propagate the failure and SHALL NOT return an empty result. THE Runtime Module SHALL NOT require an assignment or an earlier entry for a participant to be known. B1 is resolved only when joint approval is recorded (`docs/open-decisions.md`, XD-4).

8.7 **Provisional (B2).** For activities that transitioned to a terminal state before the interruption time was reliably determinable (per Requirement 3.6 and 7.4–7.5), end timestamp and `duration_ms` SHALL be absent in `get_progress` results, and THE Runtime Module SHALL report through the measurement indicator whether a value is absent because the activity is still in progress or because the measurement is unavailable, with the cause when it is documented. A measured duration of zero SHALL be returned as a value, and a read failure SHALL be an error and not an absent value. THE Runtime Module SHALL NOT recompute a stored `duration_ms` for a consumer. This changes `runtime-results-access.md` and needs joint approval.

8.8 `list_submissions` and `get_progress` are read-only operations. THE Runtime Module SHALL NOT modify any participant progress or submission data when these operations are called, SHALL return only DTOs, and SHALL NOT grant `monitoring` direct access to its database tables or ORM objects.

8.9 THE Runtime Module SHALL keep its persisted state consistent so that, at one consistent point, an activity is `completed` if and only if exactly one confirmed submission exists for that participant and occurrence, including across retries and concurrent submissions (Requirements 6.2, 6.4 to 6.6 and 6.12).

8.10 THE Runtime Module SHALL treat a difference between two separate reads that a submission confirmed between them explains as read skew and not as a defect, and SHALL treat a contradiction that persists in repeated reads as a data-integrity defect.

8.11 THE Runtime Module SHALL return server-received partial output separately from confirmed submissions, SHALL NOT count it as a submission, and SHALL NOT narrow the retention obligation of `runtime-results-access.md` to the latest output (A6).

8.12 THE Runtime Module SHALL NOT expose the technical-interruption record of Requirement 3.23 to `monitoring` unless a contract change that adds it is jointly approved.

---

### Requirement 9: Activity Context Interface for AI Interaction

**User Story:** As the AI interaction module, I want to query whether AI access is permitted and whether a participant's activity is currently active, so that chat requests can be validated and enforced correctly.

#### Acceptance Criteria

9.1 WHERE operating in Full V1 scope, THE Runtime Module SHALL expose a `get_activity_context` operation matching the interface in `runtime-activity-context.md`, accepting `participant_id` and `activity_id` and returning `ai_access_allowed` and `activity_active`. This operation is not required in Minimum V1, consistent with Requirement 4.2.

9.2 WHEN `get_activity_context` is called, THE Runtime Module SHALL derive `ai_access_allowed` from the `ai_access_allowed` field of the locked execution path entry for the given `activity_id`, and SHALL NOT derive it from client input or the latest experiment definition.

9.3 WHEN `get_activity_context` is called, THE Runtime Module SHALL derive `activity_active` from the server-side activity state: `activity_active` is `true` if and only if the participant's activity identified by `activity_id` is currently in `in_progress` state; it is `false` for all other states including `not_started`, `completed`, `timed_out`, `incomplete`, and `failed`. Because a participant has at most one `in_progress` activity (Requirement 2.2), `activity_active` is true for at most one activity of a participant at any time.

9.4 THE Runtime Module SHALL return all four combinations of `ai_access_allowed` and `activity_active` as independent values. Neither value is derived from the other.

9.5 `get_activity_context` is a read-only operation. THE Runtime Module SHALL NOT modify participant progress, activity state, or any other persisted data when this operation is called.

9.6 IF `get_activity_context` is called for a `participant_id` with no locked assignment, THEN THE Runtime Module SHALL raise `NotAssigned` in accordance with `runtime-activity-context.md`. The participation row of Runtime exists only after the first-start sequence has locked the assignment and loaded the path, so a missing participation row is not by itself a missing locked assignment. WHEN no participation row exists, THE Runtime Module SHALL establish through `get_assignment` whether the assignment is locked, and SHALL raise `NotAssigned` when the participant has no locked assignment (unassigned, not locked, or not known to `participants`).

9.7 IF `get_activity_context` is called for an `activity_id` that is not on the participant's locked execution path, THEN THE Runtime Module SHALL raise `ActivityNotFound` in accordance with `runtime-activity-context.md`. WHEN the assignment is locked but Runtime holds no participation row (the lock was acknowledged and the path load has not completed), THE Runtime Module SHALL read the locked execution path with `get_execution_path`, passing the caller's `Session` and the `assigned_path_id` and `definition_ref` returned by `get_assignment`, and SHALL NOT raise `NotAssigned`. IF the requested `activity_id` is not on that path, THEN THE Runtime Module SHALL raise `ActivityNotFound`. IF it is on that path, THEN THE Runtime Module SHALL return the `ai_access_allowed` value of that path entry and `activity_active` false, because the activity has not started. This read SHALL NOT create a participation or activity record. Any failure of `get_assignment` other than the outcomes of Requirement 9.6, and any failure of `get_execution_path` (including `PathNotFound` and `DefinitionRefNotFound`), SHALL propagate as a technical failure and SHALL NOT be reported as `NotAssigned` or `ActivityNotFound`.

9.8 THE Runtime Module provides authoritative activity context through `get_activity_context`; the `ai_interaction` module is responsible for calling this operation on every chat request and for refusing requests when `ai_access_allowed` is false or `activity_active` is false, as defined in Requirement 4.4.

9.9 THE Runtime Module SHALL NOT import or call `ai_interaction` module functions. The dependency direction is `ai_interaction` to `runtime` only, as defined in `shared-conventions.md`.

9.10 THE Runtime Module SHALL NOT include task content, raw output, or any other activity content in the `get_activity_context` result. The result is limited to `ai_access_allowed` and `activity_active` for the requested activity. Scoping of AI conversation history to an activity is a Spec 04 responsibility (D5).

---

### Requirement 10: Participant-Facing UI

**User Story:** As a participant, I want a clear, accessible Hebrew RTL interface that guides me through the experiment activities so that I can focus on the tasks without confusion.

#### Acceptance Criteria

10.1 THE Runtime Module SHALL provide a participant-facing frontend feature that presents the activity sequence, task content, and submission interface in Hebrew using the shared MUI theme and the Heebo font, with body text at 16px and task instructions at 18px (1.125rem), consistent with `ui-ux-guidelines.md`.

10.2 THE Runtime Module SHALL support right-to-left (RTL) layout throughout the participant interface, consistent with `tech.md` and `ui-ux-guidelines.md`.

10.3 THE Runtime Module SHALL present the same set of interface elements, task content layout and navigation steps to participants in all experimental conditions, except for the approved condition-dependent difference in chat interface availability defined in Requirement 4. No other aspect of the interface SHALL differ between conditions.

10.4 WHILE operating in Minimum V1 scope, THE Runtime Module SHALL NOT render any AI chat interface or AI-related UI element to any participant, consistent with Requirement 4.2.

10.5 WHILE operating in Full V1 scope, a participant's assigned condition for the current activity has `ai_access_allowed` true, and the current activity is in `in_progress` state, THE Runtime Module SHALL host, in the activity view of the current activity, the mocked AI chat component that the `ai_interaction` module provides, using the shared theme and the accessibility targets in Requirements 10.11 to 10.13, and SHALL show only the chat content of the current activity as defined in Requirements 10.16 and 10.21 to 10.24, consistent with Requirement 4.4.

10.6 WHILE operating in Full V1 scope and a participant's assigned condition for the current activity has `ai_access_allowed` false, THE Runtime Module SHALL NOT render the chat interface or any visual element that reveals the existence of an AI chat feature to that participant, consistent with Requirement 4.3.

10.7 WHILE a submission request is in progress, THE Runtime Module SHALL display a visible in-progress indicator to the participant and SHALL NOT indicate submission success before receiving server confirmation.

10.8 WHEN the server confirms a submission, THE Runtime Module SHALL display a Hebrew message stating that the submission was saved successfully, and SHALL display it before the next activity is presented.

10.9 IF the server returns a recoverable error response for a submission attempt, THEN THE Runtime Module SHALL display a Hebrew message stating that the submission was not confirmed and that the participant can try again, consistent with Requirement 6.7.

10.10 WHEN a participant completes the last activity in the path and the server confirms the final submission, THE Runtime Module SHALL display a Hebrew message confirming that the participant has completed all assigned activities, consistent with Requirement 2.6.

10.11 THE Runtime Module SHALL make every interactive element of the participant interface operable by keyboard and SHALL show a visible focus indicator on the focused element. The implementation targets WCAG 2.2 AA as referenced in `ui-ux-guidelines.md`; compliance has not been verified.

10.12 THE Runtime Module SHALL target text contrast of at least 4.5:1 for normal text and 3:1 for large text (as defined by WCAG) against adjacent background colors, and at least 3:1 for essential non-text UI indicators, throughout the participant interface, consistent with `ui-ux-guidelines.md`. These are implementation targets; compliance has not been verified.

10.13 THE Runtime Module SHALL support text enlargement to 200% throughout the participant interface without loss of content or functionality, consistent with `ui-ux-guidelines.md`.

10.14 WHILE task content is being fetched from `experiments`, THE Runtime Module SHALL display a visible loading indicator to the participant and SHALL NOT present the activity as ready for submission until the task content has been retrieved.

10.15 WHEN the participant-facing interface presents an activity, THE Runtime Module SHALL NOT display the raw output, retained partial output, or task content of any other activity, consistent with Requirement 2.11.

10.16 WHILE operating in Full V1 scope, the current activity has `ai_access_allowed` true, and the current activity is in `in_progress` state, THE chat component provided by the `ai_interaction` module SHALL retrieve the participant-facing AI chat history for the current activity only, through the `ai_interaction` module, and THE Runtime Module SHALL NOT retrieve it itself.

10.17 THE Runtime Module SHALL NOT expose internal identifiers, raw research content, or technical details in any message displayed to the participant about a submission attempt that did not result in a confirmation.

10.18 WHILE a message under Requirement 10.9 or 10.20 is displayed, THE Runtime Module SHALL keep the submission action available for retry.

10.19 IF a submission error is terminal and the activity transitions to `failed` state, THEN THE Runtime Module SHALL NOT present it as a recoverable error under Requirement 10.9. The participant-facing behavior for that state is governed by Requirement 7.3 and the unresolved recovery policy in open decision A4.

10.20 IF the participant's client receives neither a server confirmation nor an error response for a submission attempt, THEN THE Runtime Module SHALL display a Hebrew message stating that it is not known whether the submission was saved and that the participant can try again, and SHALL NOT state that the submission was saved or that it was not saved. A retry is governed by Requirements 6.4 and 6.10.

10.21 WHILE operating in Full V1 scope, the current activity has `ai_access_allowed` true, and the current activity is in `in_progress` state, THE Runtime Module SHALL host the display of the AI chat history and content that the `ai_interaction` component returns for the current activity.

10.22 THE Runtime Module SHALL NOT display AI conversations from any activity other than the current activity.

10.23 IF any of the three conditions in Requirement 10.16 does not hold, THEN THE Runtime Module SHALL NOT render the chat component, and no request for AI chat history or content SHALL be made from the activity view.

10.24 IF any of the three conditions in Requirement 10.16 does not hold, THEN THE Runtime Module SHALL NOT display AI chat history or content.

10.25 WHILE operating in Full V1 scope, THE chat component provided by the `ai_interaction` module SHALL display the single Hebrew label that marks the chat as mocked and synthetic (Spec 04 criterion 14.23), THE Runtime Module SHALL mount the component only where chat is available under Requirement 4.4 and SHALL NOT draw a second label, SHALL NOT show that label or any chat element in an activity where `ai_access_allowed` is false, and SHALL keep the Hebrew right-to-left layout, keyboard operation and focus indicators of Requirements 10.2, 10.11 and 10.13 for the host region (alignment edit: one owner of the label).

10.26 THE Runtime Module SHALL provide one editable free-text answer entry for every task variant, because `experiments` stores no response type (Spec 01, criterion 6.7), and SHALL keep the answer entry otherwise identical in all conditions (Requirement 10.3). Yehli supported a common free-text editor in his PR 7 review.

Criteria 10.16 and 10.21 to 10.24 follow the responsibility split of Spec 04 (A-4, A-5; `docs/open-decisions.md`, XD-7): Runtime owns the activity view and chat eligibility, and AI Interaction owns the chat component, history retrieval and per-request enforcement. Yehli supported this split in [the PR 5 discussion](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993070052). The frontend hosting mechanism and the history endpoint follow the working decision JD-3 (D5; Spec 04 OD-11), and final cross-module approval is pending.

---

### Requirement 11: Data Integrity and Research Traceability

**User Story:** As a researcher, I want every submission and progress record to carry the full configuration context experienced by the participant so that collected data remains interpretable if definitions change.

#### Acceptance Criteria

11.1 WHEN an activity starts, THE Runtime Module SHALL capture and store the following experienced-configuration values for that activity record: `experiment_id`, `assigned_path_id` (stored as `path_id`), and `definition_ref` from the locked assignment returned by `lock_assignment`; and `activity_id`, `task_variant_id`, and `condition_id` from the activity entry in the locked execution path returned by `get_execution_path`. Experienced configuration exists only for an activity that has started; the representation of configuration for activities that have not started, or that failed before start (Requirement 3.7), is open decision B8.

11.2 THE Runtime Module SHALL record the experienced-configuration values captured at activity start with every submission and every activity progress record for that activity, and SHALL NOT update those values if the experiment definition changes after the assignment is locked. For activities without experienced configuration, see B8.

11.3 WHEN a confirmed submission is stored, THE Runtime Module SHALL reuse the experienced-configuration values captured at activity start and stored per 11.1–11.2, and SHALL NOT re-resolve any of those values from the current experiment definition or current assignment state at submission time, consistent with Requirement 6.3.

11.4 THE Runtime Module SHALL ensure that every confirmed submission record links to: the `participant_id`, the `activity_id` and its `position` in the path, the `submission_id`, the full experienced-configuration ids in 11.1, and the raw output. This linkage must be sufficient to reconstruct which participant performed which task variant under which condition as part of which execution path at which point in the experiment, without querying any other module's tables.

11.5 THE Runtime Module SHALL ensure that every activity progress record links to: the `participant_id`, the `activity_id` and its `position` in the path, the `state`, the full experienced-configuration ids in 11.1 (subject to B8 for activities without experienced configuration), and timing fields where recorded. This linkage must be sufficient to determine participation progress per activity without querying any other module's tables.

11.6 Raw submission output immutability and the all-or-nothing confirmation of a submission are governed by Requirements 6.8 and 6.2 respectively; this requirement does not duplicate those constraints.

---

### Requirement 12: Welcome Screen (Proposed Full V1 Addition)

**Status:** Proposed by Yehli for Full V1, subject to Maor's approval (PD-2). Not an accepted requirement. Minimum V1 is unchanged. Experiments owns the configurable content and Runtime owns its presentation (PD-3). This document does not define the research text or the participation duration.

**User Story:** As a participant, I want to read an overview of the experiment at my own pace before I begin, so that I understand what taking part involves.

#### Acceptance Criteria

12.1 WHEN a participant has successfully entered the experiment and has not yet begun the first activity, THE Runtime Module SHALL present the welcome screen before the first activity.

12.2 THE Runtime Module SHALL present on the welcome screen the following content as configured by the researcher: a general experiment overview, the estimated participation duration, general participant instructions, and data collection and privacy information.

12.3 THE Runtime Module SHALL obtain the welcome screen content from `experiments` and SHALL NOT define research text or participation duration itself.

12.4 WHILE the welcome screen is displayed, THE Runtime Module SHALL NOT advance the participant automatically and SHALL NOT impose a time limit on reading it.

12.5 THE Runtime Module SHALL present the welcome screen in Hebrew with right-to-left layout, following `ui-ux-guidelines.md` and `tech.md`.

12.6 IF the welcome screen content cannot be retrieved, THEN THE Runtime Module SHALL display a Hebrew error message stating that the content could not be displayed and SHALL NOT start any activity.

---

### Requirement 13: Informed Consent (Proposed Full V1 Addition)

**Status:** Proposed by Yehli for Full V1, subject to Maor's approval (PD-2). Not an accepted requirement. Minimum V1 is unchanged. In Full V1 the consent content and consent records are synthetic or demo data only and have no research or ethical standing. The production consent text, consent-record retention and ethics-approved procedures must be established before real participants are involved (PD-11).

**User Story:** As a researcher, I want participants to give explicit consent before any activity begins, so that participation is voluntary and informed.

#### Acceptance Criteria

13.1 WHEN a participant has finished the welcome screen and chooses to continue, THE Runtime Module SHALL present the consent content before the first activity.

13.2 THE Runtime Module SHALL obtain the consent content from `experiments` and SHALL NOT define consent text itself.

13.3 THE Runtime Module SHALL require an explicit consent action by the participant and SHALL NOT infer consent from continuing past the welcome screen, from reading the consent content, or from the passage of time.

13.4 WHEN a participant gives explicit consent, THE Runtime Module SHALL durably record the consent with the `participant_id`, a server-side UTC timestamp and an identification of the consent content that was presented (PD-4).

13.5 IF a request to begin the first activity is received from a participant who has no recorded consent, THEN THE Runtime Module SHALL reject the request, whether it arrives via the UI or directly through the API.

13.6 IF a participant declines to give consent, THEN THE Runtime Module SHALL NOT record consent and SHALL NOT start any activity.

13.7 WHEN a participant's client refreshes or reconnects before the first activity begins, THE Runtime Module SHALL restore the participation stage (welcome screen, consent, or first activity) from persisted server-side state and SHALL NOT allow the consent prerequisite to be bypassed.

13.8 THE Runtime Module SHALL NOT include time spent on the welcome screen or the consent step in the `duration_ms` of any activity. This restates the start boundary in Requirements 3.18 and 3.19, which applies independently of the approval of this requirement (Requirement 3.21).

13.9 THE Runtime Module SHALL include the time the participant spends reading task-specific instructions in the measured activity time. The server-side event that starts that measurement is governed by the provisional A1 proposal in Requirement 3.18, which awaits research approval (A1).

13.10 IF the consent content cannot be retrieved, THEN THE Runtime Module SHALL display a Hebrew error message stating that the content could not be displayed and SHALL NOT start any activity.

13.11 THE Runtime Module SHALL present the consent step in Hebrew with right-to-left layout, following `ui-ux-guidelines.md` and `tech.md`.

Unresolved and not decided by these criteria: what happens after a participant declines (13.6), and the possible mismatch between the content shown and the definition that is later locked for the participant. For the mismatch, this spec only proposes that the displayed content correspond to the locked definition, with renewed consent if the relevant content changes before participation begins (PD-4). Requirement 1.4 and the assignment-locking semantics are not changed.

---

### Requirement 14: Explicit Withdrawal (Proposed Full V1 Addition)

**Status:** Proposed by Yehli for Full V1, subject to Maor's approval (PD-2). Not an accepted requirement. Minimum V1 is unchanged. Runtime is the proposed owner of participation status (PD-5). Coordination with Participants, AI Interaction and Monitoring is listed under "Cross-Module Impact of Proposed Additions".

**User Story:** As a participant, I want to be able to withdraw from the experiment at any time, so that my participation is voluntary.

#### Acceptance Criteria

14.1 WHILE a participant's participation is active, from the welcome screen until all assigned activities are completed, THE Runtime Module SHALL provide the participant with an explicit means to withdraw.

14.2 WHEN a participant explicitly requests withdrawal, THE Runtime Module SHALL durably record the withdrawal as a participation-level status with a server-side UTC timestamp.

14.3 THE Runtime Module SHALL NOT record explicit withdrawal because of disconnection, page closure, inactivity, timeout, an incomplete activity or a technical failure.

14.4 THE Runtime Module SHALL keep explicit withdrawal distinguishable in recorded data from the activity states `incomplete`, `timed_out` and `failed` and from disconnection.

14.5 WHEN a withdrawal has been confirmed, THE Runtime Module SHALL reject any request to start or advance to a further activity, whether it arrives via the UI or directly through the API.

14.6 WHEN a withdrawal has been confirmed, THE Runtime Module SHALL return `activity_active` false from `get_activity_context` for every activity of that participant.

14.7 WHEN a withdrawal request is received for a participant whose withdrawal is already confirmed, THE Runtime Module SHALL return the original confirmation and SHALL NOT create a second withdrawal record.

14.8 IF recording a withdrawal fails, THEN THE Runtime Module SHALL report the failure, SHALL NOT report the withdrawal as confirmed, and SHALL leave the participant able to request withdrawal again.

14.9 WHEN a withdrawal has been confirmed, THE Runtime Module SHALL display a Hebrew message stating that the withdrawal was recorded.

14.10 THE Runtime Module SHALL make the participation status, including withdrawal and its server-side timestamp, available to authorized Monitoring consumers through an interface agreed under PD-5.

14.11 THE Runtime Module SHALL NOT present a completion or closing message to a participant whose withdrawal is confirmed and SHALL NOT record that participant's participation as completed.

14.12 WHEN the client of a participant whose withdrawal is confirmed refreshes or reconnects, THE Runtime Module SHALL present the withdrawn state and SHALL NOT resume any activity.

Not decided by these criteria, with recommended approaches for review under the cited proposed decisions: research-data retention or deletion after withdrawal (PD-10), the treatment of an interrupted activity's output and state (PD-8, A6), withdrawal versus a concurrent submission (PD-7, A5), and the treatment of in-flight AI responses (PD-9, Spec 04 OD-1).

---

### Requirement 15: Closing Screen (Proposed Full V1 Addition)

**Status:** Proposed by Yehli for Full V1, subject to Maor's approval (PD-2). Not an accepted requirement. Minimum V1 is unchanged. Experiments owns the configurable content and Runtime owns its presentation (PD-3). If approved, the closing screen extends the completion message in Requirements 2.6 and 10.10, and the two SHALL NOT present contradictory completion messages.

**User Story:** As a participant, I want to be thanked and told that my participation is complete, so that I know I have finished and what to do next.

#### Acceptance Criteria

15.1 WHEN every activity on a participant's locked execution path has a confirmed submission, THE Runtime Module SHALL present the closing screen to that participant.

15.2 THE Runtime Module SHALL present on the closing screen a thank-you message and a confirmation that participation is complete.

15.3 WHERE the researcher has configured next steps for the experiment, THE Runtime Module SHALL present them on the closing screen.

15.4 THE Runtime Module SHALL obtain researcher-configured closing content from `experiments` and SHALL NOT define research text itself.

15.5 THE Runtime Module SHALL NOT present the closing screen or the participation-complete confirmation to a participant whose withdrawal is confirmed, who has an assigned activity without a confirmed submission, or whose participation ended in a terminal technical failure.

15.6 WHEN the client of a participant who has completed all assigned activities refreshes or reconnects, THE Runtime Module SHALL present the closing screen from persisted server-side state.

15.7 IF the researcher-configured closing content cannot be retrieved, THEN THE Runtime Module SHALL still display the completion message defined in Requirement 10.10 and SHALL NOT record the participation as incomplete.

15.8 THE Runtime Module SHALL present the closing screen in Hebrew with right-to-left layout, following `ui-ux-guidelines.md` and `tech.md`.

15.9 THE Runtime Module SHALL keep the base completion message of Requirements 2.6 and 10.10 independent of Requirements 12 to 15, of researcher-configured content and of the approval of those requirements.

### Requirement 16: Interactive Mobile-Plan Task Presentation (mandatory Full V1)

**Status:** Mandatory Full V1 deliverable, a working engineering decision by Maor, recorded in `docs/release-scope.md`. It depends on the typed content of Spec 01 Requirement 19, which stays Provisional until both leads approve the contract. Layout details are in the Design ("Interactive Mobile-Plan Task Presentation"). Concrete stimulus text needs research approval before real use.

**User Story:** As a participant, I want to compare two mobile-plan offers and read their details, so that I can complete the task.

#### Acceptance Criteria

16.1 WHEN the current activity has typed content of type `mobile_plan`, THE Runtime Module SHALL present the two offers as cards and, per offer, a details dialog with four tabs in a fixed order (plan details, domestic browsing, clarifications, countries) with fixed Hebrew labels.

16.2 THE Runtime Module SHALL present the countries tab as a scrollable list without search, and SHALL show an empty tab with one fixed neutral Hebrew line.

16.3 THE Runtime Module SHALL keep the dialog and tab state local to the browser, SHALL NOT record which tab or offer a participant opened, and SHALL keep offer text selectable.

16.4 THE Runtime Module SHALL present the task identically in every condition and independently of `ai_access_allowed` and of chat availability.

16.5 THE Runtime Module SHALL keep the dialog operable by keyboard with a focus trap, visible focus and right-to-left tab behavior, following `ui-ux-guidelines.md`.

16.6 IF the typed content is malformed, or its `task_type` or `schema_version` has no presentation, THEN THE Runtime Module SHALL start no activity, SHALL return a content-unavailable error and SHALL NOT substitute plain text.

---

## Accepted Decisions

Decisions agreed by both developers that apply to this provisional baseline. They are not research-protocol approvals, and shared documents have not yet been aligned with them.

| ID | Decision | Rationale | Approval source | Affected requirements |
| --- | --- | --- | --- | --- |
| AD-1 | V1 measures activity execution time using authoritative server-side timestamps. Active time-limit enforcement and scheduled timeout evaluation for enforcing time limits are deferred to V2. Future design should accommodate time-limit enforcement without implementing it in V1. The activity states, including `timed_out`, and the data-integrity obligations that apply when a state is reached are unchanged. This resolves the time-limit enforcement and scheduled timeout evaluation portions of B7. | The academic document assigns FR-24 (time-limit enforcement) to V2, as recorded in this spec. V1 requires consistent measurement and not enforcement (`release-scope.md`). Deferral limits V1 scope without removing states or measurement. | Maor's confirmation in [PR #4 comment](https://github.com/maorliv/ai-digital-divide-research/pull/4#issuecomment-7865005872). Yehli's explicit approval, as stated by the developer. | 3.8, 3.13, 3.16, 7.2, 7.10 |

**Shared-document alignment required.** `docs/release-scope.md` now states AD-1 as a working decision, made in the shared-document update of PR #16 and not by this spec. Both developers still have to approve that shared-document change.

Proposed clause (also in `docs/open-decisions.md`, XD-14) for `docs/release-scope.md`, under "Deferred from V1". It needs joint approval and is not applied by the alignment PR, because that file is outside its joint exception:

> Active enforcement of task time limits and scheduled time-limit evaluation (V2). V1 measures activity execution time with authoritative server-side timestamps. Activity states, including `timed_out`, and the data-integrity obligations that apply when a state is reached are unchanged. Automatic abandonment detection is not decided by this clause (Spec 03, PD-1).

## Proposed Decisions

Decisions that are not accepted. They await confirmation and must not be treated as agreed.

| ID | Proposed decision | Proposed by | Awaiting | Affected requirements |
| --- | --- | --- | --- | --- |
| PD-1 | Defer automatic abandonment detection beyond V1. | Yehli (recommendation) | Maor's confirmation | 3.17, 7.10 |

### Proposed Full V1 Scope Extensions

PD-2 to PD-11 support the proposed Requirements 12 to 15. Every recommendation below is a proposal for joint or research-supervisor review. None is approved, and none changes a contract, the research protocol or `docs/release-scope.md`. "Maor and Yehli" means both developers, with mandatory peer review for shared-contract changes under `development-workflow.md`.

**PD-2. Include the proposed participation screens in Full V1.**

- Recommended solution: include Requirements 12 to 15 in Full V1 only, leaving Minimum V1 unchanged. Under time pressure, postpone them (configurable content and the consent and withdrawal extensions) before sacrificing the mock chat and its history (`docs/open-decisions.md`, XD-12). The base completion message of Requirements 2.6 and 10.10 does not depend on them.
- Rationale: Yehli proposes them to complete the participant flow before and after the activities, using synthetic content and without changing the Minimum V1 path.
- Affected modules and contracts: `runtime`, `experiments`, `monitoring`; `docs/release-scope.md` (needs a coordinated shared-document update if approved).
- Required approver: Maor, with Yehli.
- Approval status: proposed by Yehli, not approved.

**PD-3. Content ownership.**

- Recommended solution: `experiments` owns the configurable welcome, consent and closing content, including the estimated duration and next steps, and exposes it through a new read-only operation in `experiment-definition-access.md` that is resolved under `definition_ref`. `runtime` presents it and defines no research text.
- Rationale: it follows the existing split in which `experiments` owns definitions and `runtime` consumes them, and `definition_ref` keeps what a participant saw stable if the definition later changes.
- Affected modules and contracts: `experiments` (Spec 01), `runtime`; `experiment-definition-access.md`.
- Required approver: Maor and Yehli.
- Approval status: proposed, not approved.

**PD-4. Content shown versus the definition locked later.**

- Recommended solution: the welcome and consent content a participant is shown should correspond to the experiment definition that is actually locked for that participant. Assignment locking stays at the request to begin the first activity, as in Requirement 1.4. The consent record identifies the content shown. If the definition returned by `lock_assignment` differs in the relevant content from what was shown, consent is treated as not applicable, and the participant reviews the updated content and consents again before the first activity begins. Which content differences count as relevant is open.
- Alternative for review: lock the assignment when the welcome screen is first presented. This changes the locking semantics in `participant-entry-and-assignment.md` and is not recommended unless `participants` approves it.
- Gap: `resolve_entry` returns the current `definition_ref` before locking, and the contract allows reassignment until `lock_assignment`, so content shown before locking may belong to a definition the participant is later not locked to.
- Rationale: it avoids silently changing locking semantics and avoids consent to content the participant will not experience.
- Affected modules and contracts: `runtime`, `participants`, `experiments`; `participant-entry-and-assignment.md`, `experiment-definition-access.md`.
- Required approver: Maor and Yehli, and the research supervisor for the renewed-consent rule.
- Approval status: proposed, not approved.

**PD-5. Participation status and its exposure to Monitoring.**

- Recommended solution: `runtime` owns the participation-level status (consent, completion, withdrawal with server-side timestamps) and exposes it to `monitoring` by extending `runtime-results-access.md`, either with additional fields on `get_progress` or a new read operation. The value set is defined in design and must at least distinguish completed participation from explicit withdrawal. Results carry ids only. Retries of a withdrawal request need the same duplicate protection as submissions (`shared-conventions.md` open decision 3). The extension should also settle B1, because a participant who withdraws before the first activity has no activity progress records.
- Rationale: consent and withdrawal happen before or outside activities, so per-activity progress cannot carry them, and keeping them in `runtime` avoids `participants` or `monitoring` owning execution data.
- Affected modules and contracts: `runtime`, `monitoring` (Spec 05); `runtime-results-access.md`.
- Required approver: Maor and Yehli.
- Approval status: proposed, not approved.

**PD-6. Activity context after withdrawal.**

- Recommended solution: clarify in `runtime-activity-context.md`, without a new operation or field, that `get_activity_context` returns `activity_active` false for every activity of a participant who has withdrawn, and before consent is recorded. Spec 04's per-request refusal then applies unchanged.
- Rationale: Spec 04 already refuses when `activity_active` is false, so no change to `ai_interaction` or to dependency directions is needed.
- Affected modules and contracts: `runtime`, `ai_interaction`; `runtime-activity-context.md`.
- Required approver: Maor and Yehli.
- Approval status: proposed, not approved.

**PD-7. Withdrawal versus a concurrent submission (not decided).**

- Recommended approach for review: order the two by the moment each is durably recorded. A submission confirmed before the withdrawal stays confirmed and is not undone (consistent with 6.10 and 6.11). A submission received after the confirmed withdrawal is not confirmed, and retention of its content follows the A6 policy.
- Rationale: it keeps the all-or-nothing confirmation in 6.2 and avoids fabricated or contradictory states.
- Affected modules and contracts: `runtime`, `monitoring`; Requirements 6.x, A5, A6.
- Required approver: the research supervisor, with Maor and Yehli.
- Approval status: not decided.

**PD-8. Interrupted activity's output and state (not decided).**

- Recommended approach for review: apply the A6 retention decision to the interrupted activity's output and create no separate policy. Keep withdrawal at participation level. For the activity state, prefer the existing terminal state `incomplete`, with the participation-level withdrawal record explaining the cause, because it leaves the state set and the contract value sets unchanged. This needs Requirement 7.1 to be clarified. The alternative is a new activity state, which changes the state set.
- Rationale: it reuses an open decision that already governs retained output and avoids new contract values.
- Affected modules and contracts: `runtime`, `monitoring`; Requirements 7.1, 7.6, A6; `runtime-results-access.md`.
- Required approver: the research supervisor for output retention, and Maor and Yehli for the state set.
- Approval status: not decided.

**PD-9. In-flight AI responses at withdrawal (not decided).**

- Recommended approach for review: once withdrawal is confirmed, `activity_active` is false (PD-6), so no further chat request is served. Spec 04's open decision OD-1, on requests that overlap the end of an activity, should treat a confirmed withdrawal like an activity end. Whether an in-flight exchange is recorded follows that decision.
- Rationale: it reuses the overlap decision Spec 04 already has open and adds no new mechanism.
- Affected modules and contracts: `ai_interaction` (Spec 04 R3, OD-1), `runtime`; `runtime-activity-context.md`.
- Required approver: the research supervisor for whether in-flight exchanges are recorded, with Maor and Yehli.
- Approval status: not decided.

**PD-10. Data retention or deletion after withdrawal (not decided).**

- Recommended approach for review: `runtime` records the withdrawal and takes no deletion or alteration action in V1, where data is synthetic. The retention, deletion or anonymization policy is defined as an ethics-approved procedure before real participants are involved, and the V1 design does not preclude it (compare Spec 04 criterion 7.8).
- Rationale: it avoids inventing a research policy while keeping the guardrails on data integrity.
- Affected modules and contracts: `runtime`, `ai_interaction`, `monitoring`; `research-guardrails.md`.
- Required approver: the research supervisor, through the approved ethics procedure.
- Approval status: not decided. Must be settled before real participants.

**PD-11. Consent content and records in V1.**

- Recommended solution: V1 uses synthetic or demo consent content, and V1 consent records are demo data without research standing. The production consent text, consent-record retention and ethics-approved procedures are established before real participants are involved.
- Rationale: it follows the synthetic-data rule in `research-guardrails.md` and `release-scope.md`.
- Affected modules and contracts: `runtime`, `experiments`.
- Required approver: the research supervisor, through the approved ethics procedure.
- Approval status: not decided.

## Cross-Module Impact of Proposed Additions

This section lists gaps in the existing contracts (`Agreed` 2026-12-22). This spec modifies no contract. The alignment PR drafted contract text, now part of the Agreed contracts, only for entry (Requirements 1.3, 1.6 and 1.10), the results interface (Requirements 2.12 and 8) and the chat ownership split (Requirements 4.4 and 10). Every other operation named below as a recommendation does not exist yet, and any extension needs the approvals stated in the proposed decisions. Dependency directions in `shared-conventions.md` already allow `runtime` to `experiments`, `runtime` to `participants`, `ai_interaction` to `runtime` and `monitoring` to `runtime`, so no new direction is proposed.

| Contract | What it defines today | Gap for the proposed additions | Recommended extension | Required approver | Approval status |
| --- | --- | --- | --- | --- | --- |
| `experiment-definition-access.md` | `check_path_assignable`, `get_execution_path`, `get_task_variant_content`, `get_definition_labels`. | No operation returns welcome, consent or closing content, estimated duration, next steps or a content version. | A new read operation resolved under `definition_ref` (PD-3). The content shape is defined in Spec 01. | Maor and Yehli | Proposed |
| `participant-entry-and-assignment.md` | `resolve_entry` (returns `definition_ref` and `locked`), `identify_participant`, `get_assignment`, `lock_assignment`, `list_participants`. Locking happens before the first activity, and reassignment is possible until then. | Content is shown before locking, so the definition can change in between (PD-4). The contract has no consent or withdrawal concept. | No contract change for consent or withdrawal, since `runtime` owns them. Locking semantics unchanged. `identify_participant` should keep working after withdrawal so the withdrawn state can be shown (to be confirmed). Moving the lock earlier is an alternative that needs approval (PD-4). | Maor and Yehli | Proposed |
| `runtime-results-access.md` | `list_submissions` and `get_progress` (per activity). `ParticipantNotFound` when no progress exists. | No participation-level status, consent record or withdrawal. A participant who withdraws before any activity has no progress records. | Participation status fields or a new read operation (PD-5), plus settling B1. The alignment PR drafts only the Minimum V1 session-finished indication (Requirement 2.12). | Maor and Yehli | Proposed |
| `runtime-activity-context.md` | `get_activity_context` returns `ai_access_allowed` and `activity_active`. | It does not state the value after consent is missing or after withdrawal. | Semantic clarification only (PD-6). | Maor and Yehli | Proposed |
| `ai-interaction-records-access.md` | `list_interactions`. | No change needed. Retention after withdrawal and in-flight responses are undecided (PD-9, PD-10). | None proposed. | Maor and Yehli | Not applicable |
| `shared-conventions.md` | Allowed directions and open decisions 1 to 3. | Duplicate protection for withdrawal retries relates to open decision 3. | Cover withdrawal requests in the mechanism chosen for B5. | Maor and Yehli | Proposed |

**Spec 04 (`ai_interaction`).** Its requirements already refuse chat when `activity_active` is false (R3.4) and keep an open decision for requests that overlap the end of an activity (OD-1). A follow-up update by the Spec 04 lead should note withdrawal as a case of that decision. This spec does not modify Spec 04.

**Spec 01 (`experiments`) and Spec 05 (`monitoring`).** Spec 01 would define the content shape and configuration. Spec 05 would consume the participation status. Neither is modified here.

## Open Decisions

The decisions below must be resolved before the stated stage. They are grouped by responsible party. None are independently resolved by this spec.

**Provisional exploratory design may proceed before all decisions are confirmed**, provided assumptions are explicitly identified and documented, per `development-workflow.md`. Final design approval requires all Category A and B blockers marked "Before final design approval" to be resolved.

### Category A — Research-Protocol Decisions

Require confirmation from the research supervisor or research team. A1 to A6 stay provisional until the supervisors confirm them, before final Design of the affected specs.

| ID | Decision | Affected Requirements | Stage |
| --- | --- | --- | --- |
| A1 | Which server-side event represents task presentation (e.g. page load, first interaction, explicit start action, content delivery). Established: the protocol (section 2.4.2) measures total task execution time from task presentation. Unresolved: the server event that represents it and the acceptable offset from actual presentation. A provisional, developer-approved author proposal is recorded below and is not research-approved. | 3.1, 3.18 to 3.21, 5.1, 13.9 | Before final design approval |
| A2 | (a) Which server-side event represents output submission for `completed` (e.g. request receipt, processing, commit). (b) The end event for `timed_out`, `incomplete`, and `failed`. (c) The treatment of elapsed time between a recoverable submission failure and a successful retry. Established: the protocol ends total task execution time at output submission and includes normal AI response waiting time. A provisional, developer-approved author proposal is recorded below for (a) and (c), and for the principle of not fabricating values in (b). It is not research-approved, and the end events in (b) remain with A3 to A6. | 3.2, 3.12, 3.22 to 3.25, 6.3, 7.1 | Before final design approval |
| A3 | Protocol-level definitions of `timed_out`, `incomplete`, and `failed` states: when each applies, whether the protocol permits a timeout before an activity has started, and whether a technical failure may be recorded for an activity that has not started (Requirement 3.7). A provisional, developer-approved author proposal is recorded below and is not research-approved. | 3.7, 7.1, 7.2, 7.14, 7.15 | Before final design approval |
| A4 | Whether and how a participant may recover from, abandon, or be progressed past an activity in `timed_out`, `incomplete`, or `failed` state. A provisional, developer-approved author proposal is recorded below and is not research-approved. | 2.10, 7.8, 7.16, 10.9 | Before final design approval |
| A5 | Whether a late submission received after an activity transitions to `timed_out` or `incomplete` is accepted as a confirmed submission, rejected, or treated differently depending on state. This covers acceptance only; retention of its content is covered by A6. If late submissions can be accepted, the decision must also state whether any transition out of a terminal state is permitted, how a late flag or timing is recorded (`runtime-results-access.md` open decision 4), and how Requirements 6.1, 7.1, and 7.2 are amended. A provisional, developer-approved author proposal is recorded below and is not research-approved. | 6.9, 7.9, 7.17 | Before final design approval |
| A6 | Retention of received output (research and contract decision; any change to `runtime-results-access.md` also needs joint developer approval). To be decided: (a) the precise meaning and scope of "received output"; (b) content from recoverably failed submission attempts; (c) late submissions after terminal transitions; (d) handling of multiple received outputs for one activity; (e) failure of the retention write itself. Retention of content is distinct from acceptance as a confirmed submission. The retention obligation in `runtime-results-access.md` stays in force and is not narrowed or widened here. A provisional, developer-approved author proposal is recorded below and is not research-approved. | 6.7, 6.9, 7.6, 7.7, 7.9, 7.12, 7.13, 7.18, 7.19 | Before final design approval |

### A1 and A2: Author Proposals (Provisional)

The proposals below follow the review practice agreed in the [PR #4 comment](https://github.com/maorliv/ai-digital-divide-research/pull/4#issuecomment-7865005872): the spec author proposes an answer, explains why, and states who decides. Their status is **developer-approved proposal**. The approval was stated by the Spec 03 developer and cannot be verified from repository sources. They are not research-protocol approvals, not accepted decisions, and not authorization to implement. A1 and A2 remain unresolved in the table above until the approvals below are recorded in a future requirements update. The proposed criteria are Requirements 3.18 to 3.25.

**A1. Activity start boundary.**

- Proposed baseline: record `started_at` as a server-side UTC timestamp during the transition of the activity to `in_progress`. The transition occurs after successful authorization, prerequisite validation and task-content retrieval, and before the task content is returned to the participant.
- Included in the measured duration: time spent reading task-specific instructions after the start event.
- Excluded: the general experiment introduction, informed consent, and task-content retrieval that precedes the start event.
- Failure and repetition: if task-content retrieval fails before the start, no successful start is recorded. A refresh, repeated request or retry does not reset `started_at`.
- Nature of the value: a consistent server-side proxy for task presentation. It is not proof that the participant viewed the content.
- Independence: the distinction between the general introduction and task-specific instructions holds whether or not Requirements 12 to 15 are approved (Requirement 3.21).
- Evidence:
  - Research protocol, section 2.4.2 (יעילות, efficiency). Documented research requirement. Literal wording: total execution time runs "מרגע הצגת המשימה ועד להגשת התוצר" (from the presentation of the task until submission of the output), including waiting for model responses. The English rendering is an interpretation.
  - Maor's [PR #4 comment](https://github.com/maorliv/ai-digital-divide-research/pull/4#issuecomment-7865005872), item 1. Review feedback and a developer position, not research approval: timing includes reading the task-specific instructions and excludes the general introduction.
  - Extended draft (a draft, not an approved decision): FR-28 records the start, end, duration and completion status of each task and is assigned a basic V1 implementation. NFR-12 requires time measurement that does not depend only on the participant's clock. NFR-24 requires uniform time-measurement rules according to the protocol.
  - `research-guardrails.md`: authoritative server-side timestamps, with start and end semantics defined in the relevant spec.
  - This spec: Requirements 3.1, 3.5, 3.7, 3.9, 5.1, 5.4 and 9.3 are consistent with the proposal.
- Rationale: the server cannot observe when content is rendered. The proposed event is the last server-side point before the content leaves the server, it is deterministic, and it is identical in every condition. Retrieval latency and retrieval failures fall outside the measured interval, and a failed retrieval never produces a start. The introduction, consent and any break precede the event and are therefore not measured.
- Known limitations: the measured interval can include network delay and client rendering time. A response lost after the transition leaves a recorded start for content the participant did not see. Neither is corrected. Whether the next activity is presented automatically after a confirmed submission or only on a participant request is a design question that is not decided here. It determines whether time between activities, such as a break, is excluded.
- Affected requirements: 3.1, 3.3, 3.18 to 3.21, 5.1, 13.8, 13.9.
- Required approvers: the research supervisor, because this defines a research measurement. Maor and Yehli for the contract implications below. Peer review is mandatory for time measurement (`development-workflow.md`).
- Approval status: developer-approved proposal. Not research-approved. Maor's comment supports the inclusion and exclusion rule only.

**A2. Activity end boundary.**

- Proposed baseline for a completed activity: the end timestamp is the server-side receipt timestamp of the valid submission request that ultimately results in durable confirmation. Persistence completion time and confirmation delivery time are not the boundary. `duration_ms` is computed from the corresponding start and end timestamps and includes AI waiting time.
- Retry after an unconfirmed attempt: the end timestamp is the receipt timestamp of the subsequent valid attempt that is confirmed. The elapsed interval associated with the earlier failure stays in the measured duration. The technical interruption is recorded so that it can be distinguished in analysis.
- Lost confirmation response: if persistence succeeded and the response was lost, an authorized idempotent retry returns the original submission, end timestamp and duration unchanged.
- Interrupted activities: an end timestamp and duration are recorded only when reliably determinable and are never fabricated. Incomplete, failed and timed-out activities, and explicit withdrawal if approved, stay distinguishable.
- Not proposed here: automatic abandonment detection (PD-1), active time-limit enforcement (deferred to V2 under AD-1), the end events of the non-completed states (A3), recovery and progression (A4), late submissions (A5) and partial-output retention (A6). Explicit withdrawal remains conditional on PD-2.
- Evidence:
  - Research protocol, section 2.4.2. Documented research requirement: execution time ends at "להגשת התוצר" (submission of the output). Waiting for model responses is included. The protocol also states that deducting model response time does not necessarily reflect active working time, which is consistent with Requirement 3.10.
  - Extended draft, section 5.5 (a draft, not an approved decision): normal model response time counts as part of execution time. On a technical failure the system saves the existing information and documents the event, the researcher decides how to continue, and no mechanism will stop the clock automatically ("לא יפותח מנגנון לעצירה אוטומטית של השעון"). This supports keeping the interval of the failure in the duration and recording the interruption. The draft assigns the researcher-intervention record (FR-30) to V2.
  - Extended draft NFR-10 (a retry must not execute an action twice) and NFR-12 (server-based measurement).
  - `research-guardrails.md`: server-side timestamps, and a distinction between technical interruption and participant behavior.
  - This spec: Requirements 3.2, 3.3, 3.6, 3.9, 3.10, 3.14, 6.4 and 6.10 are consistent with the proposal.
- Rationale: the protocol measures until the participant submits. Receipt time is the server event closest to that action. Persistence latency depends on server load and confirmation delivery depends on the network, so neither reflects participant behavior. Keeping the failure interval in the duration follows the draft's rule of not adjusting the clock automatically. Recording the interruption lets the researchers decide in analysis how to treat that interval.
- Known limitations: an interruption the server did not observe, such as a request that never reached it, cannot be flagged, and its interval stays in the duration. `submitted_at` (Requirement 6.3) and the end timestamp are proposed to carry the same receipt timestamp. That alignment is part of this proposal and needs the same approvals.
- Affected requirements: 3.2, 3.3, 3.12, 3.22 to 3.25, 6.3, 6.4, 6.10, 7.1.
- Required approvers: the research supervisor, because this defines a research measurement. Maor and Yehli for the contract implications below. Peer review is mandatory for time measurement and for the submission path (`development-workflow.md`). The idempotency mechanism that supports the lost-response case remains B5.
- Approval status: developer-approved proposal. Not research-approved. The sub-decision on the end events of the non-completed states stays unresolved under A3 to A6.

**A1 and A2: proposed downstream changes (not applied).** No contract, release-scope or other-spec document is changed by this record.

- `runtime-results-access.md`: open decision 2 (start and end semantics behind `duration_ms`) would be resolved once A1 and A2 are approved. The technical-interruption record in Requirement 3.23 has no field in the contract, so exposing it to `monitoring` needs a contract extension under joint approval and peer review. It relates to B2.
- `runtime-activity-context.md`: open decision 2 lists start and end semantics. `activity_active` follows the `in_progress` state (Requirement 9.3), so it becomes true at the A1 event. No contract text conflicts with the proposal.
- `shared-conventions.md`: the lost-response case depends on the idempotency mechanism in open decision 3 (B5).
- `docs/release-scope.md`: no conflict found. V1 requires consistent measurement of time, which the proposal supports. The existing alignment need for AD-1 is unchanged.
- Spec 04: no change. AI waiting time stays inside `duration_ms` (Requirement 3.10) and its separate measurement stays with D4.

### A3 to A6: Author Proposals (Provisional)

These proposals follow the same practice and status as the A1 and A2 proposals above. Their status is **developer-approved proposal**, stated by the Spec 03 developer and not verifiable from repository sources. They were approved for documentation and discussion only. They are not research-protocol approvals, not accepted decisions, and not authorization to implement. A3 to A6 remain unresolved in the table above until the approvals below are recorded in a future requirements update. The proposed criteria are Requirements 7.14 to 7.19. The A1 and A2 proposals are unchanged.

**Source evidence (documented requirements and drafts, not changed by these proposals).**

- Research protocol, time-limit paragraph under "מגבלות זמן והשלמת משימות" (within section 2.3.4). Documented research requirement. The limit is shown in the task instructions without a countdown. The participant may submit at any time until the limit. If the task is not completed in time, the system saves the existing product and records the task as not completed in time. Final limits are set after the pilot.
- Research protocol, section 2.4.2. Documented research requirement. On reaching the time limit the partial product, the time and the status are saved, and the task is distinguished from completed tasks.
- Research protocol, section 2.5.1. Documented research requirement. Rules for missing data and technical failures are defined in advance, distinguish a participant not completing a task from a system failure, and do not automatically disqualify partial data.
- Extended draft (a draft, not an approved decision). FR-24 (V2) saves the existing answer and the completion state at submission or at the limit. FR-26 (V2) documents withdrawal according to the ethics protocol. FR-27 (basic V1, autosave V2) saves the final or partial answer at the end, with no edit history. FR-30 (V2) records technical failures and researcher interventions. FR-31 (V2) restores state after a refresh or temporary disconnection without resetting execution time. NFR-06 leaves retention and deletion, including for withdrawn participants, to an ethics-approved policy. NFR-08 requires autosave at intervals of at most 10 seconds. NFR-09 and NFR-10 require that a refresh or disconnection does not lose information already saved and that a retry does not execute an action twice. Section 5.5 states that on a technical failure the system saves existing information and logs the event, the researcher decides how to continue, and the clock is not stopped automatically.
- `contracts/runtime-results-access.md`. Output that `runtime` has received for an activity that ends as incomplete, timed out or technically failed is retained and returned as `partial_output`. It is never discarded, never presented as a confirmed submission and never completed with fabricated values. How partial output reaches `runtime` is deferred beyond V1. Open decision 4 asks whether a submission confirmed after a time limit carries a flag.
- Release scope, AD-1 and PD-1. Baseline safe data handling and submission durability are not deferred. Robust recovery and autosave are V2. Time-limit enforcement is deferred to V2 (AD-1). Automatic abandonment detection is a pending proposal (PD-1).

**A3. Activity states (author recommendation).**

- Proposed baseline: keep the existing state set. A refresh, browser closure or temporary disconnection does not by itself mean abandonment or withdrawal. Recoverable errors stay distinct from terminal technical failures. `timed_out` applies only after the start. A failure before the start produces no start timestamp or duration. Whether to record such a failure remains subject to approval. Explicit withdrawal is separate from the activity states, conditional on PD-2 and PD-8.
- Rationale: protocol section 2.5.1 asks for a distinction between participant non-completion and system failure, and the draft treats withdrawal as its own case. Keeping the state set avoids contract changes.
- Affected requirements: 3.7, 7.1, 7.2, 7.14, 7.15.
- Approvers: the research supervisor for the protocol-level definitions of the states. Maor and Yehli for the state set.

**A4. Recovery and progression (author recommendation).**

- Proposed baseline: restore persisted progress after a refresh or temporary disconnection. Allow retry after a recoverable error without resetting timing or losing saved data. Do not advance past or reopen a non-completed terminal activity. Defer advanced recovery and researcher-intervention mechanisms to V2.
- Rationale: it matches the draft's V2 scope for FR-30 and FR-31, keeps the persisted-state restoration already claimed as the V1 baseline (Requirement 7.11), and leaves the research choice of how a stopped participant continues to the researchers, as section 5.5 of the draft does.
- Affected requirements: 2.9, 2.10, 7.8, 7.16, 10.9.
- Approvers: the research supervisor for the intervention and progression policy. Maor and Yehli for the V1 boundary.

**A5. Late submissions (author recommendation).**

- Proposed baseline: reject a new submission for an activity in a non-completed terminal state. The terminal state does not change. Authorized idempotent retries of an already-confirmed submission remain valid. Retention of the late output belongs to A6. Race handling at the deadline and between concurrent terminal transitions is left to coordinated design and approval.
- Rationale: the protocol saves the existing product and records the task as not completed in time, so a later submission would contradict the recorded status. A rejected request also avoids a late flag (`runtime-results-access.md`, open decision 4).
- Affected requirements: 6.1, 6.9, 7.1, 7.9, 7.17.
- Approvers: the research supervisor. Maor and Yehli for the contract effect. Peer review is mandatory for submission persistence.

**A6. Partial-output retention (author recommendation).**

- Proposed baseline: keep the existing contract obligation. Distinguish server-received content from client-only content. Retain authorized output from failed or late attempts separately from confirmed submissions. Prefer the latest valid output when several versions exist. Never overwrite a confirmed submission or report failed persistence as successful. Keep withdrawal-related retention and deletion under PD-10. Introduce no autosave or advanced recovery in V1.
- Rationale: protocol sections 2.4.2 and 2.5.1 and draft FR-27 require saving a final or partial product without disqualifying partial data. The retention policy and the "latest valid" preference are research and contract choices, so they remain proposals. The contract wording "any output `runtime` has received" is broader than "latest valid", so the preference cannot narrow it without joint approval.
- Affected requirements: 6.7, 6.9, 7.6, 7.7, 7.9, 7.12, 7.13, 7.18, 7.19.
- Approvers: the research supervisor for the retention policy. Maor and Yehli for any change to `runtime-results-access.md`. Peer review is mandatory for research data persistence.

**A3 to A6: proposed downstream changes and remaining conflicts (not applied).** No contract, release-scope or other-spec document is changed by this record.

- `runtime-results-access.md`: the contract has one `partial_output` field. Distinguishing output from failed attempts, late attempts and the latest valid version would need a contract extension under joint approval and peer review. The A5 proposal would make open decision 4 (late-submission flag) unnecessary. The state value sets are defined in this spec (B2, B8).
- `runtime-activity-context.md` and `participant-entry-and-assignment.md`: no change proposed.
- `docs/release-scope.md`: no conflict found. FR-30 and FR-31 recovery details are not listed there, and the alignment need for AD-1 is unchanged.
- Remaining conflict, V1 dead end: with no automatic progression, no reopening and no researcher intervention in V1, a participant stopped at a non-completed terminal activity cannot finish the path. Requirement 15.5 already withholds the closing screen in that case. Whether V1 accepts this, or needs a minimal researcher action, is a scope question for Maor and Yehli and the research supervisor. The same stopped path leaves the late and failed output policy (A5, A6) unresolved. Both go to the supervisors before final Design of the affected specs (`docs/open-decisions.md`, XD-5 and XD-6).
- Remaining conflict, wording: Requirement 7.2 still says it is unresolved whether a timeout may fire before the start. The A3 proposal answers no, but 7.2 stays until approval. PD-8 recommends recording an interrupted activity as `incomplete` with a participation-level withdrawal. That is compatible with A3 only if Requirement 7.1 is clarified, as PD-8 already states.

### Category B — Cross-Module Contract Decisions

Require joint developer approval and, where applicable, an update to the relevant contract. Changes to shared contracts, timing measurement, submission persistence, and shared foundation require mandatory peer review per `development-workflow.md`.

| ID | Decision | Affected Requirements | Relevant Contract | Stage |
| --- | --- | --- | --- | --- |
| B1 | Whether `ParticipantNotFound` from `get_progress` distinguishes an unknown participant from a known participant with no recorded progress. Requires a contract update if the distinction is added. | 8.6 | `runtime-results-access.md` | Before final design approval |
| B2 | Whether `duration_ms` in `get_progress` results should distinguish absent-because-unreliable from absent-because-not-yet-ended. Requires a contract update if the distinction is added. | 8.7 | `runtime-results-access.md` | Before final design approval |
| B3 | Identifier type and format (UUID or integer) for `participant_id`, `activity_id`, `submission_id`, and related ids. Requires peer review; must be resolved before the shared foundation batch. | 1, 6, 8, 11 | `shared-conventions.md` (open decision 1) | Before shared foundation |
| B4 | Whether cross-module service calls share the caller's database transaction or use their own. A database transaction is a candidate implementation approach, not a requirements-level constraint. The decision affects how the exclusivity required of `lock_assignment` and the all-or-nothing confirmation in 6.2 are achieved. Requires peer review. | 1.4, 6.2 | `shared-conventions.md` (open decision 2) | Before shared foundation |
| B5 | Idempotency and concurrency mechanism for submission: how retried client writes avoid duplicates and how concurrent duplicate requests are prevented from both producing a confirmed submission. The idempotency key mechanism and the race-prevention mechanism are a single coordinated design decision. Requires peer review per `development-workflow.md`. | 6.4, 6.6 | `shared-conventions.md` (open decision 3) | Provisional design may proceed with explicit assumptions. Peer review required before final design approval and before implementation of the submission path |
| B6 | Form and lifetime of the participant session credential. This involves `participants` (which issues the credential and owns `identify_participant`) and `runtime` (which uses it for protected requests). Bounded by V1 access-control scope in `release-scope.md`. | 1.1, 1.8 | `participant-entry-and-assignment.md` (open decision 1) | Before provisional design; may proceed with explicit assumption |
| B7 | Release scope of automatic abandonment detection only. The time-limit enforcement and scheduled timeout evaluation portions are resolved by Accepted Decision AD-1. Deferral of automatic abandonment detection beyond V1 is proposed (PD-1) and awaits Maor's confirmation. Requires joint developer confirmation and, with AD-1, a coordinated shared-document update of `docs/release-scope.md` under `development-workflow.md`. | 3.17, 7.10 | `release-scope.md` | Before final design approval |
| B8 | How planned configuration and experienced configuration are represented for activities that have not started (`not_started`) or that failed before start, and how those records are exposed to `monitoring` through `get_progress` (design issue DC1). Not decided here: nullable experienced-configuration fields, separate planned-configuration fields, omission of such records, or another representation. Requires joint developer approval and, if the contract changes, a shared-contract change under `development-workflow.md`. Related to B2. | 4.7, 8.4, 8.5, 11.1, 11.2, 11.5 | `runtime-results-access.md` | Before final design approval |

### Category C — Implementation Decisions Deferred to Design

Do not require external approval but must be resolved before implementation begins.

| ID | Decision | Affected Requirements |
| --- | --- | --- |
| C2 | Boundary between recoverable and terminal technical failure, and the corresponding retry and recovery policy. Coordinate with open decisions A3 and A4. | 6.7, 7.3 |
| C3 | How the Runtime Module handles an unknown or deferred interruption time for `timed_out`, `failed`, and `incomplete` activities (e.g. event detected on reconnect). | 3.2, 3.6, 7.2, 7.4, 7.5 |

### Deferred V2 Design Decisions

These decisions are deferred to V2 by Accepted Decision AD-1. They do not block V1 design approval or V1 implementation.

| ID | Decision | Affected Requirements |
| --- | --- | --- |
| C1 | Mechanism for server-side timeout detection and triggering, including any scheduled evaluation of time limits (no assumed time limit or research protocol rule). Not implemented in V1. | 3.8, 3.13, 3.16, 7.2 |

### Tracked External Dependencies

Decisions owned by other modules that affect this spec's implementation but are not this spec's decisions to make. This spec tracks them to identify what must be resolved before dependent implementation begins.

| ID | Decision | Owned By | Relevant Contract | Impact on This Spec |
| --- | --- | --- | --- | --- |
| D1 | Mechanism behind `definition_ref` (immutable versions, immutability after first assignment, or another). | `experiments` | `experiment-definition-access.md` (open decision 1) | Must be resolved before the shared foundation batch; determines whether the locked-definition guarantee in Requirements 5.3 and 11.2 can be enforced at the data layer. |
| D2 | Shape of task variant content returned by `get_task_variant_content`. | `experiments` | `experiment-definition-access.md` (open decision 3) | Determines how `runtime` delivers content in Requirement 5. |
| D3 | Whether mock chat responses for the AI condition are configured per variant in `experiments` or fixed inside `ai_interaction`. | `experiments` / `ai_interaction` | `experiment-definition-access.md` (open decision 4) | Working direction supported by Yehli: fixed inside `ai_interaction` behind a replaceable source (Spec 04, A-4), so `experiments` stores no mock responses. Final cross-module approval is pending. Affects Full V1 chat delivery in Requirements 4 and 9. |
| D4 | Separate measurement of AI waiting time as a complementary research metric in the full research system: its source, owner, and storage. | `ai_interaction` (Spec 04) | `ai-interaction-records-access.md` | The contract defines message timestamps (`created_at`) only. It does not define AI waiting-time measurement, and this metric is not claimed to be supported by it. `runtime` does not measure it (Requirement 3.11). Coordinate with Spec 04 so that `duration_ms` and any future AI waiting-time record stay consistent. |
| D5 | Participant-facing AI conversation history scoped to the current activity, so that a new activity shows no previous conversation. | `ai_interaction` (Spec 04) | `runtime-activity-context.md`; no contract defines participant-facing chat-history retrieval | `runtime` hosts the chat component, and `ai_interaction` retrieves and scopes the history for the current activity only (Requirements 9.10, 10.16, 10.21 to 10.24, Spec 04 A-5). The history endpoint is a design matter. |
| D6 | Operation that returns welcome, consent and closing content for a `definition_ref`, and its content shape. Proposed (PD-3). | `experiments` (Spec 01) | `experiment-definition-access.md`; no such operation exists today | Requirements 12, 13 and 15 cannot be implemented without it. |
| D7 | Whether the assignment can change between the welcome and consent presentation and `lock_assignment` (PD-4). | `participants` (Spec 02) | `participant-entry-and-assignment.md` | Determines whether renewed consent can be needed before the first activity (Requirement 13). |
| D8 | How `monitoring` consumes participation status including consent and withdrawal (PD-5). | `monitoring` (Spec 05) | `runtime-results-access.md` | Requirement 14.10 depends on the agreed interface. |
| D9 | Treatment of withdrawal in Spec 04's open decision on requests overlapping the end of an activity (PD-9). | `ai_interaction` (Spec 04) | `runtime-activity-context.md` | Affects what happens to an in-flight AI response when a participant withdraws. |

---

## Research Sources and Traceability

### Sources

The developer provided the following sources. An external reviewer directly checked the relevant passages in them. Kiro did not retrieve these documents, and statements about them in this document come from the developer's description. The research decisions referenced here have not received final approval. The exception is the A1 and A2 proposal record under Category A. Kiro retrieved its cited passages directly from the research protocol (modified 2026-12-09 10:40 UTC), the extended draft (modified 2026-12-10 12:28 UTC) and the V1 scope document (modified 2026-12-13 08:38 UTC) while preparing that record. That retrieval is limited to the cited passages and does not verify complete research coverage. The FR and NFR mappings below marked "externally verified", and the NFR table, were checked by the developer's external reviewer against the submitted academic document (modified 2026-12-13), including section 2.10.1. Kiro did not retrieve that document and did not independently verify those mappings.

- Research protocol: [Google document](https://docs.google.com/document/d/1n4kTdmb1PyIYDz2f5mcpGSJffrZ2f7SX88iaIGGWAPc/edit)
- Extended requirements draft: [Google document](https://docs.google.com/document/d/1gTI_1iPGR83H8NAHPTfr0rQYwz9cHD5L6GELOgia3WQ/edit)
- Submitted academic document: [Google document](https://docs.google.com/document/d/18ZaAVA6_HQRMBGYXsH_HMAMuZvjaZc_TF_hP1S2en6k/edit)
- V1 scope and responsibility planning: [Google document](https://docs.google.com/document/d/1Z3KU7QbZ99jTNlQ6EQYIvfEQdB2T5QQeGSbRWC74BO4/edit)

Research semantics taken from the protocol (section 2.4.2) as described by the developer: total task execution time runs from task presentation until output submission, normal AI response waiting time is included, and AI waiting time is intended to be measured separately in the full research system.

### Initial mapping (provisional)

This is a developer-provided mapping, refined with externally verified entries. It is not proof of complete coverage.

| Research requirement | Spec 03 requirement | Note |
| --- | --- | --- |
| FR-16, assignment of a participant to a path | 1.4, 1.5, 11.1 | Coverage: shared with Participants (Spec 02), which owns the assignment. Runtime locks the assignment and uses only the locked values. Externally verified mapping. |
| FR-17, participation states | 2, 7, 8, 14, 15 | Coverage: partial and proposed. Runtime covers per-activity states and, if PD-2 and PD-5 are approved, participation-level consent, completion and withdrawal. The full participation-state set and its owner are not settled (PD-5). Externally verified mapping. |
| FR-19, execution-path progression | 2 | Assigned a basic V1 implementation in the academic document |
| FR-20, explanation of the study and informed consent | 12, 13 | Coverage: proposed Full V1 addition awaiting approval (PD-2), originally V2 in the academic document (section 2.10.1). Externally verified mapping. |
| FR-22, task presentation and submission | 5, 6, 10 | Assigned a basic V1 implementation in the academic document |
| FR-23, condition-dependent AI access | 4, 9, 10 | Assigned to V2 in the academic document (section 2.10.1). V1 planning establishes partial coverage in Full V1 through mocked, condition-dependent AI chat. |
| FR-24, time-limit enforcement | 3, 7 | Assigned to V2 in the academic document. V1 measures execution time with server-side timestamps, and time-limit enforcement and scheduled timeout evaluation are deferred to V2 (AD-1, 3.13). Requirements 3 and 7 retain the activity states and measurement semantics. Automatic abandonment detection is a proposed deferral awaiting confirmation (PD-1, 3.17). |
| FR-25, prevention of access to previous outputs and conversations | 2.4, 2.11, 4, 9.10, 10.15, 10.16, 10.21 to 10.24 | Assigned to V2 in the academic document (section 2.10.1). V1 baseline is activity isolation only, without advanced recovery or additional research features. Conversation-history scoping belongs to Spec 04 (D5). Further review needed. |
| FR-26, participant withdrawal | 14 | Coverage: proposed Full V1 addition awaiting approval (PD-2), originally V2 in the academic document (section 2.10.1). Retention and deletion after withdrawal remain open (PD-10). Externally verified mapping. |
| FR-27, output persistence | 6, 7 | Assigned a basic V1 implementation in the academic document. Autosave is V2. Retention of output from failed and late attempts is a provisional proposal awaiting approval (A6, Requirement 7.18). |
| FR-28, execution-time measurement | 3 | Assigned a basic V1 implementation in the academic document. The start and end boundaries are open decisions (A1, A2) with provisional, developer-approved proposals in Requirements 3.18 to 3.25 that await research approval. Draft NFR-12 and NFR-24 (server-based, uniform time measurement) bear on the same measurement, and NFR-12 is addressed by Requirement 3.5. |
| FR-29, storage of the AI conversation | 9, D4, D5 | Coverage: interface dependency only. The capability is owned by Spec 04 (`ai_interaction`). Runtime provides the activity context. Externally verified mapping. |
| FR-30, documentation of failures and researcher interventions | 3.23, 5.5, 7.13 | Coverage: limited and provisional. Requirement 3.23 is a provisional proposal, and 5.5 and 7.13 cover operational logging of failures. The full capability, including researcher-intervention records, is deferred to V2. Externally verified mapping. |
| FR-31, restoration after interruption | 2.9, 3.9 | Assigned to V2 in the academic document (section 2.10.1). V1 planning establishes partial coverage: persisted-state restoration without resetting progression or timing (7.11). Advanced recovery and autosave remain deferred. |
| FR-32, research data traceability | 11 | Assigned a basic V1 implementation in the academic document |
| Closing screen (proposed Full V1 addition) | 15 | Source: the proposal in [PR #4 comment](https://github.com/maorliv/ai-digital-divide-research/pull/4#issuecomment-7865005872). Proposed only and not approved (PD-2). No research requirement identifier has been verified for it and none is claimed here. |

### NFR traceability (provisional)

Coverage values: baseline, partial, proposed, deferred, cross-cutting, or shared with another module. Mappings are externally verified (see Sources). A mapping is not proof that the requirement is met.

| NFR | Spec 03 coverage | Coverage | Note |
| --- | --- | --- | --- |
| NFR-06, retention and deletion policy | PD-10 | Proposed | Ethics approval is pending. V1 uses synthetic data only. |
| NFR-08, autosave | Not covered | Deferred | Autosave is deferred to V2. |
| NFR-09, no loss of saved information on refresh or disconnection | 6, 7.11 | Baseline | Applies to information already saved. Advanced recovery is deferred. |
| NFR-10, no duplicate execution on retry | 6.4 to 6.6, 6.11 | Baseline | The mechanism is open (B5). |
| NFR-11, correct linkage of data | 11 | Baseline | Runtime-owned portion only. |
| NFR-12, time measurement independent of the participant's clock | 3.4, 3.5 | Baseline | The start and end boundaries are provisional proposals (A1, A2). |
| NFR-17, Hebrew and right-to-left interface | 10.1, 10.2 | Baseline | |
| NFR-18, consistent navigation and instructions | 2, 10.3 | Partial | |
| NFR-19, plain-language messages | 5.4, 10.8 to 10.10, 10.20 | Partial | |
| NFR-20, keyboard access, readability and contrast | 10.11 to 10.13 | Partial | Compliance is unverified. |
| NFR-23, uniform interface across conditions | 4, 10.3 | Baseline | The chat window is the only intended difference. |
| NFR-24, uniform measurement rules | 3, 11 | Provisional | Timing proposals are pending (A1, A2). AI responsibilities are shared with Spec 04. |
| NFR-25, separation of test and research data | Introduction, `research-guardrails.md` | Cross-cutting | Not a Runtime acceptance criterion. |

### Flagged inconsistencies (not resolved here)

- `docs/release-scope.md` now states the deferral of time-limit enforcement and scheduled timeout evaluation to V2 (AD-1) as a working decision in the PR #16 update, which still needs both developers' approval. The deferral of automatic abandonment detection remains a proposal (PD-1, B7).
- The academic document (section 2.10.1) assigns FR-23, FR-25, and FR-31 to V2, while subsequent V1 planning establishes partial V1 coverage of each. `docs/release-scope.md` does not list these requirements by number. The partial-coverage scope needs joint confirmation and, if needed, a `release-scope.md` update.
- FR-31 is mapped to Requirements 2.9 and 3.9, while `docs/release-scope.md` lists robust recovery and autosave for V2. Only persisted-state restoration is claimed as V1 baseline.
- No contract defines participant-facing AI chat-history retrieval (D5).
- `docs/release-scope.md` does not list a welcome screen, informed consent, explicit withdrawal or closing screen for Full V1. Their inclusion needs Maor's approval and a coordinated shared-document update (PD-2).
- Requirements 2.6 and 10.10 already define a completion message. If Requirement 15 is approved, the two must not present contradictory completion messages.
- Requirement 7.1 defines `incomplete` as a participant who ceased participation without a detected timeout or technical failure. Whether that definition covers explicit withdrawal is not decided (PD-8).
- `runtime-results-access.md` raises `ParticipantNotFound` when no progress exists. A participant who withdraws before the first activity may have no progress records (B1, PD-5). The alignment draft settles the known-participant check in Requirement 8.6, pending joint approval.
- Presenting welcome and consent content before `lock_assignment` can show content from a definition the participant is later not locked to (PD-4).
- `runtime-results-access.md` (open decision 2) and `runtime-activity-context.md` (open decision 2) still list the start and end semantics as open, and no contract exposes the technical-interruption record proposed in Requirement 3.23. Alignment is a proposed downstream change under A1 and A2 and is not made here.
