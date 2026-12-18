# Requirements Document

**Status:** Provisional planning baseline for Full V1 (refined after independent review). Not approved for design or implementation. The open decisions under "Open Decisions" are unresolved, the tracked contracts are provisional and not recorded as reviewed in `contract-state.json`, and the research decisions referenced here have not received final approval. Spec 03 (PR #4) is itself a provisional baseline awaiting peer review; statements about it describe its current draft only. Directions listed under "Accepted Directions" are accepted for this baseline and are not final cross-module contract approval.

## Introduction

The AI Interaction module (`ai_interaction`) provides the participant-facing chat capability for activities whose assigned condition permits AI access, and records the conversation as research data. It is owned by Yehli (Spec 04 in `docs/release-scope.md`).

**Release scope.** Minimum V1 contains no AI chat. Full V1 adds a mocked chat interface for the AI condition, persistence and display of the resulting interaction records, and enforcement of no-AI restrictions. This baseline covers Full V1 only. `docs/release-scope.md` is the current V1 working baseline; where it differs from the full academic research plan, this document does not resolve the difference (see "Research Sources and Traceability"). **V1 uses synthetic and demo data only. No real LLM calls and no real participant involvement are authorized in V1** (`release-scope.md`, `research-guardrails.md`).

**Responsibilities.**

- `participants` owns participant identification (`participant-entry-and-assignment.md`).
- `runtime` owns activity state, assigned AI access and task execution timing (`runtime-activity-context.md`).
- `ai_interaction` owns the chat component, chat logic, participant-facing history retrieval, interaction records and their read access for `monitoring` (`ai-interaction-records-access.md`).
- `monitoring` reads interaction records only through that contract and does not collect them.

Contract details are background and are not repeated. Dependency directions follow `shared-conventions.md`: `ai_interaction` calls `runtime` and `participants`, and `monitoring` calls `ai_interaction`. `runtime` does not depend on `ai_interaction` in the backend. No other cross-module dependency is assumed.

Where this document leaves a behavior unresolved, it says so in "Open Decisions". It does not invent research policy, transaction rules or contract changes.

## Glossary

| Term | Definition |
| --- | --- |
| **AI Interaction Module** | The `ai_interaction` backend module and its participant-facing frontend feature. |
| **Runtime Module** | The `runtime` module, authority on activity state and assigned AI access. |
| **Participants Module** | The `participants` module, authority on participant identification. |
| **Monitoring Module** | The `monitoring` module, a read-only consumer of interaction records. |
| **Minimum V1** | The release scope with no AI chat interface (`release-scope.md`). |
| **Full V1** | The release scope that adds the mocked chat interface (`release-scope.md`). |
| **Participant Credential** | The credential a participant client presents on requests after entry. Form and lifetime are open (OD-14). |
| **Activity Context** | The result of `get_activity_context`: `ai_access_allowed` and `activity_active` for a participant and activity. |
| **Assigned AI Access** | Whether the participant's condition for an activity permits AI chat (`ai_access_allowed`). Owned by `runtime`. It describes access, not use. |
| **Chat Available** | The state in which the scope is Full V1, the participant is identified, and the Activity Context for the requested activity has both `ai_access_allowed` true and `activity_active` true. |
| **Chat Unavailable** | Any state that is not Chat Available. Examples: Minimum V1, `ai_access_allowed` false, `activity_active` false, no assignment, unknown activity. |
| **Chat Request** | A participant-facing request to send a message in an activity's conversation. |
| **History Request** | A participant-facing request to read the messages of an activity's conversation. |
| **Unserved Request** | A Chat Request or History Request that receives a Refusal, or whose identification or authorization fails for a technical reason. |
| **Refusal** | A response to an Unserved Request that is not served because identification or authorization failed. It is distinct from a validation error and from a technical failure. |
| **Conversation** | The ordered messages exchanged between one participant and the assistant within one activity. |
| **Participant Message** | A message whose sender is the participant. It is accepted when the request is authorized and valid. |
| **Assistant Message** | A message whose sender is the assistant. It is generated when the Mock Response Source produces it. |
| **Chat Turn** | One Participant Message and the Assistant Message that answers it. |
| **Successful Chat Turn** | A Chat Turn for which an authorized, valid Chat Request led to an Assistant Message being generated and both the Participant Message and the Assistant Message being durably persisted as Interaction Records. It is defined independently of whether the response reached the client. A successful response does not prove that the participant received, displayed or read the content. |
| **Failed Attempt** | An authorized, valid Chat Request that does not result in a Successful Chat Turn. What is persisted for a Failed Attempt is unresolved (OD-2, OD-3). |
| **Logical Request** | One participant intention to send one message, however many times the client submits it. How the module identifies a Logical Request is unresolved (OD-4). |
| **Retry** | A further submission of the same Logical Request, for example after a refresh, a timeout, a technical failure or an Uncertain Outcome. A Retry is not a new message. |
| **New Message** | A message the participant deliberately sends as a new Logical Request, including one whose content is identical to an earlier message. |
| **Uncertain Outcome** | A state in which the client has not received a definitive response to a Chat Request, so the request may or may not have been processed or persisted. |
| **Interaction Record** | One persisted message with `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender`, `content` and `created_at`. |
| **Sequence** | The position of an Interaction Record within the Conversation of one participant and activity. |
| **Recorded AI Use** | Messages persisted as Interaction Records. It is evidence of persisted chat messages, not of exposure or reading, and its completeness for Failed Attempts and refused attempts is unresolved (OD-2, OD-3, OD-6). |
| **Mock Response Source** | The component that supplies synthetic assistant content in V1. No real LLM is behind it. |
| **Server-side Timestamp** | A `timestamptz` UTC timestamp recorded by the server. Client-supplied times are not authoritative. |

## Requirements

---

### Requirement 1: Release-Scoped Chat Availability

**User Story:** As a researcher, I want chat to exist only in Full V1, only for an active activity, and only where the assigned condition permits it, so that no unauthorized AI functionality is exposed and AI use stays optional.

#### Acceptance Criteria

1.1 WHILE operating in Minimum V1 scope, THE AI Interaction Module SHALL NOT expose participant-facing Chat Request or History Request endpoints, regardless of Assigned AI Access.
1.2 WHILE operating in Minimum V1 scope, THE AI Interaction Module SHALL NOT create Interaction Records.
1.3 WHILE operating in Full V1 scope and Chat Available, THE AI Interaction Module SHALL make the chat capability available for the requested activity.
1.4 WHILE operating in Full V1 scope and the Activity Context has `ai_access_allowed` false, THE AI Interaction Module SHALL NOT make the chat capability available for that activity.
1.5 WHILE operating in Full V1 scope and the Activity Context has `activity_active` false, THE AI Interaction Module SHALL NOT make the chat capability available for that activity, even when `ai_access_allowed` is true.
1.6 WHILE Chat Available and a participant has sent no Chat Request, THE AI Interaction Module SHALL NOT require the participant or any other module to send a chat message.

Criterion 1.1 states the observable requirement carried over from Spec 03 R4.2: no chat endpoint is exposed in Minimum V1. In Full V1, a request made while chat is unavailable because identification or authorization failed (invalid credential, AI access not allowed, activity not active, no assignment, unknown activity) is a Refusal under Requirements 2 and 3. A technical failure of identification or authorization is reported as a technical failure and not as a Refusal (2.4, 2.5, 3.6, 3.7). How the release scope is selected (build composition, configuration or another way) is not decided here (C2).

---

### Requirement 2: Participant Identification

**User Story:** As a researcher, I want every chat request tied to a server-verified participant, so that records cannot be attributed to the wrong participant.

#### Acceptance Criteria

2.1 WHEN a Chat Request or History Request is received, THE AI Interaction Module SHALL identify the participant by calling `identify_participant` on the Participants Module with the Participant Credential from the request.
2.2 THE AI Interaction Module SHALL NOT use a participant identifier supplied by the client in a request body, path or query as the identity for authorization or for record linkage.
2.3 IF `identify_participant` raises `InvalidCredential`, THEN THE AI Interaction Module SHALL issue a Refusal.
2.4 IF `identify_participant` fails for a technical reason, THEN THE AI Interaction Module SHALL NOT serve the request.
2.5 IF `identify_participant` fails for a technical reason, THEN THE AI Interaction Module SHALL report a technical failure that is distinguishable from a Refusal.

---

### Requirement 3: Per-Request Server-Side Authorization

**User Story:** As a researcher, I want the server to check the assigned condition and activity state on every request, so that no-AI conditions never receive AI assistance and chat is never used outside an active activity.

#### Acceptance Criteria

3.1 WHEN a participant has been successfully identified for a Chat Request or History Request, THE AI Interaction Module SHALL obtain the Activity Context from the Runtime Module for the identified `participant_id` and the requested `activity_id` before serving the request.
3.2 THE AI Interaction Module SHALL base each authorization decision only on the Activity Context obtained for that request, and SHALL NOT substitute a cached or earlier result, a retry-recognition result or a client-supplied permission or state indicator.
3.3 IF the Activity Context has `ai_access_allowed` false, THEN THE AI Interaction Module SHALL issue a Refusal.
3.4 IF the Activity Context has `activity_active` false, THEN THE AI Interaction Module SHALL issue a Refusal.
3.5 IF `get_activity_context` raises `NotAssigned` or `ActivityNotFound`, THEN THE AI Interaction Module SHALL issue a Refusal.
3.6 IF `get_activity_context` fails for a technical reason, THEN THE AI Interaction Module SHALL NOT serve the request.
3.7 IF `get_activity_context` fails for a technical reason, THEN THE AI Interaction Module SHALL report a technical failure that is distinguishable from a Refusal.
3.8 WHEN a request is an Unserved Request, THE AI Interaction Module SHALL NOT call the Mock Response Source and SHALL NOT return conversation content.
3.9 WHEN a request is an Unserved Request, THE AI Interaction Module SHALL NOT create an Interaction Record. This follows the provisional decision in `runtime-activity-context.md`. Research-specific recording of refused attempts is unresolved (OD-6).
3.10 THE AI Interaction Module SHALL NOT expose internal identifiers or research content in a Refusal.
3.11 THE AI Interaction Module SHALL give a Refusal a response that the client can distinguish from a validation error and from a technical failure.

---

### Requirement 4: Sending Messages and Receiving Mocked Responses

**User Story:** As a participant, I want to send messages and receive replies in the chat for my activity, over several turns, so that I can use the AI assistance my condition allows.

#### Acceptance Criteria

4.1 WHEN an authorized and valid Chat Request is received that is not a Retry of a Logical Request that already resulted in a Successful Chat Turn, THE AI Interaction Module SHALL attempt to obtain an Assistant Message from the Mock Response Source.
4.2 WHEN the Mock Response Source has produced an Assistant Message for a Chat Request that is authorized and valid under Requirements 3 and 5, and both the Participant Message and the Assistant Message have been durably persisted, THE AI Interaction Module SHALL return a successful response containing both messages in Conversation order.
4.3 WHEN a Successful Chat Turn occurs in an activity that already has recorded messages, THE AI Interaction Module SHALL append the turn after the existing messages of that Conversation.
4.4 THE AI Interaction Module SHALL return in a successful response exactly the assistant content that it persists for that response.
4.5 IF response generation or persistence does not complete for an authorized and valid Chat Request, THEN THE AI Interaction Module SHALL NOT return a successful response and SHALL handle the Failed Attempt under Requirement 8.

An authorized and valid request does not guarantee success. Whether and how a Failed Attempt leaves records is unresolved (OD-2, OD-3). Whether authorization is evaluated only at receipt or again before persistence or return, for a request that overlaps activity completion or progression, is unresolved (OD-1) and is not decided by 4.2 or 7.1.

---

### Requirement 5: Input Validation

**User Story:** As a participant, I want invalid messages rejected with a clear reason, so that I can correct them without losing my place.

#### Acceptance Criteria

5.1 IF the message content of a Chat Request is empty or contains only whitespace, THEN THE AI Interaction Module SHALL reject the request as a validation error.
5.2 IF the message content of a Chat Request exceeds the maximum length, THEN THE AI Interaction Module SHALL reject the request as a validation error. The maximum length is a design decision (C1).
5.3 IF a Chat Request or History Request is missing a required field or contains a field of the wrong type, THEN THE AI Interaction Module SHALL reject the request using the validation error shape defined in `tech.md`.
5.4 WHEN a request is rejected as a validation error, THE AI Interaction Module SHALL NOT call the Mock Response Source and SHALL NOT create an Interaction Record.
5.5 IF a request fails identification or authorization, THEN THE AI Interaction Module SHALL NOT include activity-specific information or conversation content in the response, whether or not the request also contains validation errors.

The participant's frontend keeps rejected input so that it can be corrected (14.18). The server is not required to return the rejected content.

---

### Requirement 6: Activity-Scoped History and Isolation

**User Story:** As a researcher, I want each activity's conversation kept separate, so that a participant never sees or builds on another activity's or another participant's conversation.

#### Acceptance Criteria

6.1 WHEN an authorized History Request is received, THE AI Interaction Module SHALL return the messages of the Conversation of the identified participant and the requested activity, ordered by `sequence`.
6.2 THE AI Interaction Module SHALL NOT include in any response to a Chat Request or History Request a message that belongs to a different activity or a different participant than the identified participant and requested activity, including when the request is made directly to the server with a substituted `activity_id`.
6.3 THE AI Interaction Module SHALL NOT supply messages from a different activity or a different participant to the Mock Response Source.
6.4 WHEN an authorized History Request is received for an activity with no recorded messages, THE AI Interaction Module SHALL return an empty list and SHALL NOT treat this as an error.
6.5 THE AI Interaction Module SHALL NOT return participant-facing conversation content for any activity other than the identified participant's current, active, AI-authorized activity, so that a new activity presents no messages from any earlier activity.

Criteria 6.2, 6.3 and 6.5 apply to participant requests and do not depend on how OD-11 (history endpoint and frontend composition) is resolved. They do not restrict authorized Monitoring access to historical records under Requirement 12.

---

### Requirement 7: Durable Recording of Interaction Records

**User Story:** As a researcher, I want every exchanged message recorded exactly and durably with server timestamps, so that recorded AI use can be analyzed later.

#### Acceptance Criteria

7.1 WHEN the Mock Response Source has produced an Assistant Message for an authorized and valid Chat Request, THE AI Interaction Module SHALL persist the Participant Message and the Assistant Message as Interaction Records, each containing `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender`, `content` and `created_at`. Persistence order and atomicity are unresolved (OD-3), as is the treatment of a request that overlaps activity completion (OD-1).
7.2 THE AI Interaction Module SHALL store message content exactly as supplied by the participant or produced by the Mock Response Source, without trimming, normalization or other alteration, including Hebrew text and whitespace.
7.3 THE AI Interaction Module SHALL set `created_at` to a Server-side Timestamp stored as timezone-aware UTC and SHALL NOT use client-supplied times for any research measurement.
7.4 THE AI Interaction Module SHALL assign each Interaction Record a `sequence` that is unique within the Conversation of its participant and activity and whose ascending order reproduces the Conversation order: each Participant Message precedes its Assistant Message, and earlier turns precede later turns. Insertion order is not assumed to be sufficient (OD-5).
7.5 THE AI Interaction Module SHALL link each Interaction Record to its participant and activity by `participant_id` and `activity_id` only, without copying runtime or participant data into the record.
7.6 THE AI Interaction Module SHALL NOT expose any participant-facing or cross-module operation that modifies or deletes a persisted Interaction Record.
7.7 THE AI Interaction Module SHALL NOT return an Assistant Message in a successful response unless its Interaction Record has been durably persisted.
7.8 THE AI Interaction Module SHALL retain each persisted Interaction Record unchanged, independent of the later state of the activity, except under a data-retention or correction procedure that has been approved separately. No such procedure is defined or implemented in V1.

---

### Requirement 8: Failure Handling and Preservation of Saved Records

**User Story:** As a researcher, I want failures reported honestly and saved records preserved, so that no data is lost or fabricated.

#### Acceptance Criteria

8.1 IF the Mock Response Source fails to produce an Assistant Message, THEN THE AI Interaction Module SHALL report a technical failure and SHALL NOT return a successful response.
8.2 IF persisting an Interaction Record fails, THEN THE AI Interaction Module SHALL report a technical failure and SHALL NOT report that record as saved or, for an Assistant Message, return it in a successful response.
8.3 IF any failure occurs after an Interaction Record has been persisted, THEN THE AI Interaction Module SHALL NOT delete or modify that record as a consequence of the failure.
8.4 THE AI Interaction Module SHALL give a technical failure response that the client can distinguish from a Refusal and from a validation error.
8.5 THE AI Interaction Module SHALL NOT expose internal identifiers, stack traces or other participants' content in a technical failure response.
8.6 WHEN the AI Interaction Module reports a technical failure, THE AI Interaction Module SHALL write an operational log entry.

Treatment of requests that overlap the end or progression of the activity (OD-1), persistence for Failed Attempts and recovery (OD-2, OD-3) and research-specific failure recording (OD-6, OD-8) are unresolved and are not assumed by these criteria.

---

### Requirement 9: Retries and Duplicate Prevention

**User Story:** As a researcher, I want a retried or repeated request not to create duplicate records, so that recorded AI use is not inflated, and I want retries never to bypass condition enforcement.

#### Acceptance Criteria

9.1 THE AI Interaction Module SHALL create at most one Participant Message record and at most one Assistant Message record for one Logical Request, regardless of how many times it is submitted.
9.2 WHEN a Retry is received, THE AI Interaction Module SHALL apply identification and authorization under Requirements 2 and 3 before returning any content or creating any record.
9.3 IF a Retry fails identification or authorization, THEN THE AI Interaction Module SHALL issue a Refusal or report a technical failure as defined in Requirements 2 and 3.
9.4 IF a Retry fails identification or authorization, THEN THE AI Interaction Module SHALL NOT return the original response or any conversation content, and SHALL NOT create an Interaction Record.
9.5 WHEN an authorized Retry is received for a Logical Request that resulted in a Successful Chat Turn, THE AI Interaction Module SHALL return the original messages unchanged and SHALL NOT generate a new Assistant Message.
9.6 WHEN a participant sends a New Message whose content is identical to an earlier message, THE AI Interaction Module SHALL treat it as a new Logical Request and SHALL NOT treat it as a duplicate solely because the content is identical.
9.7 WHEN a Retry follows a technical failure or an Uncertain Outcome, THE AI Interaction Module SHALL NOT assume that the original request was not persisted, and SHALL NOT create a duplicate record for any message that is already persisted.
9.8 WHEN a History Request is received, whether from a page refresh or otherwise, THE AI Interaction Module SHALL NOT create any Interaction Record.

Duplicate prevention (9.1, 9.7) is a required invariant. The retry-identification mechanism, including how a Retry is told apart from a New Message with identical content, is unresolved (OD-4) and must be approved before the chat path is implemented. A Retry never requires the participant to create a new message. What a Retry returns after a Failed Attempt or Uncertain Outcome, and whether a partially persisted turn is completed or reported, depend on OD-2, OD-3 and OD-4 and are not decided here. One Successful Chat Turn creates two records, a Participant Message and an Assistant Message. That is not duplication.

---

### Requirement 10: Non-Blocking Task Work During Response Waiting

**User Story:** As a participant, I want to keep working on my task while the assistant is responding, so that waiting for the chat does not block my work.

#### Acceptance Criteria

10.1 WHILE a Chat Request is awaiting its response, THE AI Interaction Module SHALL NOT prevent or delay Runtime Module operations for the participant, including output editing and submission.
10.2 WHILE a Chat Request is awaiting its response, THE AI Interaction Module's frontend SHALL show a pending indicator.
10.3 WHILE a Chat Request is awaiting its response, THE AI Interaction Module's frontend SHALL NOT disable task output editing or submission controls owned by the Runtime Module.
10.4 THE AI Interaction Module SHALL NOT modify activity state, submission data or timing owned by the Runtime Module.
10.5 THE AI Interaction Module SHALL NOT adjust activity duration for AI response waiting time. Total task execution time includes normal AI waiting time as measured by the Runtime Module.

How a request that overlaps submission or activity end is treated is unresolved (OD-1). Separate AI waiting-time measurement is unresolved (OD-10).

---

### Requirement 11: Mock Response Source Separation

**User Story:** As a developer, I want the mock response source separated from chat logic and storage, so that a real LLM can be introduced later without changes to unrelated modules.

#### Acceptance Criteria

11.1 THE AI Interaction Module SHALL obtain every assistant response through the Mock Response Source, which SHALL be separate from request authorization, Conversation handling and persistence.
11.2 THE AI Interaction Module SHALL NOT call any real LLM provider or other external AI service in V1.
11.3 THE AI Interaction Module SHALL NOT transmit participant message content to any external service.
11.4 THE Mock Response Source SHALL produce only synthetic content that is not derived from real participant data.
11.5 THE AI Interaction Module SHALL keep the shape of Interaction Records and of the records access operation independent of how the assistant response is produced.
11.6 IF the Mock Response Source fails to produce a response, THEN THE AI Interaction Module SHALL NOT fabricate content or substitute a response from a different source.

Where mock responses are configured is unresolved (OD-9).

---

### Requirement 12: Interaction Records Access for Monitoring

**User Story:** As the monitoring module, I want to read recorded interactions through the agreed interface, so that researchers can review recorded AI use without monitoring collecting it.

#### Acceptance Criteria

12.1 WHERE operating in Full V1 scope, THE AI Interaction Module SHALL expose `list_interactions` as defined in `ai-interaction-records-access.md`, accepting `participant_id` and an optional `activity_id`.
12.2 WHEN `list_interactions` is called, THE AI Interaction Module SHALL return, per message, `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender`, `content` and `created_at`, ordered by `sequence` within each activity.
12.3 THE AI Interaction Module SHALL return message content in `list_interactions` exactly as persisted.
12.4 WHEN `list_interactions` is called with an `activity_id`, THE AI Interaction Module SHALL return only the messages of that participant and activity.
12.5 WHEN `list_interactions` is called for a participant or activity with no recorded messages, or with an unknown id, THE AI Interaction Module SHALL return an empty list and SHALL NOT treat this as an error.
12.6 WHEN `list_interactions` is called, THE AI Interaction Module SHALL NOT modify any persisted data.
12.7 THE AI Interaction Module SHALL return DTOs only from `list_interactions` and SHALL NOT grant the Monitoring Module access to its tables or ORM objects.
12.8 THE AI Interaction Module SHALL NOT make `list_interactions` reachable by participant requests.
12.9 THE AI Interaction Module SHALL NOT import or call the Monitoring Module.
12.10 WHEN `list_interactions` is called, THE AI Interaction Module SHALL return recorded history independently of the participant's current activity state and Assigned AI Access.

Researcher authorization for viewing records is a Monitoring concern and production access control is deferred (`release-scope.md`). Ordering across activities and pagination are unresolved (OD-12).

---

### Requirement 13: Module Boundaries and Assigned Versus Recorded Use

**User Story:** As a researcher, I want assigned access and recorded use kept distinct and traceable, so that the study can separate what participants were allowed from what was recorded.

#### Acceptance Criteria

13.1 THE AI Interaction Module SHALL access participant and activity information only through the operations in `participant-entry-and-assignment.md` and `runtime-activity-context.md`, and SHALL NOT query or write the tables of any other module.
13.2 THE AI Interaction Module SHALL NOT store the assigned condition or Assigned AI Access in Interaction Records.
13.3 THE AI Interaction Module SHALL NOT include in Interaction Records or in `list_interactions` results any field that states or implies that the participant received, displayed or read an Assistant Message.
13.4 THE AI Interaction Module SHALL record `participant_id` and `activity_id` in each Interaction Record so that the Monitoring Module can join the record to Runtime results for the same participant and activity.

Accepted participant messages, generated assistant messages, persisted records and returned responses are distinct stages (see Glossary). An Interaction Record shows only that a message was persisted. Which stages are persisted for a Failed Attempt is unresolved (OD-2, OD-3). Direct linkage of records to a submission is unresolved (OD-7).

---

### Requirement 14: Participant-Facing Chat Interface

**User Story:** As a participant in an AI condition, I want a clear Hebrew chat panel inside my activity, so that I can use the assistant if I choose to, without confusion.

#### Acceptance Criteria

14.1 WHILE Chat Available, THE AI Interaction Module's frontend SHALL provide the chat interface for the participant's current activity.
14.2 THE AI Interaction Module's frontend SHALL follow the shared UI standards in `ui-ux-guidelines.md` and `tech.md` for language, right-to-left layout, theme, typography and component use.
14.3 WHILE the participant's current activity has `ai_access_allowed` false, THE AI Interaction Module's frontend SHALL NOT render the chat interface or any element that reveals the existence of an AI chat feature.
14.4 WHILE the participant's current activity is not active, THE AI Interaction Module's frontend SHALL NOT display a chat input or conversation content.
14.5 WHEN a participant sends a message, THE AI Interaction Module's frontend SHALL display a pending state until the response or an error is received.
14.6 THE AI Interaction Module's frontend SHALL NOT indicate that a message was saved or answered before receiving server confirmation.
14.7 WHEN the server returns a successful response, THE AI Interaction Module's frontend SHALL, subject to 14.14 and 14.15, display the Assistant Message in Conversation order after the Participant Message.
14.8 WHEN a participant loads or refreshes the activity view while History Requests are authorized, THE AI Interaction Module's frontend SHALL, subject to 14.14 and 14.15, display the persisted Conversation of that activity only.
14.9 IF a Chat Request returns a validation error, Refusal or technical failure, THEN THE AI Interaction Module's frontend SHALL show an understandable Hebrew message that does not expose internal identifiers, raw research content or technical details.
14.10 IF a Chat Request returns a Refusal, THEN THE AI Interaction Module's frontend SHALL NOT keep the chat input enabled for that activity or offer a retry that bypasses authorization.
14.11 WHEN a participant retries a message after a technical failure or an Uncertain Outcome, THE AI Interaction Module's frontend SHALL submit it as a Retry of the same Logical Request, subject to identification and authorization under Requirements 2 and 3, and SHALL NOT submit it as a New Message.
14.12 THE AI Interaction Module's frontend SHALL meet the accessibility targets in `ui-ux-guidelines.md`. These are implementation targets and compliance has not been verified.
14.13 THE AI Interaction Module's frontend SHALL NOT introduce any difference in the participant interface between conditions other than the presence of the chat interface.
14.14 WHEN a chat or history response arrives after the participant has moved to a different activity than the one the request was made for, THE AI Interaction Module's frontend SHALL NOT display its content.
14.15 WHEN a chat or history response arrives after the frontend has learned that the participant no longer has authorized chat access for that activity, THE AI Interaction Module's frontend SHALL NOT display its content.
14.16 THE AI Interaction Module's frontend SHALL display each persisted message at most once, including after a history refresh and when original messages are returned through an authorized Retry.
14.17 WHEN a participant sends a corrected message after a validation error, THE AI Interaction Module's frontend SHALL submit it as a New Message subject to identification and authorization under Requirements 2 and 3.

14.18 WHEN a Chat Request is rejected as a validation error, THE AI Interaction Module's frontend SHALL keep the entered text in the input in the client only, so that the participant can correct it, and SHALL NOT display it as a sent message.

How the chat component is composed into the Runtime activity view is unresolved (OD-11). Criteria 14.14 and 14.15 govern display only. What the server persists for a request that overlaps activity completion is unresolved (OD-1).

---

### Requirement 15: Privacy and Operational Logging

**User Story:** As a researcher, I want minimal identifiers and clean logs, so that research content and identities are not exposed.

#### Acceptance Criteria

15.1 THE AI Interaction Module SHALL persist only the authorized `participant_id` as structured participant-identifying metadata and SHALL NOT collect or store any additional structured identifying metadata about the participant, such as name, contact details or device identifiers.
15.2 THE AI Interaction Module SHALL NOT derive or store structured identifying attributes from message content.
15.3 THE AI Interaction Module SHALL NOT write message content, Participant Credentials or personal data to operational logs.

Message content is raw research content and is preserved exactly as required by 7.2. It is not structured identifying metadata, and the module does not detect or remove personal data inside it. V1 remains restricted to synthetic and demo data.

---

## Accepted Directions

These directions are accepted for this provisional baseline only. They are not final cross-module contract approval and do not change any contract.

- **A-1.** Assistant content is durably persisted before it is returned as a successful response (7.7). This does not prove that the participant received or read the content.
- **A-2.** Participant-facing history is restricted to the identified participant's current, active, AI-authorized activity in Full V1 (6.5). "Current" and "active" are determined by the Runtime Module through `activity_active`.
- **A-3.** Authorized Monitoring access to historical records does not depend on the participant's current activity state (12.10).

## Proposed Responsibility Split (OD-11)

This is a proposed clarification for joint review. It is not an approved modification of Spec 03 or of any shared contract.

| Party | Proposed responsibility |
| --- | --- |
| Runtime | The activity view, activity state, and the decision whether chat belongs in that view. |
| AI Interaction | The chat component, chat behavior, participant-facing history retrieval, and server-side checks. |
| Monitoring | Consumes recorded interactions through `list_interactions`. |

No backend dependency from Runtime to AI Interaction is introduced. The frontend mechanism by which the Runtime activity view hosts the chat component is unresolved (OD-11). Spec 03 R4.4, R10.5 and R10.16 currently describe Runtime as exposing, rendering and requesting chat content, and would need alignment.

## Open Decisions

None of these is resolved by this document. Decisions that change a shared contract need both developers' approval and mandatory peer review (`development-workflow.md`). Provisional design may proceed with explicit assumptions.

### Category A: Research-Protocol Decisions

| ID | Decision | Affected requirements | Alternatives (none decided) |
| --- | --- | --- | --- |
| OD-1 | Treatment of a Chat Request that overlaps activity completion or progression: a request authorized just before the activity ends, an Assistant Message produced after it ends, and a submission made while a response is pending. Depends on Spec 03 A2 (end event) and A5 (late submission). | 3.4, 7.7, 10.1 | Reject at record time if inactive; record the in-flight exchange if authorized at receipt; record the Participant Message and discard or mark the response. |
| OD-2 | Persistence and recovery for a Failed Attempt: what is stored, what is shown, and whether the participant may resend. | 4.5, 8.1, 8.2, 13 | Store nothing for the failed turn; keep the Participant Message without response; record a failure marker (needs OD-8). |
| OD-6 | Research-specific recording of refused attempts and failed attempts for analysis. The contract proposes that a refusal is not stored as an AI interaction, and Spec 03 does not address it. | 3.9 | Not recorded; recorded separately from Interaction Records by `ai_interaction`; recorded by `runtime`. |
| OD-10 | Separate measurement of AI waiting time as a research metric: source, owner, storage, and whether simulated mock latency counts (Spec 03 D4). The contract carries `created_at` only. | 10.5 | Derive later from message timestamps; add dedicated fields to records; assign to another module. |
| OD-15 | Release-scope confirmation of partial V1 coverage of FR-23, FR-25 and FR-29, which the academic document assigns to later releases (as reported by Spec 03 for FR-23 and FR-25). | 1, 6, 7 | Confirm coverage as stated in `release-scope.md`; update `release-scope.md`. |

### Category B: Cross-Module Contract Decisions

| ID | Decision | Affected requirements | Relevant contract or source |
| --- | --- | --- | --- |
| OD-3 | Persistence order and atomicity of a Participant Message and its Assistant Message, and whether an accepted Participant Message remains recorded when no response is produced. Depends on whether service calls share a transaction. | 4.5, 7.1, 8.2 | `shared-conventions.md` open decision 2 |
| OD-4 | Retry-identification mechanism for Chat Requests (for example a client-supplied request key) that tells a Retry from a New Message with identical content, and what a Retry returns after a Failed Attempt or Uncertain Outcome. The duplicate-prevention invariant itself (9.1, 9.7) is required. The mechanism may need a request field that no contract defines. | 9, 14.11 | `shared-conventions.md` open decision 3 |
| OD-5 | Whether a participant may have more than one Chat Request in flight, and how `sequence` is assigned and ordered under concurrency. | 7.4 | `ai-interaction-records-access.md` |
| OD-7 | Whether records link directly to a submission or only through `activity_id`. The contract proposes `activity_id` only. | 13.4 | `ai-interaction-records-access.md` open decision 2 |
| OD-8 | How a technical failure is reported to researchers. The record `sender` values are only participant and assistant, so a failure marker would change the contract. | 8.6 | `ai-interaction-records-access.md` |
| OD-9 | Where mock responses are configured (Spec 03 D3). Alternatives for joint review: (a) fixed inside `ai_interaction`; (b) configured in `experiments` and delivered through an additional field of an existing contract that `ai_interaction` already consumes, for example the Runtime activity context, which would be a contract change but no new dependency direction; (c) configured in `experiments` and read through a new `experiments` operation, which would add a direction not listed in `shared-conventions.md`. All alternatives remain open for joint review. None is assumed or selected. | 11.1, 11.4 | `experiment-definition-access.md` open decision 4 |
| OD-11 | Frontend composition boundaries between Runtime and AI Interaction, and the participant-facing history endpoint (Spec 03 D5). No contract defines them. See "Proposed Responsibility Split". | 6.1, 14.1, 14.8, 10.3 | Spec 03 draft; no contract |
| OD-12 | Ordering across activities and pagination for `list_interactions`, and size limits for participant-facing history. | 12.2 | `ai-interaction-records-access.md` |
| OD-14 | Form and lifetime of the Participant Credential (Spec 03 B6). | 2.1 | `participant-entry-and-assignment.md` open decision 1 |

### Category C: Implementation Decisions Deferred to Design

| ID | Decision | Affected requirements |
| --- | --- | --- |
| C1 | Maximum length of a single message and any further per-message validation limits. No limit on the number of conversation turns is required or approved. | 5.2 |
| C2 | How the release scope is selected so that chat endpoints are not exposed in Minimum V1. This document does not require a dual-mode configuration. | 1.1, 1.2 |
| C3 | Whether the Mock Response Source returns fixed, rule-based or message-dependent content, and whether it simulates latency. Must not weaken 11.4. | 4.1, 11.1 |

## External Dependencies

| Dependency | Provider | Used for | Status |
| --- | --- | --- | --- |
| `identify_participant` | `participants` | Requirement 2 | Provisional contract |
| `get_activity_context` | `runtime` | Requirement 3 | Provisional contract |
| `list_interactions` consumer | `monitoring` | Requirement 12 | Provisional contract, owned by this spec |
| Identifier type (`shared-conventions.md` open decision 1) | Joint | Requirements 7, 12 | Open |
| Service-call transaction sharing | Joint | OD-3 | Open |
| Spec 03 draft decisions D3, D4, D5, A2, A5, B6 | Spec 03 | OD-1, OD-9, OD-10, OD-11, OD-14 | Provisional, PR #4 awaiting review |

`experiment-definition-access.md` and `runtime-results-access.md` are not tracked by this spec's `contract-state.json`. Possible effects of OD-9 alternatives, none selected:

- **(a)** No contract change.
- **(b)** May require changing an already tracked contract owned by `runtime` (`runtime-activity-context.md`). It would make this spec stale until reviewed again, but would not necessarily change this spec's tracked contract set.
- **(c)** Would introduce a new dependency direction in `shared-conventions.md` and an additional tracked contract (`experiment-definition-access.md`).

## Research Sources and Traceability

### Sources

The developer reviewed the research documents in Google Drive externally with ChatGPT. Kiro received the relevant source context from the developer and did not access the documents directly. Statements about them in this document come from that context and from the Spec 03 draft. The research decisions referenced here have not received final approval.

- V1 scope, responsibilities and methodology: [Google document](https://docs.google.com/document/d/1Z3KU7QbZ99jTNlQ6EQYIvfEQdB2T5QQeGSbRWC74BO4/edit)
- Research protocol: [Google document](https://docs.google.com/document/d/1n4kTdmb1PyIYDz2f5mcpGSJffrZ2f7SX88iaIGGWAPc/edit)
- Extended research requirements draft: [Google document](https://docs.google.com/document/d/1gTI_1iPGR83H8NAHPTfr0rQYwz9cHD5L6GELOgia3WQ/edit)

Protocol semantics as described to Kiro: AI assistance is optional in permitted tasks, previous task conversations are not accessible, actual interaction records are preserved for later analysis, and total task execution time includes normal AI response waiting time.

The repository `docs/release-scope.md` is the current V1 working baseline. Differences from the full academic research plan are listed below and are not resolved here.

### Mapping of source requirements to V1 coverage

This mapping is provisional and is not proof of complete coverage. "Full V1 coverage" is partial coverage of the complete research-system requirement.

| Source requirement | Covered by | Full V1 coverage (partial) | Deferred or unresolved for the complete research system |
| --- | --- | --- | --- |
| FR-23 conditional chat access | 1, 3, 14.1, 14.3, 14.4 | Server-enforced availability from Runtime context for mocked chat only | Real AI assistance and protocol-specific access (V2); OD-15 |
| FR-25 isolation from previous activities | 3, 6 | Activity-scoped history and responses, including direct requests | Advanced recovery; OD-11, OD-15 |
| FR-29 conversation records | 7, 12 | Exact content, sender, order, server time, participant and activity linkage, read access for Monitoring | Prepared-content identification, response timing and model configuration are deferred or unresolved (OD-10, OD-15); provenance fields (real AI, V2) |
| FR-32 linkage, assigned access versus recorded use | 13, 12.2 | Linkage by `participant_id` and `activity_id`; no condition in records | OD-7 direct submission link |
| FR-10 standardized rental-contract scenario | none | None | Deferred, with deliberately flawed answers (`release-scope.md`) |
| FR-14 model selection | none | None | Deferred; no model is selected and none is used in V1 |
| FR-43 data export | none | None | Deferred. Export is separate from FR-29 and is not part of this spec |
| NFR-02 server-side enforcement | 2, 3 | Identification and authorization on every request | Production authentication (V2) |
| NFR-09 durability | 7, 8 | Assistant content persisted before a successful response | Advanced recovery; OD-2, OD-3 |
| NFR-10 duplicate prevention | 9, 14.16 | Required behavioral invariant for retries, refreshes and uncertain outcomes | Mechanism and retry outcomes (OD-4, OD-2, OD-3) |
| NFR-11 data consistency | 7.4, 7.7, 8.3 | Ordered records; saved records preserved | Atomicity (OD-3); concurrency (OD-5) |
| NFR-15 non-blocking task editing | 10, 14.14, 14.15 | No blocking of Runtime operations; pending indicator; no stale display | Frontend composition (OD-11); overlap with completion (OD-1) |
| NFR-19 clear errors | 3.10, 3.11, 5, 8.4, 8.5, 14.9 | Distinct categories with Hebrew messages | Failure reporting to researchers (OD-8) |
| NFR-23 consistent participant interface | 14.2, 14.13 | Shared standards; no other condition differences | Composition (OD-11) |
| NFR-27 AI-provider separation | 11 | Separate mock source, no provider calls | Real provider (V2) |
| Separate AI waiting-time measurement | 10.5 | Not measured separately | OD-10, needs coordination with Spec 03 D4 |

### Flagged inconsistencies and conflicts

- **Chat ownership.** Spec 03 R4.4, R10.5 and R10.16 have the Runtime Module expose, render and request chat content. The proposed split assigns the chat component and history retrieval to this module (OD-11).
- **Endpoint exposure in Minimum V1.** Spec 03 R4.2 forbids any chat backend endpoint in Minimum V1, and those endpoints belong to this module. Requirement 1.1 adopts the observable requirement without fixing how scope is selected (C2).
- **History retrieval.** No contract defines participant-facing history retrieval (Spec 03 D5, OD-11).
- **Release scope.** The academic document assigns FR-23 and FR-25 to V2, as reported by Spec 03, while `release-scope.md` includes mocked chat and no-AI enforcement in Full V1 (OD-15).
- **Refused attempts.** The contract says a refusal is not stored, while its own open decision leaves recording to a research-protocol decision (OD-6).
- **Failure representation.** Records cannot express a failed turn under the current contract (OD-8).
- **Record ordering.** The contract says "ordered" without defining order across activities or under concurrency (OD-5, OD-12).

## Deferred Functionality

These items are not V1 requirements. The design should avoid blocking them without building them now.

- Real LLM integration, model selection (FR-14), parameters and real-model provenance (model, prompt, response source)
- Standardized rental-contract scenario (FR-10), prompts and deliberately flawed AI answers
- Prepared-content identification, response timing and model configuration fields of FR-29
- Advanced recovery, autosave and restoration beyond reading persisted history
- Conversation analytics and research data export (FR-43)
- Evaluation workflows, including blinding
- Separate AI waiting-time measurement (OD-10)
- Production authentication and authorization of researcher access to records
- Data-retention and correction procedures for Interaction Records (7.8)
