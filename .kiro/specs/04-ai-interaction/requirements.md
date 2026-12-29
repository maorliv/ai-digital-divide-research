# Requirements Document

**Status:** Provisional planning baseline for Full V1 (refined after independent review). Not approved for design or implementation. Revised for the cross-spec alignment PR. [Maor's review](https://github.com/maorliv/ai-digital-divide-research/pull/5#pullrequestreview-6422963680), commit `238cd15`, Yehli's replies in that PR and [Maor's final confirmation](https://github.com/maorliv/ai-digital-divide-research/pull/5#issuecomment-7888116639) support this provisional baseline, and where a reply differs from the initial PR description the reply applies. Spec 05 was merged in PR 9 as a provisional baseline. The open decisions under "Open Decisions" are unresolved unless their row states that an Agreed contract resolves them (OD-3 for synthetic Full V1, and OD-9), the tracked contracts are `Agreed` (2026-12-22) but their hashes are not yet recorded as reviewed in `contract-state.json`, and the research decisions referenced here have not received final approval. Spec 03 was merged to `main` in PR #4 and remains itself a provisional planning baseline, not an approved final design; statements about it describe its merged text only. Directions listed under "Developer-Supported Baseline Directions" are supported by the developer for this baseline. They are not final research decisions and not approved cross-module contracts.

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
| **Clearly Unrelated Question** | A participant message that has no direct or indirect connection to the current activity. In V1 this is designated only by a predefined synthetic scenario of the Mock Response Source. Directly or indirectly related questions are not clearly unrelated. |
| **Redirect Response** | An Assistant Message produced by the Mock Response Source for a Clearly Unrelated Question. It redirects the participant toward the current activity in Hebrew. It is an ordinary Assistant Message and is not a Refusal, validation error or technical failure. |
| **Failed Attempt** | An authorized, valid Chat Request that does not result in a Successful Chat Turn. For synthetic Full V1 a Failed Attempt leaves no Interaction Record (`ai-interaction-records-access.md`). Retaining a failed prompt for real participants is a research decision (OD-2). |
| **Logical Request** | One participant intention to send one message, however many times the client submits it. How the module identifies a Logical Request is decided in the Design (OD-4, DG-12). |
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
3.12 THE AI Interaction Module SHALL serve a send, history or retry request only when identification under Requirement 2 and the Activity Context obtained for that request under criterion 3.1 both succeed, and SHALL deny the request when either step fails.

---

### Requirement 4: Sending Messages and Receiving Mocked Responses

**User Story:** As a participant, I want to send messages and receive replies in the chat for my activity, over several turns, so that I can use the AI assistance my condition allows.

#### Acceptance Criteria

4.1 WHEN an authorized and valid Chat Request is received that is not a Retry of a Logical Request that already resulted in a Successful Chat Turn, THE AI Interaction Module SHALL attempt to obtain an Assistant Message from the Mock Response Source.
4.2 WHEN the Mock Response Source has produced an Assistant Message for a Chat Request that is authorized and valid under Requirements 3 and 5, and both the Participant Message and the Assistant Message have been durably persisted, THE AI Interaction Module SHALL return a successful response containing both messages in Conversation order.
4.3 WHEN a Successful Chat Turn occurs in an activity that already has recorded messages, THE AI Interaction Module SHALL append the turn after the existing messages of that Conversation.
4.4 THE AI Interaction Module SHALL return in a successful response exactly the assistant content that it persists for that response.
4.5 IF response generation or persistence does not complete for an authorized and valid Chat Request, THEN THE AI Interaction Module SHALL NOT return a successful response and SHALL handle the Failed Attempt under Requirement 8.
4.6 WHERE a predefined synthetic scenario of the Mock Response Source designates a Chat Request as a Clearly Unrelated Question, THE Mock Response Source SHALL produce a Redirect Response that tells the participant in Hebrew that the assistant is there to help with the current activity and will answer questions related to it.
4.7 THE Mock Response Source SHALL NOT produce a Redirect Response for a message that a predefined scenario designates as directly or indirectly related to the current activity.
4.8 WHEN the Mock Response Source produces a Redirect Response for an authorized and valid Chat Request, THE AI Interaction Module SHALL handle the exchange as an ordinary Chat Turn under Requirements 4, 7 and 9, and SHALL NOT report the Redirect Response itself as a Refusal, validation error or technical failure. A genuine failure of response generation or persistence for that exchange remains a Failed Attempt under Requirement 8.
4.9 WHILE Chat Available, THE AI Interaction Module SHALL continue to accept further Chat Requests after a Redirect Response.

Criteria 4.6 to 4.9 carry the developer-approved direction for clearly unrelated questions (A-8). For a CV-writing activity, "How should I describe my work experience?" is directly related, "What skills do technology employers look for?" is indirectly related, and "What will the weather be like in France next week?" is clearly unrelated. An example Redirect Response is "אני כאן כדי לעזור במשימה הנוכחית. אשמח לענות על שאלות שקשורות אליה." The final wording is a design decision. A general relevance detection is deferred to the future real LLM integration and is not required in V1 (11.7). A Redirect Response is persisted like any other mock response (7.9), and whether such interactions are retained or distinguished is a research decision (OD-16).

An authorized and valid request does not guarantee success. Whether and how a Failed Attempt leaves records is unresolved (OD-2, OD-3). Whether authorization rests only on the committed-state context read made for the request, or is checked again before persistence or return, for a request that overlaps activity completion or progression, is unresolved (OD-1) and is not decided by 4.2 or 7.1. The provisional direction is the single read with no re-check (Design R1 to R3).

---

### Requirement 5: Input Validation

**User Story:** As a participant, I want invalid messages rejected with a clear reason, so that I can correct them without losing my place.

#### Acceptance Criteria

5.1 IF the message content of a Chat Request is empty or contains only whitespace, THEN THE AI Interaction Module SHALL reject the request as a validation error.
5.2 IF the message content of a Chat Request exceeds the maximum length, THEN THE AI Interaction Module SHALL reject the request as a validation error. The maximum length is a design decision (C1).
5.3 IF a Chat Request or History Request is missing a required field or contains a field of the wrong type, THEN THE AI Interaction Module SHALL reject the request using the validation error shape defined in `tech.md`.
5.4 WHEN a request is rejected as a validation error, THE AI Interaction Module SHALL NOT call the Mock Response Source and SHALL NOT create an Interaction Record.
5.5 IF a request fails identification or authorization, THEN THE AI Interaction Module SHALL NOT include activity-specific information or conversation content in the response, whether or not the request also contains validation errors.
5.6 THE AI Interaction Module SHALL NOT reject a Chat Request as a validation error solely because its content is unrelated to the current activity.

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

Criteria 6.2, 6.3 and 6.5 apply to participant requests and do not depend on how OD-11 (history endpoint and frontend composition) is resolved. They do not restrict authorized Monitoring access to historical records under Requirement 12. Criterion 6.3 applies to the V1 Mock Response Source. A future real LLM integration (deferred, not part of V1, see 11.2) must also keep the context supplied to the model clean and scoped to the identified participant and the requested activity, with no messages from other activities or participants. That integration needs its own requirements and approval.

---

### Requirement 7: Durable Recording of Interaction Records

**User Story:** As a researcher, I want every exchanged message recorded exactly and durably with server timestamps, so that recorded AI use can be analyzed later.

#### Acceptance Criteria

7.1 WHEN the Mock Response Source has produced an Assistant Message for an authorized and valid Chat Request, THE AI Interaction Module SHALL persist the Participant Message and the Assistant Message as Interaction Records, each containing `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender`, `content` and `created_at`. For synthetic Full V1 the Participant Message and the Assistant Message of one turn are persisted together in one database transaction, so a Failed Attempt leaves no Interaction Record (`ai-interaction-records-access.md`, Pairing and failed attempts). The treatment of a request that overlaps activity completion follows `runtime-activity-context.md`, and its treatment in analysis is open (OD-1).
7.2 THE AI Interaction Module SHALL store message content exactly as supplied by the participant or produced by the Mock Response Source, without trimming, normalization or other alteration, including Hebrew text and whitespace.
7.3 THE AI Interaction Module SHALL set `created_at` to a Server-side Timestamp stored as timezone-aware UTC and SHALL NOT use client-supplied times for any research measurement. For a Participant Message `created_at` is the time at which the request was received. For an Assistant Message it is the time at which the response existed. `sequence`, not `created_at`, is the authority on order, and `created_at` is not proof of authorization or delivery (`ai-interaction-records-access.md`).
7.4 THE AI Interaction Module SHALL assign each Interaction Record a `sequence` that is unique within the Conversation of its participant and activity and whose ascending order reproduces the Conversation order: each Participant Message precedes its Assistant Message, and earlier turns precede later turns. Insertion order is not assumed to be sufficient (OD-5). For synthetic Full V1 a Participant Message has an odd `sequence` and its Assistant Message has the next even `sequence`, so every recorded Participant Message has its recorded Assistant Message directly after it and the `sequence` values of a Conversation run without gaps (`ai-interaction-records-access.md`, Pairing and failed attempts).
7.5 THE AI Interaction Module SHALL link each Interaction Record to its participant and activity by `participant_id` and `activity_id` only, without copying runtime or participant data into the record.
7.6 THE AI Interaction Module SHALL NOT expose any participant-facing or cross-module operation that modifies or deletes a persisted Interaction Record.
7.7 THE AI Interaction Module SHALL NOT return an Assistant Message in a successful response unless its Interaction Record has been durably persisted.
7.8 THE AI Interaction Module SHALL retain each persisted Interaction Record unchanged, independent of the later state of the activity, except under a data-retention or correction procedure that has been approved separately. No such procedure is defined or implemented in V1.
7.9 THE AI Interaction Module SHALL, until the policy in OD-16 is agreed, persist the Participant Message and the Redirect Response of a Clearly Unrelated Question under 7.1 like any other accepted mock interaction, and SHALL NOT exclude them, mark them or introduce a separate non-persisted response path or record category for them.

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

Duplicate prevention (9.1, 9.7) is a required invariant. The retry-identification mechanism, including how a Retry is told apart from a New Message with identical content, had to be approved before the chat path is implemented (OD-4). It is decided in the Design ("Decided mechanism (DG-10 and DG-12)"). A Retry never requires the participant to create a new message. What a Retry returns after a Failed Attempt or Uncertain Outcome, and whether a partially persisted turn is completed or reported, depend on OD-2, OD-3 and OD-4. They are not decided here. The Design decides them for synthetic Full V1 (DG-11, DG-12). Criterion 9.5 applies to a Redirect Response only when its Chat Turn is a durably persisted Successful Chat Turn. A Retry after a Failed Attempt or Uncertain Outcome follows OD-2 to OD-4 whether or not the response was a redirect. One Successful Chat Turn creates two records, a Participant Message and an Assistant Message. That is not duplication.

---

### Requirement 10: Non-Blocking Task Work During Response Waiting

**User Story:** As a participant, I want to keep working on my task while the assistant is responding, so that waiting for the chat does not block my work.

#### Acceptance Criteria

10.1 WHILE a Chat Request is awaiting its response, THE AI Interaction Module SHALL NOT require the pending Chat Request to complete before the participant can continue editing task output or submit it through Runtime Module operations.
10.2 WHILE a Chat Request is awaiting its response, THE AI Interaction Module's frontend SHALL show the pending state defined in 14.5.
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
11.7 THE AI Interaction Module SHALL NOT require a general-purpose relevance classifier, semantic analysis, an additional API call, a real LLM or any external service to produce a Redirect Response in V1.

The developer-supported baseline direction for OD-9 is that mock responses are owned by this module behind a replaceable Mock Response Source (A-4). This adds no Experiments configuration requirement and no new cross-module dependency. Its final cross-module approval is pending.

---

### Requirement 12: Interaction Records Access for Monitoring

**User Story:** As the monitoring module, I want to read recorded interactions through the agreed interface, so that researchers can review recorded AI use without monitoring collecting it.

#### Acceptance Criteria

12.1 WHERE operating in Full V1 scope, THE AI Interaction Module SHALL expose `list_interactions` as defined in `ai-interaction-records-access.md`, accepting `participant_id` and an optional `activity_id`.
12.2 WHEN `list_interactions` is called, THE AI Interaction Module SHALL return, per message, `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender`, `content` and `created_at`, ordered by `sequence` within each activity. Records are returned grouped by `activity_id`. The order of the groups carries no meaning, and the consumer groups by `activity_id` and takes the planned order from Experiments.
12.3 THE AI Interaction Module SHALL return message content in `list_interactions` exactly as persisted.
12.4 WHEN `list_interactions` is called with an `activity_id`, THE AI Interaction Module SHALL return only the messages of that participant and activity.
12.5 WHEN `list_interactions` is called for a participant or activity with no recorded messages, or with an unknown id, THE AI Interaction Module SHALL return an empty list and SHALL NOT treat this as an error.
12.6 WHEN `list_interactions` is called, THE AI Interaction Module SHALL NOT modify any persisted data.
12.7 THE AI Interaction Module SHALL return DTOs only from `list_interactions` and SHALL NOT grant the Monitoring Module access to its tables or ORM objects.
12.8 THE AI Interaction Module SHALL NOT make `list_interactions` reachable by participant requests.
12.9 THE AI Interaction Module SHALL NOT import or call the Monitoring Module.
12.10 WHEN `list_interactions` is called, THE AI Interaction Module SHALL return recorded history independently of the participant's current activity state and Assigned AI Access.
12.11 IF a `list_interactions` read fails, THEN THE AI Interaction Module SHALL raise `InteractionStoreError` (a technical failure, never an empty list, `ai-interaction-records-access.md`) and SHALL NOT return an empty list, so that a successful empty list means only that no message is recorded for the given ids.

Participant Messages and Redirect Responses for Clearly Unrelated Questions are returned by `list_interactions` like any other record. No field distinguishes them in V1 and no contract change is proposed (OD-16). Researcher authorization for viewing records is a Monitoring concern and production access control is deferred (`release-scope.md`). Ordering across activities and pagination are unresolved (OD-12).

---

### Requirement 13: Module Boundaries and Assigned Versus Recorded Use

**User Story:** As a researcher, I want assigned access and recorded use kept distinct and traceable, so that the study can separate what participants were allowed from what was recorded.

#### Acceptance Criteria

13.1 THE AI Interaction Module SHALL access participant and activity information only through the operations in `participant-entry-and-assignment.md` and `runtime-activity-context.md`, and SHALL NOT query or write the tables of any other module.
13.2 THE AI Interaction Module SHALL NOT store the assigned condition or Assigned AI Access in Interaction Records.
13.3 THE AI Interaction Module SHALL NOT include in Interaction Records or in `list_interactions` results any field that states or implies that the participant received, displayed or read an Assistant Message.
13.4 THE AI Interaction Module SHALL record `participant_id` and `activity_id` in each Interaction Record so that the Monitoring Module can join the record to Runtime results for the same participant and activity.

Accepted participant messages, generated assistant messages, persisted records and returned responses are distinct stages (see Glossary). An Interaction Record shows only that a message was persisted. Which stages are persisted for a Failed Attempt is unresolved (OD-2, OD-3). No direct submission reference is recorded in V1. The developer-supported baseline direction for OD-7 is linkage through `participant_id` and `activity_id` only (A-6), with the dependency on Runtime recorded under OD-7.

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
14.9 IF a Chat Request returns a validation error, THEN THE AI Interaction Module's frontend SHALL show a Hebrew message that states what the participant needs to correct.
14.10 IF a Chat Request returns a Refusal, THEN THE AI Interaction Module's frontend SHALL NOT keep the chat input enabled for that activity or offer a retry that bypasses authorization.
14.11 WHEN a participant retries a message after a technical failure or an Uncertain Outcome, THE AI Interaction Module's frontend SHALL submit it as a Retry of the same Logical Request, subject to identification and authorization under Requirements 2 and 3, and SHALL NOT submit it as a New Message.
14.12 THE AI Interaction Module's frontend SHALL meet the accessibility targets in `ui-ux-guidelines.md`. These are implementation targets and compliance has not been verified.
14.13 THE AI Interaction Module's frontend SHALL NOT introduce any difference in the participant interface between conditions other than the presence of the chat interface.
14.14 WHEN a chat or history response arrives after the participant has moved to a different activity than the one the request was made for, THE AI Interaction Module's frontend SHALL NOT display its content.
14.15 WHEN a chat or history response arrives after the frontend has learned that the participant no longer has authorized chat access for that activity, THE AI Interaction Module's frontend SHALL NOT display its content.
14.16 THE AI Interaction Module's frontend SHALL display each persisted message at most once, including after a history refresh and when original messages are returned through an authorized Retry.
14.17 WHEN a participant sends a corrected message after a validation error, THE AI Interaction Module's frontend SHALL submit it as a New Message subject to identification and authorization under Requirements 2 and 3.

14.18 WHEN a Chat Request is rejected as a validation error, THE AI Interaction Module's frontend SHALL keep the entered text in the input in the client only, so that the participant can correct it, and SHALL NOT display it as a sent message.
14.19 IF a Chat Request returns a Refusal, THEN THE AI Interaction Module's frontend SHALL show a Hebrew message that states that chat access is unavailable.
14.20 IF a Chat Request returns a technical failure or an Uncertain Outcome, THEN THE AI Interaction Module's frontend SHALL show a Hebrew message that states that the operation failed or could not be confirmed, SHALL offer a retry of the same message only while the applicable recovery rules permit a retry and chat access remains authorized for that activity, and SHALL NOT state or imply that the operation is guaranteed to be recoverable.
14.21 THE AI Interaction Module's frontend SHALL NOT expose sensitive information, internal identifiers, raw research content or technical details in any message shown under 14.9, 14.19 or 14.20.
14.22 WHEN the server returns a successful response whose Assistant Message is a Redirect Response, THE AI Interaction Module's frontend SHALL, subject to the current activity state, continued authorized chat access and criteria 14.14 and 14.15, display it as an Assistant Message under 14.7, SHALL keep the chat input enabled only while chat remains available for that activity, and SHALL NOT present it as an error or Refusal message. A Redirect Response that arrives after chat has become unavailable SHALL NOT display its content and SHALL NOT re-enable the chat input.
14.23 WHILE chat is available, THE AI Interaction Module's frontend SHALL label the chat in Hebrew as a mocked, synthetic chat, SHALL NOT show that label or any chat element where chat is unavailable, and SHALL keep the Hebrew right-to-left layout, keyboard operation and focus indicators of 14.2 and 14.12.

How the chat component is composed into the Runtime activity view follows the working decision JD-3, with formal approval pending (OD-11). Criteria 14.14 and 14.15 govern display only, and they apply from the moment the frontend has learned that the activity or access ended. A second tab that has not learned of it yet can display a response that was authorized before the activity ended (Design R7 and test F-9). No cross-tab synchronization is required unless both developers agree. What the server persists for a request that overlaps activity completion is decided by the Agreed `runtime-activity-context.md` (open decision 3) and the Design (OD-1, DG-10, DG-12). Its treatment in analysis stays open (OD-1). Criterion 14.20 does not guarantee recovery of every failure. Any retry remains subject to 14.10, 14.11 and the server-side identification and authorization under 9.2, and the applicable recovery rules are those decided in the Design (OD-1 to OD-4, DG-12). Criterion 14.13 is preserved. It is consistent with the statement in the Spec 03 traceability table (NFR-23) that the chat window is the only intended difference between conditions.

---

### Requirement 15: Privacy and Operational Logging

**User Story:** As a researcher, I want minimal identifiers and clean logs, so that research content and identities are not exposed.

#### Acceptance Criteria

15.1 THE AI Interaction Module SHALL persist only the authorized `participant_id` as structured participant-identifying metadata and SHALL NOT collect or store any additional structured identifying metadata about the participant, such as name, contact details or device identifiers.
15.2 THE AI Interaction Module SHALL NOT derive or store structured identifying attributes from message content.
15.3 THE AI Interaction Module SHALL NOT write message content, Participant Credentials or personal data to operational logs.

Message content, including a Clearly Unrelated Question, is raw research content and is preserved exactly as required by 7.2. Whether such content is retained for research is a data minimization and research decision (OD-16). It is not structured identifying metadata, and the module does not detect or remove personal data inside it. V1 remains restricted to synthetic and demo data.

---

## Accepted Directions

These directions are accepted for this provisional baseline only. They are not final cross-module contract approval and do not change any contract.

- **A-1.** Assistant content is durably persisted before it is returned as a successful response (7.7). This does not prove that the participant received or read the content.
- **A-2.** Participant-facing history is restricted to the identified participant's current, active, AI-authorized activity in Full V1 (6.5). "Current" and "active" are determined by the Runtime Module through `activity_active`.
- **A-3.** Authorized Monitoring access to historical records does not depend on the participant's current activity state (12.10).

## Developer-Supported Baseline Directions

These directions are supported by the developer for this provisional baseline so that design can proceed with explicit assumptions. They are not final research decisions. Several are now carried by Agreed contracts (2026-12-22), and the contract text prevails where it differs. A direction that no contract states is not a cross-module approval. Changes to shared contracts still need both developers' approval and mandatory peer review (`development-workflow.md`).

- **A-4 (OD-9).** Full V1 mock responses are owned by `ai_interaction` and produced by a replaceable Mock Response Source (11.1, 11.5). No Experiments configuration and no new cross-module dependency is required. `experiment-definition-access.md` open decision 4 records it as resolved (Agreed 2026-12-22). Yehli supported this in [the PR 5 discussion](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993069914).
- **A-5 (OD-11).** Responsibility split as documented under "Responsibility Split (OD-11)". The split is carried by the Agreed `runtime-activity-context.md` and `shared-conventions.md` decision 10, and Spec 03 is aligned. Yehli supported the split in [the PR 5 discussion](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993070052).
- **A-6 (OD-7).** V1 records link to submissions through `participant_id` and `activity_id` only, provided Runtime guarantees an unambiguous association with the confirmed submission (see OD-7). Yehli's [PR 5 reply](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993069771) supports this conditionally, and the Agreed `ai-interaction-records-access.md` and `runtime-results-access.md` now state the three guarantees that the condition names.
- **A-7 (OD-10).** Separate AI waiting-time measurement is recommended for deferral beyond V1 (see OD-10). Normal AI waiting time stays within total task execution time (10.5).
- **A-8 (clearly unrelated questions).** Directly or indirectly related questions are answered. A Clearly Unrelated Question receives a Hebrew Redirect Response that is not a Refusal, validation error or technical failure, and the participant can keep chatting while access is authorized (4.6 to 4.9, 14.22). Full V1 needs only predefined synthetic scenarios (11.7). General relevance detection is deferred to a future real LLM integration. Retention of these interactions is not decided (OD-16). Yehli's [PR 5 reply](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993069409) supports this direction.

## Responsibility Split (OD-11)

This is the developer-supported baseline direction (A-5). It is not an approved modification of Spec 03 or of any shared contract.

| Party | Responsibility |
| --- | --- |
| Runtime | The activity view, activity state, and the determination of chat availability in that view. |
| AI Interaction | The chat component, conversation behavior, participant history retrieval, and server-side authorization. |
| Monitoring | Consumes recorded interactions through `list_interactions`. |

No backend dependency from Runtime to AI Interaction is introduced. The frontend mechanism by which the Runtime activity view hosts the chat component (Runtime mounts the exported `ChatPanel`, which takes only `activityId`) and the participant-facing history endpoint follow the working decision JD-3 of the Design. They are recorded in `structure.md` and `shared-conventions` decision 10, and formal approval of those shared documents and contracts is pending (OD-11).

Alignment of Spec 03, applied as provisional edits in the cross-spec alignment PR (verified against the merged Spec 03 requirements):

- **R4.4** says Runtime SHALL expose the mocked chat interface. It should say that Runtime determines chat availability and hosts the activity view, and that `ai_interaction` provides the chat component and enforces each request.
- **R10.5** says Runtime SHALL render the mocked chat interface. It should say that the chat component is provided by `ai_interaction` and is shown only when Runtime determines chat is available.
- **R10.16** says Runtime SHALL request the participant-facing chat history. It should say that history retrieval belongs to `ai_interaction` (Spec 03 D5).
- **R9.10, R10.21 to R10.24** and the "Chat ownership" mention in Spec 03 should be checked in the same alignment for consistency with this split.

This spec does not modify Spec 03.

## Open Decisions

None of these is resolved by this document. Decisions that change a shared contract need both developers' approval and mandatory peer review (`development-workflow.md`). Provisional design may proceed with explicit assumptions. A recommendation, rationale, decision participants and timing for each decision are given under "Open Decision Recommendations". OD-13 is not used.

### Category A: Research-Protocol Decisions

| ID | Decision | Affected requirements | Alternatives (none decided) |
| --- | --- | --- | --- |
| OD-1 | Treatment of a Chat Request that overlaps activity completion or progression: a request authorized just before the activity ends, an Assistant Message produced after it ends, and a submission made while a response is pending. Depends on Spec 03 A2 (end event) and A5 (late submission). **Mechanism resolved for synthetic Full V1** by the Agreed `runtime-activity-context.md` (open decision 3) and the Design (DG-10, DG-12). The analysis treatment stays a research decision (Design RD-1). | 3.4, 7.7, 10.1 | Reject at record time if inactive; record the in-flight exchange if its context read authorized it (provisional direction); record the Participant Message and discard or mark the response. |
| OD-2 | Persistence and recovery for a Failed Attempt: what is stored, what is shown, and whether the participant may resend. **Resolved for synthetic Full V1** by the Agreed `ai-interaction-records-access.md` and the Design (DG-11, DG-12): nothing is stored for a failed turn, and the Design's recovery rules govern what is shown and when a Retry is offered. Whether losing failed prompts is acceptable for real participants stays a research decision (Design RD-2). | 4.5, 8.1, 8.2, 13 | Store nothing for the failed turn; keep the Participant Message without response; record a failure marker (needs OD-8). |
| OD-6 | Research-specific recording of refused attempts and failed attempts for analysis (distinct from OD-16, which concerns accepted interactions). The contract proposes that a refusal is not stored as an AI interaction, and Spec 03 does not address it. | 3.9 | Not recorded; recorded separately from Interaction Records by `ai_interaction`; recorded by `runtime`. |
| OD-10 | Separate measurement of AI waiting time as a research metric: source, owner, storage, and whether simulated mock latency counts (Spec 03 D4). The contract carries `created_at` only. Recommended direction (A-7, not final): defer separate measurement beyond V1 and keep normal AI waiting time inside total task execution time (10.5), without adding fields or mechanisms. Message timestamps remain available for later derivation. Spec 03 D4 and R3.11 are consistent with this. | 10.5 | Derive later from message timestamps; add dedicated fields to records; assign to another module. |
| OD-15 | Release-scope confirmation of partial V1 coverage of FR-23, FR-25 and FR-29, which the academic document assigns to later releases (as reported by Spec 03 for FR-23 and FR-25). | 1, 6, 7 | Confirm coverage as stated in `release-scope.md`; update `release-scope.md`. |
| OD-16 | Retention and analysis of Clearly Unrelated Questions and Redirect Responses: whether unrelated Participant Messages are retained, whether Redirect Responses are retained, whether these interactions are distinguished from task-related ones in analysis, and the implications for research metrics (research protocol section 2.4.4, Usage Patterns, which as currently worded suggests the number of messages and first contact as possible measures and does not mandate prompt length) and for data minimization. Unrelated questions may themselves be evidence of participant behavior, and excluding them could affect these measures. The proposal to exclude them from research records is not adopted. | 4.6 to 4.9, 7.9, 12, 15 | Retain both and treat as ordinary records; retain both and distinguish them in analysis (may need a contract field, not proposed here); exclude them (not adopted); retain the Participant Message only. |

### Category B: Cross-Module Contract Decisions

| ID | Decision | Affected requirements | Relevant contract or source |
| --- | --- | --- | --- |
| OD-3 | Persistence order and atomicity of a Participant Message and its Assistant Message, and whether an accepted Participant Message remains recorded when no response is produced. Depends on whether service calls share a transaction. **Resolved for synthetic Full V1** by the Agreed `ai-interaction-records-access.md` (atomic pairs, one local transaction of this module) and `shared-conventions.md` decision 9. Whether losing failed prompts is acceptable for real participants stays a research decision (OD-2). | 4.5, 7.1, 8.2 | `shared-conventions.md` open decision 2 |
| OD-4 | Retry-identification mechanism for Chat Requests (for example a client-supplied request key) that tells a Retry from a New Message with identical content, and what a Retry returns after a Failed Attempt or Uncertain Outcome. The duplicate-prevention invariant itself (9.1, 9.7) is required. The mechanism may need a request field that no contract defines. **Resolved for synthetic Full V1** by the Design (DG-12): a client request key with an exact-text comparison, internal to this module, so no contract field is needed. | 9, 14.11 | `shared-conventions.md` open decision 3 |
| OD-5 | Whether a participant may have more than one Chat Request in flight, and how `sequence` is assigned and ordered under concurrency. **Resolved for synthetic Full V1** by the Design (DG-12): one request in flight in the interface, and the server serializes a second request per conversation. | 7.4 | `ai-interaction-records-access.md` |
| OD-7 | Whether records link directly to a submission or only through `activity_id`. The contract proposes `activity_id` only. Recommended direction (A-6, not final): link through `participant_id` and `activity_id` with no direct submission reference in V1, provided Runtime guarantees an unambiguous association between that pair and the confirmed submission. Dependency for cross-spec alignment: Spec 03 R6.2 and R6.6 provide at most one confirmed submission per activity, but the explicit guarantee, and how `runtime-results-access.md` exposes it for Monitoring joins, must be confirmed with Spec 03. | 13.4 | `ai-interaction-records-access.md` open decision 2 |
| OD-8 | How a technical failure is reported to researchers. The record `sender` values are only participant and assistant, so a failure marker would change the contract. | 8.6 | `ai-interaction-records-access.md` |
| OD-9 | Where mock responses are configured (Spec 03 D3). Proposed Full V1 baseline direction (A-4): option (a), owned by `ai_interaction` with a replaceable Mock Response Source. Resolved by the Agreed `experiment-definition-access.md` (open decision 4). The alternatives that were listed for joint review before that approval: (a) fixed inside `ai_interaction`; (b) configured in `experiments` and delivered through an additional field of an existing contract that `ai_interaction` already consumes, for example the Runtime activity context, which would be a contract change but no new dependency direction; (c) configured in `experiments` and read through a new `experiments` operation, which would add a direction not listed in `shared-conventions.md`. Options (b) and (c) are not part of the baseline direction and are listed only for the record. Changing the resolved direction would be a contract change that needs both developers' approval. | 11.1, 11.4 | `experiment-definition-access.md` open decision 4 |
| OD-11 | Frontend composition boundaries between Runtime and AI Interaction, and the participant-facing history endpoint (Spec 03 D5). No contract defines them. The responsibility split is a developer-supported direction (A-5, see "Responsibility Split"). Working decision JD-3 (Design): Runtime mounts the exported `ChatPanel`, and the history endpoint is in the Design. Formal approval pending. | 6.1, 14.1, 14.8, 10.3 | Spec 03 (D5, R4.4, R10.5, R10.16); no contract |
| OD-12 | Ordering across activities and pagination for `list_interactions`, and size limits for participant-facing history. | 12.2 | `ai-interaction-records-access.md` |
| OD-14 | Form and lifetime of the Participant Credential (Spec 03 B6). | 2.1 | `participant-entry-and-assignment.md` open decision 1 |

### Category C: Implementation Decisions Deferred to Design

| ID | Decision | Affected requirements |
| --- | --- | --- |
| C1 | Maximum length of a single message and any further per-message validation limits. No limit on the number of conversation turns is required or approved. | 5.2 |
| C2 | How the release scope is selected so that chat endpoints are not exposed in Minimum V1. This document does not require a dual-mode configuration. | 1.1, 1.2 |
| C3 | Whether the Mock Response Source returns fixed, rule-based or message-dependent content (including predefined scenarios for Redirect Responses, 4.6), and whether it simulates latency. Must not weaken 11.4. | 4.1, 11.1 |

## Open Decision Recommendations

These are recommendations of the spec author for discussion. None is an approved decision, and none changes a contract. **Developers** means Yehli and Maor. **Supervisors** means the research supervisors. Where the available evidence (this spec, `release-scope.md`, the steering documents, the provisional contracts and Spec 03) is insufficient, the entry says that confirmation is required instead of proposing research policy. A-4 to A-8 remain as stated under "Developer-Supported Baseline Directions".

Timing groups:

- **Before implementation:** OD-1, OD-2, OD-3, OD-4, OD-5, OD-7, OD-9, OD-11, OD-12 (ordering), OD-14 (V1 form), OD-15, C1 to C3.
- **May be provisionally deferred beyond Full V1:** OD-6, OD-8, OD-10, OD-12 (pagination and size limits), the retention of Failed Attempt data.
- **Research decisions to resolve before real participants:** OD-1 (analysis treatment), OD-2 (effect on message counts), OD-6, OD-8, OD-10 (if the metric is required), OD-14 (production authentication), OD-15, OD-16.

| ID | Recommended direction | Rationale and evidence | Decision participants | Timing |
| --- | --- | --- | --- | --- |
| OD-1 | Mechanism decided (DG-10, DG-12). The analysis treatment is open. Original recommendation, kept for the record (`docs/open-decisions.md`, XD-8; [PR 5 discussion](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993068860)). Proposal: record an exchange that was authorized by a committed-state read, where authorization is the fresh Activity Context obtained for that request. Compare `created_at` with the Runtime end timestamp (Spec 03, A2: the receipt of the confirmed submission) only as a hint about messages near the end, never as proof of authorization or delivery. Serve no chat content, display no late response and reopen no chat once authorization fails. Authorization differs from delivery, so a record does not show that the content was displayed. A retry follows OD-4. Concurrent requests, and a request that races the end, are ordered by the server time of their authorization and by `sequence`, and a request authorized after the end is refused. Editing and submission are never blocked (10.1). Add no new field. | Avoids losing recorded AI use (`research-guardrails.md`), needs no contract change and keeps 10.1 non-blocking. It must align with Spec 03 A2 and A5. Whether such exchanges count in analysis is a research question and requires confirmation. | Developers for the mechanism. Supervisors for analysis treatment. | Mechanism before implementation. Analysis treatment before real participants. |
| OD-2 | Decided for synthetic Full V1 (DG-11, DG-12). Original recommendation: for V1, a Failed Attempt leaves no Interaction Record and the participant may resend through a Retry. The failure is logged operationally without content (8.6, 15.3). | Keeps records consistent with 7.7 and the current sender values, with no contract change. The cost is explicit: a failed prompt is missing from message counts and first-contact measures, which requires confirmation from the supervisors before real participants. Retaining an unanswered Participant Message remains an open alternative (Spec 05, CG-8 and OD-9, see "Flagged inconsistencies"). It needs a durable prompt and a reliable pairing guarantee. | Developers. Supervisors for the effect on usage metrics. | Before implementation. Metric effect before real participants. |
| OD-3 | Persist the Participant Message and the Assistant Message of a turn together in one database transaction inside `ai_interaction`, after the Mock Response Source has produced the response. | `tech.md` calls for transactions around related state changes, and both records are owned by this module. It does not need cross-module transaction sharing, which `shared-conventions.md` open decision 2 concerns. Open decision 2 of `shared-conventions.md` is resolved by its decision 9, and this case needs no cross-module transaction. The Agreed contract adopts atomic pairs for synthetic Full V1. Whether lost failed prompts are acceptable for real participants stays a research decision (OD-2). Its cost is that a failed prompt is not recorded. | Developers. | Before implementation. |
| OD-4 | Decided as designed (Design LD-1, DG-12). Original recommendation: use a client-supplied request key per Logical Request, unique per participant and activity, using the same mechanism as Spec 03 B5 for submissions. A Retry of a persisted turn returns the original messages (9.5). A Retry of an unpersisted turn is processed as the same Logical Request. | 9.1 and 9.7 require duplicate prevention. A shared mechanism avoids two designs for one problem (`shared-conventions.md` open decision 3). The request field and its storage are not defined in any contract, so this requires joint confirmation and mandatory peer review. | Developers. | Before implementation. |
| OD-5 | Decided as designed (Design LD-2, DG-12): the server serializes a second concurrent request. Original recommendation: allow one in-flight Chat Request per participant and activity in the chat interface. On the server, assign `sequence` inside the persistence transaction under a uniqueness constraint on participant, activity and `sequence`. | Keeps Conversation order well defined (7.4) with little complexity. How the server treats a second concurrent request (queue or reject) is not defined in the evidence and requires confirmation. If unanswered messages are retained (OD-2, OD-3), the ordering and in-flight rules must also guarantee pairing. | Developers. | Before implementation. |
| OD-6 | Do not record refused or failed attempts as research data in Full V1 (3.9). Keep operational logs without content. Revisit with the supervisors. | Matches the provisional contract and data minimization. Whether attempts to use chat when it is unavailable are research evidence is a protocol question that requires confirmation. | Supervisors and developers. | May be deferred beyond Full V1. Before real participants. |
| OD-7 | Follow A-6 (`docs/open-decisions.md`, XD-10): link through `participant_id` and `activity_id` without a direct submission reference, conditional on three guarantees: `participant_id` is unique across experiments and never reused (Spec 02, criterion 1.13), each `activity_id` identifies one occurrence of one path (Spec 01), and at most one confirmed submission exists per `participant_id` and `activity_id` (Spec 03, criterion 6.12, stated in `runtime-results-access.md`, which this spec does not track). Records carry no experiment id, so Monitoring needs an unambiguous verified roster match before it exposes any message, never joins by participant code or timestamp, and withholds a message whose join is ambiguous. Without the guarantees the proposed alternative is a record key scoped by experiment. | Spec 03 R6.2 and R6.6 provide at most one confirmed submission per activity. The explicit guarantee and how `runtime-results-access.md` exposes it require confirmation with Spec 03 and Spec 05. | Developers. | Before implementation. |
| OD-8 | Defer failure reporting to Monitoring beyond Full V1. V1 reports technical failures only through operational logs (8.6). | A failure marker would change the contract, because the `sender` values are participant and assistant only. `research-guardrails.md` requires distinguishing technical interruption from participant behavior, so the supervisors must confirm what is needed before real participants. A pairing or failure marker needed by Spec 05 PR #9 would be a contract change and keeps this open. | Developers. Supervisors for the research need. | Beyond Full V1. Before real participants. |
| OD-9 | Follow A-4: option (a), owned by `ai_interaction` behind a replaceable Mock Response Source. | Avoids Experiments configuration work and a new dependency direction, and keeps a later real model replaceable. The contract open decision is now resolved (Agreed `experiment-definition-access.md`, open decision 4). | Developers. | Before implementation. |
| OD-10 | Follow A-7: defer separate waiting-time measurement beyond V1. Keep normal waiting time in total task duration (10.5). | The protocol as relayed to Kiro includes normal waiting in total time, and the contract carries `created_at` only. Whether the supervisors need a separate metric requires confirmation. | Developers. Supervisors if the metric is required. | Beyond Full V1. Before real participants if required. |
| OD-11 | Follow A-5 (`docs/open-decisions.md`, XD-7). Runtime owns the activity view and chat availability. `ai_interaction` owns the chat component, conversation behavior, history retrieval and server-side authorization. | Matches the module ownership in `structure.md` and the dependency direction in `shared-conventions.md`. The hosting mechanism and the history endpoint still need design, and Spec 03 R4.4, R10.5 and R10.16 need alignment. | Developers. | Before implementation of the frontend and history endpoint. |
| OD-12 | Order records by `sequence` within an activity (12.2). Let Monitoring order activities using the planned order of the execution path from Experiments (`get_execution_path`). Provide no pagination in V1. | Experiments owns the planned order and Runtime stores started activities only, so `ai_interaction` avoids a new dependency. Synthetic V1 data is small. Size limits and pagination for real data require confirmation. | Developers. | Ordering before implementation. Pagination may be deferred beyond Full V1. |
| OD-14 | Treat the Participant Credential as opaque to this module. `participants` defines its form and lifetime, kept simple for V1. | `release-scope.md` defers production authentication, and 2.1 depends only on `identify_participant`. Production authentication requires approval before real participants. | Developers. Supervisors and ethics approvers for production access. | V1 form before implementation. Production authentication before real participants. |
| OD-15 | Confirm the partial coverage of FR-23, FR-25 and FR-29 in `release-scope.md`, which already lists mocked chat and no-AI enforcement in Full V1. | The differences with the academic document are as reported by Spec 03. Kiro did not read that document, so confirmation is required. | Developers and supervisors. | Before implementation. Before real participants for full coverage. |
| OD-16 | (`docs/open-decisions.md`, XD-11) Consider retaining unrelated Participant Messages and Redirect Responses for later analysis, distinguishable from task-related interactions where the protocol requires it. For the synthetic Full V1 demonstration, keep the ordinary recording of 7.1 and add no new record category or contract field. | Section 2.4.4 (Usage Patterns) currently suggests the number of messages and first contact as possible measures and does not mandate prompt length, so unrelated prompts can be behavioral evidence and excluding them could bias such measures. Retention must still satisfy data minimization and privacy requirements. This requires approval by the supervisors and applicable privacy review. | Supervisors and developers. | Before real participants. The V1 demonstration follows 7.9. |
| C1 to C3 | Decide in design. No change to requirements is recommended. | They are implementation choices that do not alter observable requirements (C1 limit, C2 scope selection, C3 mock content). | Developers. | Before implementation of the affected code. |

## External Dependencies

| Dependency | Provider | Used for | Status |
| --- | --- | --- | --- |
| `identify_participant` | `participants` | Requirement 2 | Agreed contract (2026-12-22), hash not yet recorded |
| `get_activity_context` | `runtime` | Requirement 3 | Agreed contract (2026-12-22), hash not yet recorded |
| `list_interactions` consumer | `monitoring` | Requirement 12 | Agreed contract (2026-12-22), owned by this spec, hash not yet recorded |
| Identifier type (`shared-conventions.md` open decision 1) | Joint | Requirements 7, 12 | Resolved: one UUID alias (`shared-conventions.md` open decision 1), built in the shared foundation |
| Service-call transaction sharing | Joint | OD-3 | Resolved by `shared-conventions.md` decision 9. The turn is one local transaction of this module |
| Spec 03 decisions D3, D4, D5, A2, A5, B6, and R6.2, R6.6 (OD-7) | Spec 03 | OD-1, OD-7, OD-9, OD-10, OD-11, OD-14 | Merged in PR #4 as a provisional baseline; alignment edits drafted in the alignment PR, pending approval |

`experiment-definition-access.md` and `runtime-results-access.md` are not tracked by this spec's `contract-state.json`. Possible effects of OD-9 alternatives. Option (a) is the proposed baseline direction (A-4); (b) and (c) are not selected:

- **(a)** No contract change. Spec 03 D3 would need to record this direction.
- **(b)** May require changing an already tracked contract owned by `runtime` (`runtime-activity-context.md`). It would make this spec stale until reviewed again, but would not necessarily change this spec's tracked contract set.
- **(c)** Would introduce a new dependency direction in `shared-conventions.md` and an additional tracked contract (`experiment-definition-access.md`).

## Research Sources and Traceability

### Sources

The developer reviewed the research documents in Google Drive externally with ChatGPT. Kiro received the relevant source context from the developer and did not access the documents directly. Statements about them in this document come from that context and from the merged Spec 03 requirements. The research decisions referenced here have not received final approval.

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
| FR-29 conversation records | 7, 12 | Exact content, sender, order, server time, participant and activity linkage, read access for Monitoring | Prepared-content identification, response timing and model configuration are deferred or unresolved (OD-10, OD-15); provenance fields (real AI, V2). Retention of unrelated questions and redirects (OD-16) |
| FR-32 linkage, assigned access versus recorded use | 13, 12.2 | Linkage by `participant_id` and `activity_id`; no condition in records | OD-7 direct submission link |
| FR-10 standardized rental-contract scenario | none | None | Deferred, with deliberately flawed answers (`release-scope.md`) |
| FR-14 model selection | none | None | Deferred; no model is selected and none is used in V1 |
| FR-43 data export | none | None | Deferred. Export is separate from FR-29 and is not part of this spec |
| NFR-02 server-side enforcement | 2, 3 | Identification and authorization on every request | Production authentication (V2) |
| NFR-09 durability | 7, 8 | Assistant content persisted before a successful response | Advanced recovery; OD-2, OD-3 |
| NFR-10 duplicate prevention | 9, 14.16 | Required behavioral invariant for retries, refreshes and uncertain outcomes | Mechanism and retry outcomes (OD-4, OD-2, OD-3) |
| NFR-11 data consistency | 7.4, 7.7, 8.3 | Ordered records; saved records preserved | Atomicity (OD-3); concurrency (OD-5) |
| NFR-15 non-blocking task editing | 10, 14.14, 14.15 | No blocking of Runtime operations; pending indicator; no stale display | Frontend composition (OD-11); overlap with completion (OD-1) |
| NFR-19 clear errors | 3.10, 3.11, 5, 8.4, 8.5, 14.9, 14.19, 14.20, 14.21 | Distinct categories with Hebrew messages | Failure reporting to researchers (OD-8) |
| NFR-23 consistent participant interface | 14.2, 14.13 | Shared standards; no other condition differences | Composition (OD-11) |
| NFR-27 AI-provider separation | 11 | Separate mock source, no provider calls | Real provider (V2) |
| Clearly unrelated question handling (review request) | 4.6 to 4.9, 5.6, 7.9, 11.7, 14.22 | Redirect Response as an ordinary recorded mock turn from predefined scenarios | General relevance detection (future real LLM); retention and analysis (OD-16) |
| Separate AI waiting-time measurement | 10.5 | Not measured separately | OD-10, needs coordination with Spec 03 D4 |

### Flagged inconsistencies and conflicts

- **Chat ownership.** Spec 03 R4.4, R10.5 and R10.16 have the Runtime Module expose, render and request chat content. The responsibility split (A-5) assigns the chat component and history retrieval to this module and leaves availability and the activity view with Runtime (OD-11). The alignment PR edits the Spec 03 criteria to this split as provisional drafts.
- **Endpoint exposure in Minimum V1.** Spec 03 R4.2 forbids any chat backend endpoint in Minimum V1, and those endpoints belong to this module. Requirement 1.1 adopts the observable requirement without fixing how scope is selected (C2).
- **History retrieval.** No contract defines participant-facing history retrieval (Spec 03 D5, OD-11).
- **Release scope.** The academic document assigns FR-23 and FR-25 to V2, as reported by Spec 03, while `release-scope.md` includes mocked chat and no-AI enforcement in Full V1 (OD-15).
- **Refused attempts.** The contract says a refusal is not stored, while its own open decision leaves recording to a research-protocol decision (OD-6).
- **Failure representation.** Records cannot express a failed turn under the current contract (OD-8).
- **Unanswered participant messages (Spec 05, PR #9).** Spec 05 (CG-8, E30, OD-9, 16.9 to 16.12) asks whether a Participant Message can survive when no response is produced and whether a response can be reliably paired with its turn. The OD-2 and OD-3 recommendations below favor atomic persistence of completed turns, so no unanswered message is retained. Both alternatives remain open: atomic completed turns, or retaining an unanswered Participant Message with a reliable pairing guarantee. This spec does not resolve the disagreement. It is recorded for the cross-spec alignment PR with Spec 05. The second alternative would affect OD-5 (ordering and in-flight requests would have to support pairing) and OD-8 (a pairing or failure marker would change the contract). Spec 05 was merged in PR 9 as a provisional baseline. Yehli's PR 9 review kept the pairing question open and prioritized the mock history, and his intent to approve is not a formal approval. **Resolved for synthetic Full V1:** atomic completed turns (Agreed `ai-interaction-records-access.md`, DG-11, DG-12). Retaining unanswered prompts for real participants stays a research decision (Design RD-2).
- **Record ordering.** The contract says "ordered" without defining order across activities or under concurrency (OD-5, OD-12).

## Deferred Functionality

These items are not V1 requirements. The design should avoid blocking them without building them now.

- Real LLM integration, model selection (FR-14), parameters and real-model provenance (model, prompt, response source). Any such integration must keep the model context activity-scoped (see Requirement 6 note).
- Standardized rental-contract scenario (FR-10), prompts and deliberately flawed AI answers
- Prepared-content identification, response timing and model configuration fields of FR-29
- Advanced recovery, autosave and restoration beyond reading persisted history
- Conversation analytics and research data export (FR-43)
- Evaluation workflows, including blinding
- Separate AI waiting-time measurement (OD-10)
- General relevance detection for clearly unrelated questions (future real LLM integration)
- Production authentication and authorization of researcher access to records
- Data-retention and correction procedures for Interaction Records (7.8)
