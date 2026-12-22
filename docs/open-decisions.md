# Open Cross-Spec Decisions

This file lists, once, the decisions that stay between the five V1 requirements documents. It is an index and a decision aid. The local IDs in each spec hold the detail, and the provisional contract text in `contracts/` holds the drafted wording. It is not a second source of current rules and it approves nothing. When a decision is made, record the outcome in the owning specs and contracts, and add a short entry to `docs/decisions.md` if the rationale is worth keeping.

All contracts stay Provisional. Merging a document grants no approval. Silence is not read as approval.

**Working engineering decisions (marked "working decision" below).** Maor recorded these decisions and states that Yehli delegated engineering decision-making to him. The repository cannot verify that statement, so no delegation or delegation date is recorded as fact, and Yehli is asked to confirm its scope directly. Yehli's PR #16 review supports the engineering direction of the interactive mobile-plan target with chat and history taking priority over polish, Spec 03 DA-2 and B5 submission reliability with its PostgreSQL test gates, deferred entry-attempt limiting owned by Runtime, and JD-3 to JD-5. It does not approve any contract, record a hash, authorize implementation or confirm a delegation. These decisions bind the specs, the release scope and `structure.md` as working text. They are not contract approval: each Provisional contract still needs the approval of both leads under `contracts/README.md`. Research-dependent decisions stay open.

