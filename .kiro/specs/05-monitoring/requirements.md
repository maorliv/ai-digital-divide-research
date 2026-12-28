# Requirements Document

## Introduction

**Status:** Provisional. Drafted 2026-12-20, revised 2026-12-20 after Maor's local decisions and revised again after the data-integrity comments of the peer review of PR #9. Revised again for the cross-spec alignment PR. PR 9 is merged as a provisional baseline. [Yehli's PR 9 review](https://github.com/maorliv/ai-digital-divide-research/pull/9#pullrequestreview-6430349838) supported a minimal completion indication in principle, kept the pairing question open and prioritized the mock history, and both inline safeguards were applied in commit `29e541e`. His intent to approve is not a formal APPROVED review, so no joint approval is claimed. This document changes no steering file, no release scope and no other spec, and it does not authorize design or implementation. The alignment PR drafted the provider contract text it relies on. All five tracked contracts are now `Agreed` (2026-12-22, Maor and Yehli), so the interface they state is settled. A `Joint proposal` that no contract carries is not. Every status label below is a claim about approval, and the labels are defined here:

- **Local:** a choice inside the Monitoring Module that Maor approved. The approval is stated by the developer and cannot be verified from repository sources. It still goes through peer review. A local approval never approves a contract change.
- **Baseline:** consistent with the Agreed contracts (2026-12-22) and with Specs 01 to 04.
- **Joint proposal:** depends on or changes a shared contract or the behavior of another spec. It is not settled until Maor and Yehli both approve it. A merged requirements document does not approve a contract change.
- **Full V1 proposal:** goes beyond what `docs/release-scope.md` lists for Full V1. It needs joint approval and a coordinated update of that shared document, which this spec does not make.
- **Deferred:** no V1 commitment.

This document specifies Spec 05, Monitoring, for release V1 (an initial end-to-end prototype using synthetic data only). A researcher opens one experiment to check who was assigned, what each participant did, what the system actually saved and where the evidence is incomplete. The Monitoring Module presents a read-only view of that evidence. It follows the provisional contracts `experiment-definition-access`, `participant-entry-and-assignment`, `runtime-results-access` and `ai-interaction-records-access`, and it consumes `shared-conventions`.

**Authority.** The Monitoring Module never changes a research record and never keeps a second authoritative participation state. The researcher creates participant codes, changes assignments and handles cancellations in Participants (Spec 02). Runtime (Spec 03) owns execution, progress, timing and submissions. AI Interaction (Spec 04) owns recorded messages. Experiments (Spec 01) owns definitions and the ordered path. Monitoring combines what these modules report, labels where each fact comes from, and says so explicitly when evidence is missing, stale or ambiguous.

**A walk through the researcher view.** A participant has four planned task occurrences in order. They confirmed mobile plan A and CV A without AI access, then mobile plan B with AI access. CV B has not started. The list shows the participant code, the assigned path, an evidence-backed participation state and the count 3 of 4. Opening the row shows all four occurrences, including CV B. The researcher can inspect the confirmed answers and the available server times. The two mobile tasks count separately. Permission to use AI on mobile plan B says nothing about whether the participant sent a message. In Minimum V1 the chat is unavailable. In Full V1 the researcher can inspect recorded mock messages. A successful empty read for a verified occurrence means no recorded messages. A failed read means the history is unavailable. A saved participant message without a recorded response is still evidence.

**Release boundaries.**

| Capability | Minimum V1 | Full V1 | Notes |
| --- | --- | --- | --- |
| Roster of every participant of the experiment, including those without a path | Yes | Yes | Requirement 1. Depends on CG-2 for full coverage. |
| List with four primary fields and a participant detail | Yes | Yes | Requirement 2 |
| Complete planned sequence including future occurrences | Yes. CG-1 is in the Agreed contract | Yes | Requirement 3. A limited fallback exists when the plan read fails. |
| Six participation display states | Yes. CG-3 to CG-5 are in the Agreed contract, and the evidence stays limited to what Runtime returns | Yes | Requirement 4. Unsupported states show as unknown. |
| Cancelled as a seventh display state | No | Yes, where Participants supplies a cancellation indication | Requirement 19. Depends on CG-2. |
| Status summary | Yes | Yes | Requirement 5 |
| Confirmed task occurrences out of planned task occurrences | Yes. CG-1 is in the Agreed contract | Yes | Requirement 6. Unknown denominator when the plan read fails. |
| AI permission per occurrence, with chat stated as unavailable | Yes. CG-1 is in the Agreed contract | Yes | Requirement 7 |
| Confirmed answers, saved partial output, server times, recorded technical outcomes | Yes | Yes | Requirements 8 to 10 |
| Manual refresh, last update time, stale and partial-failure handling | Yes | Yes | Requirements 11 and 12 |
| Recorded mock conversation history | No | Yes | Requirement 16. Depends on CG-8. |
| Five independent automatic review checks with results clear, flagged or unverifiable | No | Yes (Full V1 proposal) | Requirement 17. Each check is released and evaluated on its own. |
| One-time recheck of timing-sensitive contradictions | No | Yes (Full V1 proposal) | Requirement 18 |
| Testable Hebrew message semantics | Yes | Yes | Requirement 21. Final wording belongs to design. |

**Approval record.** Local approvals were given by Maor on 2026-12-20 and cannot be verified from repository sources. A joint approval is pending until Maor and Yehli both approve it.

| Item | Local approval (Maor) | Pending joint approval (Maor and Yehli) |
| --- | --- | --- |
| Runtime completion evidence in Minimum V1, based on Spec 03 criteria 2.6 and 10.10 | Proposed by Monitoring | Yes (CG-5, OD-7) |
| Participation state from occurrence-level evidence, including between completed occurrences (4.4, 4.5, 4.16) | Approved (OD-3) | Runtime semantics stay under OD-7 |
| Inferring not started from absent records only with a completeness guarantee (3.9, 4.3) | Approved | The guarantee itself (CG-4, OD-7) |
| Showing verified submitted occurrences separately when the plan is unavailable (3.5, 6.8, 6.14) | Approved | Plan access (CG-1, OD-4) |
| Cancelled as a seventh Full V1 display state, with every participant counted once (19, 5.2) | Approved (OD-2) | The cancellation indication (CG-2, OD-5) |
| Stale same-context data with timestamps, no mixing of stale and fresh inputs (11.7) | Approved | None |
| Five independent checks with results clear, flagged or unverifiable (17) | Approved (OD-6) | Release scope listing, and provider operations (CG-1, CG-6, CG-8) |
| Review Check 3 as the Timing-Sensitive Check (18.1) | Approved | None |
| Display validation of invalid durations that preserves the original value (9.10) | Approved | None |
| Row indicators beside the four list fields (2.9, 10.8, 17.2) | Approved (OD-13) | None |
| Participant Code as identifier and no login, for restricted synthetic demonstrations only (13.1, 13.7, 13.8) | Approved (OD-10, OD-14) | Shared routing and infrastructure (OD-14) |
| Testable Hebrew message semantics (21) | Approved | None |
| Full configuration matching before counting, and experiment isolation of unmatched and out-of-scope records (1.3, 6.1, 6.5, 6.16, 6.17, 8.8, 12.4, 12.13 to 12.15, 16.8, MC-22 to MC-24), applied in response to the peer review of PR #9 | Applied by Maor. Display safeguards only | None. The peer reviewer states that no provider or contract change is required |
| Alignment edits: 12.4 reconciled with 6.16, 20.2 limited to research exclusion, 12.10 limited by MC-22, the conditions in 3.9 and 4.3, the linkage conditions in 16.16 and 11.2 | Applied by Maor. Wording and display safeguards only | None for the wording. The provider text they rely on is part of the Agreed contracts (2026-12-22) |

**Outside V1 for this spec.** Live model calls, real participants, automatic abandonment detection, live polling, advanced filtering, data export, population quotas and imbalance warnings, questionnaires, judging, scores, statistical analysis, aggregate timing statistics, ticking clocks, inactivity metrics, blinded evaluator views, a separate research identifier and automatic data exclusion are not part of this spec (see Deferred Scope). No new participant autosave, timeout enforcement or recovery mechanism follows from this view. Layout, caching, request orchestration and storage belong to design.

**What this spec does not cover.** Participant entry, execution, timing and submissions belong to Runtime. Participant creation, codes, assignment and cancellation belong to Participants. Chat belongs to AI Interaction. Definitions, paths and labels belong to Experiments. Endpoints, DTO field names, screen layout, caching and storage belong to the design phase.

**How to read this document.**

- Acceptance criteria are numbered N.M, where N is the requirement and M the criterion. Numbering is local to this document.
- Open decisions are numbered OD-1 and following. Contract gaps are numbered CG-1 and following. References to other specs always name the spec, for example "Spec 03, B1".
- Operation names and error names are logical, as in the Agreed contracts, and not final code. Names that exist in the contracts are marked as such.
- A criterion that was split keeps its number for its first part. The other parts have the highest numbers of the same requirement.
- A criterion that depends on a joint proposal states the fallback behavior that applies while the proposal is unapproved.
- Mandatory peer review applies to this spec under `development-workflow.md`, because it presents time measurement, AI condition information, research data and shared contract usage.

## Glossary

| Term | Definition |
| --- | --- |
| Monitoring Module | The backend module `monitoring` together with its researcher-facing frontend feature. It reads and presents evidence from other modules and owns no research entity. |
| Researcher Interface | The Hebrew right-to-left screens of the Monitoring Module used by a Researcher. |
| Researcher | A user who configures experiments, manages participants and monitors results. |
| Experiments Module | The module that owns definitions, paths and display labels (`experiments`). |
| Participants Module | The module that owns participant records, codes and assignments (`participants`). |
| Runtime Module | The module that owns execution, progress, timing and submissions (`runtime`). |
| AI Interaction Module | The module that owns recorded chat messages (`ai_interaction`). |
| Minimum V1, Full V1 | The release scopes defined in `docs/release-scope.md`. Minimum V1 has no AI chat. Full V1 adds a mocked chat and its recorded messages. |
| Selected Experiment | The one experiment whose participants the Researcher is viewing. |
| Roster | The list of every participant of the Selected Experiment as returned by the Participants Module, including participants with no assigned path. |
| Roster Row | One participant of the Roster with participant identifier, Participant Code and, when assigned, the assigned path identifier. |
| Participant Code | The pseudonymous code of a participant, used by the participant to enter. It is the researcher-facing identifier in V1 (OD-10). |
| Participant Identifier | The opaque `participant_id`. Records are correlated only by stable identifiers and never by code text, names or arrival order. |
| Definition Reference | The opaque `definition_ref` issued by Experiments that identifies the definition state a participant was assigned. It is stored and passed back unchanged and never re-resolved to a later definition. |
| Planned Occurrence | One position of the assigned path's ordered sequence, identified by its `activity_id`. The same task or variant at two positions yields two Planned Occurrences. A step that Experiments identifies as a non-task step (for example a break) is not a Planned Occurrence for counting. |
| Planned Configuration | The task variant, Condition and `ai_access_allowed` value that the referenced path defines for a Planned Occurrence. It is known before the occurrence starts and is not evidence of what the participant experienced. |
| Experienced Configuration | The experiment, path, Definition Reference, task variant and Condition identifiers that Runtime recorded when an occurrence started. |
| AI Permission | The value of `ai_access_allowed` for a Planned Occurrence. It describes assigned access and says nothing about use. |
| Recorded AI Use | Messages persisted by the AI Interaction Module for a participant and occurrence. It is evidence of persisted messages, not of receipt or reading. |
| Confirmed Submission | A confirmed final submission returned by `list_submissions`, with raw output, `submitted_at` and `duration_ms`. |
| Confirmed Count, Planned Count | The number of Planned Occurrences with a Confirmed Submission that has a Full Configuration Match, and the number of Planned Occurrences of the resolved plan. Both are defined in Requirement 6. |
| Partial Output | Output that Runtime retained for an occurrence that did not end in a Confirmed Submission and returned as `partial_output`. It is never a submission. |
| Occurrence State | The state of an occurrence as reported by Runtime in `get_progress`: `not_started`, `in_progress`, `completed`, `timed_out`, `incomplete` or `failed`. Whether `not_started` rows exist, and whether the absence of a row establishes that an occurrence did not start, is open (CG-4). |
| Technical Failure Indication | The Occurrence State `failed`, or other documented technical failure data that a Runtime contract exposes. |
| Participation-Level Evidence | A statement by Runtime about the participation as a whole. The current contracts expose none (CG-5). Minimum V1 proposes only a completion indication, which is the session-finished fact that Spec 03 criteria 2.6 and 10.10 already produce, with a server timestamp. An indication of an ended participation, such as explicit withdrawal, belongs to the Full V1 additions of Spec 03. |
| Completeness Guarantee | A statement in a provider contract that a successful read returns a record for every started occurrence of the participant, so that the absence of a record establishes that the occurrence did not start. No current contract gives it (CG-4). |
| Participation Display State | One of the states shown for a participant: unassigned (טרם הוקצה), assigned but not started (הוקצה אך טרם התחיל), in progress (בביצוע), completed (הושלם), ended without completion (הסתיים ללא השלמה) and unknown (מצב לא ידוע). In Full V1, where Participants supplies a cancellation indication, cancelled (בוטל) is a seventh state. Unknown means that evidence is insufficient. It is not a synonym for cancelled, withdrawn or failed. |
| Verified Submitted Occurrence | A distinct `activity_id` of a Roster participant for which at least one Confirmed Submission, and only a Confirmed Submission, is a Verified In-Scope Record with the participant identifier of that Roster Row and a consistent path and Definition Reference. Task variant and Condition cannot be compared while the plan is unavailable. Partial Output and progress records never qualify. It is evidence that something was submitted. It is not validated against a plan. |
| Check Result | The outcome of one Review Check for one participant: clear, flagged or unverifiable. |
| Data Source | One provider read that the view depends on: Roster, Planned Path, Labels, Confirmed Submissions, Progress, Interaction History. |
| Source Status | The state of a Data Source in the current view: current, stale, unavailable or not applicable. |
| Successful Empty Read | A provider read that succeeded and returned no items. It is a valid result and is not a failure. |
| Failed Read | A provider read that did not return a trustworthy result, including technical failure and a provider answer that cannot be applied to the request. |
| Refresh | A Researcher action that re-reads the Data Sources of the current context. There is no automatic refresh. |
| Last Successful Update | The server time at which the data of a Data Source was last read successfully for the current context. |
| Stale Data | Data from an earlier successful read of the same context that is shown with its read time after a later read of that context failed. Data of another context is never Stale Data. |
| Coverage | Whether the view contains the whole Roster and the evidence of every roster participant. Coverage is incomplete when a source failed, a read was partial, records cannot be matched, or Out-of-Scope Records were excluded. |
| Verified In-Scope Record | A returned record whose membership in the Selected Experiment is established by stable identifiers: its recorded experiment identifier equals the Selected Experiment, or, for a record that carries no experiment identifier such as an interaction record, its participant identifier belongs to a Roster Row of the Selected Experiment. |
| Out-of-Scope Record | A returned record that belongs to another experiment, or whose membership in the Selected Experiment cannot be verified. It is never displayed, counted or attached to a participant, and it produces only the generic Integrity Warning. |
| Integrity Warning | A generic Hebrew warning that some returned data could not be verified as part of the Selected Experiment and was excluded, with Coverage marked incomplete. It exposes no content, identifier, count or description of the excluded record (Requirement 12, criterion 12.14). |
| Full Configuration Match | The condition in which a record's participant identifier, experiment identifier, path identifier, Definition Reference, `activity_id`, `task_variant_id` and `condition_id` all equal the values of the Roster Row and of the Planned Occurrence with that `activity_id` in the plan resolved under that Definition Reference. It applies to Runtime records. Interaction records carry no such configuration, so they use the join of criteria 16.2 and 16.8 and are never compared on seven fields. |
| Unmatched Record | A Verified In-Scope Record that cannot be matched by stable identifiers to a Roster Row of the Selected Experiment, or, while the plan is available, that lacks a Full Configuration Match to every Planned Occurrence. It is displayed only as separate evidence and is never counted. A Confirmed Submission that matches a Roster Row and is consistent in experiment, path and Definition Reference, while the plan is unavailable, is a Verified Submitted Occurrence and not an Unmatched Record. |
| Status Summary | The count of Roster participants per Participation Display State for the Selected Experiment. |
| Review Check | One of five independent Full V1 automatic checks defined in Requirement 17. |
| Review Flag | A read-only marker produced when a Review Check has the Check Result flagged. It invites the Researcher to review a possible inconsistency or a recorded outcome. It never changes data or decides validity. |
| Message Class | A kind of Hebrew message of the Researcher Interface whose required meaning is defined in Requirement 21. |
| Timing-Sensitive Check | A Review Check whose evidence comes from two or more provider reads of records that can change between those reads. |
| Recheck | A single targeted re-read of the facts behind a contradiction before a Timing-Sensitive Check raises a Review Flag. |
| Unverifiable | The Check Result of a Review Check, or the result of a history read, whose required evidence could not be read, matched or supported by an approved provider operation. It establishes no mismatch. |
| Synthetic Data | Invented demonstration data. V1 contains no real participant data. |

## Requirements

### Requirement 1: Experiment roster

**Status:** Local. Criteria 1.4 and 1.5 depend on CG-2.

**User Story:** As a Researcher, I want to open one experiment and see every participant enrolled in it, so that participants who have not started are not hidden.

#### Acceptance Criteria

1.1 WHEN a Researcher opens the monitoring view of an experiment, THE Monitoring Module SHALL obtain the Roster of that experiment from the Participants Module and SHALL present one Roster Row for every participant returned, including a participant with no assigned path and a participant with no Runtime records.

1.2 THE Monitoring Module SHALL NOT derive the Roster, or add a participant to it, from submissions, progress records or interaction records.

1.3 THE Monitoring Module SHALL limit every provider read to the Selected Experiment and SHALL display only Verified In-Scope Records, and SHALL NOT present a participant or the content or identifiers of an Out-of-Scope Record as part of the view. An Out-of-Scope Record produces only the Integrity Warning under criterion 12.14.

1.4 WHEN the Roster read succeeds with no participants and the Selected Experiment is established to exist, THE Researcher Interface SHALL present an experiment with no participants, distinguishable from a Failed Read.

1.5 IF the Selected Experiment cannot be established to exist, THEN THE Researcher Interface SHALL state that the experiment was not found or could not be verified, and SHALL NOT present zero participants as an established fact. WHERE the Participants Module signals an unknown experiment, THE Researcher Interface SHALL present the experiment as not found, distinct from a known empty experiment under criterion 1.4.

1.6 THE Monitoring Module SHALL present Roster Rows in a deterministic order that stays the same across refreshes while the Roster is unchanged.

1.7 WHERE a Roster read returns its result in pages or reports that its result is partial, THE Monitoring Module SHALL retrieve every page, and IF it cannot, THEN THE Monitoring Module SHALL mark Coverage incomplete and state that the Roster may be missing participants.

### Requirement 2: Participant list and detail

**Status:** Local.

**User Story:** As a Researcher, I want a compact list and a drill-down per participant, so that I can scan the experiment and inspect the evidence of one participant.

#### Acceptance Criteria

2.1 THE Researcher Interface SHALL present for each Roster Row, as its primary list fields, exactly four items: the Participant Code, the assigned path, the Participation Display State and the confirmed count out of planned count defined in Requirement 6.

2.2 THE Researcher Interface SHALL present activity details, versions, conditions, evidence and times only in the participant detail and not as primary list fields.

2.3 WHEN a Researcher opens a Roster Row, THE Researcher Interface SHALL present the participant detail with every Planned Occurrence (Requirement 3), its Planned Configuration and Experienced Configuration, AI Permission (Requirement 7), confirmed and partial outputs (Requirement 8), server times (Requirement 9) and recorded outcomes (Requirement 10).

2.4 WHILE operating in Full V1 scope, THE Researcher Interface SHALL include recorded conversation history (Requirement 16) in the participant detail.

2.5 WHEN the assigned path is shown, THE Researcher Interface SHALL show its display name from the labels of the Experiments Module, and IF the name is unavailable, THEN THE Researcher Interface SHALL state that the name is unavailable and SHALL NOT show the name of another path.

2.6 WHEN a Roster Row has no assigned path, THE Researcher Interface SHALL show the path field as empty with an explicit marker, and SHALL NOT leave it blank without explanation.

2.7 WHEN the participant detail is displayed, THE Researcher Interface SHALL show the Last Successful Update of each Data Source that the detail uses.

2.8 THE Researcher Interface SHALL NOT change any record when a Researcher opens, closes or refreshes a participant detail.

2.9 WHILE a Data Source of a Roster Row is stale or unavailable, THE Researcher Interface SHALL show an indicator on that row in addition to the four primary list fields.

### Requirement 3: Planned path and occurrence order

**Status:** Joint proposal for plan access (CG-1, CG-2). The fallback in criteria 3.5 and 3.15 applies until both are approved. The rule that not started is inferred only with a Completeness Guarantee (3.9, 3.14) is Local. The guarantee itself is a Joint proposal (CG-4).

**User Story:** As a Researcher, I want to see the complete assigned sequence in its original order, including activities that have not started, so that progress is read against the plan.

#### Acceptance Criteria

3.1 WHERE the Monitoring Module is authorized to read the execution path and a Definition Reference is available for the participant from the assignment or from the participant's Runtime records, WHEN the participant detail is built, THE Monitoring Module SHALL obtain the ordered activities for the participant's path and that Definition Reference from the Experiments Module and SHALL present every Planned Occurrence in position order, including occurrences that have not started.

3.2 THE Monitoring Module SHALL resolve a participant's plan only under the stored Definition Reference, and SHALL NOT use the latest definition, activity names, submission timestamps or arrival order to determine or reconstruct the sequence.

3.3 THE Monitoring Module SHALL treat every position as a separate Planned Occurrence identified by its `activity_id`, including when the same task or variant occurs at more than one position.

3.4 THE Monitoring Module SHALL present the Planned Configuration of an occurrence separately from its Experienced Configuration, and WHERE both exist for one occurrence, THE Monitoring Module SHALL show both without merging them and without marking differences in Minimum V1.

3.5 IF the plan of a participant cannot be resolved because the operation is not authorized, no Definition Reference is available, or the Experiments Module returns an error, THEN THE Monitoring Module SHALL state that the plan and its order are unavailable, SHALL NOT infer occurrences that no record evidences, and SHALL mark the planned count unknown.

3.6 IF the Experiments Module reports that the path or the Definition Reference is not recognized, THEN THE Monitoring Module SHALL present the plan as unavailable with a cause that is distinct from a technical failure, and SHALL NOT substitute another path or definition.

3.7 WHEN display names are shown for a task, variant, Condition or path, THE Monitoring Module SHALL obtain them by identifier from the Experiments Module under the occurrence's Definition Reference, and SHALL NOT join records by name.

3.8 IF a display name is unavailable, THEN THE Researcher Interface SHALL state that the name is unavailable and SHALL NOT replace it with another name.

3.9 WHERE the Runtime contract gives a Completeness Guarantee, WHEN a Planned Occurrence has no Runtime record, the Progress read succeeded completely, Runtime verified the participant as known and no other evidence contradicts it, THE Researcher Interface SHALL present the occurrence as not started.

3.10 THE Monitoring Module SHALL NOT assign an Experienced Configuration to an occurrence for which Runtime has recorded none.

3.11 WHERE the plan is resolved under a Definition Reference taken from Runtime records because the assignment supplies none, THE Researcher Interface SHALL state that source.

3.12 WHEN a participant's current assignment differs from the configuration that Runtime recorded as experienced, THE Researcher Interface SHALL preserve and present both as historical facts and SHALL NOT overwrite one with the other.

3.13 WHERE a Definition Reference from the assignment and one from Runtime records both exist and differ, THE Researcher Interface SHALL present both and SHALL NOT select one silently.

3.14 IF the Progress read failed, or no Completeness Guarantee exists, THEN THE Researcher Interface SHALL present the start state of a Planned Occurrence that has no Runtime record as not established, and THE Monitoring Module SHALL NOT infer from the missing record that the occurrence did not start.

3.15 WHEN the plan is unavailable, THE Researcher Interface SHALL present the Verified Submitted Occurrences of the participant in a separate section of the participant detail that states that they are not validated against a plan.

### Requirement 4: Participation display states

**Status:** Local for the states, their labels and the rules for in progress and unknown (OD-3, approved). Joint proposal for the Runtime evidence behind the states assigned but not started, in progress between occurrences, completed and ended without completion (CG-3, CG-4, CG-5, OD-7). Whether the display states realize the research participation states is open (OD-1).

**User Story:** As a Researcher, I want each participant's participation state to rest on recorded evidence, so that silence or an assignment lock is never read as a start, a departure or a failure.

#### Acceptance Criteria

4.1 THE Monitoring Module SHALL assign each Roster Row exactly one Participation Display State, SHALL present it with its Hebrew label and the evidence on which it rests, and SHALL assign cancelled only under Requirement 19.

4.2 WHEN a Roster Row has no assigned path and is not cancelled under Requirement 19, THE Monitoring Module SHALL assign the state unassigned (טרם הוקצה).

4.3 WHERE the Runtime contract gives a Completeness Guarantee and distinguishes a participant with no recorded progress from an unknown participant, WHEN a Roster Row has an assigned path, the Progress read for that participant succeeded completely, Runtime verified the participant as known with no progress and no other evidence contradicts it, THE Monitoring Module SHALL assign the state assigned but not started (הוקצה אך טרם התחיל).

4.4 WHEN Runtime reports at least one occurrence of the participant in the Occurrence State `in_progress` and no evidence conflicts with it, THE Monitoring Module SHALL assign the state in progress (בביצוע).

4.5 WHERE the Runtime contract gives a Completeness Guarantee, WHEN Runtime reports at least one started occurrence, every started occurrence has the Occurrence State `completed`, the plan is resolved, at least one Planned Occurrence has no Confirmed Submission, and no Participation-Level Evidence of completion or end exists, THE Monitoring Module SHALL assign the state in progress (בביצוע) to a participant between completed occurrences.

4.6 WHERE Runtime provides Participation-Level Evidence that participation is complete, THE Monitoring Module SHALL assign the state completed (הושלם) only when that evidence is present and no other evidence conflicts with it.

4.7 WHERE Runtime provides Participation-Level Evidence that participation ended without completion, THE Monitoring Module SHALL assign the state ended without completion (הסתיים ללא השלמה) only when that evidence is present and no other evidence conflicts with it.

4.8 IF no criterion of this requirement supports one state, or the evidence is insufficient, conflicting or unreadable, THEN THE Monitoring Module SHALL assign the state unknown (מצב לא ידוע) and SHALL state which evidence is missing, conflicting or unreadable.

4.9 THE Monitoring Module SHALL NOT infer that a participant started, departed or failed from an assignment lock, from silence, from elapsed time since the last record, from an occurrence in the state `failed`, `incomplete` or `timed_out` alone, or from the confirmed count reaching the planned count.

4.10 WHEN every Planned Occurrence has a Confirmed Submission and no Participation-Level Evidence exists, THE Researcher Interface SHALL state that all planned occurrences have confirmed submissions and that Runtime has not reported that participation is complete.

4.11 WHILE the Runtime contract gives no Completeness Guarantee or does not distinguish a participant with no recorded progress from an unknown participant, THE Monitoring Module SHALL assign the state unknown to an assigned participant for whom Runtime returns no progress, and SHALL state that the absence of progress is not established.

4.12 THE Monitoring Module SHALL keep explicit withdrawal reported by Runtime, researcher cancellation reported by Participants and assignment removal reported by Participants as three separate facts, and SHALL NOT present any of them as another or as ended without completion unless Runtime reports it as such.

4.13 THE Monitoring Module SHALL derive each Participation Display State at read time from the evidence read, and SHALL NOT store it as a participation record.

4.14 THE Monitoring Module SHALL NOT assign the state in progress to claim that a participant is currently active, and the Researcher Interface SHALL describe it as a recorded state at the Last Successful Update.

4.15 WHILE the plan is unresolved or no Completeness Guarantee exists, THE Monitoring Module SHALL NOT assign the state in progress to a participant between completed occurrences, and SHALL assign the state unknown.

4.16 WHEN the latest started occurrence of a participant has the Occurrence State `failed`, `incomplete` or `timed_out`, no occurrence is `in_progress` and no Participation-Level Evidence exists, THE Monitoring Module SHALL assign the state unknown.

### Requirement 5: Status summary

**Status:** Local. Depends on Requirements 1 and 4.

**User Story:** As a Researcher, I want to see how many participants are in each state across the experiment, so that I can tell at a glance where the study stands without counting rows.

#### Acceptance Criteria

5.1 THE Monitoring Module SHALL present a Status Summary that counts the Roster participants of the Selected Experiment per Participation Display State, with the six states in Minimum V1 and, where Requirement 19 applies, cancelled as a seventh state.

5.2 THE Monitoring Module SHALL count each Roster participant in exactly one state, so that the counts of all states shown sum to the number of Roster Rows with no separate total.

5.3 THE Monitoring Module SHALL compute the Status Summary from the same Roster and the same classification as the Roster Rows of the same refresh.

5.4 THE Monitoring Module SHALL present the count of participants in the state unknown as its own count.

5.5 IF Coverage is incomplete, THEN THE Researcher Interface SHALL mark the Status Summary as having incomplete Coverage and SHALL state which Data Sources are affected. Criterion 12.10 limits this disclosure for excluded records.

5.6 IF the Roster read fails and no earlier successful Roster exists for the context, THEN THE Researcher Interface SHALL present the Status Summary as unavailable and SHALL NOT present a total or a count of zero.

5.7 WHEN the Roster read succeeds with no participants and the experiment is established to exist, THE Monitoring Module SHALL present a zero count for every state.

5.8 THE Monitoring Module SHALL NOT present completion rates, target counts, quotas, imbalance warnings or percentages in the Status Summary.

### Requirement 6: Confirmed task occurrence count

**Status:** Local for the counting rule and for the display of Verified Submitted Occurrences when the plan is unavailable. Joint proposal for the plan that supplies the denominator (CG-1, CG-2).

**User Story:** As a Researcher, I want to see how many planned task occurrences a participant has confirmed, so that I can read progress without counting submissions.

#### Acceptance Criteria

6.1 THE Monitoring Module SHALL compute the confirmed count of a participant as the number of distinct Planned Occurrences for which at least one Confirmed Submission has a Full Configuration Match, that is, matches the participant, experiment, path, Definition Reference, `activity_id`, `task_variant_id` and `condition_id`, which is the same rule as criterion 8.8.

6.2 THE Monitoring Module SHALL compute the planned count of a participant as the number of Planned Occurrences of the resolved plan.

6.3 THE Monitoring Module SHALL count a task or variant that occurs at several positions once per position.

6.4 WHEN more than one record, including a duplicate delivery or a retry, is returned for the same Planned Occurrence, THE Monitoring Module SHALL count that occurrence once.

6.5 THE Monitoring Module SHALL NOT count Partial Output, an occurrence that has no Confirmed Submission whatever its Occurrence State, or a Confirmed Submission that lacks a Full Configuration Match to a Planned Occurrence, including one that differs only in `task_variant_id` or `condition_id`.

6.6 WHERE the Experiments Module identifies steps of the plan as non-task steps, THE Monitoring Module SHALL exclude them from the confirmed count and the planned count.

6.7 WHEN a Roster Row is unassigned or cancelled, THE Researcher Interface SHALL show a dash in place of the count.

6.8 IF the planned count is unavailable, THEN THE Researcher Interface SHALL show in place of the count the number of Verified Submitted Occurrences, labeled as submitted occurrences without a plan, and SHALL NOT present it as a fraction or as validated progress. These records are not Unmatched Records (criterion 12.12). Verified In-Scope Records that match no Roster Row remain Unmatched Records under criterion 12.4, Out-of-Scope Records are excluded under criterion 12.14, and neither is counted.

6.9 IF the Confirmed Submissions read failed, THEN THE Researcher Interface SHALL show the confirmed count as unknown and SHALL NOT show zero.

6.10 IF the resolved plan contains no Planned Occurrence, THEN THE Monitoring Module SHALL treat the planned count as unknown and SHALL NOT present 0 of 0.

6.11 THE Researcher Interface SHALL present the count so that its reading order is unambiguous in right-to-left layout, and SHALL provide a text equivalent that states both numbers.

6.12 THE Monitoring Module SHALL NOT use the confirmed count to assign the state completed.

6.13 WHEN more than one record, including a duplicate delivery or a retry, is returned for the same Planned Occurrence, THE Researcher Interface SHALL present every returned record in the participant detail.

6.14 THE Monitoring Module SHALL count each distinct `activity_id` once among the Verified Submitted Occurrences of a participant, and SHALL NOT count a Confirmed Submission that is not a Verified In-Scope Record or whose participant, path or Definition Reference is inconsistent with the Roster Row and the Selected Experiment.

6.15 WHILE the plan is unavailable, THE Monitoring Module SHALL NOT use the number of Verified Submitted Occurrences to assign a Participation Display State, and SHALL NOT present a Confirmed Count.

6.16 WHILE the plan is available, WHEN a Confirmed Submission that is a Verified In-Scope Record of a Roster participant lacks a Full Configuration Match to every Planned Occurrence with its `activity_id`, THE Researcher Interface SHALL present it in the participant detail as separate evidence labeled as a saved submission that does not match the plan, with its raw output and recorded configuration, and THE Monitoring Module SHALL NOT count it in the confirmed count or present it as validated progress.

6.17 WHEN the plan becomes available after having been unavailable, THE Monitoring Module SHALL re-evaluate every Verified Submitted Occurrence under criterion 6.1, so that only a submission with a Full Configuration Match is counted and a mismatched one is presented under criterion 6.16.

### Requirement 7: AI permission and recorded use

**Status:** Joint proposal. AI Permission depends on CG-1. Recorded use is specified in Requirement 16 (Full V1).

**User Story:** As a Researcher, I want assigned AI access shown separately from actual AI use, so that the study can tell what a participant was allowed from what was recorded.

#### Acceptance Criteria

7.1 WHERE the Planned Configuration of an occurrence is available, THE Monitoring Module SHALL present whether the Condition of that occurrence allows AI access, labeled as assigned access, using the `ai_access_allowed` value that the Experiments Module returns for the occurrence under its Definition Reference.

7.2 IF the AI Permission of an occurrence cannot be established, THEN THE Researcher Interface SHALL state that it is unavailable, and THE Monitoring Module SHALL NOT infer it from a Condition display name, from the existence of recorded messages or from current chat eligibility.

7.3 WHILE operating in Minimum V1 scope, THE Researcher Interface SHALL state for each occurrence that the chat is unavailable in this release, including where AI Permission is true.

7.4 WHILE operating in Minimum V1 scope, THE Monitoring Module SHALL NOT request interaction records and SHALL NOT present the absence of interaction records as a verified finding that no AI use occurred.

7.5 WHILE operating in Full V1 scope, THE Researcher Interface SHALL present Recorded AI Use of an occurrence separately from its AI Permission, and WHERE recorded messages exist for an occurrence whose AI Permission is false, THE Researcher Interface SHALL present both facts unchanged.

7.6 THE Monitoring Module SHALL obtain AI Permission under the Definition Reference recorded for the occurrence when Runtime has recorded one, and otherwise under the Definition Reference of the assignment.

7.7 THE Monitoring Module SHALL NOT present AI Permission as evidence that the participant used, saw or could reach the chat.

### Requirement 8: Outputs

**Status:** Baseline. Matching identifiers are carried by `runtime-results-access`.

**User Story:** As a Researcher, I want the raw confirmed answer and any saved partial output shown with distinct labels, so that I can inspect what the system actually saved.

#### Acceptance Criteria

8.1 THE Researcher Interface SHALL present the raw output of each Confirmed Submission as stored, labeled as a confirmed submission, together with its submission identifier and `submitted_at`.

8.2 THE Researcher Interface SHALL present Partial Output with a label that is distinct from the confirmed submission label and that states it is saved partial output and not a submission.

8.3 THE Monitoring Module SHALL NOT present Partial Output as a Confirmed Submission and SHALL NOT count it as submitted.

8.4 THE Monitoring Module SHALL NOT reconstruct, complete, summarize, translate or edit output text, and SHALL present the stored characters without trimming or normalization.

8.5 WHEN an occurrence has no output, THE Researcher Interface SHALL state that no output is recorded for it, distinguishably from an output that is unavailable because a read failed.

8.6 THE Researcher Interface SHALL state that content that was entered in a participant's client and never reached the server is not visible, and SHALL NOT imply that the absence of output means that nothing was written.

8.7 THE Researcher Interface SHALL render output as plain text that preserves line breaks and whitespace, SHALL NOT interpret markup or scripts in it, and SHALL display Hebrew and mixed-direction text legibly.

8.8 WHILE the plan is available, THE Monitoring Module SHALL attach an output to a Planned Occurrence only when the record has a Full Configuration Match to that occurrence, including `task_variant_id` and `condition_id`. Otherwise THE Monitoring Module SHALL present a Verified In-Scope Record as an Unmatched Record or, for a Confirmed Submission of a Roster participant, under criterion 6.16, and SHALL handle an Out-of-Scope Record under criterion 12.14.

8.10 WHILE the plan is unavailable, THE Monitoring Module SHALL present the output of a Confirmed Submission whose participant identifier matches a Roster Row and whose experiment, path and Definition Reference are consistent under its `activity_id` in the section of Verified Submitted Occurrences defined in criterion 3.15, SHALL NOT present it as an Unmatched Record, and SHALL present a Verified In-Scope Record that matches no Roster Row as an Unmatched Record and an Out-of-Scope Record under criterion 12.14. THE Monitoring Module SHALL NOT place Partial Output or a progress record in that section, and SHALL present them as occurrence evidence with their distinct labels.

8.9 WHERE both a Confirmed Submission and Partial Output exist for one occurrence, THE Researcher Interface SHALL present both with their distinct labels.

### Requirement 9: Timing

**Status:** Baseline for presenting recorded server times. Local for the display validation of invalid values in criterion 9.10, which is Minimum V1 and preserves original values. Joint proposal for the distinction of absent measurements (CG-6).

**User Story:** As a Researcher, I want the available server start time, end time and duration of each activity shown exactly as recorded, so that measurement stays consistent and nothing is invented.

#### Acceptance Criteria

9.1 THE Researcher Interface SHALL present, for each occurrence with a Runtime record, the recorded server start time, end time and duration, and SHALL label each value with the Runtime operation it comes from.

9.2 THE Monitoring Module SHALL NOT use a client timestamp for any displayed measurement, and SHALL NOT present a running clock or an elapsed time computed in the client for an occurrence in progress.

9.3 THE Researcher Interface SHALL present a recorded duration of zero as a measured zero.

9.4 THE Monitoring Module SHALL NOT replace an absent time or duration with zero or with a computed value.

9.5 THE Researcher Interface SHALL distinguish three conditions of a missing time: timing yet to start for an occurrence that has no Runtime record where a Completeness Guarantee exists and the Progress read succeeded, measurement in progress for an occurrence in the state `in_progress` without an end time, and measurement unavailable for any other missing value, including an occurrence whose start is not established.

9.6 WHERE Runtime documents the cause of an unavailable measurement, THE Researcher Interface SHALL present that cause, and IF no cause is documented, THEN THE Researcher Interface SHALL present the measurement as unavailable without a stated reason.

9.7 THE Researcher Interface SHALL present a timing value that a failed read prevented from loading as unavailable because of a read problem, distinct from a measurement that Runtime reports as absent.

9.8 THE Monitoring Module SHALL NOT recompute, adjust, estimate or round a recorded duration, and SHALL NOT subtract AI waiting time.

9.9 WHEN the same measurement is returned by two Runtime operations with different values, THE Researcher Interface SHALL present both values with their sources and SHALL NOT reconcile them or select one.

9.10 IF a recorded duration is negative or its end time precedes its start time, THEN THE Researcher Interface SHALL present the original recorded values unchanged together with a marker that states that the value is invalid, and SHALL NOT present it as a valid duration, correct it, hide it or replace it.

9.11 THE Researcher Interface SHALL present every displayed time with its time zone stated unambiguously.

9.12 THE Monitoring Module SHALL NOT infer inactivity or abandonment from elapsed time since the last record, and SHALL NOT present aggregate timing statistics.

### Requirement 10: Recorded outcomes and technical failure

**Status:** Baseline for presenting Runtime states. Joint proposal for any additional documented failure data (CG-6).

**User Story:** As a Researcher, I want an activity that ended in a documented technical failure shown separately from the participation state, so that a failure is neither hidden nor mistaken for the end of participation.

#### Acceptance Criteria

10.1 THE Researcher Interface SHALL present the Occurrence State of each occurrence with a distinct label for each of the states `not_started`, `in_progress`, `completed`, `timed_out`, `incomplete` and `failed`, and SHALL NOT merge two states under one label.

10.2 WHEN an occurrence has a Technical Failure Indication, THE Researcher Interface SHALL present it on that occurrence in the participant detail.

10.3 THE Monitoring Module SHALL NOT conclude from a Technical Failure Indication that participation ended, and SHALL NOT explain its cause beyond what Runtime documents.

10.4 THE Monitoring Module SHALL present the Participation Display State of a participant with a Technical Failure Indication according to Requirement 4 and SHALL present the indication as a separate fact.

10.5 THE Researcher Interface SHALL present a failure to load the monitoring view as a read problem that is distinct in wording and indicator from a recorded technical failure of a participant's activity.

10.6 THE Monitoring Module SHALL keep a Confirmed Submission and its count unchanged when another occurrence of the same participant has a Technical Failure Indication.

10.7 WHERE a Runtime contract exposes a record of a technical interruption of a submission, THE Researcher Interface SHALL present it with the affected occurrence and SHALL keep it distinct from participant behavior.

10.8 WHEN an occurrence has a Technical Failure Indication, THE Researcher Interface SHALL show an indicator on the Roster Row in addition to the four primary list fields.

### Requirement 11: Refresh and freshness

**Status:** Local.

**User Story:** As a Researcher, I want to refresh the view on demand and always see how current each part of it is, so that I never mistake old data for the present state.

#### Acceptance Criteria

11.1 THE Researcher Interface SHALL provide a manual refresh control that re-reads the Data Sources of the current context.

11.2 THE Monitoring Module SHALL NOT refresh any Data Source automatically, on a timer or in the background. The single targeted Recheck of Requirement 18, where it is approved, is a re-read inside one manual refresh and is not an automatic refresh.

11.3 THE Researcher Interface SHALL present the Last Successful Update of the current view, and THE Monitoring Module SHALL take that time from the server and not from the Researcher's client clock.

11.4 IF a refresh fails and a successful result exists for the same context, THEN THE Researcher Interface SHALL keep that result visible as Stale Data, SHALL mark it as potentially outdated, SHALL show its original Last Successful Update, and SHALL offer a retry.

11.5 IF a refresh fails and no successful result exists for the context, THEN THE Researcher Interface SHALL present an error with a retry and SHALL NOT present empty data as a result.

11.6 WHEN a refresh succeeds for some Data Sources and fails for others, THE Researcher Interface SHALL label the Source Status of each portion as current, stale or unavailable, each with its own Last Successful Update.

11.7 WHEN any input of a derived value, such as a Participation Display State, a count, the Status Summary or a Check Result, is not current, THE Monitoring Module SHALL either keep the last value that was computed from one consistent set of inputs of the same context, marked as Stale Data with the read time of each input, or present the value as unavailable, and SHALL NOT compute it from a mix of current and stale inputs.

11.8 WHEN a Data Source is refreshed successfully, THE Researcher Interface SHALL clear the stale or unavailable warning of that Data Source and of the derived values that depend only on current inputs.

11.9 WHEN the context changes to another experiment or participant, THE Researcher Interface SHALL NOT present data of the previous context as data of the new context.

11.10 WHEN several refreshes overlap, THE Monitoring Module SHALL apply only the result of the most recent refresh and SHALL discard a result that arrives after a newer one.

11.11 WHILE a refresh is in progress, THE Researcher Interface SHALL show that a refresh is running and SHALL NOT start a second refresh of the same context.

11.12 THE Researcher Interface SHALL state that the view shows the state at the Last Successful Update and that it does not update on its own.

11.13 WHEN no earlier successful result of the same context exists for a Data Source or a derived value, THE Researcher Interface SHALL present it as unavailable.

### Requirement 12: Partial read failure and evidence integrity

**Status:** Local. Matching rules are Baseline.

**User Story:** As a Researcher, I want the trustworthy parts of the view to stay visible when one read fails, and I want evidence never attached to the wrong participant, occurrence or definition, so that I can rely on what I see.

#### Acceptance Criteria

12.1 IF a read of one Data Source fails, THEN THE Monitoring Module SHALL keep presenting the data of the Data Sources that succeeded, SHALL offer a retry, and SHALL present the data that depends on the failed Data Source as Stale Data with its read time where an earlier successful result of the same context exists under criterion 11.7, and otherwise as unavailable.

12.2 THE Researcher Interface SHALL present a Successful Empty Read and a Failed Read with different wording in every data area that can be empty.

12.3 THE Monitoring Module SHALL attach an answer, partial output, time or message to a participant and an occurrence only through matching stable identifiers, and SHALL NOT attach it by a guess, by name, by order or by timestamp.

12.4 WHEN a Verified In-Scope Record cannot be matched to a Roster Row of the Selected Experiment, or, while the plan is available, is a record other than a Confirmed Submission of a Roster participant and lacks a Full Configuration Match to every Planned Occurrence, THE Monitoring Module SHALL present it as an Unmatched Record in a separate section of the experiment view, SHALL NOT attach it to a participant or occurrence, SHALL NOT include it in the Status Summary or counts and SHALL mark Coverage incomplete. A Confirmed Submission of a Roster participant that lacks a Full Configuration Match while the plan is available is not an Unmatched Record. It is shown in the participant detail under criterion 6.16 and is never given planned credit.

12.12 WHILE the plan is unavailable, WHEN a returned Confirmed Submission is a Verified In-Scope Record, matches a Roster Row and has a consistent path and Definition Reference, THE Monitoring Module SHALL treat it as a Verified Submitted Occurrence and not as an Unmatched Record, SHALL present it under criterion 3.15, and SHALL NOT mark Coverage incomplete because of it. THE Monitoring Module SHALL NOT treat Partial Output or a progress record as a Verified Submitted Occurrence.

12.13 WHEN the plan becomes available and a Verified In-Scope Record lacks a Full Configuration Match to every Planned Occurrence of the resolved plan, THE Monitoring Module SHALL present it under criterion 12.4, or, for a Confirmed Submission of a Roster participant, under criterion 6.16.

12.14 WHEN a returned record is an Out-of-Scope Record, THE Researcher Interface SHALL present only the Integrity Warning, THE Monitoring Module SHALL NOT display its content or identifiers, SHALL NOT state how many such records exist, SHALL NOT include it in any count, in the Status Summary, in any participant detail or in the Unmatched Record section, and SHALL mark Coverage incomplete.

12.15 IF a returned record carries an experiment identifier that differs from the Selected Experiment, or carries no experiment identifier and its participant identifier cannot be matched to a Roster Row, including because the Roster is unavailable, THEN THE Monitoring Module SHALL treat it as an Out-of-Scope Record.

12.5 IF the read for one participant fails, THEN THE Monitoring Module SHALL limit the unavailable marking to the data of that participant and SHALL keep the data of other participants unchanged.

12.6 IF the Roster read fails and an earlier successful Roster of the same context exists, THEN THE Monitoring Module SHALL present that Roster as Stale Data with its read time under criterion 11.7. IF no such Roster exists, THEN THE Monitoring Module SHALL present no Roster Rows as established, SHALL NOT infer that the experiment has no participants, and SHALL NOT present a total.

12.7 IF the Progress read for a participant fails, THEN THE Monitoring Module SHALL assign the Participation Display State unknown with a read-failure reason, and SHALL count the participant as unknown in the Status Summary of the same refresh. WHERE a state derived from one consistent earlier set of inputs of the same context exists, THE Researcher Interface SHALL show it beside the unknown state, labeled as an earlier state with its read time, and SHALL NOT present it as the current state or count it. For the Participation Display State and the Status Summary this criterion takes precedence over criteria 11.7 and 12.1. THE Monitoring Module SHALL NOT assume that the participant has not started and SHALL NOT combine the earlier Progress with current inputs.

12.8 IF a read fails, THEN THE Researcher Interface SHALL present a Hebrew message that states which data is unavailable and that a retry is possible, and SHALL NOT include internal identifiers, stack traces or raw research content.

12.9 THE Monitoring Module SHALL map each named error of a provider contract to a defined presentation and SHALL NOT handle provider failures by catching generic exceptions.

12.10 WHEN Coverage is incomplete, THE Researcher Interface SHALL state that Coverage is incomplete and which Data Sources or participants are affected. For excluded records, criterion 12.14 and MC-22 take precedence over this disclosure: the interface states only the generic Integrity Warning and discloses no content, identifier, count or source of the excluded records.

12.11 WHERE a Runtime, Experiments or AI Interaction read returns its result in pages or reports a partial result, THE Monitoring Module SHALL retrieve every page, and IF it cannot, THEN THE Monitoring Module SHALL mark the affected data as incomplete.

### Requirement 13: Identifier and privacy

**Status:** Local. The Participant Code as identifier (OD-10) and the absence of a researcher login (OD-14) are approved for restricted synthetic demonstrations only. A separate research identifier and server-side authorization are required before real participants, and the shared routing and infrastructure part of OD-14 awaits joint approval.

**User Story:** As a research lead, I want the monitoring view to use pseudonymous identifiers and to keep research content out of logs and external services, so that synthetic V1 data is traceable and no identifying data accumulates.

#### Acceptance Criteria

13.1 THE Researcher Interface SHALL present the Participant Code as the researcher-facing identifier of a participant, and SHALL NOT present the Participant Identifier as a participant label.

13.2 THE Monitoring Module SHALL correlate records only by stable identifiers and SHALL NOT correlate by Participant Code text, display name or position in a list.

13.3 THE Monitoring Module SHALL NOT write Participant Codes, outputs, messages or other raw research content to operational logs.

13.4 THE Monitoring Module SHALL NOT place a Participant Code, an output or a message in a URL.

13.5 THE Monitoring Module SHALL NOT collect or store identifying data beyond what the provider contracts return.

13.6 THE Monitoring Module SHALL NOT transmit participant or research content to a service outside the platform.

13.7 THE Monitoring Module SHALL group its researcher endpoints under a distinct researcher route area, so that server-side authorization can be added without reshaping them, and SHALL NOT make them reachable from participant-facing screens.

13.8 THE Researcher Interface SHALL state in the view that this release is restricted to synthetic demonstrations, that it shows participant entry codes without a researcher login, and that it must not be used with real participants.

### Requirement 14: Read-only boundary and module boundaries

**Status:** Baseline. Criterion 14.2 is a Joint proposal while operations are not yet in a contract.

**User Story:** As a developer, I want the module boundary respected, so that Monitoring cannot corrupt research data or become a second source of truth.

#### Acceptance Criteria

14.1 THE Monitoring Module SHALL NOT create, modify or delete any record owned by another module, and SHALL expose no operation that does.

14.2 THE Monitoring Module SHALL use only the operations listed in the interface tables of the tracked contracts for its provider reads, and SHALL NOT call an operation that a contract does not list for the `monitoring` consumer until the contract change that adds it is approved and merged.

14.3 THE Monitoring Module SHALL access other modules only through their service interfaces with DTOs, and SHALL NOT read or write the tables or persistence objects of another module.

14.4 THE Monitoring Module SHALL NOT call `resolve_entry`, `identify_participant`, `get_assignment`, `lock_assignment` or `get_activity_context`.

14.5 THE Monitoring Module SHALL NOT persist a Participation Display State, count, Status Summary or Review Flag as an authoritative record, and SHALL derive them from provider data at read time.

14.6 WHERE the Monitoring Module caches provider data, THE Monitoring Module SHALL treat the cache as non-authoritative and SHALL present cached data with the time of its original successful read.

14.7 THE Researcher Interface SHALL NOT provide controls that create participants, change or remove assignments, cancel participants, edit definitions or alter execution, and MAY provide navigation to the screens of the owning modules.

14.8 THE Monitoring Module SHALL depend only on the Experiments, Participants, Runtime and AI Interaction Modules, and no other module SHALL depend on the Monitoring Module.

14.9 THE Monitoring Module SHALL NOT provide data export.

### Requirement 15: Researcher Interface

**Status:** Local.

**User Story:** As a Researcher, I want a Hebrew, accessible interface for monitoring an experiment, so that I can read participant evidence without technical help.

#### Acceptance Criteria

15.1 THE Researcher Interface SHALL present all labels, messages and states in Hebrew with a right-to-left layout, using the shared MUI theme and the Heebo font.

15.2 THE Researcher Interface SHALL present each Participation Display State with its Hebrew label and SHALL use the same label in the list, the participant detail and the Status Summary.

15.3 THE Researcher Interface SHALL NOT communicate a Participation Display State, an Occurrence State, a stale or unavailable marker or a Review Flag by color alone.

15.4 THE Researcher Interface SHALL make every control, row and detail operable by keyboard with a visible focus indicator.

15.5 THE Researcher Interface SHALL target text contrast of at least 4.5:1 for normal text and 3:1 for large text and essential non-text indicators, and SHALL support text enlargement to 200% without loss of content or functionality. These are implementation targets and compliance has not been verified.

15.6 THE Researcher Interface SHALL use MUI icons only, SHALL mirror directional icons in right-to-left layout and SHALL NOT mirror non-directional icons.

15.7 THE Researcher Interface SHALL provide distinct loading, empty, error and stale states for the list and for the participant detail.

15.8 THE Researcher Interface SHALL present failures through the shared error-handling mechanism with understandable Hebrew messages.

15.9 THE Researcher Interface SHALL use the shared theme tokens and suitable shared components where they exist.

### Requirement 16: Conversation history

**Status:** Full V1. Joint proposal. Depends on CG-8. A successful empty read depends on the verification in criteria 16.2 and 16.3.

**User Story:** As a Researcher, I want to inspect the recorded mock messages of a verified occurrence, so that I can see what was actually recorded, separately from what was permitted.

#### Acceptance Criteria

16.1 WHILE operating in Full V1 scope, WHEN a Researcher opens the detail of a participant, THE Monitoring Module SHALL read the recorded messages of that participant from the AI Interaction Module and SHALL present them grouped by occurrence.

16.2 THE Monitoring Module SHALL verify that the participant belongs to the Roster and that the occurrence is a Planned Occurrence of the resolved plan or has a Runtime record before it presents a read result as the history of that occurrence.

16.3 WHEN a history read succeeds with no messages for a verified occurrence, THE Researcher Interface SHALL state that no messages are recorded for it.

16.4 IF a history read fails, THEN THE Researcher Interface SHALL state that the history is unavailable, distinguishably from a Successful Empty Read.

16.5 IF an occurrence cannot be verified, THEN THE Researcher Interface SHALL state that its history cannot be verified and SHALL NOT present an empty result as no recorded messages.

16.6 THE Researcher Interface SHALL present each recorded message with its sender, its original content as returned, its sequence and its timestamp, ordered by sequence.

16.7 THE Monitoring Module SHALL NOT reorder, merge, edit or complete messages.

16.8 WHEN a returned message belongs to a Roster participant of the Selected Experiment and has an `activity_id` that matches no verified occurrence of that participant, THE Monitoring Module SHALL present it as an Unmatched Record in the separate section of criterion 12.4 and SHALL NOT attach it to an occurrence. WHEN a returned message carries a participant identifier that does not belong to a Roster Row, THE Monitoring Module SHALL treat it as an Out-of-Scope Record under criterion 12.14.

16.9 THE Researcher Interface SHALL preserve and present a participant message for which no response is recorded.

16.10 WHERE the AI Interaction Module guarantees that each response directly follows the participant message it answers in sequence, WHEN a participant message has no response record following it, THE Researcher Interface SHALL state that no system response is recorded for that message.

16.11 IF the guarantee in criterion 16.10 does not exist, THEN THE Researcher Interface SHALL present the ordered records without assigning a missing response to a specific turn.

16.12 THE Monitoring Module SHALL NOT infer receipt, reading or technical failure from a missing response, and THE Researcher Interface SHALL distinguish an unavailable conversation from a missing reply.

16.13 THE Researcher Interface SHALL render message content as plain text that preserves line breaks and whitespace and SHALL NOT interpret markup or scripts in it.

16.14 THE Researcher Interface SHALL state that assistant messages in this release come from a mocked chat.

16.15 WHERE the statement in criterion 16.10 refers to the last message of a conversation, THE Researcher Interface SHALL qualify it with the Last Successful Update.

16.16 WHERE the linkage guarantees do not hold, namely that a Participant Identifier is unique across all experiments and never reused, that each `activity_id` identifies one occurrence of one path, and that at most one Confirmed Submission exists per participant and `activity_id`, or WHERE no unambiguous verified Roster match exists for a returned message, THE Monitoring Module SHALL withhold that message from every participant and occurrence view, SHALL NOT join it by Participant Code or by timestamp, and SHALL treat it under criterion 12.15.

16.17 THE Researcher Interface SHALL present a recorded message as the exact persisted content and SHALL NOT state or imply that the participant received, displayed or read it.

### Requirement 17: Review flags

**Status:** Full V1 proposal. Not listed in `docs/release-scope.md`, so the release scope update needs joint approval. The independence of the five checks and their three results are Local (OD-6, approved). The provider operations behind each check are Joint proposals (CG-1, CG-6, CG-8).

**User Story:** As a Researcher, I want each automatic check to report clear, flagged or unverifiable on its own, and rows with possible inconsistencies marked and explained, so that I review them without the system deciding whether the data is valid and without one missing dependency disabling the other checks.

#### Acceptance Criteria

17.1 WHILE operating in Full V1 scope, WHEN the data of a participant is read, THE Monitoring Module SHALL evaluate each of the five Review Checks defined in criteria 17.4 to 17.8 independently for that participant and SHALL give each one exactly one Check Result: clear, flagged or unverifiable.

17.2 WHEN a Review Check has the Check Result flagged, THE Researcher Interface SHALL mark the affected Roster Row, and THE Researcher Interface SHALL explain in the participant detail the check, the affected occurrence, the records and values used as evidence, and the time of the read.

17.3 THE Monitoring Module SHALL NOT change a stored record, disqualify data, exclude a participant or decide research validity because of a Review Flag, and THE Researcher Interface SHALL word a flag as a possible inconsistency or a recorded outcome that invites review.

17.4 Review Check 1: WHEN a successfully read Confirmed Submission has no duration, THE Monitoring Module SHALL give the check the Check Result flagged for it.

17.5 Review Check 2: WHEN an occurrence has the Occurrence State `failed`, THE Monitoring Module SHALL give the check the Check Result flagged for it, as a recorded outcome.

17.6 Review Check 3: WHEN the records show a Confirmed Submission for an occurrence that Runtime does not report as `completed`, or an occurrence that Runtime reports as `completed` with no Confirmed Submission, THE Monitoring Module SHALL treat it as a contradiction between activity state and confirmed submission, subject to Requirement 18.

17.7 Review Check 4: WHEN the execution path was read successfully under the Definition Reference recorded with a Confirmed Submission that is a Verified In-Scope Record, and the submission's `activity_id` is absent from that path or its recorded task variant or Condition differs from the path entry of that `activity_id`, THE Monitoring Module SHALL give the check the Check Result flagged for it, because that is reliable evidence of a configuration mismatch.

17.8 Review Check 5: WHEN interaction records exist for an occurrence whose experienced Condition did not allow AI access, THE Monitoring Module SHALL give the check the Check Result flagged for it.

17.9 THE Monitoring Module SHALL give a Review Check the Check Result flagged when its condition is reliably established from records that were all read successfully with matching identifiers, including a configuration mismatch established under criterion 17.7. THE Monitoring Module SHALL give it the Check Result clear only when every record it requires was read successfully, its identifiers match and its condition is absent. THE Monitoring Module SHALL give it the Check Result unverifiable, with the missing evidence stated, when a required record was not read, did not match, or depends on a provider operation that is not approved, including the insufficient evidence defined in criterion 17.18.

17.10 THE Monitoring Module SHALL NOT treat a failed lookup alone as a mismatch, and SHALL NOT give a Review Check the Check Result clear because a lookup failed.

17.18 IF the evidence for Review Check 4 is insufficient to perform the comparison, because the plan is unavailable, the path or Definition Reference is not recognized, the lookup failed, or the recorded identifiers needed for the comparison are absent, THEN THE Monitoring Module SHALL give the check the Check Result unverifiable with the missing evidence stated, and SHALL NOT give it the Check Result flagged or clear.

17.11 THE Monitoring Module SHALL NOT judge answer quality, correctness, participant intent or the plausibility of a duration.

17.12 THE Monitoring Module SHALL compute each Check Result only from inputs that are all current or all from one consistent earlier set of the same context, in accordance with criterion 11.7.

17.13 WHEN a later successful read no longer shows the condition of a Review Flag, THE Monitoring Module SHALL no longer present that flag.

17.14 IF a Review Check cannot verify a separate inconsistency, THEN THE Researcher Interface SHALL continue to present every failure that Runtime reported.

17.15 IF one Review Check is unverifiable, THEN THE Monitoring Module SHALL NOT change the Check Result or the availability of any other Review Check.

17.16 THE Researcher Interface SHALL present the Check Result of each of the five Review Checks in the participant detail, and SHALL NOT present a clear result as a statement that the data is valid.

17.17 WHILE a Review Check depends on a provider operation that is not approved, THE Monitoring Module SHALL give that check the Check Result unverifiable with the reason not supported, and SHALL still evaluate the other checks.

### Requirement 18: Recheck of timing-sensitive contradictions

**Status:** Full V1 proposal. Depends on Requirement 17. The classification of Review Check 3 as the Timing-Sensitive Check (18.1) is Local and approved.

**User Story:** As a Researcher, I want a contradiction that may come from reading records at slightly different moments confirmed before it is flagged, so that a submission in flight does not create a false alarm.

#### Acceptance Criteria

18.1 THE Monitoring Module SHALL treat Review Check 3 as a Timing-Sensitive Check.

18.2 WHEN a Timing-Sensitive Check finds a contradiction, THE Monitoring Module SHALL re-read the affected facts once before it raises a Review Flag.

18.3 IF the Recheck no longer shows the contradiction, THEN THE Monitoring Module SHALL suppress the flag and SHALL give the check the Check Result clear.

18.4 IF the Recheck still shows the contradiction, THEN THE Monitoring Module SHALL give the check the Check Result flagged as a possible inconsistency.

18.5 IF the Recheck read fails, THEN THE Monitoring Module SHALL give the check the Check Result unverifiable and SHALL NOT present the contradiction as a possible inconsistency.

18.6 THE Monitoring Module SHALL limit the Recheck to the facts affected by the contradiction and SHALL perform at most one Recheck for a contradiction in one refresh.

18.7 THE Monitoring Module SHALL NOT start polling, timers or repeated re-reads because of a Recheck.

18.8 WHEN a Recheck succeeds, THE Monitoring Module SHALL use its result in place of the earlier reading of the same facts and SHALL present the time of that read.

### Requirement 19: Cancelled participants

**Status:** Full V1. The seventh display state and its counting are Local (OD-2, approved). The cancellation indication in `list_participants` is a Joint proposal (CG-2, OD-5). Whether the path of a cancelled participant is returned is open in Spec 02 (OD-7).

**User Story:** As a Researcher, I want a participant I cancelled in Participants shown as cancelled, and counted exactly once, so that counts never mix cancelled participants with unassigned or unknown ones.

#### Acceptance Criteria

19.1 WHERE the Participants Module provides a cancellation indication, THE Monitoring Module SHALL assign the state cancelled (בוטל) as a seventh Participation Display State to every participant with that indication.

19.2 WHERE the Participants Module provides a cancellation indication, THE Monitoring Module SHALL give the state cancelled precedence over every other state, so that each Roster participant is assigned exactly one state and is counted once.

19.3 WHILE the Participants Module provides no cancellation indication, THE Monitoring Module SHALL NOT present any participant as cancelled and SHALL NOT present the state cancelled in the Status Summary.

19.4 THE Monitoring Module SHALL NOT use the state unknown as a synonym for cancelled.

19.5 WHERE a participant has the state cancelled and Runtime records exist for that participant, THE Researcher Interface SHALL present both facts in the participant detail and SHALL keep the state cancelled.

19.6 WHERE a participant has the state cancelled, THE Researcher Interface SHALL present the assigned path only if the Participants Module returns it, and SHALL label it as recorded at the time of the read.

19.7 WHERE the Participants Module provides a cancellation indication, THE Researcher Interface SHALL include the state cancelled in the Status Summary as its own count.

### Requirement 20: Scope limits and research integrity

**Status:** Local. Derived from `research-guardrails.md` and `docs/release-scope.md`.

**User Story:** As a research lead, I want the monitoring view limited to presenting evidence, so that it never decides, scores or excludes data.

#### Acceptance Criteria

20.1 THE Monitoring Module SHALL NOT evaluate, judge, score, weight or rank outputs or participants.

20.2 THE Monitoring Module SHALL NOT exclude, hide or reclassify a participant or record from the research data automatically. This limits research exclusion only. The display isolation of Out-of-Scope Records under criteria 12.14 and 12.15 is not research exclusion, and this criterion never overrides it.

20.3 THE Monitoring Module SHALL NOT compute statistical analyses, group comparisons, completion rates or timing aggregates.

20.4 THE Monitoring Module SHALL NOT detect abandonment automatically.

20.5 THE Monitoring Module SHALL NOT call a live model or any external AI service.

20.6 THE Monitoring Module SHALL NOT add participant autosave, timeout enforcement or recovery mechanisms.

20.7 THE Monitoring Module SHALL NOT be offered as an evaluator interface, because its views show condition and identity.

20.8 THE Monitoring Module SHALL NOT provide advanced filtering.

### Requirement 21: Hebrew message semantics

**Status:** Local (approved). The meaning of each message is specified here. The final Hebrew wording belongs to design and must be tested against this requirement.

**User Story:** As a Researcher, I want every message about missing, stale, unverified or recorded data to say exactly what is known and nothing more, so that I never read a conclusion into silence.

#### Acceptance Criteria

21.1 THE Researcher Interface SHALL present each message of a Message Class in the table below in Hebrew text that conveys every item listed under Must convey for that class.

21.2 THE Researcher Interface SHALL NOT present a message of a Message Class in a form that conveys any item listed under Must not convey for that class, whether by its wording or by its combination with other elements on the same screen.

21.3 THE Monitoring Module SHALL leave the final Hebrew wording to design, and the example wording in this requirement SHALL be treated as illustrative.

21.4 THE Researcher Interface SHALL NOT include internal identifiers, stack traces or raw research content in a message, except where the message class is the display of that content.

21.5 THE Monitoring Module SHALL expose the Message Class of each displayed message in a form that automated tests can read.

| Message Class | Must convey | Must not convey |
| --- | --- | --- |
| MC-1 Missing response to a participant message | No system response is recorded for this message. | That a response was generated, sent, received, read, lost or failed. |
| MC-2 History unavailable | The history could not be read and a retry is possible. | That no messages exist. |
| MC-3 No recorded messages | A successful read of a verified occurrence returned no messages. | That the participant chose not to use the chat, or that the chat was or was not permitted. |
| MC-4 History not verifiable | The participant or occurrence could not be verified, so the result is not interpreted. | That no messages exist. |
| MC-5 Chat unavailable in Minimum V1 | The chat is not available in this release, and the AI permission shown is assigned access only. | That no AI use was found or verified. |
| MC-6 Stale data | The data is from an earlier read at a stated time, the latest refresh failed and a retry is possible. | That the data is current. |
| MC-7 Data unavailable | Which data could not be loaded and that a retry is possible. | That the value is zero, empty or absent. |
| MC-8 Unknown participation state | That evidence is insufficient, conflicting or unreadable, and which evidence is missing. | That the participant is cancelled, withdrawn, failed, departed or inactive. |
| MC-9 Plan unavailable | That the plan is unavailable and that the listed submitted occurrences are not validated against a plan. | That the number shown is progress, a fraction or a completion measure. |
| MC-10 Partial output | That the text is saved partial output and not a submission. | That it was submitted or counted. |
| MC-11 Unsaved content | That content that never reached the server is not visible. | That the participant wrote nothing. |
| MC-12 Recorded technical failure | That Runtime recorded a technical failure for this occurrence. | That participation ended, or a cause that Runtime does not document. |
| MC-13 Read problem | That the view could not load data, which is separate from a recorded failure of a participant's activity. | That the participant's activity failed. |
| MC-14 Flagged check | That the check found a possible inconsistency or a recorded outcome that invites review, with its evidence. | That the data is invalid, excluded or the participant's fault. |
| MC-15 Unverifiable check | That the check could not be completed and which evidence is missing or unsupported. | That no inconsistency exists, or that one exists. |
| MC-16 Clear check | That this check found no condition in the records read at the stated time. | That the data is valid. |
| MC-17 Cancelled participant | That a researcher cancelled the participant in Participants. | That the participant withdrew, failed or is unassigned. |
| MC-18 Invalid recorded value | That the recorded value is invalid and that the original value is shown unchanged. | A corrected or computed value. |
| MC-19 All occurrences confirmed without completion evidence | That all planned occurrences have confirmed submissions and that Runtime has not reported completion. | That participation is complete. |
| MC-20 Synthetic restriction | That the view is for synthetic demonstrations, shows entry codes without a login and must not be used with real participants. | That the view is approved for real participants. |
| MC-21 Mock chat | That assistant messages in this release come from a mocked chat. | That the messages come from a real model. |
| MC-22 Integrity warning | That some returned data could not be verified as part of this experiment, was excluded, and that coverage is incomplete. | Any identifier, content, number or source of the excluded data, or that it belongs to another experiment or participant. |
| MC-23 Submission not matching the plan | That a saved submission exists that does not match the planned task variant or condition, is shown separately and is not counted as planned progress. | That the submission is invalid, excluded or the participant's fault. |
| MC-24 Unmatched record | That a record belonging to this experiment could not be matched to a participant or planned occurrence and is shown separately. | That it belongs to a specific participant or occurrence, or that it is counted. |

An illustrative Hebrew example for MC-1 is "לא תועדה תשובת מערכת להודעה זו."

## Edge Cases

Each edge case lists the criteria that cover it.

| # | Edge case | Expected behavior | Criteria |
| --- | --- | --- | --- |
| E1 | Participant created and assigned, has never entered | The row appears. The state is assigned but not started only with a Completeness Guarantee and a successful read, otherwise unknown. Without a plan, the count field shows zero submitted occurrences without a plan. | 1.1, 4.3, 4.11, 6.8 |
| E2 | Participant has no assigned path | State unassigned, empty path marker, a dash in place of the count. | 2.6, 4.2, 6.7 |
| E3 | Assignment is locked but no activity started | No start is inferred from the lock. | 4.9, 4.11 |
| E4 | Three of four occurrences confirmed, the fourth not started | All four occurrences are shown. The fourth is not started only with a Completeness Guarantee. The state is in progress only when the plan is resolved and the guarantee exists, otherwise unknown. | 3.1, 3.9, 4.5, 4.15, 6.1 |
| E5 | Four of four occurrences confirmed, Runtime reports no completion indication | State unknown, with the statement that Runtime has not reported completion. With the completion indication the state is completed. | 4.6, 4.8, 4.10, 6.12 |
| E6 | Same task variant at two positions | Two occurrences, counted separately. | 3.3, 6.3 |
| E7 | Duplicate delivery or retry returns two records for one occurrence | Counted once. Every returned record is shown. | 6.4, 6.13 |
| E8 | An occurrence ended in a technical failure | The failure is shown on the occurrence and as a row indicator. The participation state is not changed by it. | 4.9, 10.2 to 10.4, 10.8 |
| E9 | Only partial output is saved for an occurrence | Shown with the partial label. Not counted. | 6.5, 8.2, 8.3 |
| E10 | A measured duration of zero versus an absent duration | Zero is shown as a measured zero. Absent is never shown as zero. | 9.3, 9.4 |
| E11 | Occurrence in progress has no end time | Shown as measurement in progress, without a running clock. | 9.2, 9.5 |
| E12 | Occurrence in a terminal state has no end time or duration | Shown as unavailable, with a cause only if Runtime documents one. | 9.5, 9.6 |
| E13 | Submission and progress report different values for one measurement | Both values are shown with their sources. | 9.9 |
| E14 | The Roster read fails | With an earlier successful Roster of the same context: that Roster as Stale Data with its read time. Without one: no rows, no summary, no total of zero. | 5.6, 11.7, 11.13, 12.6 |
| E15 | Experiment exists and has no participants | An empty experiment with zero counts. An unverifiable experiment is not presented as empty. | 1.4, 1.5, 5.7 |
| E16 | The Progress read fails for one participant | Unknown with a read-failure reason, and counted as unknown in the summary. A state derived from one consistent earlier set of the same context is shown beside it, labeled as earlier with its read time. Never combined with current inputs. Others are unchanged. | 5.3, 5.4, 5.5, 12.5, 12.7 |
| E17 | A refresh fails after an earlier success | The earlier result stays, marked outdated with its original time and a retry. | 11.4, 12.1 |
| E18 | The first load fails | An error with a retry, no empty data. | 11.5 |
| E19 | A refresh succeeds for some sources and fails for others | Fresh and stale portions are labeled separately. No new value is derived from a mix. | 11.6, 11.7, 17.12 |
| E20 | Two refreshes overlap or the Researcher switches context during a refresh | Only the newest result of the current context applies. | 11.9, 11.10 |
| E21 | A record is verified as belonging to the Selected Experiment but its participant is not in the Roster | Shown as an Unmatched Record in the separate section. Not attached, not counted. Coverage is incomplete. | 12.4, 12.14 |
| E22 | While the plan is available, a Confirmed Submission of a Roster participant lacks a Full Configuration Match to every Planned Occurrence with its `activity_id` (another path, definition, `activity_id`, `task_variant_id` or `condition_id`) | Not counted. Shown as separate evidence labeled as a saved submission that does not match the plan, with its raw output. In Full V1, Review Check 4 is flagged only if the path was read successfully under the recorded Definition Reference and shows a mismatch. | 6.1, 6.5, 6.16, 8.8, 17.7 |
| E50 | A returned record belongs to another experiment, or its membership in the Selected Experiment cannot be verified | Only the generic Integrity Warning is shown. No content, identifier or count. Excluded from all counts, the Status Summary, participant details and the Unmatched Record section. Coverage is incomplete. | 1.3, 12.14, 12.15 |
| E51 | A Confirmed Submission differs from its Planned Occurrence only in `task_variant_id` or `condition_id` | Not counted. Its output is not attached to the occurrence and is shown as separate evidence. | 6.1, 6.5, 6.16, 8.8 |
| E52 | The plan was unavailable and a submitted occurrence was shown, then the plan becomes available and the submission has no Full Configuration Match | The occurrence leaves the verified submitted occurrences, is not counted, and is shown as separate evidence. | 6.17, 12.13 |
| E53 | An interaction record has a participant identifier that is not in the Roster | Treated as an Out-of-Scope Record with only the Integrity Warning. | 12.15, 16.8 |
| E23 | The plan cannot be resolved | The planned count is unknown. Confirmed Submissions that match a Roster Row and are consistent are shown as verified submitted occurrences (Partial Output and progress records never qualify), not validated against a plan, are not Unmatched Records, and are not used for state or progress. | 3.5, 3.15, 6.8, 6.14, 6.15, 8.10, 12.12 |
| E48 | The plan becomes available after having been unavailable and a Verified In-Scope Record has no Full Configuration Match | The record is then shown as an Unmatched Record, or as a submission that does not match the plan. | 12.13, 6.17 |
| E49 | Review Check 4 cannot compare because the plan is unavailable or the lookup failed | The check is unverifiable and not flagged. | 17.7, 17.18 |
| E24 | Experiments does not recognize the path or the Definition Reference | The plan is unavailable with a distinct cause. No substitution. | 3.6 |
| E25 | A display name is unavailable | The name is shown as unavailable and no other name is used. | 2.5, 3.8 |
| E26 | Minimum V1 and AI is permitted for an occurrence | Permission is shown. The chat is stated as unavailable. No interaction read is made. | 7.3, 7.4 |
| E27 | Full V1, AI permitted, no messages for a verified occurrence | No messages are recorded. This is not a statement about participant intent. | 7.5, 16.3 |
| E28 | Full V1, messages exist where AI was not permitted | Both facts are shown unchanged. Review Check 5 applies. | 7.5, 17.8 |
| E29 | An empty interaction result for an occurrence that cannot be verified | History is stated as unverifiable and not as empty. | 16.5 |
| E30 | A participant message has no recorded response | The message is preserved. The notice appears only under the pairing guarantee. | 16.9 to 16.12, 16.15 |
| E31 | The interaction read fails | History is unavailable, distinct from empty. | 16.4 |
| E32 | A message of a Roster participant carries an `activity_id` of no verified occurrence | Shown as an Unmatched Record in the separate section. | 12.4, 16.8 |
| E33 | A submission is confirmed between the progress read and the submissions read | The contradiction is rechecked once. A resolved contradiction is suppressed. | 18.2 to 18.4 |
| E34 | The Recheck read fails | The check is Unverifiable. Reported failures stay visible. | 17.14, 18.5 |
| E35 | A lookup needed by a Review Check fails | No mismatch is established and the check is unverifiable. | 17.9, 17.10, 17.18 |
| E36 | One Review Check lacks an approved provider operation | That check is unverifiable with the reason not supported. The other four checks are evaluated normally. | 17.15, 17.17 |
| E37 | A participant was cancelled in Participants | Shown as cancelled, counted once, only where a cancellation indication exists. | 19.1 to 19.4, 5.2 |
| E38 | Output or message text contains markup | Rendered as plain text. | 8.7, 16.13 |
| E39 | The count is shown in right-to-left layout | The reading order is unambiguous and has a text equivalent. | 6.11 |
| E40 | A recorded duration is negative | The original values are shown unchanged with an invalid marker. | 9.10 |
| E41 | Current assignment differs from the experienced configuration | Both are shown as historical facts. | 3.4, 3.11 to 3.13 |
| E42 | A planned occurrence has no Runtime record and no Completeness Guarantee exists | Its start state is not established. It is not shown as not started. | 3.14, 4.11, 9.5 |
| E43 | A refresh fails after a partial success, so some sources are current and others stale | Each portion shows its own time. Derived values come from one consistent set of the same context or are unavailable. | 11.6, 11.7, 11.13 |
| E44 | One Review Check is unverifiable while others are clear or flagged | Each check keeps its own result. | 17.1, 17.15, 17.16 |
| E45 | A cancelled participant has Runtime records | The state stays cancelled and both facts are shown. | 19.2, 19.5 |
| E46 | A message class in the Hebrew message table is worded in design | The wording is tested against its Must convey and Must not convey items. | 21.1, 21.2, 21.5 |
| E47 | The view is opened for a demonstration | The synthetic restriction notice is shown. | 13.8 |

## Deferred Scope

The release scope governs V1. FR identifiers are those of the submitted research document and are used for source identification only.

| Item | Source | V1 treatment |
| --- | --- | --- |
| Live polling and automatic refresh | Release planning | Deferred. Manual refresh only. Reconsider in V2. |
| Automatic abandonment detection | Spec 03, PD-1 | Not provided. No inference from silence. |
| Advanced filtering and sorting controls | FR-44 | Outside this scope. |
| Data export | FR-43, `docs/release-scope.md` | Deferred. |
| Population quotas, targets and imbalance warnings | FR-18 | Deferred. The Status Summary does not implement quotas. |
| Questionnaires | `docs/release-scope.md` | Deferred. |
| Human or LLM judging, scores and weights | `research-guardrails.md` | Deferred. |
| Statistical analysis, completion rates and timing aggregates | `product.md` | Outside this scope. Analysis is external. |
| Ticking clocks, inactivity metrics | Spec 03, A1 and A2 | Deferred. |
| Automatic data exclusion | `research-guardrails.md` | Not provided. Flags never exclude data. |
| Blinded evaluator views | `research-guardrails.md` | Deferred. Monitoring shows condition and identity and is not an evaluator view. |
| Separate research identifier | Spec 02, OD-12 | Revisit in V2 (OD-10). |
| Full model logging, intervention recording and participant recovery | FR-29 to FR-31 | Not fulfilled by this view. Mock history, read-only flags and dashboard retry do not replace them. |
| Real LLM calls and real participants | `release-scope.md` | Not authorized in V1. |

## Contract Implications and Gaps

This spec modifies no contract, steering file or other spec. The alignment PR drafted the provider contract text it relies on, and the contracts are now `Agreed` (2026-12-22). The Gap column describes the contracts as they were on `main` before it. Under `contracts/README.md`, the owner lead proposes a contract change in a PR and every consumer lead approves it. This spec tracks `ai-interaction-records-access`, `experiment-definition-access`, `participant-entry-and-assignment`, `runtime-results-access` and `shared-conventions`. It does not track `runtime-activity-context`, and the Monitoring Module does not call `get_activity_context` (criterion 14.4). Dependency directions in `shared-conventions.md` already allow `monitoring` to `experiments`, `participants`, `runtime` and `ai_interaction`, so no new direction is proposed.

| # | Gap or dependency | Provider and contract | Needed by | Fallback while the capability is absent |
| --- | --- | --- | --- | --- |
| CG-1 | The contract header names `monitoring` only for display labels. `get_execution_path` returns ordered activities, occurrence identifiers, the Condition and `ai_access_allowed`, and is used by Runtime. Monitoring needs it to show future occurrences, the planned count, planned Conditions and AI Permission (Spec 01, D11 and G6). Extending its use was a contract change needing both leads. The Agreed contract (2026-12-22) names `monitoring` as a caller of `get_execution_path`, and Monitoring treats the operation as unavailable only when a read fails or the capability is absent. The freeze at the first assignment and the participant-specific lock are separate events. No field identifies non-task steps. | Experiments (Spec 01), `experiment-definition-access` | Requirements 3, 6, 7, 17 (checks 4 and 5) | Show only labels and Runtime-recorded facts. Plan, order, planned count and AI Permission are unavailable (3.5, 7.2, 6.8), and Verified Submitted Occurrences are shown separately (3.15). Review Checks 4 and 5 are unverifiable and the other checks continue (17.17). Never join by name. |
| CG-2 | `list_participants` returns participant identifier, code and path identifier. Monitoring needs: the path optional for unassigned participants, the stored `definition_ref` of assigned rows, a distinct cancellation indication in Full V1, a rule that separates an unknown experiment from a valid empty roster, and a deterministic order. No lock field is requested. Monitoring has no implicit permission to call `get_assignment` (Spec 02, R13, CG-7 and OD-7). Agreed (2026-12-22): the path and `definition_ref` are present together only for an assigned participant, the cancellation indicator exists only where cancellation is in the release, there is no lock field, and an unknown experiment is signalled apart from a known empty roster. | Participants (Spec 02), `participant-entry-and-assignment` | Requirements 1, 3, 4, 19 | Flag unsupported roster or plan coverage. Resolve the plan for participants with Runtime records, labeled by source (3.11). Show no cancelled participant, so the state cancelled and its count are absent (19.3). Verify the experiment through its label where available. Unknown is a display fallback and never a synonym for cancelled. |
| CG-3 | `get_progress` raises `ParticipantNotFound` when no progress exists, so an unknown participant and a known participant with no progress look alike (Spec 03, B1 and 8.6). Even after clarification, Runtime may not know a participant who never entered, so the contract must state how a roster participant with no records is answered. Agreed: Runtime verifies membership through `get_assignment` and returns a successful empty result for a known participant (Spec 03, criterion 8.6). | Runtime (Spec 03), `runtime-results-access` | Requirement 4 (state assigned but not started) | An assigned participant with no progress is unknown (4.11). |
| CG-4 | The contract does not say whether `get_progress` returns rows for occurrences that have not started, what configuration such rows carry (Spec 03, B8), or whether a successful read returns a record for every started occurrence. Monitoring proposes an explicit Completeness Guarantee, so that the absence of a record establishes that an occurrence did not start. Agreed: rows exist for started occurrences only, and a successful read returns every started one (Spec 03, criterion 8.4). | Runtime (Spec 03), `runtime-results-access` | Requirements 3, 4, 9, 10 | Without the guarantee, an occurrence with no record has a start state that is not established, and the states assigned but not started and in progress between occurrences are not assigned (3.14, 4.11, 4.15). Assign no experienced configuration to a future step (3.10). |
| CG-5 | No participation-level evidence exists in the contract. Monitoring proposes a minimal completion indication in Minimum V1: the session-finished fact that Spec 03 criteria 2.6 and 10.10 already produce when the last activity is confirmed, exposed read-only with a server timestamp and separable from consent and withdrawal. An indication of an ended participation, such as explicit withdrawal, stays with the proposed Full V1 additions of Spec 03 (PD-5, Requirements 12 to 15). It changed `runtime-results-access`, which now carries it. Agreed: `session_finished_at` as an independent timestamp (Spec 03, criterion 2.12). | Runtime (Spec 03), `runtime-results-access` | Requirement 4 (states completed and ended without completion) | The states completed and ended without completion are not shown. Participants appear as in progress or unknown (4.5, 4.8, 4.10). |
| CG-6 | The contract returns `duration_ms` "when ended" and does not separate an absent value because the end is unreliable from one that has not ended (Spec 03, B2 and 8.7). Valid combinations of Occurrence State and Confirmed Submission are not defined. A technical interruption of a submission (Spec 03, 3.23) has no field. Agreed: a measurement indicator and a consistency rule (Spec 03, criteria 8.7 and 8.9). | Runtime (Spec 03), `runtime-results-access` | Requirements 9, 10, 17 (checks 1, 2 and 3) | Missing values are unavailable without a stated reason (9.6). Review Check 3 is unverifiable with the reason not supported before the combinations are agreed (17.17). |
| CG-7 | `list_submissions` has no agreed pagination or ordering (contract open decision 1), and `get_progress` takes one participant. A refresh therefore needs one progress read per Roster participant. | Runtime (Spec 03), `runtime-results-access` | Requirements 1, 5, 12 | Read per participant. Mark Coverage incomplete if reads fail or are partial (12.10, 12.11). A bulk read is a design-stage proposal. |
| CG-8 | `list_interactions` returns an empty list for unknown identifiers, so Monitoring must verify the participant and occurrence first. The contract does not say whether a participant message survives when no response is produced, or how a response is paired with its turn. The Agreed contract (2026-12-22) settles atomic persisted pairs for synthetic V1, ordering by `sequence` within an activity and no pagination in V1 (Spec 04, OD-2, OD-3, OD-5 and OD-12). | AI Interaction (Spec 04), `ai-interaction-records-access` | Requirement 16 | Verify before reading (16.2). Without a pairing guarantee, present ordered records without assigning a missing response to a turn (16.11). |
| CG-9 | Contract headers describe Monitoring as a consumer for "display labels" and "participant listing". The Agreed headers now name `monitoring` for the execution path as well, so the purpose text has changed, and this spec's tracked hashes are recorded after this review. | Experiments and Participants | Contract Sync | The purpose text stays as is. |

**Contract synchronization.** `contract-state.json` was created with `python scripts/contract_sync.py init 05-monitoring --modules monitoring`. The derived tracked contracts are the five named above, and every hash was `null` at creation. The initial review is recorded by a developer with `record` (`contracts/README.md`, rules 2 and 3), so `contract-state.json` holds the current values.

## Open Decisions

Maor leads Specs 01, 02 and 05. Yehli leads Specs 03 and 04. "Joint approval" means both developers approve a change to a shared contract. "Research approval" means the research or supervisor approval that the protocol requires. Each decision names its type. Provisional design may proceed with the explicit assumptions stated in the recommendation. Decisions that change a shared contract also need mandatory peer review under `development-workflow.md`.

### OD-1. Display states versus research participation states

- **Type:** Research.
- **Status:** Open. The six display states are a local choice. The research participation states, as reported in Spec 02 (OD-6), are unassigned, assigned but not started, in progress, completed, incomplete and cancelled.
- **Recommendation:** Keep the six display states and cancelled as the seventh Full V1 state (OD-2). Ask the research team to confirm that ended without completion corresponds to the research state incomplete, that cancelled corresponds to the research state cancelled and that unknown may remain a display state for insufficient evidence.
- **Rationale:** Unknown prevents the view from claiming a state that no record supports. The research names were not verified against the source document.
- **Approvers:** Research supervisors for the mapping. Maor for the display.

### OD-2. Display and totals of cancelled participants

- **Type:** Cross-module contract.
- **Status:** Display approved locally by Maor: cancelled is a seventh Full V1 display state and every participant is counted exactly once (Requirement 19, 5.2). Pending joint approval: the cancellation indication in `list_participants` (CG-2, OD-5). Open in Spec 02 (OD-7): whether a cancelled participant keeps its path in the listing.
- **Recommendation:** Keep cancelled as a seventh state with precedence over the other states. Show the path of a cancelled participant only if Participants returns it, and label it as recorded.
- **Rationale:** Counting cancelled participants as unassigned would inflate the unassigned count, and a separate total would break the rule that the counts sum to the Roster.
- **Approvers:** Maor (local, given). Maor and Yehli for the indication.

### OD-3. Participation state from occurrence-level evidence

- **Type:** Research and local.
- **Status:** Approved locally by Maor, including the state of a participant between completed occurrences (4.4, 4.5, 4.15, 4.16). The Runtime evidence it relies on stays a joint proposal (OD-7). Research supervisors have not confirmed the meaning of in progress.
- **Recommendation (adopted):** Show in progress when an occurrence is `in_progress`, or when a Completeness Guarantee exists, the plan is resolved, every started occurrence is `completed` and a planned occurrence remains. Show unknown when the last evidence is a failed, incomplete or timed-out occurrence with no participation-level evidence, and when all planned occurrences are confirmed but Runtime reports no completion.
- **Rationale:** Runtime determines completion, and a failed activity alone cannot establish that participation ended. The alternative, treating all confirmed occurrences as completed, is simpler and matches Runtime's own closing-screen logic, but it contradicts the rule that Monitoring does not decide completion.
- **Approvers:** Maor (local, given). Yehli for the Runtime semantics. Research supervisors for the meaning of in progress.

### OD-4. Planned path access for Monitoring

- **Type:** Cross-module contract (CG-1).
- **Status:** Open. Spec 01 (D11, G6) proposes it and marks it subject to joint approval. Consolidated in `docs/open-decisions.md`, XD-3.
- **Recommendation:** Authorize `get_execution_path(path_id, definition_ref)` for `monitoring`, read-only, and update the contract header purpose. Add a way to identify non-task steps only when a definition contains them.
- **Rationale:** The operation already returns ordered activities for a fixed definition, so it avoids a new operation. Without it, future occurrences, the planned count, planned Conditions and AI Permission are unavailable.
- **Approvers:** Maor and Yehli.

### OD-5. Roster extension in Participants

- **Type:** Cross-module contract (CG-2).
- **Status:** Open. Spec 02 (CG-7) leaves `definition_ref` to this spec.
- **Recommendation:** Make the path optional for unassigned rows, add the stored `definition_ref` for assigned rows, add a cancellation indication in Full V1, state how an unknown experiment differs from a valid empty roster, and define a deterministic order. Add no lock field. Until then, verify the experiment through its label.
- **Rationale:** The definition reference lets Monitoring resolve the intended version before the first activity without calling `get_assignment`. A lock proves only that the allocation cannot change, not that an activity started.
- **Approvers:** Maor and Yehli.

### OD-6. Independence of the five checks and release scope

- **Type:** Release scope.
- **Status:** The independence of the five checks is approved locally by Maor and replaces the earlier rule that all five move together. Pending joint approval: the listing of the status summary, review checks and recheck in `docs/release-scope.md`, which does not list them today.
- **Recommendation (adopted):** Evaluate each check on its own with the Check Result clear, flagged or unverifiable (Requirement 17). A check that lacks an approved provider operation is unverifiable with the reason not supported, and the other checks continue (17.17). Treat Requirements 17 and 18 as Full V1 proposals and update the release scope only if both developers approve. Under time pressure, postpone them before the mock chat history (`docs/open-decisions.md`, XD-12).
- **Rationale:** A missing dependency of one check should not disable the others, and a three-valued result prevents the absence of a flag from being read as proof that the data is sound. The release scope asks for the minimum working path before optional features, and the prototype target is 2026-12-24.
- **Approvers:** Maor (local, given). Maor and Yehli for the release scope.

### OD-7. Runtime progress and participation evidence

- **Type:** Cross-module contract (CG-3, CG-4, CG-5). Related to Spec 03, B1, B8 and PD-5.
- **Status:** Open. Yehli's PR 9 review supports a minimal completion indication in principle. The Agreed `runtime-results-access.md` (2026-12-22) carries the session-finished fact and the completeness guarantee.
- **Recommendation:** Runtime returns an empty result, not an error, for a participant with no progress records. Runtime returns rows only for started occurrences and states a Completeness Guarantee, so that the absence of a row establishes that an occurrence did not start. Runtime exposes a minimal completion indication in Minimum V1: the session-finished fact of Spec 03 criteria 2.6 and 10.10, read-only, with a server timestamp, separable from consent and withdrawal. An indication of an ended participation stays with the Full V1 additions of Spec 03.
- **Rationale:** An absence of progress is reliable only if the contract says so. Spec 03 scopes participation status to Full V1 additions, so without the completion indication the state completed never appears in Minimum V1, and without the guarantee the states assigned but not started and in progress between occurrences never appear.
- **Approvers:** Yehli and Maor, with mandatory peer review. Agreed in `runtime-results-access.md` (2026-12-22). The fallback in criteria 3.14, 4.11 and 4.15 applies when the read fails or the capability is absent. Consolidated in `docs/open-decisions.md`, XD-4.

### OD-8. Missing duration and valid state combinations

- **Type:** Cross-module contract (CG-6). Related to Spec 03, B2.
- **Status:** Open.
- **Recommendation:** Runtime states that every confirmed submission has a duration, that a terminal occurrence has a duration or a documented reason for its absence, and which combinations of Occurrence State and Confirmed Submission are valid. Until then, Review Check 3 is unverifiable with the reason not supported, and the other checks are not affected.
- **Rationale:** Without agreed combinations, a check could flag normal states as contradictions.
- **Approvers:** Yehli and Maor. Research supervisors for timing semantics.

### OD-9. Unanswered messages and history verification

- **Type:** Cross-module contract (CG-8). Related to Spec 04, OD-2, OD-3 and OD-5.
- **Status:** Resolved for synthetic Full V1 in the final alignment, pending contract approval: atomic persisted pairs (Spec 04 JD-1). Yehli preferred them in the PR 10 review and Maor, who owns this spec, favored them in his PR 14 review. Whether failed prompts must be retained before real participants stays a research decision. Yehli's PR 9 review had kept the question open.
- **Recommendation:** Spec 04 confirms that an accepted participant message stays recorded when no response is produced, and that a response directly follows the message it answers or carries an explicit link. Monitoring verifies participant and occurrence before presenting an empty result as no recorded messages. Spec 04 proposes atomic persisted pairs for synthetic Full V1, which records no unanswered prompt. Atomic pairs are now the working decision for synthetic data (`docs/open-decisions.md`, XD-9). Monitoring still preserves any stored unanswered prompt regardless (16.9), which is vacuous under atomic pairs and keeps the criteria valid if retention is later required.
- **Rationale:** `list_interactions` returns an empty list for unknown identifiers, so an empty list alone cannot establish that no messages exist. Interleaved requests could make a later response look like the answer to another message.
- **Approvers:** Yehli and Maor. Research supervisors for the recording of failed attempts.

### OD-10. Participant Code as the researcher-facing identifier

- **Type:** Research and local.
- **Status:** Approved locally by Maor for restricted synthetic demonstrations only (13.1, 13.8). Revisit in V2. No joint approval is needed unless a contract changes.
- **Recommendation (adopted):** Use the Participant Code in V1 with Synthetic Data only. Before real participants, decide on a separate research identifier (Spec 02, OD-12).
- **Rationale:** The code is also the key a participant uses to enter. Anyone who can open the view can read every code, and V1 has no researcher login (OD-14).
- **Approvers:** Maor. Yehli if a contract changes. Research supervisors before the pilot.

### OD-11. Provider answers that are not technical failures

- **Type:** Cross-module contract.
- **Status:** Open.
- **Recommendation:** Treat `PathNotFound`, `DefinitionRefNotFound` and `TaskVariantNotFound` as plan unavailable with a distinct cause (3.6) and as Unverifiable for Review Check 4. Raise no mismatch.
- **Rationale:** A failed lookup alone establishes no mismatch. The distinct cause still lets the Researcher inspect the record manually.
- **Approvers:** Maor and Yehli.

### OD-12. Divergent values for one measurement

- **Type:** Local.
- **Status:** Open.
- **Recommendation:** Show both values with their sources (9.9) and add no sixth check.
- **Rationale:** The five checks are fixed. Showing both keeps Monitoring from choosing a value.
- **Approvers:** Maor. Yehli informed.

### OD-13. Row indicators beside the four list fields

- **Type:** Local.
- **Status:** Approved locally by Maor. Criteria 2.9, 10.8 and 17.2 add indicators to rows.
- **Recommendation (adopted):** Allow indicators for stale data, recorded technical failure and flagged checks, and keep the four primary fields unchanged.
- **Rationale:** An indicator is not a field, and a failure that is visible only in the detail can be missed.
- **Approvers:** Maor.

### OD-14. Researcher access control in V1

- **Type:** Cross-module contract (shared infrastructure and routing).
- **Status:** Approved locally by Maor for restricted synthetic demonstrations only (13.7, 13.8). Joint approval proposed in `docs/decisions.md`, DEC-001 (DG-04). It takes effect on merge under the verbal approval exception documented in PR #20.
- **Recommendation (adopted):** No login in V1, a distinct researcher route area, and an entry in the known-gaps list (`docs/open-decisions.md`, XD-13). Add server-side authorization before any real participant.
- **Rationale:** `tech.md` requires server-side authorization appropriate to the release, and `release-scope.md` defers production authentication.
- **Approvers:** Maor and Yehli.

### OD-15. Evaluator access and blinding

- **Type:** Research.
- **Status:** Deferred. No evaluator workflow exists in V1.
- **Recommendation:** Do not offer the Monitoring Module to evaluators (20.7). Design a blinded view separately when evaluation is scoped.
- **Rationale:** `research-guardrails.md` requires evaluator independence and no leakage through metadata or UI, and the Monitoring Module shows condition and identity.
- **Approvers:** Research supervisors, Maor and Yehli.

### Implementation decisions deferred to design

These need peer review but no further approval before design: layout, caching, request orchestration and storage, endpoint and DTO field names, time zone and format of displayed times, how a refresh scales to one progress read per participant, how the release scope is selected (Spec 04, C2), how experiment existence is verified, and the final Hebrew wording of every message, including the label of the state cancelled (proposed: בוטל), which design tests against Requirement 21. Review Check 3 is approved as the only Timing-Sensitive Check (18.1), so no further classification is deferred.

## Research and Source Traceability

FR and NFR identifiers are those of the submitted research document: functional requirements are in section 2.3.3 and non-functional requirements in section 2.4. These references were externally verified against the submitted research document. Kiro could not retrieve the document (see Verification Status). The mapping is not proof of complete coverage.

| Requirements | Research capability | Source | V1 coverage |
| --- | --- | --- | --- |
| 1, 2, 5, 11, 12 | Researcher monitoring of collected results (FR-42), the primary driver of this spec | Submitted document 2.3.3 | Partial. Read-only inspection of results with synthetic data. Evaluation workflows are not covered. |
| 1, 2, 13 | Research identifier and unique participant code (FR-15) | Submitted document 2.3.3 | The Participant Code is the V1 identifier. A separate research identifier is open (OD-10). |
| 3, 6, 7 | Assignment of a participant to a path (FR-16) and assigned AI access versus actual use (FR-32) | Submitted document 2.3.3 | The plan is read from the stored definition reference. Assigned access and recorded use are shown separately. |
| 4, 5, 19 | Participation states (FR-17) | Submitted document 2.3.3 | Partial. Six display states with evidence rules, and cancelled as a seventh Full V1 state. Mapping to the research states is open (OD-1). |
| 8 | Output persistence (FR-27) | Submitted document 2.3.3 | Display of confirmed answers and saved partial output. Autosave is not claimed. |
| 9 | Execution-time measurement (FR-28) and time integrity (NFR-12) | Submitted document 2.3.3 (FR-28), 2.4 (NFR-12) | Display of server times as recorded, with invalid values marked and preserved. No client timer and no recomputation. |
| 10 | Documentation of failures (FR-30, context only) | Submitted document | Display of Runtime-reported failures only. Intervention records are not covered. |
| 13, 14 | Authorized access (NFR-04) | Submitted document 2.4 | Distinct researcher route area and a notice that the view is for restricted synthetic demonstrations. Authorized access is not implemented in V1 and is a known gap (OD-14). Data minimization follows `research-guardrails.md`. |
| 1, 6, 8, 12, 16 | Research data traceability and linkage (FR-32), correct linkage of data (NFR-11) | Submitted document 2.3.3 (FR-32), 2.4 (NFR-11); `research-guardrails.md` (Traceability and Versioning) | Counting requires a full configuration match. Mismatched, unmatched and out-of-scope records are separated, and records outside the Selected Experiment are never displayed or counted. |
| 21 | Understandable, non-misleading messages | `ui-ux-guidelines.md`, `research-guardrails.md` | Message meanings are testable. Final wording belongs to design. No research requirement identifier is claimed. |
| 16 | Conversation storage (FR-29, context only) | Submitted document | Display of recorded mock messages. Model logging is not covered. |
| 17, 18 | Detection of inconsistencies (supports FR-42) | Submitted document 2.3.3, `research-guardrails.md` | Full V1 proposal. Five independent read-only checks with results clear, flagged or unverifiable that never decide validity. |
| 20 | Evaluation independence | `research-guardrails.md` | No scoring, judging, exclusion or blinded view in V1. |

FR-18 (population quotas) is not implemented by the Status Summary. FR-43 (data export) and FR-44 (filtering) remain outside this scope. FR-29 to FR-31 provide broader context only. Mock history, read-only flags and a retry of a failed read do not fulfill full model logging, intervention recording or participant recovery.

**Engineering sources.** `AGENTS.md`, the six steering files in `.kiro/steering/` (`product.md`, `research-guardrails.md`, `tech.md`, `structure.md`, `development-workflow.md`, `ui-ux-guidelines.md`), `docs/release-scope.md`, `contracts/README.md`, `contracts/shared-conventions.md`, `contracts/experiment-definition-access.md`, `contracts/participant-entry-and-assignment.md`, `contracts/runtime-results-access.md`, `contracts/runtime-activity-context.md`, `contracts/ai-interaction-records-access.md`, and Specs 01, 02, 03 and 04.

**Research source.** [Submitted literature review and research plan](https://docs.google.com/document/d/18ZaAVA6_HQRMBGYXsH_HMAMuZvjaZc_TF_hP1S2en6k/edit), sections 2.3.3 (functional requirements) and 2.4 (non-functional requirements).

### Verification Status

- The submitted research document could not be retrieved by Kiro (HTTP 401, authentication required). The section, FR and NFR references were externally verified against the submitted research document (FRs in section 2.3.3, NFRs in section 2.4, NFR-04 concerning authorized access). That verification cannot be checked from repository sources.
- Specs 01 to 04 were read from the repository on `main` at `c3c0354` for the alignment revision. Specs 01 and 02 were reported as approved in provisional form in Yehli's PR 7 and PR 8 reviews, and Specs 03 and 04 are provisional planning baselines. Merge alone grants no approval.
- Spec 04 is merged to `main` in [PR 5](https://github.com/maorliv/ai-digital-divide-research/pull/5) as a provisional baseline. Kiro did not open the pull request pages. The alignment revision relies on the review positions that the developer supplied and that are linked in Specs 01, 02 and 04.
- The research protocol and the extended requirements draft were not consulted for this spec.
- All four provider contracts and `shared-conventions.md` were `Provisional` when this was written and are now `Agreed` (2026-12-22). Where a contract covers an assumption, the contract prevails. Other cross-spec assumptions in this document are proposals, not joint approvals.

## Flagged Inconsistencies and Assumptions

- **Release timing of participation evidence.** Monitoring proposes a minimal Runtime completion indication in Minimum V1, based on Spec 03 criteria 2.6 and 10.10 (CG-5, OD-7). The Agreed `runtime-results-access.md` now carries `session_finished_at` (2026-12-22). Spec 03 scopes the rest of participation-level status to proposed Full V1 additions. While `session_finished_at` is absent, the state completed never appears in Minimum V1, and the state ended without completion needs the Full V1 additions.
- **Assigned but not started.** The state needs a Completeness Guarantee and a way to tell an unknown participant from one with no progress (CG-3, CG-4). Without them the state is unknown in Minimum V1. A clarified contract may still not help for a participant who never entered, because Runtime may not know that participant.
- **In progress between occurrences.** The state is approved locally (OD-3), but it needs a resolved plan (CG-1) and a Completeness Guarantee (CG-4). Without them such a participant shows as unknown (4.15).
- **All occurrences confirmed.** Confirmed counts of N of N do not make a participation completed (4.10). Such a participant shows as unknown unless Runtime supplies the completion indication.
- **Plan resolution for unstarted participants.** The definition reference of an assigned participant who has not started is available through the `list_participants` extension of the Agreed contract (CG-2). The fallback for participants with Runtime records is an assumption of this draft (3.11).
- **Review Check 2 duplicates a Minimum V1 display.** A flag for `failed` repeats what Requirement 10 already shows. It is kept as a row marker for scanning, which adds little value (OD-6).
- **Non-task steps.** No contract identifies steps that are not task occurrences, and V1 definitions contain only task activities. Criterion 6.6 is conditional and has no V1 effect.
- **Timing-Sensitive Checks.** Only Review Check 3 compares two mutable reads. Checks 1, 2, 4 and 5 compare a record with itself or with an immutable definition. This classification (18.1) is approved locally.
- **Invalid durations.** Criterion 9.10 is approved locally as Minimum V1 display validation that preserves the original values. It is not derived from a research requirement.
- **Checks without a provider operation.** Review Checks 3, 4 and 5 depend on provider operations that the Agreed contracts carry (CG-1, CG-6, CG-8). They are unverifiable only when a read fails or the capability is absent, and the other checks continue (17.17).
- **Experiment isolation is a display safeguard.** It relies on the experiment identifier that Runtime records carry and on the Roster for records without one, such as interaction records. It needs no provider or contract change. Whether Spec 04 should add an experiment identifier to interaction records is not proposed.
- **Submitted occurrences without a plan.** The count field then shows a number that is not progress. Messages must state this (MC-9), which is why Requirement 21 is testable.
- **Local versus joint approvals.** Local approvals do not approve any contract change. The Approval record in the Introduction lists what remains pending.
- **Per-participant reads.** `get_progress` takes one participant, so a refresh needs one read per Roster participant. The planned sample is small, but this is a design risk (CG-7).
- **Entry codes.** The Participant Code is also an entry key, so a view that shows all codes without a login exposes every participant's entry. This is accepted for restricted synthetic demonstrations only and the view says so (13.8, OD-10, OD-14).
- **Hebrew wording.** The six state labels are specified, and the seventh label (בוטל) is proposed. The meaning of every other message is specified in Requirement 21. Final wording, including the illustrative missing-response example, belongs to design.
