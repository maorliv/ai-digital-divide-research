# Design Document

## Overview

**Status:** Provisional design for review. Not approved. It was written against `main` at `9f0e59e` (PR #10, the merged cross-spec alignment baseline) and against the open Design pull requests #11 (Spec 01, `ac4620b`), #12 (Spec 03, `cfbd204`) and #13 (Spec 02, `c43ab59`). All contracts were Provisional when this was written. They are now `Agreed` (2026-12-22). The four contracts that this spec tracks still have `null` hashes in `contract-state.json`, and no `record` command was run. Nothing here approves a contract, a research decision or an implementation batch. This document changes no requirements, contract, steering file, task list, synchronization metadata or other spec.

The `ai_interaction` module gives a participant a mocked chat inside an activity whose assigned condition allows AI, stores the conversation as research data, and lets `monitoring` read the stored messages. It is owned by the Spec 04 developer (Yehli, `docs/release-scope.md`). Full V1 is the target. Minimum V1 is the fallback and contains no chat, no chat endpoint and no record from this module.

Design priorities, in order:

1. **Enforcement.** Every send, history read and retry identifies the participant through `participants` and obtains a fresh Activity Context from `runtime`. Any failure denies the request.
2. **Research integrity.** A turn is stored exactly as exchanged, in one transaction, in a defined order, with server timestamps. A repeated request creates no duplicate. Persisted never means delivered or read.
3. **Simplicity for the 24 December 2026 prototype.** Two participant endpoints, one table, one transaction per turn, one scripted mock source and one frontend component.
4. **Seams without scope.** A real LLM, provenance fields, prepared prompts, pagination and failure markers stay out of V1. The design only avoids blocking them.

### Design at a glance

| Topic | Proposal | Class |
| --- | --- | --- |
| Participant API | `POST` and `GET` on `/api/v1/ai-interaction/activities/{activity_id}/messages`. The credential travels as a bearer token. The request body carries a client `request_key` and the message text. | Joint (hosting and endpoint, OD-11) |
| Enforcement | Route dependencies run `identify_participant`, then a fresh `get_activity_context`, before the body is validated or any record is touched. Failures are Refusals (401, 403) or technical failures (503). | Established requirement, local mechanism |
| Persistence | One table, `interaction_record`. A turn is two rows inserted in one transaction after the response exists. A failed turn leaves nothing. | Joint (OD-2, OD-3), decided for synthetic Full V1 (DG-11, DG-12) |
| Duplicates | A unique constraint on participant, activity, `request_key` and sender. A retry returns the stored turn. | Local (OD-4), decided jointly (DG-12) |
| Ordering | A per-conversation advisory lock and `sequence` assigned inside the insert transaction. | Local (OD-5), decided jointly (DG-12) |
| Overlap with activity end | A request authorized by a committed-state context read is completed and stored. Nothing is served after authorization fails. | Joint (OD-1), decided (DG-10, DG-12). Analysis is RD-1 |
| Mock source | A replaceable `MockResponseSource` with a scripted, deterministic implementation owned by this module. | Established direction (A-4), local detail |
| Frontend | An exported `ChatPanel` that takes only `activityId`, hosted by Runtime. | Joint (OD-11) |
| Monitoring | `list_interactions` returns DTOs only, grouped by activity and ordered by `sequence`. | Agreed contract (2026-12-22) |

### Status vocabulary used in this document

| Class | Meaning |
| --- | --- |
| Established | Supported by both developers or by a baseline that both approved (`docs/open-decisions.md`). Not reopened here. |
| Assumption | A working assumption stated so that design can proceed. It has a fallback and is not an approval. |
| Local | A decision inside this module. The Spec 04 developer decides. Mandatory peer review still applies where `development-workflow.md` lists the category. |
| Joint | A shared contract or cross-spec change. Both developers approve. |
| Research | A protocol or measurement choice. The research supervisors approve. |

## Sources and Review Input

### Sources read

| Source | Revision or version | Used for | Limits |
| --- | --- | --- | --- |
| Git working tree | Branch `docs/spec-04-ai-interaction-design`, `HEAD` equals `origin/main` equals `9f0e59e`. Working tree clean at the start. GitHub `main` was `9f0e59e` when checked. | Baseline | No branch was merged or switched. |
| Steering, `AGENTS.md` | `product`, `research-guardrails`, `tech`, `structure`, `development-workflow`, `ui-ux-guidelines` at `9f0e59e` | Constraints | None |
| Spec 04 `requirements.md` and `contract-state.json` | `9f0e59e`. All four tracked contract entries and `steering_hash` are `null`. `contract_sync.py check` reports NOT SYNCHRONIZED (exit 1). | Requirements 1 to 15, OD-1 to OD-16, C1 to C3, A-1 to A-8 | Provisional baseline |
| Contracts and conventions | `ai-interaction-records-access`, `runtime-activity-context`, `participant-entry-and-assignment`, `shared-conventions` (tracked); `runtime-results-access`, `experiment-definition-access`, `README.md` (read, not tracked). All Provisional. | Interfaces and invariants | Not agreed |
| `docs/release-scope.md`, `docs/open-decisions.md` | `9f0e59e` | Scope, XD-1 to XD-14 | `release-scope.md` is a working baseline |
| Specs 01, 02, 03, 05 requirements | `9f0e59e` | Chat-relevant criteria (Spec 03 R1, R4, R9, R10; Spec 05 R7, R16, CG-8, OD-9, E30, R17.8) | Read by search and by section. Not every criterion was re-read. |
| PR #10 (merged) | Merge `9f0e59e`. One review (`yali4343`, APPROVED, with five inline comments). | XD-8, XD-9, XD-10 positions | Provisional approval only |
| PR #11, Spec 01 Design | Head `ac4620b`. Open. Review CHANGES_REQUESTED (`yali4343`) and three inline threads. | `activity_id`, U-16 UUID alias, no task content to AI Interaction | Read the actual `design.md` |
| PR #12, Spec 03 Design | Head `cfbd204`. Open. No human review (an automated reviewer reported a quota failure). | Activity context, chat hosting, credential, timing, error codes, assumptions, blockers | Read the actual `design.md`. The interactive mobile-plan section and the detailed test list were skimmed only. |
| PR #13, Spec 02 Design | Head `c43ab59`. Open. Review APPROVED (`yali4343`) with four inline threads. | Credential form, `identify_participant`, transaction ownership | Read the actual `design.md`. |
| Monitoring Design PR | None found among pull requests #1 to #13 | Spec 05 requirements used instead | A later Monitoring Design may change "Monitoring Integration" |
| Research protocol (Drive) | `1n4kTdmb1PyIYDz2f5mcpGSJffrZ2f7SX88iaIGGWAPc`, modified 2026-12-09 | Sections 2.3.2 (conditions and controls), 2.3.3 (tasks), 2.3.4 (flow), 2.4.2, 2.4.4 | The document was retrieved in full. Only the sections named were used. Hebrew. |
| Extended planning draft (Drive) | `1gTI_1iPGR83H8NAHPTfr0rQYwz9cHD5L6GELOgia3WQ`, modified 2026-12-10 | FR-23, FR-25, FR-29, FR-30, FR-32, NFR-09 to NFR-11, NFR-23 and the retention and privacy text. Sections read: 3.4, 3.5, 4.2, 4.7, 5.2, 5.5, 6.3, 10.1. | Relevant sections only |
| Literature and planning document (Drive) | `18ZaAVA6_HQRMBGYXsH_HMAMuZvjaZc_TF_hP1S2en6k`, modified 2026-12-13 | Requirement tables (2.3.3, 2.4.2) and the participant interface (2.5.2) | The ID in the task request (`18ZaAVA6_HQRMBGYXs_HMAMuZvjaZc_TF_hP1S2en6k`, without the `H` after `Xs`) returned "not found". The ID linked from the V1 scope document worked. The literature chapters were not used. |
| V1 scope and methodology (Drive) | `1Z3KU7QbZ99jTNlQ6EQYIvfEQdB2T5QQeGSbRWC74BO4`, modified 2026-12-13 | Spec 04 role, the separation of the response source | Read in full |
| Work schedule (Drive) | `12IXxG1vPEg7aIE7qMHu-eMI_UOjW4WWc4x76H6FAPmM`, modified 2026-12-19 | Dates and order of work | It names the hackathon on 24 December, while `release-scope.md` names the prototype on 24 December and the demonstration on 7 January 2027. This design follows `release-scope.md`. |
| Architecture folder (Drive) | `15e_kvMeDg7Vf6gtnQkDu8WR6ZR5Yhfow` | Architecture guide, route "B" (send a message) | First page listed. Only the architecture guide was read. |
| Course materials (Drive) | Specifications, class diagrams, use cases, wireframes (the four file IDs from the request) | Method for the design sections, UML notation, wireframe practice | Text extraction only. Slide images and diagrams were not extracted. |

### Review input applied

| Input | Effect on this design |
| --- | --- |
| Yehli, PR #10, XD-8 | Chat authorization is ordered against the Runtime end boundary explicitly (Section "Ordering of chat authorization against the Runtime end boundary"). Submission stays independent of chat. Timestamps are not treated as proof of authorization or delivery. |
| Yehli, PR #10, XD-9 | Atomic stored pairs are the proposal for synthetic Full V1. The loss of failed prompts is documented and needs research approval before real use. |
| Yehli, PR #10, XD-10 | Records link to a started occurrence by `participant_id` and `activity_id` whether or not a submission was confirmed. |
| Yehli, PR #13, DD-3 comment | This module consumes `identify_participant` and the shared credential. It never parses, issues, validates or stores a credential. |
| Yehli, PR #13, DD-1 and DD-11 comments | Transaction boundaries and request identifiers are stated per operation. An uncertain outcome is reconciled by a repeat of the same Logical Request. |
| Yehli, PR #11 | Mocked chat is part of the Full V1 priority. Interactive task presentation stays independent of AI availability. |
| Spec 03 Design (PR #12) | Same retry principles where they fit (Section "Evaluation of Significant Design Alternatives", reuse table), same `received_at` capture point, same error vocabulary style. |

Maor's PR #5 review and Yehli's replies were not retrieved again. The requirements text quotes them, and this design relies on that text.

## Requirements Coverage and Release Boundaries

| Capability | Minimum V1 (fallback) | Full V1 (target) |
| --- | --- | --- |
| Chat endpoints | None. The router is not registered. | `POST` and `GET` messages |
| Interaction records | None are created | Created by the chat turn only |
| `list_interactions` | Not called by `monitoring` (Spec 05, criterion 7.4) | Available |
| Mock Response Source | Not instantiated | Scripted, deterministic, no network |
| Frontend `ChatPanel` | Bundled but never mounted, because Runtime omits `ai_access_allowed` from its payload | Mounted by Runtime only for an `in_progress` activity with `ai_access_allowed` true |
| Real LLM, real participants | No | No |

Coverage of the source requirements, as described by the requirements document (partial coverage, not a claim of full coverage):

| Source requirement | Coverage in this design | Not covered |
| --- | --- | --- |
| FR-23 (chat only where AI is assigned) | Server enforcement per request, mocked chat | Real AI, protocol-specific access (V2) |
| FR-25 (no earlier-task chats, protocol 2.3.2) | Activity-scoped history and responses, including direct requests | Advanced recovery |
| FR-29 (stored conversation) | Exact content, sender, order, server time, ids | Prepared-content marking, response time fields, model configuration |
| FR-32 (assigned access versus use) | Records carry no condition. Linkage by ids. | Direct submission link |
| NFR-09, NFR-10, NFR-11 | Atomic turns, retry safety, ordered records | Autosave, advanced recovery |
| NFR-23 | One extra component in the AI condition and no other difference | Layout parity check at integration (Spec 03) |

Not designed here: a real model or provider, prepared prompts and the rental-contract scenario (FR-10), provenance fields, response-time fields, failure markers, researcher access control, data export, retention and correction procedures, pagination, rate limiting.

## Design Principles and Assumptions

### Principles

- **Fail closed.** If identification or authorization cannot be completed, nothing is served and nothing is stored.
- **One owner per fact.** Runtime owns activity state and assigned access. Participants owns identity. This module owns messages. It stores no condition and no activity state.
- **Persist what happened, claim nothing more.** A record shows that a message was persisted. No field or message implies receipt, display or reading.
- **Raw and exact.** Content is stored as supplied or produced. Derived values are computed elsewhere.
- **Smallest mechanism that holds the invariant.** One table, one transaction, one lock, one key.
- **No content in logs.** Operational logs and research records stay separate.

### Assumptions

| ID | Assumption | Class | Source | Fallback |
| --- | --- | --- | --- | --- |
| AS-1 | The credential is an opaque string. Spec 02 DD-3 proposes a signed, 24-hour, identity-only token. `identify_participant` is a pure verification with no database access. | Assumption | `participant-entry-and-assignment`, Spec 02 DD-3, Spec 03 PA-4 | Any opaque credential works. Only the `identify_participant` contract is used. |
| AS-2 | `get_activity_context(participant_id, activity_id)` returns `ai_access_allowed` and `activity_active`. It raises `NotAssigned` or `ActivityNotFound`. `activity_active` is true only for an `in_progress` activity. A participant has at most one `in_progress` activity at a time. | Assumption | `runtime-activity-context`, Spec 03 Design | A contract-conforming fake in tests. The "at most one" invariant is needed for criteria 6.2 and 6.5 (CS-4). |
| AS-3 | Identifiers are UUIDs behind one shared alias. | Assumption | Spec 01 U-16, Spec 03 PA-1 | Change of alias type only |
| AS-4 | One shared setting selects the release scope. | Assumption | Spec 03 PA-13 | See JD-4 |
| AS-5 | One backend instance, one application clock, PostgreSQL, synchronous endpoints and a synchronous SQLAlchemy session. | Assumption | `tech.md`, Spec 03 PA-14 | None needed for V1 |
| AS-6 | The Runtime activity view hosts one exported frontend component and passes it only `activity_id`. | Assumption | Spec 03 PA-21 | A stub in Runtime until agreed |
| AS-7 | The shared API access layer attaches the session credential to requests. | Assumption | Spec 03 PA-4, Spec 02 DD-3 review comment | A prop-based hand-over |
| AS-8 | Task content is not available to this module. Spec 01 states that task content must not flow to AI Interaction. | Assumption | Spec 01 Design | Mock scenarios are activity-independent (LD-7) |
| AS-9 | The cross-module transaction convention (`shared-conventions`, open decision 2) is undecided. This design needs no shared transaction. | Assumption | `shared-conventions` | None |
| AS-10 | V1 data volume is small (the extended draft estimates 20 messages per conversation). | Assumption | Extended draft, section 3.5 | Pagination before real data (RD-6) |

## Evaluation of Significant Design Alternatives

Evidence column names the source of the problem. "Blocks" says whether dependent implementation must wait. Details follow the register.

### Decision register

| ID | Topic | Class | Recommended V1 approach | Blocks |
| --- | --- | --- | --- | --- |
| OD-1 | Request that overlaps activity end | Joint, Research | Store an exchange authorized by a committed-state context read. Serve nothing after authorization fails. | Nothing. Mechanism decided 2026-12-29 (DG-10, DG-12). The analysis treatment is RD-1 |
| OD-2, OD-3 | Failed attempts and atomicity | Joint, Research | One transaction per turn after the response exists. A failed turn leaves nothing. | Nothing. Decided for synthetic Full V1 (DG-11, DG-12). Failed-prompt data is RD-2 |
| OD-4 | Request identity and retries | Local | Client `request_key`, unique constraint, retry returns the stored turn | Nothing. Decided 2026-12-29 (DG-12) |
| OD-5 | Concurrency and order | Local | One in flight in the UI. Server serializes per conversation. `sequence` assigned in the insert transaction. | Nothing. Decided 2026-12-29 (DG-12) |
| OD-6, OD-8 | Research logging of failures | Research | Operational log only | Nothing in V1 |
| OD-7 | Linkage and XD-10 | Joint | `participant_id` and `activity_id` only | Shared foundation, as XD-10 states |
| OD-9 | Mock source ownership | Established direction (A-4, XD-7), formal approval pending | In-module, replaceable | Nothing |
| OD-10 | AI waiting time | Research | Derive later from timestamps | Nothing in V1 |
| OD-11 | Frontend hosting and history endpoint | Joint | Exported `ChatPanel`. `GET` messages endpoint. | The history endpoint and the frontend composition |
| OD-12 | Ordering and pagination | Local, Research | Order by `sequence`, group by activity, no pagination | Nothing in V1 |
| OD-14 | Credential handling | Joint, Research | Opaque. Bearer header. Invalid or expired means Refusal. | Nothing, with a fake |
| OD-15, OD-16 | Research coverage, unrelated questions | Research | Ordinary records, no new field | Nothing in V1 |
| C1 | Maximum message length | Local | 10,000 characters | Nothing |
| C2 | Release scope selection | Joint | Shared setting, router registered only for `full` | Nothing |
| C3 | Mock content | Local | Scripted, deterministic, no latency by default | Nothing |

### Decided mechanism (DG-10 and DG-12)

Decided by Maor and Yehli on 2026-12-29, effective when the pull request that carries `Resolves: DG-10` and `Resolves: DG-12` merges with the approval of the developer who did not open it (`docs/integration-plan.md`, Section 5.2). It closes OD-1 to OD-4 for synthetic Full V1, together with the persistence and ordering rules that the request key depends on (OD-5). The sections named below are the normative text. This record adds no behavior to them.

| Topic | Decision | Normative text |
| --- | --- | --- |
| Overlap with the end of an activity (OD-1, JD-2, DG-10) | The committed-state authorization read is the decision point. A request authorized by it is completed and stored even if the activity ends before the commit, and no re-check happens at commit. A request read after the commit of the confirming submission is refused. Nothing is served after authorization fails, and nothing reopens the chat. Client display is suppressed from the moment the client has learned that the activity or access ended. A stale second tab can display an already-authorized response, which is a documented limitation of the synthetic demo. Submission never waits for chat. | `runtime-activity-context.md` (Behavior and invariants, open decision 3), "Ordering of chat authorization against the Runtime end boundary" (R1 to R7) |
| Persistence (OD-2, OD-3, JD-1) | One transaction per turn after the response exists. A failed turn leaves no record. | `ai-interaction-records-access.md`, "Chat turn", `interaction_record` |
| Request identity, replay and conflict (OD-4, LD-1) | The client generates one `request_key` per Logical Request. The key is unique per participant, activity and sender, so a turn is stored at most once. A replay with the same key and the exact same text returns the stored turn unchanged and does not call the source. The same key with different text returns 409 `request_key_reuse` and writes nothing. The key is internal and is not part of the records contract, so no contract field is needed. Overlapping requests with one key may each call the source. Exactly one commits, and the others return the stored turn, so exactly-once generation is not claimed. | OD-4, "Chat turn", "Retries, duplicates and concurrency" |
| Ordering under concurrency (OD-5, LD-2, LD-12) | A per-conversation advisory lock with a configured timeout (default 3 seconds), the key re-check and `MAX(sequence) + 1` inside the insert transaction. The unique constraints are the backstop. | OD-5, "Chat turn" |
| Failures and recovery (LD-4, LD-10) | One technical code, `technical_failure`, whose text never claims "saved" or "not saved". One request in flight. The key and the text live in component memory only. Retry reuses the key and the exact text. A request without a response after 30 seconds is aborted and treated as an unknown outcome. A confirmed Discard drops the key and the text, reloads the history once and never refills the composer. After a page refresh, a crash or an unmount, no Retry is possible, and the design claims no recoverability. | "Error Handling", "Recovery paths", "Behavior rules" |

The following stay as they are:

- The completion gates. The ordering tests are written before the chat path (Spec 04 Batch 3, Spec 03 Batch 10), and the concurrency and uncertain-outcome tests of Task 3.5 pass before Batch 3 merges.
- The trim order of "Delivery Priorities and Deferred Scope". The Discard action stays deferrable under it.
- The research decisions for the supervisors: RD-1 (analysis of turns around the end of an activity), RD-2 (failed-prompt data) and RD-4 (recording of refused and failed attempts). RD-3, RD-5 and RD-6 are not affected.

### OD-1. Request that overlaps activity completion

- **Problem and evidence.** An exchange can be authorized while the activity is `in_progress` and finish after Runtime confirms the submission. `runtime-activity-context` open decision 3 and XD-8 leave it open. Yehli (PR #10) supports the direction only as provisional, asks that submission stays independent of chat, asks how authorization is ordered against the end boundary (Spec 03 A2: receipt of the confirmed submission) and how late responses are suppressed, and warns that timestamps alone prove neither authorization nor delivery.
- **Alternatives.**
  - A. Re-check the Activity Context before commit and reject if inactive.
  - B. Store an exchange whose context read authorized it. Never re-check at commit.
  - C. Store the participant message and discard or mark the late response.
  - D. Store, then re-check after commit and withhold the content.
- **Recommended.** B, with frontend suppression of late display (14.14, 14.15).
- **Rationale.** A is still a check followed by a commit, so it narrows the window and does not close it. Closing it would need Runtime's row locks, which couples the modules. It also drops AI use that happened, which the guardrails warn against. C needs an unanswered message or a marker and so conflicts with OD-3 and the record shape. D adds a second Runtime call and a new failure mode and still cannot recall a response already generated. B needs no contract change and matches the provisional contract text.
- **Affected.** Runtime (`activity_active` turns false when the confirmation commits, `ended_at` is a receipt time), Monitoring (analysis of late records), research analysis.
- **Approval.** Developers for the mechanism (Joint). Supervisors for the analysis treatment (Research, RD-1).
- **Decision.** B is decided for the mechanism (DG-10, DG-12, "Decided mechanism"). The analysis treatment stays open (RD-1).
- **Blocks.** Nothing since DG-10 and DG-12. The ordering tests stay a completion gate of the send batch.

### OD-2 and OD-3. Failed attempts and persistence atomicity

- **Problem and evidence.** A turn has a participant message and an assistant message. Spec 04 recommends storing them together. Spec 05 (CG-8, OD-9, criteria 16.9 to 16.12) asks whether a participant message survives when no response is produced. Yehli (PR #10) prefers atomic stored pairs for synthetic Full V1, with the loss of failed prompts documented and research approval before real use. Both alternatives stay open (XD-9).
- **Alternatives.**
  - A. One transaction after generation. A failed turn leaves nothing.
  - B. Store the participant message first, then the assistant message in a second transaction, linked by an explicit key.
  - C. Store the participant message with a pending marker and update it later (an update, which conflicts with append-only records).
- **Recommended.** A.
- **Rationale.** It satisfies 7.1, 7.7, 8.2, 8.3 and 4.5 with one transaction owned by this module. It needs no cross-module transaction, so it does not depend on `shared-conventions` open decision 2. It gives a simple pairing guarantee: sequence `2k-1` is a participant message and `2k` is its answer. B needs an unanswered-message path and a pairing link in the contract. C breaks append-only. The cost of A is explicit. A prompt whose turn failed leaves no research trace, so counts of messages and the time of first contact (protocol 2.4.4) miss it. In V1 the scripted source does not fail, so the loss is theoretical. It matters before a real model is used (RD-2).
- **Affected.** `ai-interaction-records-access` open decision 1, Spec 05 requirement 16.
- **Approval.** Both developers for the contract guarantee. Supervisors for failed-prompt data before real participants.
- **Decision.** A is decided for synthetic Full V1 (JD-1, DG-11, DG-12). Failed-prompt data stays open (RD-2).
- **Blocks.** Nothing since DG-11 and DG-12.

#### Conflict check: Monitoring's preference versus atomic turns

| Layer | Finding |
| --- | --- |
| Spec 05 requirements 16.9 to 16.12 | No conflict. 16.9 preserves any stored unanswered message, which is vacuous when none exists. 16.10 applies where the provider guarantees that each response directly follows its message. Atomic turns give that guarantee for committed data. |
| Spec 05 OD-9 recommendation | Conflict. It asks Spec 04 to confirm that an accepted participant message stays recorded when no response is produced. Atomic turns do not do that. |
| Research effect | Failed prompts are invisible to researchers and to usage measures. Operational logs record a code and no content and are not research data. |
| Reversibility | The table already stores `request_key` on both rows of a turn. Retaining unanswered messages later means a changed flow and a contract extension (an explicit link or marker). It does not need a schema rewrite. |

This conflict is recorded and not resolved here (CF-1).

### OD-4. Request identity, retries and duplicate prevention

- **Problem and evidence.** Requirement 9 requires at most one record per sender for one Logical Request, and requires a retry to be told apart from a new message with identical content (9.6). The mechanism is open (`shared-conventions` open decision 3).
- **Alternatives.**
  - A. A client-generated `request_key` per Logical Request, unique per participant and activity and sender.
  - B. De-duplicate by content and time window.
  - C. A server-issued turn token fetched before sending.
- **Recommended.** A.
- **Rationale.** B violates 9.6 by construction. C adds a round trip and a table. A is the same principle as Spec 03 B5 and fits one unique index. The key lives on the two rows of a turn, so the database enforces 9.1. Two cases are kept apart. A replay finds a committed turn and returns it unchanged without calling the source. Overlapping requests with one key that all find no committed turn may each call the source, because generation runs before the lock. Exactly one commits. The others return the winner's stored turn and discard their own reply, so a committed response is never replaced and no duplicate is stored. The design does not claim exactly-once generation. The scripted source is deterministic and has no side effects, so the waste is harmless in V1. A real model would make it a cost and a provenance question, and a per-key in-flight guard would then be needed.
- **Affected.** Only this module's HTTP API and table. Runtime hosts the component and passes `activity_id` only, so no cross-module contract carries the field. The requirements list OD-4 as a contract decision because no contract defined the field. This design finds that none is needed (LD-1).
- **Approval.** Local, with mandatory peer review (persistence and duplicate prevention). Maor is asked to confirm that no contract is needed.
- **Decision.** A is decided by both developers (DG-12, "Decided mechanism"), including the confirmation that no contract field is needed.
- **Blocks.** Nothing since DG-12. The concurrency and uncertain-outcome tests of Task 3.5 stay a gate before the send batch merges.

#### Reuse of Spec 03 principles

| Spec 03 mechanism | Here | Reason |
| --- | --- | --- |
| Client key and unique constraint | Adopted | Same invariant |
| Content hash next to the key | Not adopted | The exact participant text is stored, so equality is compared directly |
| Activity row `FOR UPDATE` | Replaced by a per-conversation advisory lock | There is no owned activity row. The lock serializes sequence allocation and the key re-check. |
| Verified outcome after an uncertain commit (DA-2) | Adapted | The retry itself re-checks the key under the lock. A lock timeout is an unknown outcome. |
| Two codes, `not_confirmed` and `outcome_unknown` | Not adopted | Chat retries are idempotent and no interruption record exists. One code and an honest Hebrew message are enough. |
| Interruption record | Not adopted | Failure recording for research is deferred (OD-6, OD-8) |
| Key kept in `sessionStorage` | Not adopted | The retry needs the message text. Text is not kept in browser storage. The key lives in component memory. |
| `received_at` captured by the first route dependency | Adopted | Same measurement point for the participant message |
| Frontend generation counter against stale responses | Adopted | Criteria 14.14, 14.15 |
| `expected_activity_id` | Not needed | Runtime validates `activity_id` on every request |

### OD-5. Concurrent requests and ordering

- **Problem and evidence.** A second tab, a double click or a retry that overlaps its original can put two requests in flight. 7.4 requires a unique `sequence` that reproduces the order of turns, and insertion order is not assumed sufficient.
- **Alternatives.**
  - A. The UI allows one request in flight. The server serializes persistence per conversation with an advisory lock and assigns `sequence` inside the transaction.
  - B. The server rejects a second concurrent request with 409.
  - C. Optimistic: compute `max + 1`, insert, retry on a unique violation.
  - D. A conversation counter table.
- **Recommended.** A, with the unique constraint as a backstop.
- **Rationale.** B turns a harmless overlap, such as a retry racing its original, into a user-visible failure. C needs a retry loop that must tell a sequence clash from a duplicate key. D adds an entity for a counter. A adds one SQL call and also makes the key re-check race-free. Generation happens before the lock, so the lock is held only for the insert. The price is that overlapping requests with the same key may generate in parallel. Only the lock winner persists, and the others replay its stored turn.
- **Approval.** Local (peer review). The requirements ask that the server treatment of a second request be confirmed. The proposal is to queue it (serialize), not reject it.
- **Decision.** A is decided by both developers (DG-12, "Decided mechanism"): a second request is serialized, not rejected.
- **Blocks.** Nothing since DG-12.

### OD-6 and OD-8. Research logging of refused and failed attempts

Recommended: not recorded as research data in Full V1. A Refusal creates no record (3.9). A technical failure writes an operational log entry with a reason code and no content (8.6, 15.3). A failure marker would change the `sender` values of the contract. The guardrails require technical interruption to be distinguishable from participant behavior and the extended draft makes fault documentation essential (FR-30), so this is a decision before real participants (RD-4). Not a V1 blocker.

### OD-7. Linkage to participant and occurrence (XD-10)

Recommended: `participant_id` and `activity_id` only, with no experiment id and no submission reference (A-6). The linkage does not depend on a confirmed submission, so a started occurrence with chat and no submission stays linked (Yehli, PR #10). The three guarantees of XD-10 are that `participant_id` is unique across experiments and never reused (Spec 02), that each `activity_id` identifies one occurrence of one path (Spec 01), and that at most one confirmed submission exists for a `participant_id` and `activity_id` (Spec 03, criterion 6.12). They belong to those specs and are not created here. They are needed before the shared foundation. The conversation key of this module is the same pair, so it is unique per occurrence only if the first two hold.

### OD-9. Mock Response Source ownership

Established direction (A-4): owned by this module behind a replaceable interface. The alternatives (a field in the Runtime context, or an Experiments operation) add a contract change or a new dependency direction and are not designed. The scripted implementation is local (LD-7). Spec 03 D3 and `experiment-definition-access` open decision 4 need wording alignment (CS-2).

### OD-10. AI waiting time

Recommended (A-7): no separate measurement. Normal waiting stays inside Runtime's duration (10.5). The participant message `created_at` is the receipt time and the assistant message `created_at` is the time the response existed (LD-3), so the difference can be derived later. A simulated delay in the mock source is not a measurement. RD-5.

### OD-11. Frontend hosting and the history endpoint

- **Problem and evidence.** Runtime owns the activity view and chat availability. This module owns the chat component and history retrieval. No contract defines how they meet (Spec 03 D5, PA-21).
- **Alternatives.** A. Runtime imports one component exported from the `ai-interaction` feature and passes `activity_id`. B. Runtime renders chat UI from hooks exported by this module (splits ownership). C. A nested route that renders the chat as a route outlet (a panel is not a page). D. An embedded frame (too heavy).
- **Recommended.** A, and a participant-facing `GET` endpoint of this module.
- **Rationale.** A is the smallest interface and keeps request state inside the owner. It adds a frontend import from `runtime` to `ai-interaction`, which `structure.md` does not describe. The reverse import must not exist.
- **Approval.** Joint (JD-3). `structure.md` mentions route exports only.
- **Blocks.** The history endpoint and the frontend composition. Backend work with fakes does not wait.

### OD-12. Ordering across activities and pagination

Recommended: records are ordered by `sequence` within an activity. `list_interactions` returns activities grouped and ordered by `activity_id`, which carries no meaning. Monitoring groups by `activity_id` and orders groups by the planned path (`get_execution_path`). No pagination in V1. Spec 05 (12.11) retrieves all pages if pages exist. Size limits for real data are a decision before real participants (RD-6).

### OD-14. Credential handling

Recommended: the credential is opaque. The module reads the bearer value and passes it unchanged to `identify_participant`. It never parses the value, never issues one and never stores one. An invalid, missing or expired credential is a Refusal (401). Re-entry belongs to Runtime. Production authentication needs approval before real participants (RD-6).

### OD-15 and OD-16. Research coverage and unrelated questions

OD-15 is a release-scope confirmation (`docs/release-scope.md` already lists mocked chat and no-AI enforcement). OD-16: V1 keeps a clearly unrelated message and its Redirect Response as ordinary records (7.9, XD-11) and adds no field. Retention and analysis are for the supervisors before real participants (RD-3).

### C1 to C3

| ID | Decision | Rationale |
| --- | --- | --- |
| C1 | At most 10,000 characters per participant message, counted as Unicode code points. No limit on the number of turns. | Matches Spec 03's answer limit (PA-15). Task text and a draft CV can be pasted into the chat (protocol 2.3.3). The extended draft estimates 4 KiB per message, which is smaller. |
| C2 | The router is registered only when the shared `release_scope` setting is `full`. The default is `minimum`. | Minimum V1 then has no endpoints and no entry in OpenAPI (1.1). Fail-safe default. |
| C3 | A scripted, deterministic source that depends only on the current message text. No latency by default. | Testable, no external service, no task content (11.7) |

## Architecture

### Module placement

```text
backend/app/modules/ai_interaction/
  router.py        participant HTTP API, route dependencies, error mapping
  service.py       ChatService (send, history) and the public list_interactions
  authorization.py ActivityAuthorizer and the two gateways
  repository.py    all SQL for this module
  models.py        SQLAlchemy model InteractionRecord
  schemas.py       request, response and cross-module DTOs
  errors.py        Refusal, TechnicalFailure, RequestKeyReuse, InteractionStoreError
  mock_source.py   MockResponseSource interface and ScriptedMockSource
  mock_scenarios.py synthetic scenario data
frontend/src/features/ai-interaction/
  index.ts         exports ChatPanel only
  ChatPanel.tsx, MessageList.tsx, ChatComposer.tsx
  useChatConversation.ts, aiInteractionApi.ts, messages.he.ts
```

`backend/app/db_models.py` registers the model for Alembic. Model definitions stay in this module (`structure.md`). File names follow the snake_case and PascalCase conventions of `structure.md`.

### Dependencies

| Direction | Operation | Use | Allowed by `shared-conventions` |
| --- | --- | --- | --- |
| `ai_interaction` to `participants` | `identify_participant` | Every chat request | Yes |
| `ai_interaction` to `runtime` | `get_activity_context` | Every chat request | Yes |
| `monitoring` to `ai_interaction` | `list_interactions` | Researcher history view | Yes |
| `runtime` frontend to `ai-interaction` frontend | Exported `ChatPanel` | Hosting | Not covered (JD-3) |

There is no call from `runtime` or `participants` to this module and no import of `monitoring`. This module reads no table of another module and writes none. Only the provider functions named above cross the boundary.

### Component and architecture diagram

```mermaid
flowchart TB
    subgraph Browser["Browser (React, Hebrew RTL)"]
        RT["runtime feature<br/>ActivityPage and ChatHost"]
        CP["ai-interaction feature<br/>ChatPanel (activityId)"]
        API["shared/api<br/>requests, error layer,<br/>attaches the credential"]
        RT -->|"mounts only when Runtime<br/>says chat is available"| CP
        CP --> API
    end

    subgraph Backend["FastAPI modular monolith"]
        subgraph AI["ai_interaction (Spec 04)"]
            R["router.py<br/>POST and GET messages"]
            AUTH["ActivityAuthorizer<br/>identify, then fresh context"]
            SVC["ChatService<br/>send, history, replay"]
            SRC["MockResponseSource<br/>replaceable, no network"]
            REPO["InteractionRepository"]
            LIST["service.list_interactions"]
            R --> AUTH
            R --> SVC
            SVC --> SRC
            SVC --> REPO
            LIST --> REPO
        end
        PART["participants service<br/>identify_participant"]
        RUN["runtime service<br/>get_activity_context"]
        MON["monitoring (Spec 05)<br/>read only"]
        AUTH -->|"credential, opaque"| PART
        AUTH -->|"participant_id, activity_id"| RUN
        MON -->|"DTOs only"| LIST
    end

    DB[("PostgreSQL<br/>interaction_record<br/>owned by ai_interaction")]
    API -->|"HTTPS /api/v1/ai-interaction"| R
    REPO --> DB
```

Runtime's backend never calls this module. Runtime and Participants tables are not reachable from the repository.

### Release scope composition (C2)

`main.py` includes the router of this module only when `settings.release_scope == "full"`. The setting lives in `core/config.py`, defaults to `minimum`, and is read once at application composition. Runtime reads the same setting to omit `ai_access_allowed` from its activity payload (Spec 03 PA-13). Database tables are migrated in both scopes, because a table is not an exposure. In Minimum V1 no write path is reachable, so no record is created (1.2). `list_interactions` has no scope-specific behavior. Monitoring does not call it in Minimum V1 and does not treat an empty result as a finding there (Spec 05, 7.4). The API type generation and its drift check must use the `full` schema, which is a shared infrastructure item (JD-4).

### Injected collaborators and transactions

`ChatService` takes a database session, a clock (`core/clock.py`), a `MockResponseSource`, and two gateways, `ParticipantsGateway` and `RuntimeGateway`. The gateways default to the public service functions and are replaced by contract-conforming fakes in tests and while the other modules are unfinished. A fake uses the same DTOs and named errors as the contract.

| Operation | Transaction | Notes |
| --- | --- | --- |
| Identification, activity context | None of this module's | Reads inside other modules |
| Retry lookup | A read, ended before the source call | No transaction is held while the response is generated |
| Persist a turn | One transaction opened after the response exists | Advisory lock, key re-check, `max + 1`, two inserts, commit |
| History, `list_interactions` | A read on the caller's session | No writes |

The persist transaction needs no other module's session. It does not depend on the unresolved cross-module transaction convention (AS-9).

## Components and Interfaces

### Participant HTTP API

Base path `/api/v1/ai-interaction`, JSON, snake_case (`tech.md`). The OpenAPI schema is authoritative. The field names below are illustrative. Generated TypeScript types come from OpenAPI and are never edited by hand. Both endpoints are synchronous `def` handlers. The request credential is sent as `Authorization: Bearer <credential>`. The module removes the scheme prefix and passes the remaining text unchanged to `identify_participant`. It does not interpret it.

| Method and path | Purpose | Success | Other outcomes |
| --- | --- | --- | --- |
| `POST /activities/{activity_id}/messages` | Send one message and receive the answer | 200 `ChatTurnResponse`. A new turn and a replay look the same. | 401 `invalid_credential`, 403 `chat_unavailable`, 409 `request_key_reuse`, 422, 503 `technical_failure` |
| `GET /activities/{activity_id}/messages` | Read the conversation of this activity | 200 `ChatHistoryResponse`. An empty list is valid. | 401, 403, 422 (malformed id), 503 |

```python
# Illustrative shapes, not final code. Pydantic v2.
class SendMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")   # a client-supplied participant_id is rejected
    request_key: UUID                           # one per Logical Request, created by the client
    content: str                                # not blank, at most 10,000 characters, stored unmodified

class InteractionMessage(BaseModel):            # participant-facing view of one record
    interaction_id: UUID
    sequence: int
    sender: Literal["participant", "assistant"]
    content: str
    created_at: datetime

class ChatTurnResponse(BaseModel):
    participant_message: InteractionMessage
    assistant_message: InteractionMessage

class ChatHistoryResponse(BaseModel):
    messages: list[InteractionMessage]          # ordered by sequence
```

Errors use the FastAPI `detail` shape. A Refusal or technical failure carries an object with one stable `code` and nothing else (3.10, 8.5). The full list is under "Error Handling".

### Interface provided to `monitoring`

```python
# Illustrative. A DTO is returned, never an ORM object (shared-conventions, decision 2).
class InteractionRecord(BaseModel):
    interaction_id: UUID
    participant_id: UUID
    activity_id: UUID
    sequence: int
    sender: Literal["participant", "assistant"]
    content: str
    created_at: datetime

def list_interactions(db: Session, participant_id: UUID,
                      activity_id: UUID | None = None) -> list[InteractionRecord]: ...
```

| Behavior | Rule |
| --- | --- |
| Filter | `participant_id` always. `activity_id` when given (12.4). |
| Order | `activity_id`, then `sequence`. Consumers group by `activity_id` and must not read meaning into the order of groups (OD-12). |
| Unknown or empty | An empty list, never an error (12.5). |
| Failure | A technical failure raises `InteractionStoreError`. It is never an empty list (12.11). |
| State independence | No call to Runtime and no check of assigned access. Recorded history stays readable after the activity ends (12.10). |
| Side effects | None (12.6). Not reachable by any participant route (12.8). |

The `db` parameter follows the session-first convention of the Spec 01 and Spec 02 Designs. The name `InteractionStoreError` and the session parameter are part of the Agreed contract (`ai-interaction-records-access.md`, failure cases, and `shared-conventions.md`, decision 9).

### Interfaces consumed

| Gateway | Calls | Outcome mapping |
| --- | --- | --- |
| `ParticipantsGateway.identify(credential)` | `participants.identify_participant` | `participant_id`. `InvalidCredential` becomes a Refusal. Any other exception becomes a technical failure. |
| `RuntimeGateway.get_context(participant_id, activity_id)` | `runtime.get_activity_context` | `ai_access_allowed`, `activity_active`. `NotAssigned` and `ActivityNotFound` become a Refusal. Any other exception becomes a technical failure. |

A gateway catches a broad exception only to turn an error outside the contract into a technical failure, so that the request fails closed (2.4, 3.6). It never interprets a named domain error as anything but the outcome in the table.

### Per-request enforcement

`ActivityAuthorizer` runs as a route dependency, so it executes before the request body is validated.

```python
def authorize(self, credential: str | None, activity_id: UUID) -> AuthorizedActivity:
    if not credential:
        raise Refusal(INVALID_CREDENTIAL)          # nothing to identify
    try:
        participant_id = self.participants.identify(credential)
    except InvalidCredential:
        raise Refusal(INVALID_CREDENTIAL)
    except Exception as exc:                        # not a contract error
        raise TechnicalFailure("identification_failed") from exc
    try:
        context = self.runtime.get_context(participant_id, activity_id)   # fresh, every request
    except (NotAssigned, ActivityNotFound):
        raise Refusal(CHAT_UNAVAILABLE)
    except Exception as exc:
        raise TechnicalFailure("context_failed") from exc
    if not (context.ai_access_allowed and context.activity_active):
        raise Refusal(CHAT_UNAVAILABLE)
    return AuthorizedActivity(participant_id, activity_id)
```

- The result is used for the one request that obtained it. It is never cached, and a retry-recognition result never replaces it (3.2).
- The only identity used for queries and records is `AuthorizedActivity.participant_id` (2.2).
- FastAPI resolves route dependencies before it validates body fields. A body that is not parseable JSON is rejected earlier with a 422 that contains no activity data. A test asserts that a request with an invalid credential and an invalid body gets a 401, so a framework change would be caught (LD-5, test I-3).

### Chat turn

```python
def send_message(self, auth, request, received_at):
    key = TurnKey(auth.participant_id, auth.activity_id, request.request_key)

    stored = self.repository.find_turn(key)             # read, no lock
    self.db.rollback()                                  # end the read transaction
    if stored is not None:                              # committed turn: replay, no source call
        return self._replay(stored, request.content)
    # No committed turn yet. Overlapping requests with this key may all reach the
    # source below. That speculative generation is accepted (not exactly-once).

    try:
        reply = self.source.generate(MockRequest(content=request.content))
    except MockSourceError as exc:
        raise TechnicalFailure("generation_failed") from exc
    responded_at = self.clock.now()

    try:
        with self.db.begin():                           # one transaction for the whole turn
            self.repository.lock_conversation(auth.participant_id, auth.activity_id)
            stored = self.repository.find_turn(key)    # re-check under the lock
            if stored is not None:                      # another request committed first:
                return self._replay(stored, request.content)  # return its turn, drop our reply
            first = self.repository.next_sequence(auth.participant_id, auth.activity_id)
            turn = build_turn(auth, key, request.content, reply.content,
                              first, received_at, responded_at)
            self.repository.insert_turn(turn)           # both rows
    except DBAPIError as exc:                           # includes lock timeout and integrity errors
        raise TechnicalFailure(classify(exc)) from exc
    return turn

def _replay(self, stored, content):
    if stored.participant.content != content:
        raise RequestKeyReuse()
    if stored.assistant is None:                        # cannot happen under atomic inserts
        raise TechnicalFailure("incomplete_turn")       # never fabricate the missing half
    return stored
```

- `received_at` comes from a clock reading taken by the first route dependency, before identification, using the injected clock.
- The source is called outside any transaction and before the lock. The lock is held only for the re-check and the inserts.
- `lock_conversation` runs `SELECT pg_advisory_xact_lock(hashtextextended('ai_interaction:' || :participant_id || ':' || :activity_id, 0))` after `SET LOCAL lock_timeout`. A hash collision between two conversations only causes an unneeded wait. The unique constraints stay the final guard. The lock timeout is a setting (default 3 seconds). It is expected to apply to advisory locks, and test I-8 confirms it on the pinned PostgreSQL version.
- `next_sequence` is `COALESCE(MAX(sequence), 0) + 1` for the conversation. Because turns are always complete, the result is odd. The repository checks that and raises a technical failure otherwise.
- If an insert still raises a violation of `uq_interaction_request`, the repository rolls back and runs the replay lookup once. A violation of `uq_interaction_sequence` means the lock was bypassed. It is logged and reported as a technical failure.
- History is `repository.list_conversation(participant_id, activity_id)` ordered by `sequence`, with both ids mandatory in the signature, so no query can omit one.

### Mock Response Source

```python
@dataclass(frozen=True)
class MockRequest:
    content: str            # the current message only. No ids, no history, no task content.

@dataclass(frozen=True)
class MockResponse:
    content: str

class MockResponseSource(Protocol):
    def generate(self, request: MockRequest) -> MockResponse: ...   # raises MockSourceError
```

`ScriptedMockSource` implements it from data in `mock_scenarios.py`. Rows below show the structure. The Hebrew fixtures are written and reviewed by the developer.

| Scenario | Kind | Example trigger | Reply |
| --- | --- | --- | --- |
| `plans_compare` | Directly related | The message mentions a plan, a price or an amount of data | A synthetic reply about comparing price, data and contract length |
| `cv_experience` | Directly related | The message mentions a CV or work experience | A synthetic reply about describing experience |
| `skills_market` | Indirectly related | A question about which skills employers want | A synthetic general reply |
| `unrelated_weather` | Clearly unrelated | The weather in a foreign country | The Redirect Response |
| `unrelated_sports` | Clearly unrelated | Sports results | The Redirect Response |
| default | Neutral | No scenario matches | A short synthetic reply that asks for more detail |

- The Redirect Response is fixed text: "אני כאן כדי לעזור במשימה הנוכחית. אשמח לענות על שאלות שקשורות אליה." (4.6). It is produced only by the two scenarios designated unrelated. A message that matches no scenario never receives it (4.7, 5.6).
- Matching runs on a casefolded, Unicode-normalized copy of the message. The stored content is never changed (7.2).
- The reply depends only on the current message, so it is deterministic and does not change with conversation history or timing.
- The source cannot see the activity (AS-8). Triggers are therefore activity-independent and are chosen to be unrelated to every V1 demo task. This is a limitation of V1 and is not a relevance classifier (11.7).
- Optional simulated delay: `MOCK_RESPONSE_DELAY_MS`, default 0. It exists to show the pending state in a demo. Tests use a fake source that blocks on an event.
- No network call, no provider, no participant data (11.2 to 11.4). The source has no access to the repository or the clock.
- **Seam for a real model.** A later source takes a history that the service builds from this participant's and this activity's records only, may be asynchronous, and records provenance. That changes the interface and one call site. The table, the DTOs and the contract stay as they are (11.5).

### Validation

| Rule | Behavior |
| --- | --- |
| `content` is empty or contains only whitespace (Python `str.strip()` is empty, which includes Unicode whitespace) | 422 with type `blank_content` (5.1) |
| `content` longer than 10,000 characters | 422 with the standard `string_too_long` type (5.2, C1) |
| `request_key` missing or not a UUID, an unknown field, a wrong type | 422 in the standard shape (5.3) |
| Content unrelated to the activity | Never rejected (5.6) |
| The stored text | The original string. A trimmed or normalized copy is never stored (7.2). |

A custom type name comes from `PydanticCustomError`, so the frontend maps codes and never message text. A rejected request calls no source and writes nothing (5.4). The frontend applies the same two rules before it sends.

**Validation error privacy (LD-15).** FastAPI's default 422 body lists, per error, `loc`, `msg`, `type` and also `input` and sometimes `ctx`. `input` echoes the offending value, which can be raw message content, and `msg` for some types quotes the value (for example UUID parse errors). The sanitizing behavior below is required for every route of this module. **Registration scope (decided 2026-12-24, JD-8, DG-15: mechanism (a), the application-level handler).** FastAPI registers exception handlers on the application (`app.add_exception_handler` or `@app.exception_handler`), and `APIRouter` has no exception-handler registration, so this design does not assume a router-level handler. Two supported mechanisms exist. (a) An application-level `RequestValidationError` handler registered in `main.py`, which is shared infrastructure and changes the 422 body of every module, which is the working direction because the same leak applies to every module. (b) A route-scoped mechanism, a custom `APIRoute` subclass set as `route_class` of this module router, whose route handler catches `RequestValidationError` for that router only. Mechanism (a) is chosen and FND-4 already registers it in `backend/app/core/errors.py`. The rules below hold for it. The application-level handler also needs a handler for unexpected exceptions with the same rules. The behavior, with these rules:

- The body keeps the standard shape, `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`. `msg` is replaced by a fixed text chosen from the `type`, so no submitted value can appear in it. `loc` is rebuilt before it reaches the response or a log: segments that are known schema names (`body`, `path`, `header`, `content`, `request_key`, `activity_id`) and integer indices are kept, and any other segment, such as the name of an unexpected JSON field that a participant chose, is replaced by the fixed placeholder `"<unknown_field>"`. A participant can therefore not smuggle text into the response or the log through a field name.
- `input`, `ctx`, `url` and the request body are never copied to the response.
- The credential is read from the `Authorization` header, which is not part of the validated body, and is never echoed. A validation error that involves the `activity_id` path value reports only `loc` and `type`.
- Operational logs for a validation failure carry the route name, the list of sanitized `loc` and `type` pairs and the correlation id only. Never `exc.errors()` with inputs, `exc.body`, the raw request body, headers or the exception text.
- The same rule applies to the 401/403/503 bodies and to the handler for unexpected exceptions. No debug mode or framework exception log may print request bodies.

### Internal components

```mermaid
classDiagram
    class ActivityAuthorizer {
        +authorize(credential, activity_id) AuthorizedActivity
    }
    class ChatService {
        +send_message(auth, request, received_at) ChatTurn
        +get_history(auth) list~InteractionMessage~
    }
    class InteractionRepository {
        +find_turn(key) ChatTurn
        +lock_conversation(participant_id, activity_id)
        +next_sequence(participant_id, activity_id) int
        +insert_turn(turn)
        +list_conversation(participant_id, activity_id) list~InteractionRecord~
        +list_for_monitoring(participant_id, activity_id) list~InteractionRecord~
    }
    class MockResponseSource {
        <<interface>>
        +generate(request) MockResponse
    }
    class ScriptedMockSource {
        -scenarios
    }
    class ParticipantsGateway {
        <<interface>>
        +identify(credential) UUID
    }
    class RuntimeGateway {
        <<interface>>
        +get_context(participant_id, activity_id) ActivityContext
    }
    class Clock {
        <<interface>>
        +now() datetime
    }
    ActivityAuthorizer ..> ParticipantsGateway : uses
    ActivityAuthorizer ..> RuntimeGateway : uses
    ChatService ..> InteractionRepository : uses
    ChatService ..> MockResponseSource : uses
    ChatService ..> Clock : uses
    ScriptedMockSource ..|> MockResponseSource : realizes
```

The classes show responsibilities and seams. `ChatService` never imports another module. The two gateways are the only code that does.

### Domain exceptions

| Exception | Raised by | Becomes |
| --- | --- | --- |
| `Refusal(code)` with `INVALID_CREDENTIAL` or `CHAT_UNAVAILABLE` | `ActivityAuthorizer` | 401 or 403 |
| `TechnicalFailure(reason)` | `ActivityAuthorizer`, `ChatService`, and the catch-all at the endpoint boundary | 503 and one log entry |
| `RequestKeyReuse` | `ChatService` replay check | 409 |
| `MockSourceError` | `MockResponseSource` | `TechnicalFailure("generation_failed")` |
| `InteractionStoreError` | `list_interactions` | Raised to the consumer. Monitoring treats it as an unavailable read. |
| Consumed: `InvalidCredential`, `NotAssigned`, `ActivityNotFound` | `participants`, `runtime` | A Refusal, through the gateways only |

## Data Models

### `interaction_record`

Owned by `ai_interaction`, created by Alembic, registered in `db_models.py`. Timestamps are `timestamptz` UTC. The identifier type follows the shared UUID alias (AS-3).

| Column | Type | Constraint | Notes |
| --- | --- | --- | --- |
| `interaction_id` | uuid | Primary key | Generated by the service before the insert |
| `participant_id` | uuid | Not null | Taken from `identify_participant`, never from the request |
| `activity_id` | uuid | Not null | The activity that Runtime authorized for this participant on this request |
| `sequence` | integer | Not null, at least 1 | Per participant and activity. Participant rows are odd, assistant rows even. |
| `sender` | text | Not null, `participant` or `assistant` | |
| `content` | text | Not null, not empty | Exactly as supplied or produced |
| `created_at` | timestamptz | Not null | From the injected clock. No database default. |
| `request_key` | uuid | Not null | Internal. The same value on both rows of a turn. Not exposed. |

| Constraint | Definition | Protects |
| --- | --- | --- |
| `uq_interaction_sequence` | Unique on (`participant_id`, `activity_id`, `sequence`) | Order, no duplicate position (7.4) |
| `uq_interaction_request` | Unique on (`participant_id`, `activity_id`, `request_key`, `sender`) | At most one record per sender for one Logical Request (9.1) |
| `ck_interaction_sender` | `sender` is one of the two values | Contract values |
| `ck_interaction_parity` | A participant row has an odd `sequence`. An assistant row has an even one. | A structural pairing check under atomic turns (LD-9). Dropped if OD-3 chooses the alternative. |
| `ck_interaction_content` | `char_length(content) > 0` | No empty content |

The unique constraints also serve the history and `list_interactions` queries through their leading columns. The maximum message length is enforced by the application only, so a longer assistant message from a later model needs no migration. There is no foreign key to `participants` or Runtime tables. A cross-module key would tie migration order of parallel work for no gain. The two ids are verified through the public interfaces on every write path (LD-8).

A conversation is a derived grouping of (`participant_id`, `activity_id`). It has no table.

### Timestamp semantics (LD-3)

| Record | `created_at` | Reason |
| --- | --- | --- |
| Participant message | The server time at which the chat request was received, captured by the first route dependency | Same measurement point as Runtime's `received_at` (Spec 03 A2). Time of first contact does not include response latency. |
| Assistant message | The server time at which the response existed, after the source returned and before the transaction | The difference between the two is the response latency |

Both are server-side and authoritative, and client times are never used (7.3). Persistence time is not stored. `sequence` is the authority on order, and `created_at` may be out of order between two concurrent turns that were serialized by the lock. A timestamp shows when a message was received or produced. It does not show that the request was authorized at that instant, that the content was delivered or that it was read.

### Not stored

The assigned condition or `ai_access_allowed` (13.2), activity state, an experiment id, a submission reference, any delivered, displayed or read flag (13.3), credentials, device or network data, an authorization time, model, prompt or other provenance, and an edit history. A later addition is a nullable column and a contract change.

### Entity relationship diagram

```mermaid
erDiagram
    PARTICIPANT ||..o{ INTERACTION_RECORD : "participant_id (logical link, no foreign key)"
    ACTIVITY_OCCURRENCE ||..o{ INTERACTION_RECORD : "activity_id (logical link, no foreign key)"
    INTERACTION_RECORD {
        uuid interaction_id PK
        uuid participant_id "not null, from identify_participant"
        uuid activity_id "not null, authorized by Runtime"
        int sequence "unique with participant_id and activity_id"
        text sender "participant or assistant"
        text content "exact text"
        timestamptz created_at "server clock"
        uuid request_key "internal, unique with ids and sender"
    }
    PARTICIPANT {
        uuid participant_id "owned by participants"
    }
    ACTIVITY_OCCURRENCE {
        uuid activity_id "defined by experiments, state owned by runtime"
    }
```

`PARTICIPANT` and `ACTIVITY_OCCURRENCE` are shown only to mark ownership boundaries. This module has no tables for them and does not read their tables.

### Mapping of fields

| Field | Participant response | `list_interactions` | Stored |
| --- | --- | --- | --- |
| `interaction_id`, `sequence`, `sender`, `content`, `created_at` | Yes | Yes | Yes |
| `participant_id`, `activity_id` | No (the client already knows `activity_id`) | Yes | Yes |
| `request_key` | No | No | Yes |

## Key Interaction Flows

### Use cases

Mermaid has no native UML use-case diagram. The diagram below approximates UML use-case notation with a flowchart. Actors stand outside the system boundary, system actors carry a stereotype, `include` and `extend` are dashed arrows (the arrow of an `extend` points at the extended use case), and the release scope is stated in the boundary title. The textual use cases that follow carry the detail.

```mermaid
flowchart LR
    P["«actor»<br/>Participant<br/>activity with AI allowed"]
    NP["«actor»<br/>Participant<br/>no-AI or ended activity"]
    PM["«system actor»<br/>Participants module"]
    RM["«system actor»<br/>Runtime module"]
    R["«actor»<br/>Researcher"]

    subgraph AIB["System boundary: AI Interaction module, Full V1 only"]
        UC1(["UC-1 Send message"])
        UC2(["UC-2 View conversation history"])
        UC3(["UC-3 Retry message"])
        UC4(["UC-4 Identify participant"])
        UC5(["UC-5 Authorize request"])
        UC6(["UC-6 Obtain mock response"])
        UC7(["UC-7 Persist turn"])
        UC8(["UC-8 Refuse request"])
        UC9(["UC-9 Read interaction records"])
        UC11(["UC-11 Attempt chat request"])
    end

    subgraph MONB["Context: Monitoring module, Spec 05"]
        UC10(["UC-10 View recorded conversation"])
    end

    P --- UC1
    P --- UC2
    NP --- UC11
    R --- UC10
    UC4 --- PM
    UC5 --- RM
    UC1 -.->|"«include»"| UC4
    UC1 -.->|"«include»"| UC5
    UC1 -.->|"«include»"| UC6
    UC1 -.->|"«include»"| UC7
    UC2 -.->|"«include»"| UC4
    UC2 -.->|"«include»"| UC5
    UC11 -.->|"«include»"| UC4
    UC11 -.->|"«include»"| UC5
    UC3 -.->|"«extend»<br/>outcome failed or unknown"| UC1
    UC8 -.->|"«extend»<br/>identification or authorization fails"| UC1
    UC8 -.->|"«extend»<br/>identification or authorization fails"| UC2
    UC8 -.->|"«extend»<br/>identification or authorization fails"| UC11
    UC10 -.->|"«include»"| UC9
```

The Researcher reaches recorded conversations only through Monitoring (UC-10). No participant route reaches UC-9 (12.8). The no-AI participant has no chat control in the interface (14.3), so UC-11 only happens through a stale page or a direct request, and its only outcome is UC-8.

| ID | Use case | Actor | Precondition | Main flow | Alternative outcomes | Requirements |
| --- | --- | --- | --- | --- | --- | --- |
| UC-1 | Send message | Participant (AI allowed) | Full V1. Activity `in_progress`, `ai_access_allowed` true. | Type and send. UC-4, UC-5. Validate. UC-6. UC-7. The two messages appear in order. | Refusal (UC-8). Validation error, the text stays for correction. Technical failure, then UC-3. Key conflict (409). | 3, 4, 5, 7, 9, 14 |
| UC-2 | View conversation history | Participant (AI allowed) | As UC-1 | The panel loads or refreshes. UC-4, UC-5. The stored messages of this activity are shown once each. | Refusal (UC-8). Technical failure, a retry control. No records are created. | 6, 9.8, 14.8 |
| UC-3 | Retry message | Participant | The last send ended in a technical failure or an unknown outcome and chat is still available | Resend the same text with the same key. UC-4, UC-5 again. The stored turn is returned, or the turn is processed once. | Refusal. The original content is not returned (9.2 to 9.4). | 9, 14.11, 14.20 |
| UC-4 | Identify participant | Participants module | A credential on the request | `identify_participant` returns `participant_id`. | `InvalidCredential` leads to a Refusal. Another failure is a technical failure. | 2 |
| UC-5 | Authorize request | Runtime module | A participant is identified | A fresh `get_activity_context` shows access allowed and the activity active. | A Refusal or a technical failure. | 3 |
| UC-6 | Obtain mock response | Mock Response Source | An authorized, valid, new request | `generate(content)` returns the reply. | A failure is a technical failure. Nothing is substituted. | 4, 11 |
| UC-7 | Persist turn | Database | A reply exists | One transaction stores both messages. | A failure rolls back. Nothing is stored. | 7, 8, 9 |
| UC-8 | Refuse request | Participant, system | Identification or authorization failed | 401 or 403 with a code. No content, no record, no source call. | None | 2.3, 3.3 to 3.5, 3.8 to 3.11 |
| UC-9 | Read interaction records | Monitoring module | Full V1 | `list_interactions` returns DTOs for the ids given. | A failed read is an error. | 12 |
| UC-10 | View recorded conversation | Researcher | Full V1, Monitoring access (Spec 05) | Monitoring verifies the participant and occurrence, then shows the records. | Monitoring states unavailable or unverifiable. | Spec 05 R16 |
| UC-11 | Attempt chat request | Participant (no-AI or ended activity) | A stale page or a direct request | UC-4, UC-5, then UC-8. | None | 1.4, 1.5, 3.3, 3.4 |

### Successful chat turn

```mermaid
sequenceDiagram
    autonumber
    actor U as Participant
    participant FE as ChatPanel (browser)
    participant RT as ai_interaction router
    participant PT as participants.identify_participant
    participant RN as runtime.get_activity_context
    participant SV as ChatService
    participant MS as MockResponseSource
    participant DB as PostgreSQL

    U->>FE: Type a message and press send
    FE->>FE: Create request_key, show the pending state
    FE->>RT: POST messages (Bearer credential, request_key, content)
    RT->>RT: received_at = clock.now()
    RT->>PT: identify_participant(credential)
    PT-->>RT: participant_id
    RT->>RN: get_activity_context(participant_id, activity_id)
    RN-->>RT: ai_access_allowed true, activity_active true
    RT->>RT: Validate the body (not blank, length, request_key)
    RT->>SV: send_message(auth, request, received_at)
    SV->>DB: Find turn by participant, activity and request_key
    DB-->>SV: none
    SV->>MS: generate(content)
    MS-->>SV: reply content
    SV->>SV: responded_at = clock.now()
    SV->>DB: BEGIN, advisory lock on the conversation
    SV->>DB: Re-check request_key, compute next sequence
    SV->>DB: INSERT participant row (n) and assistant row (n+1)
    SV->>DB: COMMIT
    DB-->>SV: committed
    SV-->>RT: ChatTurn as stored
    RT-->>FE: 200 ChatTurnResponse
    FE->>FE: Merge by interaction_id, clear the pending state
    FE-->>U: Both messages shown in sequence order
```

The response contains exactly the stored assistant content and is built after the commit (4.4, 7.7). A 200 shows that the turn is durable. It does not show that the browser displayed it.

### History retrieval and refusal

```mermaid
sequenceDiagram
    autonumber
    participant FE as ChatPanel
    participant RT as router and ActivityAuthorizer
    participant PT as participants
    participant RN as runtime
    participant SV as ChatService
    participant DB as PostgreSQL

    FE->>RT: GET messages (Bearer credential)
    RT->>PT: identify_participant(credential)
    alt missing or invalid credential
        PT-->>RT: InvalidCredential
        RT-->>FE: 401 invalid_credential (Refusal, no activity data)
    else identification technical failure
        PT--xRT: unexpected error
        RT-->>FE: 503 technical_failure (log entry, no content)
    else identified
        PT-->>RT: participant_id
        RT->>RN: get_activity_context(participant_id, activity_id)
        alt NotAssigned, ActivityNotFound, access not allowed or activity not active
            RN-->>RT: refusal condition
            RT-->>FE: 403 chat_unavailable (Refusal, no content)
        else context technical failure
            RN--xRT: unexpected error
            RT-->>FE: 503 technical_failure
        else authorized
            RN-->>RT: allowed and active
            RT->>SV: get_history(participant_id, activity_id)
            SV->>DB: SELECT where participant_id and activity_id ORDER BY sequence
            alt read succeeds
                DB-->>SV: records, possibly none
                SV-->>RT: messages
                RT-->>FE: 200 ChatHistoryResponse (an empty list is valid)
            else read fails
                DB--xSV: error
                SV-->>RT: technical failure
                RT-->>FE: 503 technical_failure (never an empty list)
            end
        end
    end
```

### Retries, duplicates and concurrency

The first diagram follows a lost response. The second follows overlapping requests. The third follows an uncertain commit.

```mermaid
sequenceDiagram
    autonumber
    participant FE as ChatPanel
    participant RT as router and authorizer
    participant SV as ChatService
    participant DB as PostgreSQL

    Note over FE,DB: First attempt. The turn was stored but the response was lost.
    FE->>RT: POST message (request_key K, content C)
    RT->>SV: send_message (authorized)
    SV->>DB: persist the turn, commit succeeds
    RT--xFE: response lost (timeout or network error)
    FE->>FE: Show failed or could not be confirmed, keep K and C in memory

    Note over FE,DB: Retry with the same key. Authorization is repeated.
    FE->>RT: POST message (request_key K, content C)
    RT->>RT: identify and fresh get_activity_context
    alt still authorized
        RT->>SV: send_message
        SV->>DB: find turn by participant, activity and K
        DB-->>SV: the stored pair
        SV-->>RT: original records (no source call, no insert)
        RT-->>FE: 200 original messages
        FE->>FE: Merge by interaction_id, shown once
    else Refusal (activity ended or access lost)
        RT-->>FE: 403 chat_unavailable (original content not returned)
    end

    Note over FE,DB: Same key with different content
    FE->>RT: POST message (request_key K, content C2)
    RT->>SV: send_message (authorized)
    SV->>DB: find turn by K
    DB-->>SV: stored pair with content C
    SV-->>RT: RequestKeyReuse
    RT-->>FE: 409 request_key_reuse (nothing written)
```

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A (key K)
    participant B as Request B (retry, same key K)
    participant C as Request C (new key L)
    participant DB as PostgreSQL

    Note over A,C: All three are authorized and found no committed turn for their key. Each ran the source speculatively and holds its own reply.
    A->>DB: BEGIN, advisory lock on the conversation
    B->>DB: BEGIN, advisory lock (waits)
    C->>DB: BEGIN, advisory lock (waits)
    A->>DB: re-check K (none), insert sequences 1 and 2
    A->>DB: COMMIT
    DB-->>B: lock granted
    B->>DB: re-check K
    DB-->>B: found, sequences 1 and 2
    B->>DB: COMMIT with no writes
    Note over B: B returns A's committed turn unchanged. Its own generated reply is discarded and never stored.
    DB-->>C: lock granted
    C->>DB: re-check L (none), insert sequences 3 and 4
    C->>DB: COMMIT
    Note over C: Pairs stay adjacent. Order follows lock acquisition and not receipt time.
```

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A (key K)
    participant B as Retry B (same key K)
    participant DB as PostgreSQL

    A->>DB: BEGIN, lock, insert sequences 1 and 2
    A->>DB: COMMIT
    DB--xA: acknowledgement lost, outcome unknown
    A->>A: respond 503 technical_failure (no claim about persistence)
    Note over B: B repeats identification and authorization, then looks up K.
    B->>DB: BEGIN, advisory lock
    alt A's commit took effect
        DB-->>B: lock granted
        B->>DB: re-check K
        DB-->>B: found, B returns the original turn
    else A's transaction rolled back
        DB-->>B: lock granted
        B->>DB: re-check K
        DB-->>B: not found, B inserts the turn once
    else lock wait exceeds lock_timeout
        DB-->>B: lock_not_available
        B->>B: respond 503 technical_failure, the client may retry again
    end
```

A replay of a committed turn needs no lock and no source call (first diagram). Overlapping requests with the same key may each call the source, but only the lock winner persists, and the others return the stored turn (second diagram). A retry is the verification. Under the conversation lock, the key re-check resolves an unresolved original transaction, so no separate verification mechanism or "not confirmed" state is needed. At most one turn exists for a key in every branch (AP-7, AP-10).

### Request that overlaps activity completion

```mermaid
sequenceDiagram
    autonumber
    participant FE as ChatPanel
    participant RV as Runtime activity view
    participant AI as ai_interaction
    participant RN as Runtime service
    participant MS as MockResponseSource
    participant DB as PostgreSQL
    participant X as Stale tab or direct client

    FE->>AI: POST message (request_key K)
    AI->>RN: get_activity_context (fresh)
    RN-->>AI: access allowed, activity_active true
    Note over AI: Authorized by the committed-state read (decided rule, OD-1, DG-10)
    AI->>MS: generate(content)
    RV->>RN: Submit the answer (independent of chat, never waits for it)
    RN->>RN: Commit the confirmed submission, activity_active becomes false
    RN-->>RV: Confirmation, ended_at is the receipt time of the submission
    RV->>RV: Unmount ChatHost, abort pending chat requests
    MS-->>AI: reply
    AI->>DB: BEGIN, lock, insert the pair, COMMIT
    Note over AI,DB: The turn is durable. Persisted does not mean delivered or read.
    AI-->>FE: 200 turn (no listener, request aborted or panel unmounted)
    Note over FE: The response is discarded and nothing is displayed (14.14, 14.15)
    X->>AI: Any later send, retry or history request
    AI->>RN: get_activity_context (fresh)
    RN-->>AI: activity_active false
    AI-->>X: 403 chat_unavailable (no content, nothing reopened)
```

The diagram shows the rule decided by DG-10 and DG-12. How such turns are treated in analysis stays open (RD-1).

### Ordering of chat authorization against the Runtime end boundary

Three server instants matter. Runtime sets `ended_at` to the receipt time of the confirming submission (Spec 03 A2). Runtime reports `activity_active` false when that submission's transaction commits. A chat request is authorized by a `get_activity_context` read, which sees committed state only. The authorization decision point is that committed-state read. The receipt time of the chat request is not the decision point, and it is not compared with `ended_at` to decide anything.

| Rule | Statement |
| --- | --- |
| R1 | A request whose context read happens before the submission commits is authorized, whatever its receipt time is relative to `ended_at`. |
| R2 | A request whose context read happens after the commit is refused. |
| R3 | Persistence does not re-check. A turn authorized under R1 is stored even if the response is produced after the commit. |
| R4 | After a Refusal, no send, retry or history request returns content, and nothing reopens the chat. |
| R5 | A response already generated cannot be recalled. The frontend does not display it after the panel is unmounted or a Refusal was learned. |
| R7 | The UI suppression guarantee (R5) holds only from the moment the client has learned that the activity or the access ended, by a Refusal, by Runtime unmounting the panel, or by an activity change. Before that, a tab that does not know yet can display an already-authorized response. Example: tab B still shows the activity after tab A submitted, a request from tab B is authorized before the commit and its response arrives at tab B before tab B learns of the completion. That display is a known limitation of the synthetic demo. No synchronization mechanism between tabs (broadcast, polling or push) is added unless both developers agree. |
| R6 | Submission never waits for chat. This module never calls a Runtime write and never changes activity state or time (10.1, 10.4). |

| Situation | Context read | Stored | Participant message `created_at` against `ended_at` | Assistant message `created_at` against `ended_at` |
| --- | --- | --- | --- | --- |
| Whole exchange before the submission is received | Active | Yes | Before | Before |
| Request received before, response produced after the submission is received | Active | Yes | Before | After (a late response) |
| Request received after the submission is received but before it commits | Active | Yes | After, inside the commit window | After |
| Request read after the commit | Inactive | No | Not stored | Not stored |

What the records support: a stored turn proves that the request was authorized by Runtime's committed state at some moment before the transaction. Timestamps give the order of receipt and production against Runtime's `ended_at`. They do not show the exact authorization instant, delivery or reading. The commit window is the time Runtime needs to commit a submission. It is not measured. Whether turns with an assistant timestamp after `ended_at` count in analysis is a research decision (RD-1).

## Participant-Facing Chat Interface

### Hosting and ownership

Runtime owns the activity view and decides that chat is available. This module owns the chat component and its requests (XD-7, Spec 03 4.4, 10.5).

| Party | Obligation |
| --- | --- |
| Runtime `ChatHost` | Render `<ChatPanel activityId={...} />` only while Full V1 is on, the activity has `ai_access_allowed` true and the activity is `in_progress`. Unmount it when the activity is confirmed or leaves `in_progress`. Pass nothing else. Never read the panel's request state. Keep the answer editor and the submit control enabled whatever the panel is doing. |
| `ChatPanel` | Make its own requests through `shared/api`. Keep its own state. Import nothing from the `runtime` feature. Abort every in-flight request when it unmounts. |
| `shared/api` | Attach the session credential to every request, centralize error handling and generate the types. The panel never receives the credential. |

The hosting mechanism is a joint proposal (JD-3). Until it is agreed, Runtime renders a stub with the same props (Spec 03 PA-21).

### Layout sketch

Position and width inside the activity view belong to Runtime. The sketch shows the panel only. Labels are English placeholders. The Hebrew text is in the catalog below. The layout is right-to-left.

```text
+--------------------------------------------------------------+
| Region label: mocked, synthetic chat                         |
+--------------------------------------------------------------+
| Message list (live region, scrolls, newest at the bottom)    |
|   Sender label + message text (plain text, line breaks kept) |
|   Sender label + message text                                |
|   ...                                                        |
|   Status line: pending, failed (Retry, Discard) or notice    |
+--------------------------------------------------------------+
| Composer: multiline outlined text field                      |
| [Send]  hint: Ctrl+Enter sends                               |
+--------------------------------------------------------------+
```

### States

```mermaid
stateDiagram-v2
    [*] --> Loading : mount with activityId
    Loading --> Ready : history 200
    Loading --> HistoryFailed : 503 or network error
    Loading --> Unavailable : 401 or 403
    HistoryFailed --> Loading : retry history
    Ready --> Pending : send with a new request_key
    Pending --> Ready : 200, merged by interaction_id
    Pending --> ValidationError : 422
    ValidationError --> Ready : the text is edited
    Pending --> SendFailed : 503, timeout or network error
    SendFailed --> Pending : retry with the same request_key
    SendFailed --> Ready : confirmed discard, key and text dropped, history reloaded
    Pending --> Unavailable : 401 or 403
    SendFailed --> Unavailable : 401 or 403
    Ready --> Unavailable : a refusal on any request
    Unavailable --> [*] : the host unmounts the panel
```

| State | What is shown | Controls |
| --- | --- | --- |
| Loading | A progress indicator in the message area | None |
| Ready | The stored messages, the composer, the label | Send |
| Pending | The text stays in the composer, read-only, with a progress indicator. It is not shown as a sent message (14.5, 14.6). | None. The task editor and submit control of Runtime stay enabled (10.3). |
| ValidationError | A Hebrew message that says what to correct. The text stays in the input (14.9, 14.18). | Send after editing |
| SendFailed | The Hebrew failure message and the unsent text, still tied to its key (14.20) | Retry, Discard (with confirmation) |
| HistoryFailed | A Hebrew message | Retry |
| Unavailable | The Hebrew "chat unavailable" message only. No input, no conversation, no label (14.4, 14.10, 14.19, 14.23). | None |

### Behavior rules

- **One request in flight.** The Send button is inactive while a request is pending. The server stays correct if the UI is bypassed (OD-5).
- **Request key.** A new message gets a new `crypto.randomUUID()`. A retry reuses the key and the exact text (14.11). A corrected message after a validation error is a new message with a new key (14.17). The key and the text live in component memory only. Neither is written to browser storage (LD-10). `crypto.randomUUID()` exists only in secure contexts (HTTPS or localhost), so a demonstration served over plain HTTP from another host would need a fallback. None is designed.
- **Client timeout.** A request that has no response after 30 seconds is aborted and treated as an unknown outcome, which is SendFailed. The server may still finish and store the turn, and a retry returns it.
- **Discard and uncertain outcomes.** Retry is the only action that resolves an unknown outcome, because only a retry reuses the same `request_key` and the exact text. Reloading history does not resolve it. A history read shows what was committed when it ran, and a request still in flight, or one that commits after the read, can appear later. Discard therefore never turns an unresolved Retry into a New Message silently:
  - Discard is offered only as an explicit "give up on this message" action, with a Hebrew confirmation that says the message may still have been saved (`discard_confirm`).
  - Discard aborts the client request, drops the key and the text, reloads history once, and shows the result. It does not return the text to the composer, so no automatic resend is possible. Resending needs the participant to type or paste the text again, which is a New Message with a new key (9.6).
  - A late commit of the abandoned request can still appear in a later history read. The panel merges it by `interaction_id` and shows it once (14.16). A deliberate re-send of the same text is then stored as a second Logical Request. That is the participant's decision and is not a duplicate.
  - **Recovery limits.** The key and the text live in component memory only (LD-10). After a page refresh, a crash or an unmount, they are lost, so a Retry is impossible and only the stored history is shown. A turn that was in flight at that moment may or may not appear in it. The participant cannot learn the outcome of the lost request, and the design does not claim recoverability (14.20).
  - **Task independence.** The panel is the only chat state. Pending, failed, discarded and lost-request states never disable or block Runtime's editor or submit control (10.1, 10.3), so the participant can finish the experimental task without resolving the chat.
- **No duplicates (14.16).** The panel keeps messages in a map keyed by `interaction_id`. A history response, a send response and a replay merge into it and are rendered sorted by `sequence`.
- **Stale responses (14.14, 14.15).** Each request carries the generation counter and the `activityId` it was sent for. A response is applied only if both still match and the state is not Unavailable. A refusal on any request moves to Unavailable, drops the messages from memory and aborts the others. Unmounting aborts everything. A redirect response is an ordinary message and never re-enables a disabled input (14.22).
- **Refusal handling (14.10, 14.19).** Both 401 and 403 lead to Unavailable. Re-entry after an invalid or expired credential is Runtime's concern and is handled by the shared API layer, so the panel does not implement it.
- **A 409 `request_key_reuse`.** It cannot happen in normal use. The panel shows the generic failure message. Discard drops the key, and the next message gets a new one.
- **Redirect Response.** It is rendered like any assistant message, with no error styling (14.22). The input stays enabled while chat is available (4.9).
- **Plain text.** Messages are rendered as text with line breaks preserved. HTML and Markdown are not interpreted. The text is selectable and the composer accepts paste, because the protocol allows copying between task material, chat and editor in the AI condition (protocol 2.3.3). The panel records no copy or paste events.
- **No task coupling.** The panel never opens a modal, traps focus, blocks navigation or shows a page-level overlay. A chat error never reaches Runtime's controls (10.1, 10.3).

### Hebrew text catalog

Draft wording for Hebrew review. Messages contain no internal identifiers or technical details (14.21). Wording does not encourage use of the chat, because use is optional (1.6).

| Key | Hebrew text (draft) | Use |
| --- | --- | --- |
| `label` | צ'אט מדומה – תשובות סינתטיות לצורכי הדגמה | Region label while available (14.23) |
| `empty` | אין הודעות עדיין. | Empty history |
| `pending` | ממתין לתשובה… | Pending |
| `blank_content` | יש להקליד הודעה לפני השליחה. | Validation (5.1) |
| `too_long` | ההודעה ארוכה מדי. אפשר לשלוח עד 10,000 תווים. | Validation (5.2) |
| `unavailable` | הצ'אט אינו זמין כרגע. | Refusal (14.19) |
| `send_failed` | השליחה נכשלה או שלא ניתן היה לאשר אותה. אפשר לנסות שוב. | Technical failure or unknown outcome (14.20) |
| `discard_confirm` | ייתכן שההודעה כבר נשמרה. לוותר עליה ולטעון מחדש את השיחה? | Discard confirmation |
| `lost_request` | לא ניתן לדעת אם הודעה שנשלחה לפני הרענון נשמרה. אפשר לבדוק בשיחה שלמעלה. | After a refresh, shown only when history cannot settle the question and the panel knows a send was pending |
| `history_failed` | לא ניתן לטעון את השיחה כרגע. | History failure |
| `sender_participant`, `sender_assistant` | את/ה, עוזר מדומה | Sender labels, so meaning is not carried by color |

### Accessibility and RTL

These are implementation targets from `ui-ux-guidelines.md`. Compliance has not been verified (14.12).

- Hebrew right-to-left layout from the app root. MUI outlined text field, contained Send button, outlined Discard button. Heebo, theme colors and spacing come from the shared theme.
- Full keyboard operation with visible focus. Enter inserts a new line. Ctrl+Enter or Cmd+Enter sends, and the hint is visible text. Tab reaches Send, Retry and Discard.
- The message list is a polite live region, so a new assistant message and a status change are announced. Meaning is never carried by color alone. Each message has a sender label.
- The panel reflows at 200 percent text size without loss of function.
- The send icon is directional and is mirrored in right-to-left layout. Only MUI icons are used.
- Chat is the only difference between conditions that this component introduces (14.13).

## Monitoring Integration

`monitoring` reads records through `list_interactions` only (Section "Components and Interfaces"). There is no researcher HTTP route in this module. Researcher authorization belongs to Monitoring (`release-scope.md` defers production access control).

### What Monitoring may rely on

| Guarantee | Basis | Status |
| --- | --- | --- |
| Records of one activity are ordered by `sequence`, unique and without gaps | AP-6, AP-11 | Requirement 7.4 and 12.2 |
| For committed data, `sequence` `2k-1` is a participant message and `2k` is the answer to it. Every participant message has an answer directly after it. | AP-6 | Proposal that closes `ai-interaction-records-access` open decision 1 if approved (JD-1). It lets Spec 05 apply 16.10. |
| Content is exactly as persisted | AP-12 | 12.3 |
| Records link to a started occurrence by `participant_id` and `activity_id`, with or without a confirmed submission | AP-3, AP-13 | A-6, XD-10 conditions are guaranteed elsewhere |
| A failed read raises `InteractionStoreError`. A successful empty list means only that nothing is recorded for the ids. | AP-14 | 12.5, 12.11 |
| `created_at` is the receipt time of a participant message and the production time of an assistant message | LD-3 | Proposal for the contract text (JD-7) |
| Everything is returned in one list without pages | OD-12 | V1 only |

### What Monitoring must not infer

- That a participant received, displayed or read a message (13.3).
- That a prompt was never attempted because no record exists. A failed turn leaves no record (OD-2).
- That a missing answer exists. Under atomic turns it does not occur, so Spec 05's criteria 16.9 to 16.12 find nothing to apply to.
- That a Redirect Response or its prompt is distinguishable. Both are ordinary records (OD-16).
- That an assistant `created_at` after Runtime's `ended_at` means the response reached the participant (R5).

### Interplay with Spec 05

- Review Check 5 (17.8) flags records for an occurrence whose condition did not allow AI. Enforcement reads Runtime's copy of `ai_access_allowed`, and Monitoring derives permission from Experiments under the same `definition_ref`. A flagged record therefore signals a defect or a data inconsistency, and it is not a normal case.
- Records carry no experiment id. Spec 05 isolates experiments through the roster (12.14, 16.8). This design does not add one.
- The Spec 05 Design (PR #15, merged as provisional) groups by `activity_id`, handles `InteractionStoreError`, verifies the participant and occurrence before it reads an empty list as "no messages" (16.2), and states that the chat is mocked (16.14). The final alignment review confirmed this against the Spec 05 gateway table.

## Correctness Properties

Each property holds for every request and every interleaving unless a condition is stated. Test identifiers are defined under "Testing Strategy".

| ID | Property | Criteria | Verified by |
| --- | --- | --- | --- |
| AP-1 | Fail closed. A send, history read or retry is served, and a record is created, only if identification succeeded and the Activity Context obtained for that request shows access allowed and the activity active. Any exception or other combination serves no content, calls no source and writes nothing. | 2.1 to 2.5, 3.1, 3.3 to 3.9, 3.12, 9.2 to 9.4 | U-1, I-3, M-2 |
| AP-2 | The Activity Context is requested once per request, after identification, and is never cached, reused across requests or replaced by a client flag or a retry result. | 3.1, 3.2 | U-1, I-5 |
| AP-3 | The participant identity in every query and stored row is the one returned by `identify_participant`. No request field supplies it. | 2.2, 7.5, 13.1 | U-2, I-2, I-3 |
| AP-4 | In Minimum V1 no route of this module is registered and no record is created. | 1.1, 1.2 | U-8, I-12, M-4 |
| AP-5 | A request with an invalid body calls no source and writes nothing. A request that fails identification or authorization never receives a validation response for its body, even when the body is invalid. A malformed path `activity_id` gets a 422 that carries no activity data and reveals nothing about the credential. | 5.1 to 5.6 | U-2, I-3 |
| AP-6 | Complete turns only. At any committed state, for each participant and activity, `sequence` runs `1..2k` without gaps, odd for participant rows and even for assistant rows, and each participant row and the next row share a `request_key`. | 4.2, 4.3, 7.1, 7.4, 8.2, 8.3 | I-1, I-4, I-7, I-11, I-15 |
| AP-7 | At most one participant record and at most one assistant record exist for one Logical Request, under concurrency. | 9.1, 9.7 | I-6, I-11 |
| AP-8 | Replay of a committed turn. An authorized request with the same key and the same text that finds a committed turn returns the stored records unchanged (same ids, sequence, content, `created_at`), calls no source and writes nothing. Overlapping requests that all find no committed turn may each call the source. Exactly one wins the conversation lock and commits, and every other one returns the winner's stored turn and discards its own generated reply. A committed turn is never replaced. Generation is not exactly-once under concurrency. Persistence is. | 4.4, 9.1, 9.5, 14.16 | I-5, I-6 |
| AP-9 | The same text under a new key is a new turn. The same key with different text is rejected and writes nothing. | 9.6 | I-5 |
| AP-10 | After an unknown outcome, a repeat of the same Logical Request leaves exactly one turn, whether the original committed or not. | 9.7 | I-8 |
| AP-11 | Conversation order is `sequence`. Concurrent turns do not interleave, and `list_interactions` and history return `sequence` order within an activity. | 6.1, 7.4, 12.2 | I-7, I-10 |
| AP-12 | Stored content equals supplied or produced content character for character. A returned assistant message is exactly the stored one and is returned only after the commit. | 4.4, 7.2, 7.7, 12.3 | U-2, I-1 |
| AP-13 | Every read and write is scoped to the identified participant and the requested activity. No other participant's or activity's content is returned or given to the source. Participant requests are served only for the activity that Runtime reports active. | 6.1 to 6.5, 12.4 | I-2, I-10 |
| AP-14 | History, a retry that finds a turn and `list_interactions` write nothing. An empty result is not an error. A failed read is never an empty result. | 6.4, 9.8, 12.5, 12.6, 12.11 | I-2, I-10 |
| AP-15 | The module has no operation that updates or deletes a record, and no route other than `GET` and `POST`. A failure never deletes a stored record. | 7.6, 7.8, 8.3, 12.7, 12.8 | I-14 |
| AP-16 | Failures are honest and distinguishable. A Refusal, a validation error and a technical failure have different statuses and codes. No response carries internal identifiers, stack traces or other participants' content. A failure never fabricates or substitutes content. | 2.5, 3.7, 3.10, 3.11, 5.3, 8.1, 8.4, 8.5, 11.6 | U-4, I-3, I-4 |
| AP-17 | Overlap (OD-1, decided by DG-10 and DG-12). A request authorized by a committed-state context read completes and is stored even if the activity ends meanwhile. Every later send, retry or history request for that activity is refused. | 3.4, 10.1 | I-9 |
| AP-18 | This module never calls a Runtime write and never changes activity state, submission data or timing. A pending chat request never delays a submission. | 10.1, 10.4, 10.5 | I-9, F-6, M-3 |
| AP-19 | The response source is separate from authorization, ordering and persistence, calls no network service and receives only the current message text. | 11.1 to 11.7, 6.3 | U-3 |
| AP-20 | The frontend shows each persisted message at most once. It shows no content after a refusal, after an activity change or after unmount, shows no message as saved before confirmation, and never offers a retry that bypasses authorization. | 14.5 to 14.8, 14.10, 14.14 to 14.16, 14.20, 14.22 | F-1 to F-5, F-8 |
| AP-22 | Validation responses and logs expose no submitted value. A 422 keeps the standard shape but carries no `input`, `ctx`, raw content or credential, and `msg` is fixed per error type. Validation log entries hold only route, `loc`, `type` and correlation id. | 5.3, 3.10, 8.5, 15.3 | U-9, U-10, I-16 |
| AP-21 | Records hold no condition and no delivery claim. Operational logs hold no message content, credential or participant identifier. Only `participant_id` is stored as participant-identifying data. | 13.2, 13.3, 15.1 to 15.3 | U-6, I-11 |

## Error Handling

All HTTP errors use the FastAPI `detail` shape. A Refusal or technical failure uses an object with a stable `code`. Participant-facing text comes from the frontend by code (14.21).

| Condition | Status and `code` | Category | Stored | Participant text key | Criteria |
| --- | --- | --- | --- | --- | --- |
| Missing, malformed, invalid or expired credential | 401 `invalid_credential` | Refusal | No | `unavailable` | 2.3, 3.11 |
| `NotAssigned`, `ActivityNotFound`, `ai_access_allowed` false, `activity_active` false | 403 `chat_unavailable` | Refusal | No | `unavailable` | 3.3 to 3.5 |
| Blank or too long content, missing or wrong-type field, unknown field, malformed `activity_id` | 422, standard `detail` list of `loc`, `msg`, `type`, with `msg` fixed per type and no `input` or `ctx` (LD-15). `blank_content` is a custom type. | Validation | No | `blank_content`, `too_long` | 5.1 to 5.3 |
| Same `request_key` with different content | 409 `request_key_reuse` | Conflict | No | `send_failed` | 9.1 |
| Identification or context failure, source failure, persistence failure, lock timeout, unknown error, incomplete turn | 503 `technical_failure` | Technical failure | No, or unknown after a commit failure | `send_failed` | 2.4, 2.5, 3.6, 3.7, 8.1, 8.2, 8.4 |
| History read failure | 503 `technical_failure` | Technical failure | Not applicable | `history_failed` | 8.4 |
| `list_interactions` read failure | `InteractionStoreError` | Technical failure | Not applicable | Not applicable | 12.11 |

- One technical code. The text says "failed or could not be confirmed" and never claims "not saved" or "saved". The log reason tells the cases apart: a failure before the commit call is known not stored, and a failure during the commit is unknown. The client action is the same, a retry with the same key.
- A replayed turn is a 200. A client cannot and need not tell it from a new turn.
- A failure after the commit never deletes or changes a stored record (8.3). A failure in the response path after the commit is a lost response (unknown outcome for the client).
- At the endpoint boundary, an unexpected exception is converted to the 503 body and logged by class name only. It never reaches the client as a stack trace (8.5).

### Recovery paths

| Situation | What the participant can do | What the server guarantees |
| --- | --- | --- |
| Validation error | Edit the text and send it as a new message | Nothing was written |
| Refusal | Nothing in this panel. The task continues in Runtime. | No content returned, no record created |
| Technical failure or unknown outcome | Retry with the same key, or confirmed Discard (which is not a retry and may leave a stored turn) | A retry leaves exactly one stored turn and returns the stored one if it exists |
| Lost response | Retry | The original turn is returned and no duplicate is created |
| Page refresh | The history is reloaded. The key and text of a failed or pending send are lost, so a Retry is no longer possible. The outcome of that send stays unknown unless it appears in history. | Stored turns are intact and shown once |
| Activity ended during a request | Nothing. Runtime unmounts the panel. | A turn authorized earlier stays stored. Every later request is refused. |
| Expired credential | Re-enter through Runtime | Refusal until then |

### Operational log entry (8.6, 15.3)

| Field | Value |
| --- | --- |
| `event` | `ai_interaction.technical_failure` |
| `reason` | `identification_failed`, `context_failed`, `generation_failed`, `persist_failed`, `commit_unknown`, `lock_timeout`, `incomplete_turn`, `read_failed` |
| `error_class` | The exception class name only |
| `correlation_id`, `http_status` | From the request |

Never logged: message content, credentials, participant or activity identifiers, request keys, request bodies, `Authorization` headers, and the text of any exception. SQLAlchemy error text can contain bound parameters, which may be message content, so `str(exc)` is never logged. Operational logs are not research records, and research records are not logs.

## Security, Privacy and Research Integrity

### Trust boundaries

| Input | Treatment |
| --- | --- |
| Credential | Opaque. Verified only by `identify_participant`. Never parsed, issued or stored here. |
| `activity_id` in the path | Untrusted. Valid only if Runtime reports it active and permitted for the identified participant. |
| `content`, `request_key` | Untrusted. Validated, stored exactly, rendered only as text. |
| Participant identity | From the credential only. A request field with that name is rejected. |
| Runtime and Participants results | Trusted only as the outcome of their public functions. A technical failure denies the request. |

### Threats

| Threat | Control | Residual |
| --- | --- | --- |
| Reading another participant's or activity's chat by changing ids | Identity from the credential. Every query takes both ids. Runtime authorizes the requested activity for that participant. | Depends on the Runtime invariant of one active activity (AS-2, CS-4) |
| Using chat in a no-AI condition or after the activity ended | Per-request enforcement with a fresh context, on send, history and retry | None designed |
| Replaying a stored turn after the activity ended | Authorization is repeated first. A Refusal returns no content. | None |
| Forged, expired or guessed credentials | `identify_participant` denies. | Six-digit codes and no limit on entry attempts are Spec 02 and Spec 03 gaps (Spec 02 DD-5). They block real participants. |
| SQL injection | The ORM binds parameters. The advisory lock key is a bound parameter. | None |
| Stored XSS through message text | Plain-text rendering, no HTML or Markdown | None |
| Leakage through logs or errors | Section "Operational log entry". Generic bodies. | Infrastructure access logs must not record bodies or `Authorization`. |
| CSRF | The credential is a bearer header, not an ambient cookie. | Changes if the credential moves to a cookie (JD-5) |
| Oversized or repeated requests | A 10,000-character limit. | No rate limit in V1. Required before any real use. |
| Data sent to an external service | None. There is no external call (11.2, 11.3). | None |

### Research integrity

- **Assigned versus actual use.** Records carry no condition. Assigned access stays in Runtime. Recorded use is only persisted messages (13.2, `research-guardrails.md`).
- **Server time.** `created_at` comes from the server clock only and is defined in LD-3. Client timers are never used.
- **Exactness and durability.** Content is stored unmodified, in one transaction, before it is returned. Stored records are never changed.
- **No fabricated or silent values.** A failed turn leaves no partial record. A missing half of a turn is an error, never a default.
- **Unrelated questions.** They are ordinary records in V1. Nothing is excluded, so later analysis is not biased by this module (RD-3).
- **Honesty about failures.** A failed prompt is not recorded as research data. This is a stated gap (RD-2, RD-4).
- **Privacy.** Only `participant_id` is stored. The module derives no identifying attribute from message text and does not detect personal data inside it. V1 uses synthetic data only. No compliance or ethics approval is claimed.

## Testing Strategy

Tests use real PostgreSQL, an injected clock, contract-conforming fakes for `participants` and `runtime`, and synthetic fixtures. No live model is called. Concurrency tests use threads with separate sessions. There is no coverage quota (`tech.md`).

### Unit tests (no database)

| ID | Test |
| --- | --- |
| U-1 | Authorization matrix. Identification succeeds, is invalid or fails technically, crossed with the four context combinations, `NotAssigned`, `ActivityNotFound` and a technical failure. The result is a served request, a Refusal or a technical failure, with the source never called and no write. The context is fetched once per request. |
| U-2 | Validation and exactness. Empty, whitespace-only (including Unicode whitespace), 10,000 and 10,001 characters, a missing or malformed key, an unknown field such as `participant_id`, Hebrew text, surrounding whitespace and line breaks preserved. |
| U-3 | Mock source. Related, indirectly related, unrelated and unmatched messages. A redirect only for the designated scenarios. Determinism. No import of a network client. Input limited to the message text. |
| U-4 | Error mapping. Every exception maps to the status and code in the table, with no internals in the body. |
| U-5 | Gateways. Named errors map as specified. Unknown exceptions become technical failures. |
| U-6 | Logging. An entry for each technical failure contains no content, credential, identifier or exception text. |
| U-7 | Turn construction. Odd and even sequences, the same key on both rows, `created_at` order. |
| U-9 | Validation response shape. For blank, too long, wrong type, missing key, malformed UUID and unknown field, the body is `{"detail": [...]}` with only `loc`, `msg`, `type`. The `msg` is the fixed text of its type. No `input` or `ctx` key exists. A sentinel string placed in the content, in the key and in an unknown field name's value never appears anywhere in the body. |
| U-10 | Validation logging. A captured log of a validation failure holds route, sanitized `loc`/`type` pairs and correlation id, and contains neither the sentinel content, the sentinel field name, the `Authorization` value, nor the raw body. |
| U-8 | Release scope. An application built with `minimum` has no `/ai-interaction` path in routes or OpenAPI. |

### Integration tests (PostgreSQL)

| ID | Test |
| --- | --- |
| I-1 | Successful turn. Two rows with sequence 1 and 2, content equal to the response, `created_at` semantics with a fake clock. |
| I-2 | History. Empty, ordered, scoped to the participant and activity, a substituted `activity_id`, another participant, no write. |
| I-3 | End to end refusals. 401 and 403 bodies, no source call, no row, and an invalid credential together with an invalid body returns 401 and not 422. |
| I-4 | Technical failures. A gateway failure, a source failure and a failure on the second insert leave no row. The response is 503 and one log entry is written. |
| I-5 | Replay. Same key and text returns the stored turn and writes nothing. A different text gives 409. The same text under a new key is a new turn. A replay after the activity ended is a Refusal. |
| I-6 | Concurrency, same key. Eight parallel requests with a source that blocks until all have arrived produce exactly two rows and eight identical responses equal to the first committed turn. Several source calls are expected and allowed. No stored content differs from the winner's reply. A sequential replay after the commit makes no source call. |
| I-7 | Concurrency, different keys. Eight parallel requests produce sequences 1 to 16 with adjacent pairs. |
| I-8 | Uncertain outcomes. A commit acknowledgement lost after the commit, then a retry returns the original. A commit that did not happen, then a retry stores one turn. A held advisory lock beyond `lock_timeout` returns 503 and no row, and a later retry succeeds. |
| I-9 | Overlap. A fake Runtime turns inactive after authorization, using a source that blocks on an event. The turn is stored and returned. Every later send, retry and history request is refused. No Runtime write is called. |
| I-10 | `list_interactions`. Order by activity then sequence, filter by activity, empty for unknown ids, `InteractionStoreError` on failure, DTOs only, row counts unchanged. |
| I-11 | Direct SQL against the constraints. A duplicate sequence, a duplicate key and sender, a wrong sender, a parity violation, empty content. |
| I-12 | Minimum V1 composition. The OpenAPI paths lack the module and a request returns 404. |
| I-13 | The migration applies cleanly and exactly one head exists (shared CI check). |
| I-14 | No update or delete path. The module's routes are `GET` and `POST` only, and no service function updates or deletes. |
| I-16 | Validation privacy end to end, through the application as registered (the real handler registration, not a unit call). Requests with a sentinel in the message, in a malformed `request_key`, in a malformed `activity_id`, **in the name of an unknown JSON field**, and with a sentinel credential, return 422 or 401 bodies and write log lines that contain none of the sentinels, with no row created and no source call. The test builds the application through the real composition (`main.py`), so it exercises whichever registration mechanism JD-8 selects, and it fails if the sanitizer is not active on this module's routes. Sentinels are checked in the response body, in captured log records and in the sanitized `loc`. This test is part of the core gates. |
| I-17 | Authorization ordering (the server half of F-9), with a fake Runtime that exposes the commit instant. A context read before the commit authorizes the turn whatever its receipt time is against `ended_at`, and a read after the commit gives a Refusal with no row and no source call. No Runtime write is called in either case. |
| I-15 | Invariant scan after a randomized mixed workload (turns, retries, failures). AP-6 and AP-11 hold. |

### Frontend tests (Vitest and React Testing Library, only for the logic below)

| ID | Test |
| --- | --- |
| F-1 | The reducer merges history and responses by `interaction_id`, shows each message once and sorts by sequence. |
| F-2 | A response after an activity change, unmount or refusal is discarded. |
| F-3 | A validation error keeps the text and shows no sent message. |
| F-4 | A refusal disables input, hides the conversation and offers no retry. |
| F-5 | A failure offers Retry with the same key and text. Discard asks for confirmation, drops key and text, reloads history, never refills the composer and never resends. A turn that commits after a Discard appears once. After a simulated refresh no Retry is offered. |
| F-6 | With a fake Runtime editor beside the panel, a pending request does not disable the editor or the submit control. |
| F-7 | Message text is rendered literally, with line breaks preserved. |
| F-8 | The label and input exist only in the available states. |
| F-9 | Two-tab test with two panel instances against one fake server and one fake Runtime, in both orderings. Ordering 1: tab B sends before tab A's submission commits, and the response reaches tab B before tab B learns of the completion. The turn is stored and tab B may display it (the documented limitation). Ordering 2: the submission commits first, then tab B sends and receives a Refusal, so tab B displays no content, disables input and drops its messages. After tab B has learned of the end (Refusal or unmount), a late response for an in-flight request is discarded and the input stays disabled. In every ordering the submission control of tab A works while tab B has a pending request, and submission never waits for chat. |

### Manual checklist items for the V1 demonstration

| ID | Check |
| --- | --- |
| M-1 | AI activity. Send a message, reload the page and see the same conversation without duplicates. |
| M-2 | No-AI activity. No chat element is shown, and a direct request is refused (401 or 403). |
| M-3 | Submit the answer while a chat request is pending. The submission is not delayed. |
| M-4 | A Minimum V1 build shows no chat and exposes no endpoint. |
| M-5 | Keyboard use, right-to-left layout and 200 percent text size. |
| M-6 | Stop the backend during a send. The panel shows the failure message, and Retry after the restart shows no duplicate. |

Not tested in V1: accessibility compliance, load, rate limits, a real model. Known gaps are reported with the actual results (`release-scope.md`).

## Requirements Traceability

| Requirement | Criteria | Design elements | Properties | Tests |
| --- | --- | --- | --- | --- |
| 1 Release-scoped availability | 1.1 to 1.6 | Release scope composition (C2). Runtime `ChatHost` decides availability. Per-request enforcement. The server never prompts the participant to chat. | AP-1, AP-4 | U-8, I-12, M-2, M-4 |
| 2 Participant identification | 2.1 to 2.5 | `ActivityAuthorizer`, `ParticipantsGateway`, route dependency, `extra="forbid"`, 401 and 503 mapping | AP-1, AP-3, AP-16 | U-1, U-2, U-5, I-3 |
| 3 Per-request authorization | 3.1 to 3.12 | `ActivityAuthorizer`, `RuntimeGateway`, Refusal codes, no write on a Refusal | AP-1, AP-2, AP-16 | U-1, I-3, I-5 |
| 4 Sending and mock responses | 4.1 to 4.9 | `send_message`, `MockResponseSource`, `ScriptedMockSource` scenarios, `ChatTurnResponse` | AP-6, AP-8, AP-12, AP-19 | U-3, I-1, I-5, F-1 |
| 5 Input validation | 5.1 to 5.6 | Validation table, validation error privacy, authorization before body validation | AP-5, AP-22 | U-2, U-9, I-3, I-16 |
| 6 History and isolation | 6.1 to 6.5 | `get_history`, repository signatures that require both ids, Runtime invariant (AS-2) | AP-13, AP-14 | I-2 |
| 7 Durable recording | 7.1 to 7.9 | `interaction_record`, one transaction per turn, LD-3, sequence allocation, no update path | AP-6, AP-11, AP-12, AP-15 | I-1, I-7, I-11, I-14 |
| 8 Failure handling | 8.1 to 8.6 | Error table, rollback, operational log entry | AP-6, AP-16 | I-4, U-4, U-6 |
| 9 Retries and duplicates | 9.1 to 9.8 | `request_key`, `uq_interaction_request`, advisory lock, replay, uncertain-commit flow | AP-7 to AP-10, AP-14 | I-5, I-6, I-8, F-5 |
| 10 Non-blocking task work | 10.1 to 10.5 | Rules R1 to R6, independent panel state, no Runtime writes | AP-17, AP-18 | I-9, F-6, M-3 |
| 11 Source separation | 11.1 to 11.7 | `MockResponseSource`, `ScriptedMockSource`, no network | AP-19 | U-3 |
| 12 Records access | 12.1 to 12.11 | `list_interactions`, Monitoring Integration | AP-11, AP-13 to AP-15 | I-10 |
| 13 Boundaries | 13.1 to 13.4 | Gateways only, "Not stored", field mapping | AP-3, AP-21 | I-11, code review |
| 14 Participant interface | 14.1 to 14.23 | Participant-Facing Chat Interface | AP-20 | F-1 to F-8, M-1 to M-5 |
| 15 Privacy and logging | 15.1 to 15.3 | "Not stored", operational log entry, validation error privacy | AP-21, AP-22 | U-6, U-10, I-11, I-16 |

### Open decisions

| ID | Where it is handled | Status after this design |
| --- | --- | --- |
| OD-1 | Alternatives, "Ordering of chat authorization against the Runtime end boundary", diagram F | Mechanism decided (JD-2, DG-10, DG-12). Analysis treatment is RD-1. |
| OD-2, OD-3 | Alternatives, conflict check, `interaction_record` | Decided for synthetic Full V1 (JD-1, DG-11, DG-12). RD-2. |
| OD-4, OD-5 | Alternatives, chat turn, constraints | Decided by both developers (LD-1, LD-2, LD-10, DG-12) |
| OD-6, OD-8, OD-10 | Alternatives, error handling | Deferred beyond V1. RD-4, RD-5. |
| OD-7 | Alternatives, Monitoring Integration | Proposal under XD-10 conditions |
| OD-9 | Alternatives, Mock Response Source | Established direction (A-4), local detail (LD-7) |
| OD-11 | Alternatives, hosting | Proposal pending JD-3 |
| OD-12 | Alternatives, Monitoring Integration | V1 shape proposed. Real data is RD-6. |
| OD-14 | Alternatives, security | V1 form assumed (AS-1). Production is RD-6. |
| OD-15, OD-16 | Alternatives | Research items RD-6, RD-3 |
| C1 to C3 | Alternatives | Decided locally or jointly (LD-6, JD-4, LD-7) |

## Cross-Spec Dependencies and Contract Implications

### Counterpart specs

| Spec | This design depends on | Status | Items |
| --- | --- | --- | --- |
| 01 Experiments | `activity_id` identifies one occurrence of one path (XD-10). The shared UUID alias. No task content flows here. | Design merged (PR #11), provisional | None for V1 |
| 02 Participants | `identify_participant` is a pure check that raises `InvalidCredential` for an invalid or expired credential. `participant_id` is unique and never reused. | Design merged (PR #13), provisional | CS-3 |
| 03 Runtime | `get_activity_context`. Hosting. The release flag. At most one `in_progress` activity. | Design merged (PR #12), provisional | CS-1 and CS-8 aligned, CS-2, CS-4, CS-5, CS-7 |
| 05 Monitoring | `list_interactions` | Design merged (PR #15), provisional | CS-6, CF-1 |

### Contracts

This design changes no contract file. The wording below was proposed before approval. The six contracts are now `Agreed` (2026-12-22), and the contract text prevails where it differs from this table. `contract-state.json` of this spec stays `null` until a developer records the reviewed hashes. `record` is run only on explicit developer instruction after review, and a contract PR does not edit other specs' state.

| Contract | Effect of this design | Proposed wording (since carried by the Agreed contract unless noted) |
| --- | --- | --- |
| `ai-interaction-records-access` (owner) | No change to the operation or the fields | The pairing guarantee of JD-1, which closes open decision 1. The `created_at` meaning (LD-3). Ordering across activities is not defined (OD-12). A named read error and the session parameter (JD-7). |
| `runtime-activity-context` (consumer) | None | Confirm that `activity_active` turns false when the confirming submission commits, that a participant has at most one `in_progress` activity, and record the OD-1 mechanism in open decision 3 once approved. |
| `participant-entry-and-assignment` (consumer) | None | Confirm that an expired credential raises `InvalidCredential` and that `identify_participant` does not touch the database. |
| `shared-conventions` | None required. This module needs no shared transaction (AS-9). Open decision 1 (identifier) must be settled before the first migration. | The frontend import from `runtime` to `ai-interaction` is not covered by the backend direction list (JD-3). |
| `runtime-results-access`, `experiment-definition-access` (not tracked by this spec) | None | XD-10 depends on the one-confirmed-submission and one-occurrence guarantees stated there |

### Cross-spec items

| ID | Item | With | Needed |
| --- | --- | --- | --- |
| CS-1 | Spec 03 10.25 and its "Chat hosting" section had Runtime label the chat, and Spec 04 14.23 has this module label it. **Aligned in the final cross-spec alignment:** the panel draws the single label and Runtime draws none (JD-6). Spec 03 criterion 10.25 and its design now say so, with Maor's support in PR #12 and PR #14. | Spec 03 | Done |
| CS-2 | Record that mock responses are owned by this module (option a) in Spec 03 D3 and in `experiment-definition-access` open decision 4. | Spec 03, Spec 01 | Wording alignment |
| CS-3 | One participant-side credential policy. A bearer header, the shared API layer as the only reader of the stored credential, `sessionStorage` as Spec 03 PA-4 states, and the behavior on an expired credential (a Refusal, then Runtime's re-entry). | Spec 02, Spec 03, shared infrastructure | Accepted by Maor as a working engineering decision (JD-5) |
| CS-4 | Runtime states the invariant that a participant has at most one `in_progress` activity, and that `activity_active` turns false at the commit of the confirming submission, while `ended_at` is a receipt time. Criteria 6.2, 6.5 and the overlap analysis rely on this. | Spec 03 | Confirmation |
| CS-5 | One `release_scope` setting in `core/config.py`, default `minimum`, read by Runtime (payload) and by `main.py` (router). OpenAPI generation and its drift check use `full`. | Spec 03, shared infrastructure | Accepted by Maor as a working engineering decision (JD-4) |
| CS-6 | Spec 05 applies the pairing guarantee (16.10), expects no unanswered messages, groups by `activity_id`, handles `InteractionStoreError` and keeps its fallback until the contract is agreed. | Spec 05 | After JD-1 and JD-7 |
| CS-7 | The hosting mechanism of JD-3 and a note in `structure.md` that a feature may export one component. | Spec 03, shared steering | Accepted by Maor as a working engineering decision (JD-3). `structure.md` now carries the note |
| CS-8 | `get_activity_context` took no session in the Spec 03 Design while the Spec 01 and Spec 02 Designs pass a session first. **Aligned in the final cross-spec alignment:** every provider read function takes the caller's `Session` first (`shared-conventions.md`, decision 9), and the Spec 03 Design now shows `get_activity_context(db, participant_id, activity_id)`. | Spec 03, shared-conventions | Done in the Provisional contract text. Joint approval of the contract is pending. |

## Proposed Requirement Changes

None is applied. `requirements.md` is unchanged. Any change needs impact review across design, tasks and tests.

| ID | Requirement | Proposed change | Reason | Class |
| --- | --- | --- | --- | --- |
| RC-1 | 9 (OD-4) | State that a Chat Request carries a client-generated request key, that the same key with different content is a conflict and writes nothing, and that the key is not exposed in records. | The mechanism is now designed (LD-1). | Local, after peer review |
| RC-2 | 7.1, 7.3 | Say that a record may hold internal attributes that are not part of the contract, and define `created_at` for each sender (LD-3). | 7.1 lists fields and the design adds one internal key. 7.3 does not define the instant. | Local, contract wording is Joint (JD-7) |
| RC-3 | 12.2 (OD-12) | Say that order across activities is not defined and that consumers group by `activity_id`. | The design returns activities grouped and ordered by an arbitrary identifier. | Joint |
| RC-4 | 14.23 and Spec 03 10.25 | Name one owner of the label (CS-1). | Two specs require the same label. | Joint |
| RC-5 | 4.6 to 4.7 | State that V1 Redirect scenarios are activity-independent and chosen to be unrelated to every V1 demo task. | The source cannot see the activity (AS-8). | Local |
| RC-6 | 14.3, 14.19 | Say that the "chat unavailable" message appears only inside a panel that Runtime already mounted. | Avoids revealing a chat feature to a participant without AI access. | Local |

## Delivery Priorities and Deferred Scope

Minimum V1 is the first working milestone and the fallback. This module adds nothing to it. Full V1 is the target. In the postponement order of XD-12 the mocked chat and its history are the last items to be postponed. The prototype date is 24 December 2026 and the demonstration is 7 January 2027 (`release-scope.md`). Implementation is coordinated centrally from an integration plan that does not exist yet, and no batch starts before it is approved.

| Tier | Content | If time runs out |
| --- | --- | --- |
| P0, Full V1 core | `interaction_record` and its migration. Gateways and contract-conforming fakes. `ActivityAuthorizer`. `send_message` with the request key, atomic persistence and replay. The history endpoint. `ScriptedMockSource` with the Redirect scenarios. `ChatPanel` with history, send, pending, failure, retry and refusal. `list_interactions`. Release scope composition. Tests U-1 to U-8, I-1 to I-5, I-9 to I-12, I-14. | Not cut. Without it there is no mocked chat. |
| P1, hardening | Concurrency and uncertain-outcome tests I-6 to I-8 and I-15. Frontend tests F-1 to F-8. The Discard action. The accessibility pass. The manual checklist. Simulated latency. | Cut order: simulated latency, Discard, I-15, breadth of the frontend tests |
| P2, deferred | The items below | Not in V1 |

Never cut: per-request enforcement, atomic persistence, the request key, exact storage, isolation by participant and activity.

### Ordering aid (not a task list)

1. Shared foundation (owned elsewhere). Then model, migration, repository, DTOs and fakes.
2. Authorizer and the send path with a fake source, including replay and error mapping, with their tests. Stop and review.
3. History endpoint and `list_interactions`.
4. `ScriptedMockSource`.
5. `ChatPanel` against a stub host. Then the integration with Runtime's `ChatHost`.
6. Integration checkpoint with the real `participants` and `runtime` functions, and with Monitoring.
7. Full V1 demonstration check.

### Deferred scope and seams

| Deferred item | What a later change touches |
| --- | --- |
| Real model | A new `MockResponseSource` implementation with an activity-scoped history, possibly asynchronous. Provenance fields as nullable columns and a contract change. |
| Prepared prompts and their marking (FR-10, protocol 2.4.4) | A nullable origin column and a contract change |
| Response-time fields | Derive from timestamps first (OD-10) |
| Records of refused or failed attempts, failure markers, retained unanswered prompts | A changed flow and a contract extension. `request_key` already pairs the two rows. |
| Pagination and size limits for real data | A cursor on `sequence`. A consumer must retrieve every page (Spec 05, 12.11). |
| Rate limiting, production access control, retention and correction procedures | Infrastructure and a research decision |
| General relevance detection | A real model |
| Autosave, recovery beyond reading stored history, export | Other specs |

## Shared and Local Design Decisions

### Joint decisions (both developers approve)

| ID | Decision | Status | Affects |
| --- | --- | --- | --- |
| JD-1 | One transaction per turn. A failed turn leaves no record. The pairing guarantee (participant at odd `sequence`, its answer directly after) enters `ai-interaction-records-access`. | Supported by both developers for synthetic Full V1 (Yehli in PR #10, Maor in his PR #14 review) and written into the Agreed contract (2026-12-22). Spec 05 OD-9 is superseded for synthetic data. Research approval (RD-2) is needed before real data. | Spec 04, Spec 05, contract |
| JD-2 | A request authorized by a committed-state context read is stored. Nothing is served after authorization fails. | Supported by both developers (Yehli in PR #10, Maor in PR #14), written into `runtime-activity-context`. **Decided 2026-12-29 (DG-10, DG-12).** The analysis treatment (RD-1) is open. | Spec 03, Spec 04, Spec 05 |
| JD-3 | `ChatPanel` is the only export. It takes `activityId`. The history endpoint is `GET /api/v1/ai-interaction/activities/{activity_id}/messages`. | Accepted by Maor as a working engineering decision. Matches Spec 03 PA-21. `structure.md` updated. Runtime mounts `ChatPanel`, which AI Interaction owns. | Spec 03, Spec 04, `structure.md` |
| JD-4 | `release_scope` is one shared setting with default `minimum`. The router is registered only for `full`. | Accepted by Maor as a working engineering decision (C2, Spec 03 PA-13). Default `minimum`. | Shared infrastructure |
| JD-5 | The credential travels as a bearer header through the shared API layer. An invalid or expired credential is a Refusal. | Accepted by Maor as a working engineering decision for synthetic V1 (OD-14, Spec 03 PA-4, Spec 02 DD-3): bearer credential through `shared/api`. Production transport is a separate decision. | Specs 02, 03, 04 |
| JD-6 | The panel owns the label. Runtime draws none. | Carried by the Agreed `runtime-activity-context.md` (CS-1) | Spec 03, Spec 04 |
| JD-7 | Contract wording: `created_at` meaning, order across activities, a named read error, the session parameter. | Carried by the Agreed `ai-interaction-records-access.md` | `ai-interaction-records-access` |
| JD-8 | Where the validation sanitizer (LD-15) is registered. FastAPI exception handlers belong to the application, and `APIRouter` has none. **Decided 2026-12-24 (DG-15):** one application-level handler, registered through `register_exception_handlers` in `backend/app/core/errors.py`, which `main.py` calls (built by FND-4). The `route_class` alternative is not used. | Decided. The I-16 gate still applies. | Shared infrastructure, all modules |

### Local decisions (Spec 04 developer)

| ID | Decision |
| --- | --- |
| LD-1 | Client `request_key` per Logical Request. Unique on participant, activity, key and sender. An exact-text comparison decides replay or conflict. No hash. |
| LD-2 | A per-conversation advisory lock, then `MAX(sequence) + 1` inside the insert transaction. Unique constraints are the backstop. |
| LD-3 | A participant message has the receipt time. An assistant message has the time the response existed. `sequence` is the authority on order. |
| LD-4 | One technical code. The text never claims saved or not saved. The log reason separates the cases. |
| LD-5 | Authorization runs as route dependencies before body validation. A test guards the framework order. |
| LD-6 | 10,000 characters per message, no turn limit, no cap on history size in V1. |
| LD-7 | The source is scripted and deterministic. It sees only the current text. Scenarios are activity-independent. No delay by default. |
| LD-8 | No foreign key to another module's table. The ids are verified through public functions on every write path. |
| LD-9 | A parity check ties odd sequences to participant rows and even to assistant rows. It is dropped if JD-1 is decided the other way. |
| LD-10 | One request in flight. The key and the text stay in memory only. Retry reuses the key. Confirmed Discard drops the key and text and reloads history. A 30-second client timeout is an unknown outcome. |
| LD-11 | Messages are plain text with line breaks. No copy or paste restriction and no copy telemetry. |
| LD-12 | The advisory lock timeout is a setting, default 3 seconds. |
| LD-13 | The read transaction ends before the source call. The source runs outside any transaction. |
| LD-14 | Logs hold a reason code, an exception class name and a correlation id only. |
| LD-15 | A `RequestValidationError` sanitizer (registered at application level or route-scoped, see JD-8, never assumed on `APIRouter`) keeps the standard 422 shape, replaces `msg` with a fixed per-type text, drops `input` and `ctx`, rebuilds `loc` from known schema segments and integer indices with a fixed placeholder for any untrusted field name, and logs only the sanitized `loc`, `type` and the correlation id. |

### Research decisions (supervisors)

| ID | Decision |
| --- | --- |
| RD-1 | How turns around the end of an activity are treated in analysis (OD-1, XD-8). |
| RD-2 | Whether losing the prompts of failed turns is acceptable for real participants, or unanswered prompts must be kept (XD-9, OD-2). |
| RD-3 | Retention of unrelated questions and Redirect Responses, and whether analysis distinguishes them (OD-16, XD-11). |
| RD-4 | Research recording of refused and failed attempts and of technical failures (OD-6, OD-8). |
| RD-5 | Whether a separate AI waiting-time measure is required (OD-10) and whether the timestamp meaning of LD-3 suits it. |
| RD-6 | Release-scope coverage of FR-23, FR-25, FR-29 (OD-15), production access and entry limits (OD-14), and pagination and size limits for real data (OD-12). |

## Remaining Conflicts and Implementation Blockers

### Conflicts not resolved here

| ID | Conflict | Needed to resolve |
| --- | --- | --- |
| CF-1 | Atomic turns (Spec 04 OD-2 and OD-3) against the earlier Spec 05 OD-9 recommendation that an accepted participant message stay recorded without a response. **Resolved for synthetic Full V1 in the final alignment:** Maor, who owns Spec 05, favors atomic pairs (PR #14 review), as does Yehli (PR #10). Requirements 16.9 to 16.12 of Spec 05 are neutral. | Contract approval. For real data, RD-2 |
| CF-2 | Two specs require the mocked-chat label (Spec 03 10.25, Spec 04 14.23). | JD-6 |
| CF-3 | Spec 03 4.2 says Runtime must not expose a chat endpoint, which is a Spec 04 matter, and Spec 04 1.1 covers it. | Wording alignment only |
| CF-4 | A frontend import from `runtime` to `ai-interaction` is not covered by `structure.md` or the backend direction list. | JD-3, CS-7 |
| CF-5 | Runtime ends an activity at the receipt time of the submission, but reports `activity_active` false only at the commit. Chat requests can be authorized in between. | CS-4 and RD-1 |
| CF-6 | `release-scope.md` names the prototype on 24 December and the demonstration on 7 January 2027. The work schedule document names the hackathon on 24 December. | Developers. No design effect. |

### Implementation blockers

| ID | Blocker | Blocks |
| --- | --- | --- |
| BL-1 | The shared foundation does not exist: backend skeleton, `core/clock.py`, `core/config.py` with `release_scope`, Alembic, `db_models.py`, the UUID alias (Spec 01 U-16), the shared API layer and the type generation. | Everything |
| BL-2 | The tracked contracts are `Agreed` (2026-12-22), but `contract-state.json` holds `null` hashes until a developer records them after review, so `check --require-agreed` cannot pass. | Authorization of any batch |
| BL-3 | JD-1 is decided for synthetic data and carried by the Agreed contract. Research approval (RD-2) is needed before real data, and spec synchronization is pending. | The persistence batch |
| BL-4 | JD-2 is carried by the Agreed `runtime-activity-context.md` (open decision 3) and decided (DG-10, DG-12). The ordering tests of Batch 3 stay a completion gate, and the analysis treatment (RD-1) is open. | The send batch |
| BL-5 | JD-3 is carried by the Agreed `shared-conventions.md` (decision 10) and `runtime-activity-context.md`. The history endpoint path is a design decision of this spec, and OpenAPI is authoritative once it is built. | The history endpoint and the frontend composition |
| BL-6 | JD-5 is carried for synthetic V1 by the Agreed `participant-entry-and-assignment.md` (open decision 1) and `shared-conventions.md` decision 10. Production access stays open. | Integration. Work with fakes continues. |
| BL-7 | The real `get_activity_context` and `identify_participant` do not exist. | The integration checkpoint only |
| BL-8 | Mandatory peer review of persistence, enforcement and the schema. | Merging |
| BL-9 | The integration plan and the central coordination do not exist. | Starting any batch |

Not blocking V1: OD-6, OD-8, OD-10, pagination, OD-15, OD-16, the analysis treatment of the end boundary, and C1 to C3 (decided here). Research decisions RD-1 to RD-6 must be settled before real participants and do not block the synthetic demonstration.

## Pull Request Disclosure Items

- **Scope.** One new file, `.kiro/specs/04-ai-interaction/design.md`. No requirements, tasks, contract, steering, synchronization metadata, other spec or code is changed. Nothing was committed, pushed, merged or approved. No `record` command was run.
- **Status.** Provisional. No contract, research decision or batch is approved. The Spec 04 task list is not started.
- **Size.** The file is over 1,500 lines, which is above the 1,000-line splitting guideline of `development-workflow.md` and longer than the open Design PRs #11 (1,008 lines), #12 (771) and #13 (864). It cannot be split without breaking the single `design.md` that Kiro expects, and its properties, decisions and traceability refer to each other by identifier. About 230 lines are diagrams. Suggested reading order: Overview, the decision register, "Shared and Local Design Decisions", "Remaining Conflicts and Implementation Blockers", then the sections on interfaces and flows.
- **Mandatory peer review categories touched.** AI condition enforcement, research data persistence, time measurement (the timestamp meaning), participant privacy, shared contracts (proposals only), database schema, and shared infrastructure (the release flag).
- **Review requested.** JD-1 and CF-1 (atomic turns), JD-2 (overlap rule and its ordering text), LD-1 and LD-2 (key and lock), LD-3 (timestamps), LD-4 (one technical code), JD-3 (hosting), JD-5 (credential transport), JD-6 (label).
- **Source notes.** The literature URL in the request returned "not found". The document was read through the ID linked from the V1 scope document. Course PDFs were read as text only. Maor's PR #5 review and Yehli's replies were not retrieved again. Spec 03's interactive mobile-plan section and detailed test list were skimmed only. There is no Monitoring Design yet.
- **Verification.** See the final report of the author for the actual command results. Nothing in this file claims a passed check that was not run.
- **Not done.** No code, test, migration or runtime check exists, so every property and test here is a plan. The Mermaid diagrams were checked for syntax and were not rendered. PostgreSQL behavior of the advisory lock and `lock_timeout`, and the FastAPI order of dependency and body validation on the pinned versions, are assumptions that tests I-3 and I-8 are written to confirm. Accessibility was not checked. The Hebrew catalog and the mock fixtures were not reviewed by a Hebrew editor.