**Update at the final cross-spec alignment (after the Design PRs #11 to #15 were merged).** The five provisional Designs are on `main`. This update re-read the pull request reviews of #7 to #15 directly from GitHub and reconciled every decision with the Designs. The first bullet under each decision heading, "Status after the Designs", is the current position and prevails over the bullets below it, which record the position at PR #10. Where the Designs and the developers' reviews agree, the agreed text is now written into the Provisional contracts. No contract is `Agreed`, because no contract has been approved as a whole by both leads, and no `contract-state.json` hash was recorded. Support in a review of a design is not approval of a contract.

## How each decision is classified

- **Established developer agreement:** a position that both developers have supported, or that a baseline approved by both already contains. It is not reopened here.
- **Conditional agreement:** support that depends on a stated condition, or on a joint decision that is still pending.
- **Remaining unresolved questions:** what no source decides.
- **Formal approval still required:** the contract approval, research approval or review that has to happen before the decision is final. Developer agreement is not contract approval, and a developer's statement of a research position is not research approval.

Deadline vocabulary: **provisional Design** (a first design with stated assumptions), **final Design** (approval of a spec's design), **shared foundation** (shared models, migrations and infrastructure), **dependent implementation** (code that relies on the decision) and **real study** (any real participant, which also needs ethics approval).

| ID | Decision | Agreement status | Decision owner | Affected specs | Latest decision point |
| --- | --- | --- | --- | --- | --- |
| XD-1 | Assignment preview, confirmation and commit | Supported in principle by both. Contract approval pending | Maor and Yehli | 01, 02, 03, 05 | Contract approval and the `definition_ref` mechanism before the shared foundation |
| XD-2 | Entry, credential and unassigned or cancelled signals | Partly established | Maor and Yehli | 02, 03, 04, 05 | Assumption before provisional Design. Production access before the real study |
| XD-3 | Monitoring access to the roster and the plan | Supported in principle by Yehli (PR #10). Contract approval pending | Maor and Yehli | 01, 02, 05 | Contract approval before dependent implementation. The Spec 05 fallbacks apply until then |
| XD-4 | Runtime results: progress rows, session finished and timing | Supported in principle by both. Contract approval pending | Yehli and Maor | 03, 05, 02 | Contract approval before dependent implementation. Timing semantics with XD-5 |
| XD-5 | Timing boundaries and terminal states (A1 to A6) | Partly established | Supervisors, with Maor and Yehli | 03, 04, 05 | Before final Design of the affected specs. Before the real study |
| XD-6 | Stopped path and late or failed output | Mostly open | Supervisors, with Maor and Yehli | 03, 04, 05 | Before final Design of 03 and 05. Before the real study |
| XD-7 | Chat ownership and history retrieval | Established, pending formal approval | Maor and Yehli | 03, 04, 01 | Hosting and endpoint at Design. Formal approval before final Design |
| XD-8 | Chat request that overlaps the end of an activity | Provisional direction supported by both (decision point is the committed-state read, stale-tab limitation documented). Analysis open | Maor and Yehli. Supervisors for analysis | 03, 04, 05 | Concurrency and ordering tests before the chat path is implemented. Analysis before the real study |
| XD-9 | Failed attempts and unanswered prompts | Resolved for synthetic Full V1 (atomic pairs). Research decision open | Maor and Yehli. Supervisors for failed-prompt data | 04, 05 | Contract approval before dependent implementation. Supervisors before the real study |
| XD-10 | Linkage of records to participant and occurrence | Guarantees stated in the Designs and contracts. Contract approval pending | Maor and Yehli | 02, 03, 04, 05 | Contract approval and the identifier type before the shared foundation |
| XD-11 | Retention and analysis of unrelated questions and redirects | Established for V1 | Supervisors | 04, 05 | Before the real study |
| XD-12 | Scope priority under time pressure | Deferral order established. Mobile-plan task and chat priority: working decision recorded in `release-scope.md` (supported in Yehli's PR #16 review), formal approval of the shared document pending | Maor and Yehli | 02, 03, 05, 01 | Release-scope update and the integration plan |
| XD-13 | Researcher access in V1 | Routing proposed in `docs/decisions.md`, DEC-001 (DG-04), joint approval on merge. Authorization open | Maor and Yehli | 01, 02, 05 | Routing before the shared foundation. Authorization before the real study |
| XD-14 | Release-scope clauses | Working decisions recorded (AD-1, mobile-plan task, entry-limit deferral), formal approval pending. Research clauses open | Maor and Yehli | 03, 04, 05 | Before final Design |

## Decisions

### XD-1. Assignment preview, confirmation and commit

- **Working decision (submission reliability, Spec 03 B5; engineering direction supported in Yehli's PR #16 review, formal approval pending):** the submission approach is taken as designed: idempotency key, content hash, activity row lock, uniqueness constraints, verified outcome after an uncertain commit and the planned PostgreSQL concurrency tests. The PostgreSQL concurrency and fault-injection tests are a mandatory gate for accepting the complete submission flow, marking it ready or showing it in a demo. An intermediate increment may merge before the gate only if an uncertain outcome fails closed (returns `submission_outcome_unknown`) and nothing claims that a failed attempt persisted nothing. This is outside XD-1 and is listed here for the record.
- **Status after the Designs:** Yehli supported the read-only preview and check, the whole-definition confirmation and the atomic freeze and assignment outcome in his PR #10 review. The Spec 01 Design (U-1, U-2, U-4, U-21) and the Spec 02 Design (DD-1, DD-2, DD-12) describe the mechanism: one `participants` transaction that calls `commit_assignment`, a preview that is one consistent snapshot of content and frozen state with `path_name`, a retryable `ExperimentBusy`, and `definition_ref` as one nullable unique value generated at the first assignment. This text is now in `experiment-definition-access`, `participant-entry-and-assignment` and `shared-conventions` (decision 9). Still open: approval of the three contracts, the `definition_ref` mechanism (Spec 01 U-1) before the shared foundation, and the participant-side wording of the freeze warning. Spec 02 criterion 4.9 and Spec 01 criteria 18.1 and 18.6 were aligned to the single-preview rule.

- **Evidence:** Spec 01 D1, D2, D7, D12, G1 to G3, G8, Requirements 4, 9 and 18. Spec 02 CG-1 to CG-3, CG-9, CG-10, OD-10, Requirements 5 and 6. Contracts `experiment-definition-access`, `participant-entry-and-assignment` and `shared-conventions` (decision 4, open decision 2).
- **Established developer agreement:** the freeze happens at the first successful assignment and never at a check. A failed or unpersisted assignment freezes nothing. A frozen experiment is not released in V1. Yehli's PR 7 review supported the first-assignment freeze, and his PR 8 review approved the provisional 02 baseline.
- **Conditional agreement:** an atomic commit that freezes together with the assignment and returns the authoritative reference. The 02 baseline assumes it, but Yehli reserved CG-1 to CG-3 for a joint decision in his PR 8 review, so the commit is agreed only as a working assumption.
- **Remaining unresolved questions:** the assignment preview, the whole-definition confirmation, dropping the reference from the check, proceeding when identical content was frozen meanwhile, the failure names, and the `definition_ref` mechanism (Spec 01 D13). These are alignment proposals that no developer has approved. Whether the preview is a separate operation or composed from Spec 01 data is a design question.
- **Formal approval still required:** both developers approve the three contracts. Mandatory peer review applies, because the change affects shared contracts, persistence and schemas.

### XD-2. Entry, credential and unassigned or cancelled signals

- **Status after the Designs:** `NoAssignment` is a named error in the contract and in the Specs 02 and 03 Designs. The lock commits its own short transaction before it returns and Runtime holds no row lock when it calls it (Yehli's PR #11 and PR #13 reviews, Spec 02 DD-1, `shared-conventions` decision 9). The credential is a working assumption for synthetic V1 only: signed, identity-only, 24 hours (Spec 02 DD-3), which Yehli supported as provisional in PR #13, with Spec 03 PA-4 keeping it in `sessionStorage`. Spec 04 only calls `identify_participant`. Cancellation is not built in V1 (XD-12), so `ParticipantCancelled` stays a seam. **Working decisions (engineering direction supported in Yehli's PR #16 review):** Runtime owns entry-attempt limiting and `participants` owns code validation. The limit is deferred beyond synthetic V1 and mandatory before real participants. The credential travels as a bearer header through `shared/api` for synthetic V1. Still open: contract approval, the production access decision before the real study, and the limit itself before real participants.

- **Evidence:** Spec 02 OD-8, OD-9, CG-4 to CG-6, criteria 7.3, 7.6, 9.12, 10.3 to 10.18. Spec 03 B6, criteria 1.3, 1.6, 1.10. Spec 04 OD-14.
- **Established developer agreement:** an unassigned participant cannot start, and entry tells that case apart from an unknown code. The lock is requested at the first-start request, is idempotent and one-way, and is not evidence that an activity started. Locking and reassignment are serialized. V1 has no exclusive-device rule. These sit in the 02 baseline that Yehli approved in PR 8 and in the 03 baseline.
- **Conditional agreement:** the workflow allows Specs 02 to 04 to proceed under one explicit credential assumption (Spec 03 B6). The drafted assumption is an opaque, identity-only credential that grants no activity access. It is a working assumption and not an agreed contract term. `ParticipantCancelled` applies only if cancellation enters the release, which Yehli recommended deferring in PR 8.
- **Remaining unresolved questions:** credential form, lifetime and protection against guessing. A named `NoAssignment` error versus a result without a path. Precedence of `ParticipantCancelled`, and what `get_assignment` returns for a cancelled participant.
- **Formal approval still required:** both developers approve `participant-entry-and-assignment`. A production access decision with the supervisors and ethics procedure before the real study.

### XD-3. Monitoring access to the roster and the plan

- **Status after the Designs:** Yehli supported read-only Monitoring access to the execution path and the extended roster, including the stored `definition_ref` and the unknown versus empty experiment distinction, in his PR #10 review. The contract text carries both, `list_participants` has a deterministic order, and its existence check can raise `ExperimentBusy`, which the Spec 05 Design maps to an unavailable roster. The question whether a cancelled participant keeps its path is moot while cancellation is deferred. Contract approval is still pending, and the Spec 05 fallbacks apply until then.

- **Evidence:** Spec 01 D11, G6, criterion 12.1. Spec 02 CG-7, OD-7, Requirement 13. Spec 05 CG-1, CG-2, OD-4, OD-5.
- **Established developer agreement:** none on the proposed solution. Maor's local decisions in Spec 05 and Spec 01 D11 state the proposal. Yehli explicitly requested joint resolution of these contract gaps in PR #9, without approving the proposed solution (`get_execution_path` for `monitoring` and the extended listing).
- **Conditional agreement:** none.
- **Remaining unresolved questions:** the permission for `monitoring`, the extended `list_participants` (path with `definition_ref` only when assigned, no lock field, unknown experiment apart from known empty), and whether a cancelled participant keeps its path. Until approval the Spec 05 fallbacks apply: labels and Runtime-recorded facts only.
- **Formal approval still required:** both developers approve `experiment-definition-access` and `participant-entry-and-assignment`.

### XD-4. Runtime results: progress rows, session finished and timing

- **Status after the Designs:** Yehli supported the completeness guarantee, `session_finished_at`, membership verification and the measurement indicator, and asked that the known-participant paragraph match Spec 03 criterion 8.6 (PR #10). That paragraph in `runtime-results-access` was corrected: verification establishes membership only, and `get_progress` returns existing rows and the recorded finish time. Spec 03 (8.4 to 8.12, PA-5, PA-20) and Spec 05 (MA-12) match the contract. Provider reads take the caller's `Session` first (decision 9), which lets Monitoring read in one snapshot. Still open: contract approval, pagination or a bulk read (Spec 05 MA-8, after the demo) and the timing semantics of XD-5.

- **Evidence:** Spec 03 B1, B2, B8, PD-5, criteria 2.12, 8.4 to 8.12. Spec 05 CG-3 to CG-7, OD-7, OD-8. Spec 02 CG-8. Contract `runtime-results-access`.
- **Established developer agreement:** Runtime already produces the session-finished fact when the last submission is confirmed (Spec 03 criteria 2.6 and 10.10). Yehli supported a minimal completion indication in principle in his PR 9 review. V1 measures with server timestamps (AD-1). A confirmed submission has a start, an end and a duration (criterion 3.15). Partial output is retained and never counted. A lock or four confirmed submissions of four does not establish completion (Spec 05 criteria 4.9, 4.10, local).
- **Conditional agreement:** Yehli's support is in principle. The drafted shape (a separate `session_finished_at`, one row per started activity, a known-participant check through `get_assignment`) depends on joint approval of the contract.
- **Remaining unresolved questions:** the final B1, B2 and B8 forms, the measurement indicator, whether failures before the start are recorded at all, whether technical interruptions are exposed, and pagination or a bulk read.
- **Formal approval still required:** both developers approve `runtime-results-access`, with mandatory peer review. Timing semantics also need the research approval of XD-5.

### XD-5. Timing boundaries and terminal states (A1 to A6)

- **Evidence:** Spec 03 A1 to A6, criteria 3.18 to 3.25 and 7.14 to 7.19, AD-1, PD-1. Protocol sections 2.3.4, 2.4.2, 2.4.4 and 2.5.1, and extended draft section 5.5.
- **Established developer agreement:** AD-1, as the developers stated it: V1 measures execution time with authoritative server timestamps, and active or scheduled time-limit enforcement is deferred to V2. The states, including `timed_out`, stay. Reading task-specific instructions is inside the measured time and the general introduction is outside it (Maor's PR 4 comment). Normal AI waiting stays inside the duration, and V1 has no separate waiting metric. No automatic advance past a terminal non-completed activity without an explicit decision (Spec 03 criteria 2.10 and 7.8).
- **Conditional agreement:** the A1 and A2 proposals (a server proxy that starts after content retrieval and before return, an end at the receipt of the valid attempt that is finally confirmed, a lost confirmation keeping the original timing) and the A3 to A6 proposals are developer-approved proposals as the Spec 03 developer stated them. They stay conditional on research approval and peer review. The repository cannot verify who approved them.
- **Remaining unresolved questions:** the protocol-level definition of each non-completed state, whether a timeout may precede a start, late submissions (A5), the scope of retained output (A6), and how the interval of a failed attempt is treated in analysis. Abandonment detection is PD-1 and stays separate.
- **Formal approval still required:** the research supervisors approve the measurement rules before final Design of the affected specs. Both developers approve the contract effects. Mandatory peer review applies to time measurement and the submission path.

### XD-6. Stopped path and late or failed output

- **Evidence:** Spec 03 criteria 2.10, 7.8, 7.16 to 7.18, the remaining conflicts under A3 to A6, and criterion 15.5.
- **Established developer agreement:** nothing is skipped automatically and no terminal activity is reopened (Spec 03 criteria 2.10 and 7.8).
- **Conditional agreement:** the A4 to A6 proposals, under the conditions of XD-5.
- **Remaining unresolved questions:** whether synthetic V1 accepts a stopped path as a known gap or needs a minimal researcher action, and the retention policy for late and failed output.
- **Formal approval still required:** the research supervisors, and both developers for any V1 researcher action.

### XD-7. Chat ownership and history retrieval

- **Status after the Designs:** The ownership split is unchanged. One owner of the mock label was decided: the chat component of `ai_interaction` draws it, and Runtime mounts the component and draws none (Spec 04 JD-6 and 14.23, Maor's PR #12 and PR #14 comments). Spec 03 criterion 10.25 and its Design were aligned. The Designs propose the same hosting mechanism (one exported `ChatPanel` that takes `activityId`, Spec 04 JD-3 and Spec 03 PA-21) and the history endpoint `GET /api/v1/ai-interaction/activities/{activity_id}/messages`. **Working decisions (engineering direction supported in Yehli's PR #16 review):** JD-3 (Runtime mounts `ChatPanel`, owned by AI Interaction, endpoint as proposed), JD-4 (shared `release_scope`, default `minimum`) and JD-5 (bearer credential through `shared/api`, synthetic V1). `structure.md` now records the single component export and `shared-conventions` decision 10 records all three. Still open: the approval of the contracts that carry them.

- **Evidence:** Spec 03 D3, D5, criteria 4.4, 9.10, 10.5, 10.16, 10.21 to 10.26. Spec 04 A-4, A-5, OD-9, OD-11. Yehli's replies on [ownership](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993070052) and the [mock source](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993069914). Yehli's PR 7 review, and Maor's final confirmation in PR 5.
- **Established developer agreement:** Runtime owns the activity view and eligibility. AI Interaction owns the chat component, the replaceable synthetic response source, history retrieval and per-request enforcement. Mock responses are not configured in Experiments. There is no backend call from Runtime to AI Interaction. Minimum V1 exposes no chat endpoint, chat interface, record or Monitoring history call. This is not reopened.
- **Conditional agreement:** the Spec 03 edits that apply the split are provisional drafts, and Spec 04 records its own final cross-module approval as pending.
- **Remaining unresolved questions:** the frontend hosting mechanism and the history endpoint. These are design matters.
- **Formal approval still required:** both developers approve `runtime-activity-context` and any history contract, and close open decision 4 of `experiment-definition-access` in an approved contract change.

### XD-8. Chat request that overlaps the end of an activity

- **Status after the Designs:** Both developers support the direction as provisional (Yehli in PR #10, Maor in PR #14): the authorization read of committed state is the decision point, an exchange authorized by a committed-state read is stored, no content is served after authorization fails, late display is suppressed in the client, and submission never waits for chat. `runtime-activity-context` now says so, and states that `activity_active` turns false when the confirming submission commits while the end timestamp is the receipt time, that a participant has at most one `in_progress` activity, and that a message timestamp is not proof of authorization or delivery. The guarantee of client suppression holds only once the client has learned of the end, so a stale second tab can show an already-authorized response (Spec 04 R7, test F-9, no cross-tab mechanism). Still open: tests of both orderings before the chat path is implemented, and the analysis treatment (supervisors).

- **Evidence:** Spec 04 OD-1, criterion 10.1. Spec 03 A2, A5. Contract `runtime-activity-context`, open decision 3. [Yehli's reply](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993068860).
- **Established developer agreement:** chat never blocks editing or submission (Spec 04 criteria 10.1 and 10.3). Authorization uses a fresh activity context for each request. Normal AI waiting stays in the task duration, and V1 has no separate waiting metric (Spec 04 A-7). Yehli's reply leaves the overlap itself open.
- **Conditional agreement:** none beyond the above.
- **Remaining unresolved questions:** final confirmation by both developers that an exchange authorized by a committed-state read is stored when the activity ends before it is stored (the ordering rules R1 to R3 in Spec 04 are provisional), and how messages near or after the end are treated in analysis. The spec author's recommendation in Spec 04 OD-1 (store such an exchange, use `created_at` against the Runtime end timestamp only as a hint, serve no content after a refusal) is a provisional direction and not an agreement.
- **Formal approval still required:** the supervisors for the analysis treatment. Both developers for any contract effect. Mandatory peer review for the chat path.

### XD-9. Failed attempts and unanswered prompts

- **Status after the Designs:** Resolved for synthetic Full V1. Yehli (PR #10) and Maor (PR #14 review) both prefer atomic persisted message pairs. `ai-interaction-records-access` now states the pairing guarantee, the `created_at` meaning, that order across activities is not defined, and the named read error `InteractionStoreError`. Monitoring never claims that a response was generated, lost or failed. Still open: contract approval, and the supervisors' decision whether the loss of failed prompts is acceptable before real participants (Spec 04 RD-2, Spec 05 MA-21).

- **Evidence:** Spec 04 OD-2, OD-3, OD-5, OD-8. Spec 05 CG-8, OD-9, criteria 16.9 to 16.12. Yehli's PR 9 review.
- **Established developer agreement:** Yehli prioritized the mock history over optional features and kept the pairing question open. Monitoring preserves any stored unanswered prompt (Spec 05 criterion 16.9, local). Neither alternative is approved.
- **Conditional agreement:** Monitoring states that no reply is recorded only under a pairing guarantee, and otherwise shows the ordered history (Spec 05 criteria 16.10 and 16.11, local).
- **Remaining unresolved questions:** atomic persisted pairs, which lose failed prompts but simplify retries, or a durable prompt with a reliable pairing guarantee, which needs a link or marker and stricter ordering. The cost to message counts. The recommendation of atomic pairs for synthetic Full V1 is an alignment proposal.
- **Formal approval still required:** both developers approve `ai-interaction-records-access`. The supervisors on failed-prompt data before the real study.

### XD-10. Linkage of records to participant and occurrence

- **Status after the Designs:** The three guarantees that Yehli made a condition now have a provider in each Design. `participant_id` is unique across experiments and never reused (Spec 02 Design). Each `activity_id` identifies one occurrence of one path (Spec 01 criterion 8.7). A database constraint allows one confirmed submission per `participant_id` and `activity_id` (Spec 03 criterion 6.12), and `runtime-results-access` states that a started occurrence has its row with or without a confirmed submission. Spec 05 requirement 12.15 and its Design withhold ambiguous joins without leaking content. Still open: approval of the three contracts and the identifier type (UUID alias, Spec 01 U-16).

- **Evidence:** Spec 04 OD-7, A-6. Spec 02 criterion 1.13. Spec 03 criterion 6.12. Spec 05 criteria 16.2, 16.8, 16.16. Contracts `ai-interaction-records-access` and `runtime-results-access`. Yehli's [linkage reply](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993069771).
- **Established developer agreement:** records carry `participant_id` and `activity_id` and no condition or configuration. Each `activity_id` identifies one occurrence of one path (Spec 01 criterion 8.7). Runtime allows at most one confirmed submission per activity (Spec 03 criteria 6.2 and 6.4 to 6.6). Monitoring never joins by participant code, name, order or timestamp (Spec 05 criteria 12.3 and 13.2).
- **Conditional agreement:** Yehli supports linking through `participant_id` and `activity_id` only if Runtime guarantees an unambiguous association with the confirmed submission (A-6). The condition is not met by any approved contract yet.
- **Remaining unresolved questions:** the explicit guarantee in `runtime-results-access`, global uniqueness and non-reuse of `participant_id` across experiments (a new 02 criterion that no developer has approved), and the fallback of a record key scoped by experiment.
- **Formal approval still required:** both developers approve the three contracts, and the identifier type (`shared-conventions` open decision 1) is settled before the shared foundation.

### XD-11. Retention and analysis of unrelated questions and redirects

- **Evidence:** Spec 04 criteria 4.6 to 4.9, 7.9, 11.7, OD-2, OD-16, A-8. Protocol section 2.4.4 as currently worded suggests message count and first contact as possible measures and does not mandate prompt length. Yehli's [redirect reply](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4993069409).
- **Established developer agreement:** for V1, an unrelated question and its redirect are kept as ordinary synthetic messages. Indirectly related questions are answered. There is no classifier, no new record category and no new field. This is not reopened.
- **Conditional agreement:** none.
- **Remaining unresolved questions:** retention for a real study, whether these records are distinguished in analysis, data minimization, and the effect on the usage measures.
- **Formal approval still required:** the research supervisors and a privacy review before the real study.

### XD-12. Scope priority under time pressure

- **Status after the Designs:** Yehli recommended deferring bulk creation, researcher cancellation, configurable participation screens, extended consent and withdrawal flows and the optional Monitoring checks (PR #8, PR #10, PR #13), and the Designs follow it: Spec 02 DD-4 defers cancellation, bulk creation and assignment history, Spec 03 builds no Requirements 12 to 15, and Spec 05 defers Requirements 17 to 19. These items stay requirement-level proposals and are not removed from the requirements or from the contract seams. **Working decision (engineering direction supported in Yehli's PR #16 review):** the interactive mobile-plan task (configurable offers, interactive details, polished presentation) is a mandatory Full V1 deliverable and the mocked chat with its history is a committed Full V1 target. Under time pressure the chat and history keep priority, and the polish of the mobile-plan task is trimmed before the task itself. `docs/release-scope.md` was updated, together with Spec 01 Requirement 19, Spec 03 Requirement 16 and the Spec 01, 03 designs (I-9 closed). The older postponement order below, which only ranks the chat last to be postponed, is consistent with this.

- **Evidence:** `docs/release-scope.md` (Minimum before optional features). Yehli's PR 8 and PR 9 positions. Spec 01 D10. Spec 02 OD-14. Spec 03 PD-2. Spec 05 OD-6.
- **Established developer agreement:** Minimum V1 is the first working milestone and the fallback, and Full V1 is the target. Yehli's Minimum-first priority is compatible with building towards Full V1. He recommended deferring bulk creation and cancellation (PR 8) and prioritized the mock history (PR 9). None of bulk creation, cancellation, configurable welcome, consent and closing screens, or the optional checks is listed in `docs/release-scope.md`, so none is a commitment.
- **Conditional agreement:** Spec 03 Requirements 12 to 15 are Yehli's proposal and need Maor's approval (PD-2). Spec 05 Requirements 17 to 19 are a Full V1 proposal.
- **Remaining unresolved questions:** the final scope list, and whether each optional item is included. The postponement order is an alignment recommendation and not an agreement: configurable content and the consent and withdrawal extensions first, then bulk creation and cancellation, then the optional checks, and only then the mock chat and its history. Reserve time for integration, verification and rehearsal before the prototype date of 24 December 2026 and the demonstration of 7 January 2027.
- **Formal approval still required:** both developers, with a coordinated update of `docs/release-scope.md` for any scope change.

### XD-13. Researcher access in V1

- **Status after DG-04:** `docs/decisions.md`, DEC-001 proposes the routing convention, the shared error shape and the researcher shell for synthetic V1 without login, and `docs/known-gaps.md`, KG-01 records the missing researcher authorization. Both take effect on merge under the verbal approval exception documented in PR #20. Server-side authorization and the ethics procedure remain required before any real participant.

- **Evidence:** Spec 01 D6. Spec 02 OD-15. Spec 05 OD-14, criteria 13.7 and 13.8.
- **Established developer agreement:** `docs/release-scope.md` defers production authentication. Maor approved no login and a distinct researcher route area locally for restricted synthetic demonstrations (Spec 05). Entry codes are demonstration labels, and missing researcher authorization blocks any real use.
- **Conditional agreement:** Yehli approved the provisional 01 and 02 baselines, which carry the same recommendation. Spec 01 D6 still marks the shared routing as needing joint approval, and no separate approval of it was supplied.
- **Remaining unresolved questions:** the shared routing convention and the known-gaps entry.
- **Formal approval still required:** both developers approve the routing. Server-side authorization and the ethics procedure before any real participant.

### XD-14. Release-scope clauses

- **Working decision:** AD-1 and its deferral clause are now stated in `docs/release-scope.md`, as proposed below. Automatic abandonment detection (Spec 03 PD-1) stays open for the supervisors.

- **Evidence:** Spec 03 AD-1, PD-1, B7. Spec 04 OD-15. Spec 02 OD-14. Spec 05 OD-6. The submitted plan sections 2.3.3, 2.4 and 2.10.1, and the V1 working plan sections 1 to 6.
- **Established developer agreement:** AD-1, as the developers stated it (see XD-5). Coverage follows the later working split. The submitted plan gives basic V1 coverage of FR-02, 04, 06, 07, 15 to 17, 19, 22, 27, 28, 32 and 42. The working plan and repository scope add the mock chat and its history, partial FR-23, FR-25 and FR-29, and stored-state recovery for FR-31 only. No claim of full coverage.
- **Conditional agreement:** the wording of the clause below is an alignment proposal.
- **Remaining unresolved questions:** PD-1, abandonment detection, which awaits Maor's confirmation. The listing of any approved optional feature.
- **Formal approval still required:** both developers approve the update of `docs/release-scope.md`, which is a shared document and is not changed here. Proposed clause, under "Deferred from V1":

  > Active enforcement of task time limits and scheduled time-limit evaluation (V2). V1 measures activity execution time with authoritative server-side timestamps. Activity states, including `timed_out`, and the data-integrity obligations that apply when a state is reached are unchanged. Automatic abandonment detection is not decided by this clause (Spec 03, PD-1).

## What stays undecided after the Designs

The five Designs are on `main` and the shared contracts carry the aligned text. Writing the Tasks does not wait for any item below. Each item must be settled before the dependent implementation it names.

- **Contract approvals that only the two developers can give:** the six Provisional contracts, with the first changes to review in `shared-conventions` (decision 9 and the UUID alias), `experiment-definition-access` (preview snapshot, `ExperimentBusy`, typed content, `definition_ref` mechanism), `participant-entry-and-assignment` (lock transaction, credential assumption, combined-creation outcomes) and `runtime-results-access` (known-participant wording). Both leads approve each contract, then the leads of the dependent specs review and a developer records state (`contracts/README.md`). Before the shared foundation and before any batch is authorized.
- **Submission approach (Spec 03 B5):** taken as designed as a working engineering decision. Yehli's PR #16 review supports the engineering direction and does not approve a contract. The tests listed in PR #12 stay required. The PostgreSQL concurrency and fault-injection tests are a mandatory gate for accepting the complete submission flow, marking it ready or showing it in a demo. An intermediate increment may merge before the gate only if an uncertain outcome fails closed (returns `submission_outcome_unknown`) and nothing claims that a failed attempt persisted nothing.
- **Research decisions with the supervisors:** XD-5 and XD-6 (timing boundaries, terminal states, stopped path, late and failed output), XD-8 analysis, XD-9 failed-prompt data, XD-11 retention, abandonment detection (Spec 03 PD-1). Before final design approval of the affected specs where they change a design, and in any case before the real study. They do not block the synthetic demonstration.
- **Chat path and entry decisions:** JD-3 to JD-5 and entry-limit ownership are working engineering decisions and are recorded in `structure.md`, `shared-conventions` decision 10 and the Designs. What remains is the approval of the contracts that carry them, the implementation of the entry limit before any real participant, and a production credential transport and access decision before the real study.
- **Scope:** a working engineering decision recorded in `docs/release-scope.md`: the mobile-plan task is a mandatory Full V1 deliverable, the mocked chat and history are committed and keep priority under time pressure, and AD-1 is stated. Yehli's PR #16 review supports this engineering direction. `docs/release-scope.md` is a shared document, so its change still needs the approval of both developers.

Not reopened for the synthetic demo (still subject to contract approval): the working decisions above, the first-assignment freeze (XD-1), the chat ownership split (XD-7), the atomic persisted pairs for synthetic data (XD-9), V1 handling of unrelated questions (XD-11), AD-1 (XD-5, XD-14), the deferral of cancellation, bulk creation and assignment history (XD-12) and Minimum V1 as the fallback (XD-12).
