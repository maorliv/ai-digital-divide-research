# Requirements Document

## Introduction

**Status:** Provisional. Drafted 2026-12-19 and revised for the cross-spec alignment PR. [Yehli approved this provisional baseline in the PR 8 review](https://github.com/maorliv/ai-digital-divide-research/pull/8#pullrequestreview-6426217509), reserved CG-1 to CG-3 for a joint decision and recommended deferring bulk creation and cancellation. His Minimum-first priority is compatible with building towards Full V1. The matching contract text was drafted in the alignment PR, and the contracts are now `Agreed` (2026-12-22, Maor and Yehli). This document changes no steering file and no release scope, and it does not authorize design or implementation. Every status label below is a claim about approval, and the labels are defined here:

- **Local:** a choice inside the Participants Module that Maor endorsed. The endorsement is stated by the developer and cannot be verified from repository sources. It still goes through peer review.
- **Baseline:** consistent with the Agreed contracts (2026-12-22) and with Specs 01 and 03.
- **Joint proposal:** depends on or changes a shared contract or the behavior of another spec. It is not settled until Maor and Yehli both approve it.
- **Full V1 proposal:** goes beyond what `docs/release-scope.md` lists for Full V1. It needs joint approval and a coordinated update of that shared document, which this spec does not make.
- **Deferred:** no V1 commitment.

This document specifies Spec 02, Participants, for release V1 (an initial end-to-end prototype using synthetic data only). The Participants Module owns participant records, participant codes, researcher actions that assign a path to a participant, participant identification after entry, and the locking of an assignment. It follows the contract `participant-entry-and-assignment` and consumes `experiment-definition-access` from Spec 01.

The study compares how access to an LLM chat affects task performance between groups of young adults. The path that a participant is given decides which tasks, variants and AI-access conditions they experience. The platform must therefore preserve the allocation actually used, and the allocation is a researcher decision in V1.

**Typical flow.** A researcher opens a demo experiment, creates a participant and receives a code. The researcher selects a path, for example cellular plan A without AI followed by cellular plan B with AI. The first successful assignment freezes the experiment definition (Spec 01, Requirement 4). Until Runtime locks the assignment, the researcher can still switch the participant to another eligible path of the same experiment. The participant enters the code in Runtime. When the participant asks to start the first activity, Runtime locks the assignment and uses the values the lock returns. A lock proves only that the allocation can no longer change. It does not prove that an activity started.

**Responsibilities of each module in this flow.**

| Module | Responsibility relevant to this spec |
| --- | --- |
| 01 Experiments | Owns definitions, paths, eligibility, validation reports, the Definition Reference and the freeze. |
| 02 Participants | Owns participant records, codes, researcher assignment actions, identification and assignment locking. |
| 03 Runtime | Owns participant entry screens, execution, progress, timing and submissions. Calls the lock. |
| 04 AI Interaction | Uses Participants to identify a participant and Runtime to learn whether chat is allowed (Full V1). |
| 05 Monitoring | Combines assignment facts and execution evidence for the researcher (Spec 05, merged as a provisional baseline). |

**Release boundaries.**

| Capability | Minimum V1 | Full V1 | Notes |
| --- | --- | --- | --- |
| Create one participant, with or without a path | Yes | Yes | Requirements 1 and 2 |
| Manual assignment, reassignment and unassignment before lock | Yes | Yes | Requirements 4 to 8 |
| Freeze warning | Yes, if the freeze in Spec 01 is approved | Yes | Requirement 5 |
| Entry by code, identification, locking, listing | Yes | Yes | Requirements 10 to 13 |
| Researcher cancellation | No | Full V1 proposal | Requirement 9. Not a Minimum V1 gate. |
| Bulk creation of unassigned participants | No | Optional Full V1 proposal | Requirement 3. Not a Minimum V1 gate. |

`docs/release-scope.md` lists neither cancellation nor bulk creation, so both need joint approval and a coordinated update of that file before they become commitments. If time is short, they are postponed before the mock chat and its history (`docs/open-decisions.md`, XD-12).

**What this spec does not cover.** Participant entry screens, execution, progress, timing, submissions, consent, withdrawal and the closing screen belong to Runtime (Spec 03). Chat belongs to AI Interaction (Spec 04). Presentation of combined status belongs to Monitoring (Spec 05). Definitions, paths and eligibility rules belong to Experiments (Spec 01). Design, storage, endpoints and DTO field names belong to the design phase.

**How to read this document.**

- Acceptance criteria are numbered N.M, where N is the requirement and M the criterion. Numbering is local to this document. A criterion that was split keeps its number for its first part. The other parts have the highest numbers of the same requirement.
- Open decisions are numbered OD-1 and following. Contract gaps are numbered CG-1 and following. References to other specs always name the spec, for example "Spec 03, B6".
- Operation names and error names that appear here are provisional and logical, not final code. Names that exist in the current contracts are marked as such.
- Mandatory peer review applies to this spec's behavior under `development-workflow.md`, because it covers assignment persistence, execution-path allocation, condition assignment, shared contracts and schemas.

## Glossary

| Term | Definition |
| --- | --- |
| Participants Module | The backend module `participants` together with its researcher-facing frontend feature. It has no participant-facing screens. |
| Researcher Interface | The Hebrew right-to-left screens of the Participants Module used by a Researcher. |
| Researcher | A user who configures experiments and manages participants. |
| Participant Record | The stored record of one participant. It belongs to exactly one experiment from creation and has a participant identifier, a Participant Code and an optional current assignment. |
| Participant Identifier | The opaque `participant_id` issued by the Participants Module. Other modules store only this value. |
| Participant Code | A pseudonymous code generated by the server. A participant types it to enter. It is unique across all experiments. |
| Research Identifier | The identifier that appears with the participant in research data. Whether it is the Participant Identifier or a separate value is open (OD-12). |
| Unassigned | A participant record with no current assignment. An Unassigned participant cannot start participation. |
| Assignment | The pairing of a participant with one path of the participant's experiment, with the `experiment_id`, `assigned_path_id` and `definition_ref` stored with it. |
| Assignable | A path state, defined by Spec 01 (Requirement 9), in which Experiments reports that Participants may assign it. |
| Assignment Commit | The Spec 01 write operation that re-checks assignability, makes the experiment a Frozen Experiment and returns the authoritative Definition Reference. It takes the participant's experiment, the path and the Assignment Confirmation. It is part of the Agreed `experiment-definition-access.md` (CG-1, CG-2). |
| Definition Reference | The opaque `definition_ref` issued by Experiments. Participants stores the one returned by the Assignment Commit and never re-resolves it. |
| Frozen Experiment | An experiment whose definition became read-only at its first successful assignment, as defined in Spec 01. |
| Freeze Warning | The Researcher Interface message that precedes the first assignment of an experiment. It explains that the definition becomes read-only (Requirement 5). |
| Stale Warning | A Freeze Warning that no longer describes the experiment definition that the assignment would freeze. |
| Assignment Confirmation | The opaque evidence of the whole definition state that the Researcher Interface showed with the Freeze Warning, obtained from the Assignment Preview of Spec 01. Participants passes it to the Assignment Commit and does not store it. It is not a Definition Reference. |
| Lock | The state in which an assignment can no longer change. Runtime requests it through `lock_assignment`. The lock is one-way in V1. |
| Locked Assignment | An assignment for which a lock was acknowledged. |
| Cancelled Participant | A participant record that a Researcher cancelled before the lock. The cancellation is retained and irreversible in V1. It is distinct from Unassigned and from participant withdrawal (Full V1 proposal, Requirement 9). |
| Participant Credential | The value that a participant client presents on requests after entry. It is opaque to consumers, is issued only by `resolve_entry` and grants no activity access. Its form and lifetime are open (OD-8). |
| Request Identifier | A client-supplied value that lets the server recognize a repeated logical request. Its mechanism belongs to design. |
| Synthetic Data | Invented demonstration data. V1 contains no real participant data. |

## Requirements

### Requirement 1: Participant creation

**Status:** Local. Criterion 1.7 depends on CG-10. Criterion 1.12 is Local (OD-11). Criterion 1.13 is a Joint proposal (Spec 04, OD-7).

**User Story:** As a Researcher, I want to create a participant in an experiment, with or without a path, so that I can prepare participants in advance or assign one at once.

#### Acceptance Criteria

1.1 WHEN a Researcher requests a participant for an existing experiment without a path, THE Participants Module SHALL persist a Participant Record that is Unassigned, with a generated Participant Code, and return the Participant Identifier and the code.

1.2 WHEN a Researcher requests a participant for an existing experiment together with a path, THE Participants Module SHALL first create the Participant Record under criterion 1.1 and then attempt the assignment under Requirement 6.

1.3 THE Participants Module SHALL associate every Participant Record with exactly one experiment from creation, and SHALL NOT provide an operation that changes that association.

1.4 THE Participants Module SHALL treat each Participant Record as independent of every Participant Record of other experiments, and SHALL NOT store a reference between such records.

1.5 THE Participants Module SHALL NOT cause an experiment to become a Frozen Experiment by creating a Participant Record.

1.6 WHILE an experiment is a Frozen Experiment, THE Participants Module SHALL accept the creation of further Participant Records for it.

1.7 IF the requested experiment does not exist, THEN THE Participants Module SHALL reject the request with a not-found error and persist nothing.

1.8 IF the creation succeeds and the immediate assignment is refused or its commit outcome is unknown, THEN THE Participants Module SHALL keep the Participant Record with its identifier and code, SHALL leave it in the state that its confirmed commits left (Unassigned unless another action assigned or locked it in between), and, WHEN the assignment is a confirmed rollback, SHALL leave the freeze state of the experiment as it was before the request. WHEN the commit outcome is unknown, THE Participants Module SHALL NOT state that the participant is unassigned, that the assignment failed or that nothing changed (alignment edit after the PR 13 review).

1.9 WHEN a Researcher retries the assignment of a participant created under criterion 1.8, THE Participants Module SHALL use the existing Participant Record and SHALL NOT create another one.

1.10 WHILE a participant is Unassigned, THE Participants Module SHALL prevent that participant from starting participation, as specified in Requirements 10 and 11.

1.11 IF the creation succeeds and the immediate assignment is refused or its commit outcome is unknown, THEN THE Participants Module SHALL return a result that identifies the created participant and reports the creation outcome separately from the assignment outcome, stating the reason when the assignment was refused and that the outcome is not known when it was not confirmed.

1.12 WHEN a Researcher requests the creation of a participant together with a path in an experiment that is not a Frozen Experiment, THE Researcher Interface SHALL show the Freeze Warning before the Participant Record is created, and WHEN the Researcher cancels it, THE Participants Module SHALL create no record.

1.13 THE Participants Module SHALL issue each Participant Identifier so that it is unique across all experiments and is never reused, separately from the membership of one experiment in criterion 1.3.

### Requirement 2: Participant codes

**Status:** Local.

**User Story:** As a Researcher, I want each participant to receive a unique code that I can read at any time, so that I can give it to the participant and a participant can enter with the code alone.

#### Acceptance Criteria

2.1 WHEN a Participant Record is created, THE Participants Module SHALL generate the Participant Code on the server, and a Researcher SHALL NOT supply it.

2.2 THE Participants Module SHALL ensure that no two Participant Records, in any experiment, have the same Participant Code, including when creation requests are processed concurrently.

2.3 IF a generated Participant Code equals an existing one, THEN THE Participants Module SHALL generate another code, and the request SHALL NOT fail only because of that collision.

2.4 THE Participants Module SHALL NOT derive a Participant Code from the Participant Identifier, from text entered by a Researcher, or from personal data.

2.5 WHEN a Researcher views a Participant Record, THE Researcher Interface SHALL show its existing Participant Code.

2.6 THE Participants Module SHALL NOT provide replacement or regeneration of a Participant Code in V1.

2.7 THE Participants Module SHALL resolve one Participant Code to exactly one Participant Record without requiring the experiment as input.

### Requirement 3: Bulk creation (optional Full V1 proposal)

**Status:** Full V1 proposal and joint proposal. Optional. Not a Minimum V1 gate.

**User Story:** As a Researcher, I want to create several unassigned participants at once, so that I can prepare a group without repeating one action.

#### Acceptance Criteria

3.1 WHERE bulk creation is included in the release, WHEN a Researcher requests a quantity of participants for an existing experiment, THE Participants Module SHALL create exactly that number of Unassigned Participant Records, each with its own unique Participant Code, as one all-or-nothing operation.

3.2 WHERE bulk creation is included in the release, IF any record of the batch cannot be created, THEN THE Participants Module SHALL persist no record of that batch and SHALL report that no participant was created.

3.3 WHERE bulk creation is included in the release, WHEN the Participants Module receives a repeated request with the same Request Identifier as a request already processed, THE Participants Module SHALL return the result of the first request and SHALL NOT create further records.

3.4 WHERE bulk creation is included in the release, THE Participants Module SHALL treat a request with a different Request Identifier as a new request, even when its quantity equals an earlier one.

3.5 WHERE bulk creation is included in the release, THE Participants Module SHALL NOT assign paths or cause a freeze as part of bulk creation.

3.6 WHERE bulk creation is included in the release, IF the requested quantity is not a positive whole number or exceeds a maximum set in design, THEN THE Participants Module SHALL reject the request with a Validation Error and persist nothing.

### Requirement 4: Path selection and eligibility

**Status:** Joint proposal. Depends on the data that Experiments provides (CG-9).

**User Story:** As a Researcher, I want to see every path of the participant's experiment and why some cannot be chosen, so that I only choose a path that can run.

#### Acceptance Criteria

4.1 WHEN a Researcher opens path selection for a participant, THE Researcher Interface SHALL show every path of the participant's experiment and no path of another experiment.

4.2 THE Researcher Interface SHALL disable the selection of each path that is not Assignable, and SHALL show a Hebrew message that states the reason as visible text, not only as color or hover text.

4.3 WHEN at least one path is Assignable, THE Researcher Interface SHALL allow selecting it even when other paths of the experiment are not Assignable.

4.4 WHEN a Researcher requests an assignment, THE Participants Module SHALL have the path's eligibility checked again on the server as part of the Assignment Commit, and SHALL NOT rely on what the Researcher Interface displayed.

4.5 IF the server finds that the requested path is not Assignable, THEN THE Participants Module SHALL leave the participant's assignment and Definition Reference as they were and SHALL leave the freeze state unchanged.

4.6 IF the requested path does not exist, THEN THE Participants Module SHALL reject the request with a not-found error, and the participant's assignment SHALL remain unchanged.

4.7 IF the requested path belongs to an experiment other than the participant's experiment, THEN THE Participants Module SHALL NOT persist the assignment and SHALL NOT cause any experiment to become a Frozen Experiment.

4.8 IF the server finds that the requested path is not Assignable, THEN THE Researcher Interface SHALL show a Hebrew message that states the reason and SHALL refresh the displayed path eligibility from a new Assignment Preview.

4.9 THE Researcher Interface SHALL obtain the frozen indication, the path names, the paths, every issue of each path and the Assignment Confirmation of the Freeze Warning from one Assignment Preview response and from no other read, SHALL show the Researcher every issue of a path, and SHALL NOT duplicate the eligibility rules of Spec 01 (alignment edit: the warning and its confirmation must describe one state of the definition). WHEN the Assignment Preview is reported as busy, THE Researcher Interface SHALL show a retry message, SHALL show no warning, issue or confirmation from older data and SHALL NOT send an assignment request.

4.10 THE Participants Module SHALL state to the Researcher, as the server-side reason for a refusal, the single Reason Code that the Assignment Commit returns, while the Researcher sees all issues of the path under criterion 4.9.

### Requirement 5: Freeze Warning

**Status:** Joint proposal. Depends on the freeze in Spec 01 (D1), on CG-2 and CG-9, and on OD-10.

**User Story:** As a Researcher, I want to be told before the first assignment that it freezes the experiment definition, so that I do not lose the chance to fix incomplete paths without knowing.

#### Acceptance Criteria

5.1 WHEN a Researcher requests an assignment for an experiment that is not a Frozen Experiment, THE Researcher Interface SHALL show a Freeze Warning before it sends the assignment to the server.

5.2 THE Freeze Warning SHALL list every path of the experiment that is not Assignable, with every reason of that path, including when the selected path is Assignable.

5.3 WHEN a Researcher requests an assignment for an experiment that is not a Frozen Experiment and every path of that experiment is Assignable, THE Researcher Interface SHALL still show the Freeze Warning.

5.4 THE Freeze Warning SHALL offer two choices: cancel and return to editing, or confirm the assignment.

5.5 WHEN the Researcher cancels the Freeze Warning, THE Participants Module SHALL NOT create or change any assignment, and the freeze state of the experiment SHALL remain unchanged.

5.6 THE Participants Module SHALL decide whether a Freeze Warning applies from the frozen state that Experiments reports, and SHALL NOT infer it from whether any assignment currently exists.

5.7 WHILE an experiment is a Frozen Experiment, THE Researcher Interface SHALL NOT require a Freeze Warning for an assignment of its participants.

5.8 IF the experiment definition changed after the Freeze Warning was displayed and before the freeze took effect, THEN THE Participants Module SHALL stop that assignment without creating it and without causing a freeze.

5.9 THE Participants Module SHALL apply criteria 5.8 and 5.12 when the changed content is only another path of the experiment, and not the path selected for the participant.

5.10 THE Researcher Interface SHALL show the Freeze Warning in Hebrew.

5.11 THE Freeze Warning SHALL state that editing the experiment definition and adding paths become unavailable after the assignment.

5.12 IF the experiment definition changed after the Freeze Warning was displayed and before the freeze took effect, THEN THE Researcher Interface SHALL show a refreshed warning and SHALL require a new confirmation before another attempt.

5.13 WHEN a Researcher confirms the Freeze Warning, THE Participants Module SHALL pass the Assignment Confirmation obtained with that warning to the Assignment Commit, and SHALL NOT create the assignment when the commit rejects a missing or stale confirmation.

5.14 IF another assignment froze identical definition content after the Freeze Warning was displayed, THEN THE Participants Module SHALL let the Assignment Commit re-evaluate and proceed without a new warning, and IF the content differs, THEN criteria 5.8 and 5.12 apply.

### Requirement 6: Atomic assignment and freeze

**Status:** Carried by the Agreed contracts (2026-12-22), which contain the Assignment Commit (CG-1, CG-2, CG-3). Criterion 6.7 (one participant per assignment request) is Local.

**User Story:** As a Researcher, I want an assignment either to succeed completely or to change nothing, so that a failed assignment never freezes a study or leaves a participant half assigned.

#### Acceptance Criteria

6.1 WHEN a Researcher assigns a path, for a first assignment or a reassignment, THE Participants Module SHALL request the Assignment Commit for that path, naming the participant's experiment as the expected experiment, in the same unit of work in which it persists the assignment.

6.2 THE Participants Module SHALL store with the assignment the `experiment_id` and the `definition_ref` returned by the Assignment Commit.

6.3 IF the Assignment Commit is rejected, or the assignment cannot be persisted, THEN THE Participants Module SHALL leave the previous assignment or its absence unchanged, including its previous Definition Reference.

6.4 THE Participants Module SHALL NOT create or change an assignment without a successful Assignment Commit.

6.5 WHILE an experiment is a Frozen Experiment, THE Participants Module SHALL request an Assignment Commit for every assignment and reassignment of its participants.

6.6 THE Participants Module SHALL keep at most one current assignment per participant.

6.7 THE Participants Module SHALL assign one participant per request in V1, and SHALL NOT provide assignment of several participants in one action.

6.8 THE Participants Module SHALL NOT assign a path to a Cancelled Participant.

6.9 THE Participants Module SHALL store as the `assigned_path_id` of the assignment the path identifier that the Researcher requested and for which the Assignment Commit succeeded, and SHALL NOT assume that the Assignment Commit returns a path identifier.

6.10 THE Participants Module SHALL NOT store a reference returned by an earlier read, including `check_path_assignable`, as the Definition Reference of an assignment.

6.11 IF the Assignment Commit is rejected, or the assignment cannot be persisted, THEN THE Participants Module SHALL leave the freeze state of the experiment unchanged.

6.12 WHEN a Researcher repeats the assignment of the path that is already the current assignment of a participant whose assignment is not locked, for example after a lost response, THE Participants Module SHALL return the current assignment as a success, SHALL leave it unchanged and SHALL create no second record.

6.13 THE Participants Module SHALL store, with a reassignment, the Definition Reference returned by the commit of that reassignment as the only reference of the new assignment, and SHALL NOT keep the reference of the replaced assignment as current.

### Requirement 7: Reassignment before the lock

**Status:** Baseline.

**User Story:** As a Researcher, I want to change a participant's path until the participant's assignment is locked, so that I can correct an allocation without rewriting execution history.

#### Acceptance Criteria

7.1 WHILE a participant's assignment is not locked, WHEN a Researcher selects another Assignable path of the same experiment, THE Participants Module SHALL replace the current assignment under Requirement 6.

7.2 THE Participants Module SHALL allow the reassignment of criterion 7.1 after the participant entered the code and before the lock.

7.3 WHEN `resolve_entry` is called for a participant who is not a Cancelled Participant and has a current assignment, or `get_assignment` is called for a participant who has a current assignment, THE Participants Module SHALL return the assignment that is current at that moment, and SHALL NOT return an assignment that a later reassignment replaced. For a Cancelled Participant, `get_assignment` raises `ParticipantCancelled` under criterion 9.12.

7.4 IF a reassignment fails, THEN THE Participants Module SHALL keep the previous assignment and its Definition Reference.

7.5 IF a Researcher requests the reassignment of a Locked Assignment, THEN THE Participants Module SHALL refuse it with the locked-assignment refusal (`AssignmentLocked` in the current contract) and SHALL leave the assignment unchanged.

7.6 WHEN `resolve_entry`, `get_assignment` or `lock_assignment` is called for a participant who is not a Cancelled Participant and whose assignment was removed under Requirement 8 and not replaced, THE Participants Module SHALL NOT return the removed assignment, and SHALL treat the participant as having no assignment under criteria 10.3, 10.10 and 11.5. For a Cancelled Participant, criteria 10.5 and 11.7 take precedence for `resolve_entry` and `lock_assignment`, and `get_assignment` raises `ParticipantCancelled` under criterion 9.12.

### Requirement 8: Unassignment before the lock

**Status:** Joint proposal.

**User Story:** As a Researcher, I want to remove a participant's assignment before the lock, so that I can correct an allocation without cancelling the participant.

#### Acceptance Criteria

8.1 WHILE a participant's assignment is not locked, WHEN a Researcher removes the assignment, THE Participants Module SHALL remove it and SHALL retain the Participant Record, its experiment membership and its Participant Code.

8.2 WHEN an assignment is removed, THE Participants Module SHALL treat the participant as Unassigned and SHALL block the start of participation until a new assignment exists.

8.3 WHEN an assignment is removed, THE Participants Module SHALL leave the freeze state of the experiment unchanged, including when the removed assignment was the last one in the experiment.

8.4 WHEN a Researcher assigns a path to a participant whose assignment was removed, THE Participants Module SHALL apply Requirement 6 as for any assignment.

8.5 IF a Researcher requests the removal of a Locked Assignment, THEN THE Participants Module SHALL refuse it with the locked-assignment refusal and SHALL leave the assignment unchanged.

### Requirement 9: Researcher cancellation (Full V1 proposal)

**Status:** Full V1 proposal and joint proposal. Not a Minimum V1 gate. Only cancellation-specific behavior is conditional on Full V1: every criterion of this requirement, and each part of a criterion elsewhere that refers to cancellation or to a cancelled participant, applies only where cancellation is included in the release. The remaining parts of those criteria, and the core entry, assignment and locking behavior (in particular Requirements 1, 2, 4 to 8 and 10 to 12), remain applicable in Minimum V1. Where cancellation is not included, every participant is treated as not cancelled.

**User Story:** As a Researcher, I want to cancel a participant's participation before it starts, so that a participant who must not take part cannot enter, while the record stays for traceability.

#### Acceptance Criteria

9.1 WHERE researcher cancellation is included in the release, WHILE a participant's assignment is not locked, WHEN a Researcher confirms the cancellation, THE Participants Module SHALL mark the participant as cancelled and SHALL retain the Participant Record, its identifier, its Participant Code and its experiment membership.

9.2 THE Participants Module SHALL distinguish a Cancelled Participant from an Unassigned participant and from a participant who has not yet entered, in its service results and in the Researcher Interface.

9.3 WHILE a participant is cancelled, THE Participants Module SHALL refuse entry by code.

9.4 WHEN a Researcher asks to cancel a participant, THE Researcher Interface SHALL require an explicit confirmation that states in Hebrew that entry will be blocked, that the record is retained and that the cancellation cannot be undone.

9.5 WHEN a Researcher declines the confirmation of criterion 9.4, THE Participants Module SHALL change nothing.

9.6 THE Participants Module SHALL NOT provide a way to restore a Cancelled Participant in V1.

9.7 IF a Researcher requests the cancellation of a participant whose assignment is locked, THEN THE Participants Module SHALL refuse it with the locked-assignment refusal and SHALL leave the participant unchanged.

9.8 WHEN a participant is cancelled, THE Participants Module SHALL leave the freeze state of the experiment unchanged.

9.9 THE Participants Module SHALL NOT mark a participant as cancelled from participant behavior, disconnection or inactivity.

9.10 THE Participants Module SHALL NOT implement participant withdrawal, which is a separate research matter (OD-4).

9.11 WHILE a participant is cancelled, THE Participants Module SHALL refuse the lock, including for a client that entered before the cancellation, and SHALL NOT lock the assignment.

9.12 WHERE researcher cancellation is included in the release, THE Participants Module SHALL raise the named signal `ParticipantCancelled` from `resolve_entry`, `get_assignment` and `lock_assignment` for a Cancelled Participant, whether or not an assignment exists, and this signal SHALL take precedence over `NoAssignment` and over any stored assignment values, which are not returned.

9.13 WHERE researcher cancellation is included in the release, `identify_participant` SHALL keep recognizing a Participant Credential issued before the cancellation, because entry and the lock enforce the cancellation (OD-9).

### Requirement 10: Entry and identification

**Status:** Baseline for the existing contract operations. Joint proposal for the signalling of unassigned and cancelled participants (CG-4, CG-5).

**User Story:** As the Runtime Module, I want to resolve a participant code to an identity and a current assignment and to identify later requests, so that a participant can enter and continue.

#### Acceptance Criteria

10.1 WHEN `resolve_entry` receives the Participant Code of a participant who has an assignment and is not cancelled, THE Participants Module SHALL return the Participant Identifier, a Participant Credential, and the current assignment: `experiment_id`, `assigned_path_id`, `definition_ref` and `locked`.

10.2 IF the code is unknown or malformed, THEN THE Participants Module SHALL raise `UnknownParticipantCode` and SHALL NOT disclose which of the two applies.

10.3 IF the participant exists, is not a Cancelled Participant and has no assignment, THEN THE Participants Module SHALL raise `NoAssignment` from `resolve_entry` and return no Participant Credential, so that the case is distinct from an unknown code, from an assigned participant and from a Cancelled Participant.

10.4 THE Participants Module SHALL report an assignment that exists and is not locked as a valid assignment with `locked` false, and SHALL NOT report it as a missing assignment.

10.5 WHERE researcher cancellation is included in the release, IF the participant is cancelled, THEN THE Participants Module SHALL refuse entry with `ParticipantCancelled` (criterion 9.12), which is distinct from `UnknownParticipantCode` and `NoAssignment`, whether or not the participant has an assignment, and this refusal SHALL take precedence over the missing-assignment signal of criterion 10.3.

10.6 WHEN `identify_participant` receives a valid Participant Credential, THE Participants Module SHALL return the Participant Identifier.

10.7 IF `identify_participant` receives a credential that it does not recognize, THEN THE Participants Module SHALL raise `InvalidCredential`.

10.8 WHEN `get_assignment` receives the identifier of a participant who has an assignment and is not a Cancelled Participant, THE Participants Module SHALL return the current assignment values.

10.9 IF `get_assignment` receives an unknown participant identifier, THEN THE Participants Module SHALL raise `ParticipantNotFound`.

10.10 IF `get_assignment` receives the identifier of a participant who has no assignment and is not a Cancelled Participant, THEN THE Participants Module SHALL raise `NoAssignment`.

10.11 WHEN a participant with a Locked Assignment enters again, THE Participants Module SHALL return the locked values with `locked` true and SHALL NOT change the assignment.

10.12 THE Participants Module SHALL NOT store or return execution progress, timing or completion. Re-entry that resumes saved progress is the responsibility of Runtime.

10.13 THE Participants Module SHALL NOT require that a new entry invalidates an earlier Participant Credential, and SHALL NOT provide exclusive-device access in V1.

10.14 THE Participants Module SHALL NOT change assignment, lock or cancellation state in `resolve_entry`, `identify_participant` or `get_assignment`.

10.15 THE Participants Module SHALL return no personal data through these operations, because it stores none.

10.16 IF the participant exists, is not a Cancelled Participant and has no assignment, THEN THE Participants Module SHALL NOT report the participant as ready to proceed.

10.17 THE Participants Module SHALL issue a Participant Credential only from `resolve_entry` for a participant who has an assignment and is not cancelled, SHALL keep it opaque to every consumer, and SHALL NOT let it grant activity access. `identify_participant` returns only the Participant Identifier, and activity access stays decided per request by Runtime from the assignment and its lock.

10.18 THE Participants Module SHALL NOT invalidate a Participant Credential because of a reassignment, an unassignment or a cancellation (OD-8, OD-9).

### Requirement 11: Assignment lock

**Status:** Baseline. The refusal for cancelled participants is a joint proposal (CG-5).

**User Story:** As the Runtime Module, I want to lock a participant's assignment before the first activity and receive the values that apply, so that the allocation cannot change under a participant.

#### Acceptance Criteria

11.1 WHEN `lock_assignment` receives the identifier of a participant who has an assignment and is not cancelled, THE Participants Module SHALL lock the assignment and return `experiment_id`, `assigned_path_id` and `definition_ref` as stored at that moment, together with `locked_at`, the stored server time of the first lock.

11.2 WHEN `lock_assignment` is repeated for a Locked Assignment, THE Participants Module SHALL return the same values and SHALL NOT change them or the recorded lock time.

11.3 WHEN a lock is acknowledged, THE Participants Module SHALL refuse every later reassignment, unassignment and cancellation of that assignment.

11.4 WHEN `lock_assignment` locks an assignment, THE Participants Module SHALL return the values of the assignment that is current at the moment of the lock, reflecting the latest acknowledged reassignment, and SHALL NOT return the values of a replaced assignment.

11.5 IF the participant is not a Cancelled Participant and has no assignment at the time of the lock, including after an acknowledged unassignment that no new assignment followed, THEN THE Participants Module SHALL raise `NoAssignment` and SHALL NOT lock anything.

11.6 IF the participant identifier is unknown, THEN THE Participants Module SHALL raise `ParticipantNotFound`.

11.7 WHERE researcher cancellation is included in the release, IF the participant is cancelled, THEN THE Participants Module SHALL refuse the lock under criterion 9.11, whether or not the participant has an assignment, and SHALL NOT raise `NoAssignment`.

11.8 THE Participants Module SHALL NOT provide an operation that releases a lock in V1.

11.9 WHEN `lock_assignment` is repeated after a failure in Runtime, THE Participants Module SHALL return the same values and the same `locked_at` as the first acknowledged lock, and SHALL NOT generate a new lock time.

11.10 THE Participants Module SHALL NOT report a Locked Assignment as an activity that started or as execution in progress.

11.11 IF Runtime fails to load the path after an acknowledged lock, THEN THE Participants Module SHALL keep the assignment locked.

11.12 IF an unassignment or a cancellation was acknowledged after the latest reassignment and before the lock, THEN THE Participants Module SHALL NOT lock the earlier assignment or return its values, and criterion 11.5 (unassignment) or criterion 11.7 (cancellation) SHALL apply.

### Requirement 12: Concurrent actions and consistency

**Status:** Baseline for the lock against reassignment (existing contract invariant). Joint proposal for unassignment and cancellation.

**User Story:** As a Researcher, I want concurrent actions on one participant to produce one consistent outcome, so that no acknowledged action contradicts what the participant experiences.

#### Acceptance Criteria

12.1 IF a lock and a reassignment, unassignment or cancellation of the same participant are processed concurrently, THEN THE Participants Module SHALL serialize them and apply one of them first. A reassignment applied first can succeed, and the lock that follows returns its values. A change that follows an acknowledged lock is rejected. No action acknowledged as successful SHALL contradict the final stored state.

12.2 IF a reassignment wins before the lock, THEN THE Participants Module SHALL return the reassigned values from `lock_assignment`.

12.3 IF an unassignment wins before the lock, THEN THE Participants Module SHALL refuse the lock under criterion 11.5 and SHALL block the start of participation.

12.4 IF the lock wins, THEN THE Participants Module SHALL refuse the competing change with the locked-assignment refusal and SHALL leave the Locked Assignment unchanged.

12.5 IF two researcher changes to the same participant are processed concurrently, THEN THE Participants Module SHALL leave a final stored state equal to applying the acknowledged changes in one order.

12.6 THE Participants Module SHALL NOT return a Locked Assignment that differs from the values returned by an earlier acknowledged lock.

12.7 WHEN a participant client refreshes or reconnects, THE Participants Module SHALL return the same assignment values as before for the same unchanged state.

12.8 WHERE researcher cancellation is included in the release, IF a cancellation wins before the lock, THEN THE Participants Module SHALL refuse the lock under criterion 11.7 and SHALL block the start of participation.

### Requirement 13: Participant listing and status facts

**Status:** The Agreed `participant-entry-and-assignment.md` (2026-12-22) carries the extended `list_participants` (CG-7). Status mapping is open (OD-6).

**User Story:** As the Monitoring Module and as a Researcher, I want to list the participants of an experiment with their assignment facts, so that results can be matched to the allocation and a researcher can see who is ready.

#### Acceptance Criteria

13.1 WHEN `list_participants` receives an experiment identifier, THE Participants Module SHALL return for each participant of that experiment the Participant Identifier, the Participant Code and, for an assigned participant, the assigned path identifier together with the stored Definition Reference, and SHALL omit both for an Unassigned participant.

13.2 WHERE researcher cancellation is included in the release, THE Participants Module SHALL include a cancellation indicator in each listed participant.

13.3 THE Participants Module SHALL NOT include a lock indicator in `list_participants`, because a lock is not evidence that an activity started.

13.4 WHEN an experiment has no participants, THE Participants Module SHALL return an empty list, which is a valid result and not an error.

13.5 THE Participants Module SHALL return the listed participants in a deterministic order.

13.6 THE Participants Module SHALL supply only assignment facts, and SHALL NOT supply or infer the states in progress, completed or incomplete, which Runtime evidence determines.

13.7 WHEN a Researcher opens the participant list of an experiment, THE Researcher Interface SHALL show for each participant the Participant Code and one of these states: unassigned, assigned and changeable, assigned and locked, and, where included, cancelled.

13.8 THE Researcher Interface SHALL show a Locked Assignment as locked and SHALL NOT describe it as started.

13.9 THE Researcher Interface SHALL NOT communicate a participant state by color alone.

13.10 IF `list_participants` receives an unknown experiment identifier, THEN THE Participants Module SHALL raise an experiment-not-found error that is distinct from the empty list of criterion 13.4.

13.11 THE Participants Module SHALL supply the assigned path and the Definition Reference to the Monitoring Module through `list_participants` only, and SHALL NOT permit Monitoring to call `resolve_entry`, `identify_participant`, `get_assignment` or `lock_assignment`.

13.12 IF `list_participants` cannot establish whether the experiment exists because the Assignment Preview of Spec 01 reports the retryable busy error, THEN THE Participants Module SHALL raise that retryable error and SHALL NOT return an empty list (`participant-entry-and-assignment.md`, Listing, and `shared-conventions.md`, decision 7).

### Requirement 14: Researcher Interface

**Status:** Local.

**User Story:** As a Researcher, I want a Hebrew, accessible interface for managing participants, so that I can prepare and assign participants without technical help.

#### Acceptance Criteria

14.1 THE Researcher Interface SHALL present all labels, messages and validation errors in Hebrew with a right-to-left layout.

14.2 THE Researcher Interface SHALL provide screens to create a participant, show its code, list the participants of an experiment, assign, reassign and unassign a path, and, where included, cancel a participant and create participants in bulk.

14.3 WHEN a participant is created, THE Researcher Interface SHALL show the Participant Code.

14.4 WHEN creation succeeds and the immediate assignment is refused or its outcome is unknown, THE Researcher Interface SHALL tell the Researcher in Hebrew that the participant was created and SHALL state why the assignment was refused, or that its outcome is not known.

14.5 WHEN the server refuses a request, THE Researcher Interface SHALL show a Hebrew message through the shared error-handling mechanism.

14.6 IF saving fails, THEN THE Researcher Interface SHALL keep the entered data on screen.

14.7 THE Researcher Interface SHALL make every control and confirmation operable by keyboard with a visible focus indicator.

14.8 THE Researcher Interface SHALL present the cancellation action in the error color for destructive actions of the shared theme.

14.9 THE Researcher Interface SHALL use the shared theme and shared components where suitable ones exist.

14.10 THE Participants Module SHALL NOT provide the participant entry screen, which Runtime owns.

14.11 WHEN the server refuses a request with the locked-assignment refusal, THE Researcher Interface SHALL refresh the displayed participant state.

14.12 WHEN creation succeeds and the immediate assignment is refused or its outcome is unknown, THE Researcher Interface SHALL offer the explicit assignment action for the same record and SHALL NOT repeat the creation request to retry the assignment.

### Requirement 15: Data handling and privacy

**Status:** Local. Criterion 15.7 is a joint proposal.

**User Story:** As a research lead, I want participant data kept minimal and consistent, so that synthetic V1 data is traceable and no identifying data accumulates in the platform.

#### Acceptance Criteria

15.1 THE Participants Module SHALL validate all inputs on the server, including identifiers, quantities, Request Identifiers and the text length of every text field.

15.2 THE Participants Module SHALL NOT provide fields for names, contact details or free text that identifies a person.

15.3 THE Participants Module SHALL record as timezone-aware UTC timestamps, using an injectable clock, the creation of a Participant Record, the time of the current assignment, the lock and, where included, the cancellation.

15.4 THE Participants Module SHALL NOT write Participant Codes, Participant Credentials or researcher-entered text to operational logs.

15.5 THE Participants Module SHALL persist an assignment together with its Definition Reference and the freeze of Requirement 6 as one consistent state transition.

15.6 THE Participants Module SHALL provide Synthetic Data participants through the shared seed mechanism for demonstration and tests.

15.7 THE Participants Module SHALL group its researcher endpoints under a distinct researcher route area, so that server-side authorization can be added later without reshaping them, consistent with the V1 treatment proposed in Spec 01, D6.

15.8 THE Participants Module SHALL NOT delete a Participant Record in V1.

### Requirement 16: Module boundary

**Status:** Baseline.

**User Story:** As a developer, I want the module boundary respected, so that Participants can evolve independently and other modules cannot corrupt participant data.

#### Acceptance Criteria

16.1 THE Participants Module SHALL expose data to other modules only through its service interface, with DTOs and no persistence objects.

16.2 THE Participants Module SHALL obtain definition and eligibility information only through the Experiments Service Interface, and SHALL NOT read or write tables owned by another module.

16.3 THE Participants Module SHALL NOT depend on the service interface of Runtime, AI Interaction or Monitoring.

16.4 THE Participants Module SHALL expose no cross-module operation that modifies participant data other than `lock_assignment`.

16.5 THE Participants Module SHALL NOT store consent, withdrawal, progress, submission or AI interaction data.

## Edge Cases

Each edge case lists the criteria that cover it. "Open" marks a case that the agreed behavior does not decide.

| # | Edge case | Expected behavior | Criteria |
| --- | --- | --- | --- |
| E1 | Participant created without a path | Unassigned record with a code. Entry is refused until a path is assigned. The experiment is not frozen. | 1.1, 1.5, 10.3 |
| E2 | Creation succeeds, immediate assignment is refused or unknown | The record, identifier and code remain, in the state its confirmed commits left. A confirmed rollback leaves the freeze state unchanged. An unknown outcome is reported as unknown. The researcher is told why or that the outcome is unknown, and can retry the assignment explicitly. | 1.8, 1.9, 1.11, 14.4, 14.12 |
| E3 | Researcher cancels the Freeze Warning | Nothing is assigned. The freeze state is unchanged. | 5.5 |
| E4 | Every path is Assignable and the experiment is not frozen | The Freeze Warning is still shown. For a Frozen Experiment no warning is required, whether or not every path is Assignable. | 5.3, 5.7 |
| E5 | Only another path changed after the warning was shown | The assignment is stopped and a fresh confirmation is required. | 5.8, 5.9, 5.12 |
| E6 | A control is stale and its path is no longer Assignable, or the request is crafted | The server refuses. The previous assignment stays. The interface states the reason and refreshes eligibility. | 4.4, 4.5, 4.8 |
| E7 | The last assignment of a Frozen Experiment is removed, then a path is assigned again | The experiment stays frozen and no new warning is required. | 5.6, 5.7, 8.3 |
| E8 | Reassignment after the participant entered the code and before the lock | Allowed. Later entry and the lock return the new values. | 7.1 to 7.3, 11.4 |
| E9 | Reassignment races with the lock | They are applied in one order. A reassignment applied first succeeds and the lock returns its values. After an acknowledged lock no change succeeds. | 11.3, 12.1, 12.2, 12.4 |
| E10 | Unassignment or cancellation races with the lock | They are applied in one order. If an unassignment is first, the lock is refused as a missing assignment. If a cancellation is first, the lock is refused as cancelled. The start is blocked either way. | 11.12, 12.1, 12.3, 12.8 |
| E11 | Participant is cancelled while a client has already entered | The lock is refused, so the start is blocked. | 9.3, 9.11 |
| E12 | Cancellation or removal is requested after the lock | Refused with the locked-assignment refusal. | 7.5, 8.5, 9.7 |
| E13 | Code is unknown or malformed | `UnknownParticipantCode`. No indication of which applies. | 10.2 |
| E14 | Participant is assigned but not locked and enters | Valid. `locked` is false. This is not a missing assignment. | 10.4 |
| E15 | Participant with a Locked Assignment enters again | The locked values are returned and nothing changes. Runtime resumes saved progress. | 10.11, 10.12 |
| E16 | Runtime cannot load the path after an acknowledged lock | The lock stays. A retry returns the same values. | 11.8, 11.9 |
| E17 | Same person is registered in two experiments | Two independent records with different codes, with no link. | 1.4, 2.2 |
| E18 | Participants are created in an experiment that is already frozen | Allowed. | 1.6 |
| E19 | Path belongs to another experiment | Not persisted. No experiment is frozen. | 4.7 |
| E20 | Path or experiment does not exist | A not-found error. Nothing changes. | 1.7, 4.6 |
| E21 | Generated code collides with an existing code | Another code is generated. | 2.3 |
| E22 | Two creation requests run at once | Distinct codes. | 2.2 |
| E23 | Bulk request is repeated after a lost response | The first result is returned. No second batch. | 3.3 |
| E24 | Two intentional bulk requests have the same quantity | Two batches. | 3.4 |
| E25 | One record of a bulk batch cannot be created | No record of the batch exists. | 3.2 |
| E26 | A participant client refreshes or uses a second device | The same assignment is returned. Earlier credentials are not required to be invalidated. | 10.13, 12.7 |
| E27 | Listing for an experiment with unassigned participants | The path identifier is omitted for them. | 13.1 |
| E28 | Another participant's assignment freezes the experiment after the warning was shown | The commit re-evaluates and proceeds when the content is identical (joint proposal). Otherwise the warning is refreshed. | 5.14, OD-10 |
| E29 | Researcher cancels the warning during a combined create-and-assign action | The warning comes first, so cancelling creates no record. | 1.12, OD-11 |
| E30 | Researcher repeats an assignment of the same path, a removal or a cancellation | Repeating the assignment of the same unlocked path returns the current state. Repeating a removal or a cancellation remains open. | 6.12, OD-13 |
| E31 | Researcher cancels an unassigned participant | Treated as allowed because the lock has not happened. This is an assumption. | 9.1, OD-7 |
| E32 | Researcher retries an individual creation after a lost response | Open. Only bulk creation is protected against duplicates. | OD-13 |
| E33 | Locked participant was never able to start because of a technical failure | No release in V1. A researcher cannot cancel or reassign the participant. | 11.8, 11.11, OD-2 |
| E34 | Assignment is removed after the participant entered, and no new assignment follows (participant not cancelled) | Later entry and lock report a missing assignment. The removed assignment is not returned. | 7.6, 8.2, 10.3, 11.5, 11.12 |
| E35 | Participant is cancelled, with or without an assignment | Entry and lock are refused as cancelled, not as a missing assignment. | 10.5, 11.7, 12.8 |

## Deferred Scope

The release scope governs V1. FR identifiers are those of the submitted research document and are used for source identification only.

| Item | Source | V1 treatment |
| --- | --- | --- |
| Population groups and group membership | FR-05 | Deferred to V2. Group definitions are outside Spec 01's V1 scope. V1 assigns paths manually. |
| Automatic, balanced or random allocation | Research method | Deferred. The research method needs protocol review (OD-1). Software automation is separate from the protocol's balancing goals. |
| Target counts and imbalance warnings | FR-18 | Deferred to V2. |
| Assignment of several participants in one action | Spec 02 decision | Deferred to V2, to avoid partial success and locking ambiguity across participants. |
| Replacement or regeneration of a Participant Code | Spec 02 decision | Not provided. Revisit replacement and credential consequences before the pilot (OD-8). |
| Exclusive-device access and forced logout on new entry | Spec 02 decision | Deferred to V2. V1 still protects stored data against duplicate submissions and conflicting actions. |
| Restoration of a Cancelled Participant | Spec 02 decision | Deferred. Reconsider in V2, to avoid ambiguous reactivation of old codes or assignments. |
| Release of a Locked Assignment, and exceptions to irreversible locking | Research protocol | Not provided. Needs protocol review (OD-2). |
| Participant withdrawal, consent, welcome and closing screens | Spec 03 proposals | Not part of this spec. They belong to Runtime and need research approval (OD-3, OD-4). |
| Recovery of unsaved participant input | Release scope | Not covered. Only saved information is restored, by Runtime. |
| Participant deletion, anonymization and retention | Ethics procedure | Not provided and not decided. Needed before real participants (OD-5). |
| Mapping of codes to real persons | Pilot preparation | Not handled in the platform in V1 (OD-5). |
| Researcher and participant authentication, and protection against code guessing | `docs/release-scope.md` | Deferred with production security. See OD-15. |
| Participant data export | `docs/release-scope.md` | Deferred. |
| Display of combined participation status | Spec 05 | Not defined here (OD-6). |

## Contract Implications and Gaps

No steering file or other spec was modified. The alignment PR drafted contract text for these gaps, and the contracts are now `Agreed` (2026-12-22). The Gap column describes the contracts as they were on `main` before it, and the last column states the handling that the Agreed contracts carry. Under `contracts/README.md`, the owner lead proposes a contract change in a PR and every consumer lead approves it. Spec 02 tracks `experiment-definition-access`, `participant-entry-and-assignment` and `shared-conventions`. It does not track `runtime-results-access`, so a change there will not mark this spec stale.

| # | Gap or contradiction | Affected contracts and specs | Proposed handling |
| --- | --- | --- | --- |
| CG-1 | `participant-entry-and-assignment` says an assignment is created after `check_path_assignable` succeeds and stores the reference from that check. Spec 01 (D1, criteria 4.3 and 9.2) says the reference from the Assignment Commit is authoritative and the reference from the check is not. The documents contradict each other. | `participant-entry-and-assignment`, `experiment-definition-access`, Spec 01 | Carried by the Agreed contracts: the check returns no reference and the commit returns the authoritative one. Agreed by Maor and Yehli (2026-12-22), who reserved CG-1 to CG-3 in the PR 8 review. |
| CG-2 | The Assignment Commit is absent from `experiment-definition-access`. Its input is `path_id` only in Spec 01, and its output is the experiment identifier and the Definition Reference, with no path identifier, so Participants stores the requested path (criterion 6.9). Two needs of this spec are unmet. First, rejecting a path of another experiment without freezing it (criterion 4.7) needs the participant's experiment as input or an equivalent. Second, detecting a Stale Warning (criterion 5.8) needs a proof of the definition state the researcher saw. | `experiment-definition-access`, Spec 01 | Drafted: the commit takes the expected experiment and the Assignment Confirmation, and a read-only Assignment Preview supplies the frozen state, the path issues and the confirmation (Spec 01, Requirement 18). Agreed by Maor and Yehli (2026-12-22). |
| CG-3 | `shared-conventions` names `lock_assignment` as the only cross-module write. The Assignment Commit would be a second write, and it needs one shared unit of work with the assignment. | `shared-conventions` | Drafted: decision 4 names both writes and open decision 2 states the shared unit of work. The mechanism is a design matter. Agreed by Maor and Yehli (2026-12-22). |
| CG-4 | `resolve_entry` is described as returning the current assignment, and `NoAssignment` is described as raised when a participant has no path. The contract does not say which operations raise it. Spec 03 (criteria 1.3 and 1.6) handles both a result without a path and a raised `NoAssignment`. | `participant-entry-and-assignment`, Spec 03 | Drafted: `NoAssignment` is raised by `resolve_entry`, `get_assignment` and `lock_assignment` and is never returned as a result without a path (Spec 03, criterion 1.3, aligned). Agreed by Maor and Yehli (2026-12-22). |
| CG-5 | No cancellation signal exists. The contract has no error for a cancelled participant on `resolve_entry` or `lock_assignment`, and `AssignmentLocked` is described as raised inside `participants`. The behavior of `get_assignment` for a cancelled participant is also undefined. | `participant-entry-and-assignment`, Specs 03, 04 and 05 | Drafted for Full V1 only where cancellation is included: `ParticipantCancelled` from entry, get and lock, with precedence over `NoAssignment` (criterion 9.12). `AssignmentLocked` is raised inside Participants for researcher actions. Agreed by Maor and Yehli (2026-12-22) as a seam that applies only if cancellation enters the release. |
| CG-6 | The contract proposes one active assignment per participant. It does not describe unassignment, the retention of a removed assignment, or credentials issued before a change. | `participant-entry-and-assignment` | Drafted: unassignment is a researcher action inside Participants, and it does not invalidate credentials (criterion 10.18). Agreed by Maor and Yehli (2026-12-22). |
| CG-7 | `list_participants` returns an assigned path for every participant. Unassigned participants have none. The contract has no cancellation indicator, no rule for an unknown experiment, and no ordering. Whether the listing needs `definition_ref` for planned order is left to Spec 05. | `participant-entry-and-assignment`, Spec 05 | Drafted: the path and the stored `definition_ref` are present together only for an assigned participant, a cancellation indication exists in Full V1, there is no lock field, the order is deterministic, and an unknown experiment is distinct from a known empty list (Requirement 13). Agreed by Maor and Yehli (2026-12-22). |
| CG-8 | `runtime-results-access` raises `ParticipantNotFound` when no progress exists, and does not state participation-level evidence. Spec 03 (B1, B8, PD-5) leaves both open. Participants cannot define a combined status until they are settled. | `runtime-results-access`, Spec 03, Spec 05 | Drafted in `runtime-results-access`: complete started rows, `session_finished_at` and a known-participant check through `get_assignment` (Spec 03, criteria 8.4 to 8.12). Resolve with Spec 03 and Spec 05 (OD-6). Agreed by Maor and Yehli (2026-12-22). |
| CG-9 | `experiment-definition-access` has no operation that lists an experiment's paths with their assignability, or reports the frozen state (Spec 01, G3 and G8). Spec 01 proposes either a new read or use of its Researcher Interface. The Researcher Interface of Spec 01 offers the frozen flag (criterion 2.1), the paths (2.3) and a Validation Report per path (2.4). Whether that suffices for the warning and the disabled choices needs Spec 01's confirmation. | `experiment-definition-access`, Spec 01 | Reuse the existing Researcher Interface data of Spec 01 for display where it suffices. The Assignment Preview adds only the server evidence that data lacks (Spec 01, Requirement 18). Check how Hebrew messages for Reason Codes are shared between the two features. |
| CG-10 | Participants has no contract operation to confirm that an experiment exists before creating a record or listing its participants. A database foreign key can protect integrity, but it does not grant permission to read the experiment. | `experiment-definition-access`, `structure.md` | The Assignment Preview of Spec 01 also answers existence (experiment-not-found), so no lookup across tables is needed. A foreign key still protects integrity. Confirm in design. |

Contract synchronization: `contract-state.json` was created with `python scripts/contract_sync.py init 02-participants --modules participants`. All hashes were `null` at creation. The initial review is recorded by a developer with `record`, so `contract-state.json` holds the current values and this paragraph is history. The alignment PR changed the tracked contracts and edited no state file (`contracts/README.md`, rule 5). `record` requires a developer-approved review after the design is approved (`contracts/README.md`, rules 2 and 3).

## Open Decisions

Maor leads Specs 01, 02 and 05. Yehli leads Specs 03 and 04. "Joint approval" means both developers approve a change to a shared contract. "Research approval" means the research or supervisor approval that the protocol requires. Provisional design may proceed with explicit assumptions. Decisions that block shared models and migrations must be resolved first.

### Research and Protocol Decisions

#### OD-1. Allocation method

- **Status:** Open. V1 behavior is manual assignment.
- **Recommendation:** Keep assignment manual in V1. Treat balanced random allocation as a research-method question for protocol review, and do not infer it from the software.
- **Rationale:** The research protocol's counterbalancing goals explain why the allocation actually used must be preserved. They do not require automation in V1.
- **Approvers:** Research supervisors for the method. Maor and Yehli for any later design.

#### OD-2. Exceptions to irreversible locking

- **Status:** Open. `participant-entry-and-assignment` lists it as open decision 3.
- **Recommendation:** No release of a lock in V1, including after a technical failure before any participation. Record the consequence that a locked participant who cannot start can be neither cancelled nor reassigned, which matches the dead end noted in Spec 03 (A3 to A6).
- **Rationale:** An acknowledged lock protects the allocation from retrospective change. An exception is a research-protocol rule.
- **Approvers:** Research supervisors. Maor and Yehli for the contract.

#### OD-3. Consent shown before a reassignment

- **Status:** Open. Depends on Spec 03, PD-2 and PD-4, which are proposals.
- **Recommendation:** If consent enters scope, compare the content shown with the definition locked later, and consider renewed consent for relevant differences. Welcome, consent, withdrawal and closing stay proposals.
- **Rationale:** Reassignment is allowed until the lock, so content shown earlier may belong to a different definition.
- **Approvers:** Both developers for scope. Supervisors for consent, withdrawal and research policy.

#### OD-4. Cancellation, withdrawal and participation status

- **Status:** Open. Cancellation by a researcher and withdrawal by a participant are separate matters.
- **Recommendation:** Keep them separate. Participants owns only cancellation. Runtime owns participation-level evidence if Spec 03, PD-5 is approved.
- **Rationale:** Merging them would blur who acted and when, and would put execution data into Participants.
- **Approvers:** Maor and Yehli. Research supervisors for withdrawal policy.

#### OD-5. Real persons, codes and retention

- **Status:** Open. V1 uses synthetic data only.
- **Recommendation:** Do not store a mapping between codes and real persons in the platform in V1. Define retention, deletion and the handling of that mapping through the ethics procedure before any real participant is involved.
- **Rationale:** `research-guardrails.md` requires approvals and secure storage before real participants, and it asks for data minimization.
- **Approvers:** Research supervisors through the approved ethics procedure.

### Cross-Module Contract Decisions

All items in this group need joint approval of Maor and Yehli unless stated otherwise. An item that the Agreed contracts of 2026-12-22 carry is settled by them.

#### OD-6. Status ownership and display mapping

- **Status:** Open. Related to Spec 03, B1, B8 and PD-5.
- **Recommendation:** Participants supplies assignment facts, Runtime supplies execution evidence, and Monitoring presents the combined view. Keep execution unconfirmed until Runtime supplies evidence, and map a locked participant with no activity start in Monitoring, to avoid false starts. The research states are unassigned, assigned but not started, in progress, completed, incomplete and cancelled.
- **Rationale:** One owner per fact avoids conflicting progress records. A lock is insufficient evidence of execution.
- **Approvers:** Maor and Yehli.

#### OD-7. Representation of cancellation

- **Status:** Open. Full V1 proposal. Criterion 9.1 assumes cancellation of an Unassigned participant is allowed, because the lock has not happened.
- **Recommendation:** Preserve history, distinguish cancelled from unassigned, and block further start attempts. Decide what the listing returns for a cancelled participant, including whether a previously assigned path is still shown, before any count relies on it.
- **Rationale:** Counts of unassigned participants would otherwise include cancelled ones.
- **Approvers:** Maor and Yehli.

#### OD-8. Credential lifetime and re-entry

- **Status:** Open. Equals `participant-entry-and-assignment` open decision 1, Spec 03 B6 and Spec 04 OD-14 (`docs/open-decisions.md`, XD-2).
- **Recommendation:** Work under one opaque credential assumption, drafted in the contract: only `resolve_entry` issues it, only for an assigned and not cancelled participant. Identification alone grants no activity access. Reassignment, unassignment and cancellation do not invalidate it. Coordinate the validity period and failure behavior across Specs 02 to 04. Leave the format to design. Re-entry must preserve saved progress. State the effect of a later unassignment, cancellation or code replacement before the pilot.
- **Rationale:** Three specs depend on one credential, and V1 does not enforce exclusive devices.
- **Approvers:** Maor and Yehli.

#### OD-9. Identification of a cancelled participant

- **Status:** Open. Spec 03 notes that `identify_participant` should keep working after a withdrawal so the state can be shown.
- **Recommendation:** Keep identification independent of cancellation, and enforce cancellation at entry and at the lock.
- **Rationale:** Enforcing cancellation only at entry and at the lock keeps one rule for Runtime and AI Interaction. A cancelled participant has no started activity, so a credential that survives exposes nothing.
- **Approvers:** Maor and Yehli.

#### OD-10. Detection of a Stale Warning

- **Status:** Open. Requirement 5 needs it. Spec 01, D12 proposes no extension for the frozen indication.
- **Recommendation:** Drafted as a joint proposal: the Assignment Commit accepts the Assignment Confirmation of the whole experiment definition and refuses when the state differs. When another assignment froze identical content meanwhile (E28), the commit re-evaluates and proceeds (criterion 5.14).
- **Rationale:** Only Experiments can compare the shown state with the stored one, and it must hold even when only another path changed.
- **Approvers:** Maor and Yehli.

#### OD-11. Warning order in a combined create-and-assign action

- **Status:** Open. Local to the Researcher Interface, but it affects what exists after a cancelled warning (E29).
- **Recommendation:** Adopted in criterion 1.12. Show the Freeze Warning before creating the record, so that cancelling creates nothing. A failure after creation follows criterion 1.8.
- **Rationale:** It avoids an unassigned record the researcher did not intend, and it keeps the all-or-nothing outcome of assignment and freeze separate from creation.
- **Approvers:** Maor, with peer review.

#### OD-12. Research Identifier

- **Status:** Open. The contracts carry a `participant_id` and a `participant_code`. The research source also names a research identifier.
- **Recommendation:** Decide whether the Research Identifier is the Participant Identifier or a separate human-readable label. Keep it separate from the Participant Code, so that a code can change in a later release without changing the research identity.
- **Rationale:** Research data must keep one identifier across exports, while entry codes may need to rotate.
- **Approvers:** Maor. Yehli, if the listing contract changes.

#### OD-13. Retry safety of researcher actions

- **Status:** Open. Only bulk creation has a stated rule. Related to `shared-conventions` open decision 3.
- **Recommendation:** Criterion 6.12 covers repeating the assignment of the same unlocked path. Protect individual creation against duplicate records with a Request Identifier. Treat repeating an action whose result already holds (assigning the same path, removing an absent assignment, cancelling a cancelled participant) as a success that returns the current state.
- **Rationale:** `research-guardrails.md` requires protection from duplicates on retry. An unintended extra record is a smaller harm than a submission duplicate, but it makes counts uncertain.
- **Approvers:** Maor, with peer review. Yehli for the shared mechanism.

#### OD-14. Release scope for Full V1 additions

- **Status:** Open. Cancellation and bulk creation are not in `docs/release-scope.md`. Yehli's PR 8 review recommends deferring both (`docs/open-decisions.md`, XD-12).
- **Recommendation:** Treat both as optional Full V1 proposals. Neither blocks Minimum V1. Update the release scope in a coordinated change if approved.
- **Rationale:** `release-scope.md` says to deliver the minimum working path before optional features.
- **Approvers:** Maor and Yehli.

#### OD-15. Researcher access control in V1

- **Status:** Follows Spec 01, D6: no login in V1 and a distinct researcher route area. Joint approval proposed in `docs/decisions.md`, DEC-001 (DG-04). It takes effect on merge under the verbal approval exception documented in PR #20.
- **Recommendation:** Follow Spec 01, D6, and list the lack of authorization in the V1 known-gaps list (`docs/open-decisions.md`, XD-13). Add protection against code guessing before any real participant (OD-5).
- **Rationale:** `tech.md` requires server-side authorization appropriate to the release. `release-scope.md` defers production authentication.
- **Approvers:** Maor and Yehli (shared infrastructure and routing).

#### OD-16. History of assignment changes

- **Status:** Open. Not covered by the agreed behavior.
- **Recommendation:** Record each change of assignment, each removal and the cancellation with a server timestamp, even when the current assignment replaces the previous one.
- **Rationale:** Corrections of an allocation are research-relevant. The guardrails ask for sufficient linkage between participant, path and condition.
- **Approvers:** Maor, with mandatory peer review. Research supervisors if the protocol requires an audit trail.

### Implementation Decisions Deferred to Design

These need peer review but no further approval before design: code length and generation method, identifier types, concurrency controls for the lock and for researcher actions, the Request Identifier mechanism, storage and the unit of work shared with Experiments, definition versioning, detection of a Stale Warning, the maximum batch size, error names and HTTP status mapping, endpoint and DTO field names, and screen layout. Identifier type and the shared transaction also appear in `shared-conventions` as open decisions 1 and 2 and must be settled before the shared foundation work.

## Research and Source Traceability

FR and NFR identifiers are those of the submitted research document. Section citations and coverage statements come from the developer's description of those documents. They were not re-read when this draft was prepared (see Verification Status below), so peer review should confirm them.

| Requirements | Research capability | Source | V1 coverage |
| --- | --- | --- | --- |
| 1, 2, 10, 11 | Entry by code without an account (FR-02). Research identifier and unique code (FR-15). | Submitted document 2.3.3, 2.4, 2.5.1, 2.10.1 | Entry and codes are covered. Global uniqueness of the code is an additional choice. The research identifier is open (OD-12). |
| 4 to 9, 12 | Manual path assignment and correction before the lock (FR-16). Group assignment (FR-05). | Submitted document 2.3.3, 2.10.1. Extended draft 2.3(a), 3.3 | Manual assignment, reassignment and unassignment. Group assignment is deferred with group definitions. |
| 13 | Participation states (FR-17). Targets and imbalance warnings (FR-18). | Submitted document 2.3.3, 2.10.1 | Partial coverage across Specs 02, 03 and 05. The research states are unassigned, assigned but not started, in progress, completed, incomplete and cancelled. Targets and warnings are V2. |
| 6, 10, 11, 15 | Execution-path progression (FR-19), execution-time measurement (FR-28) and data traceability (FR-32) | Submitted document 2.3.3, 2.10.1 | Participants preserves the assignment context. Runtime records execution, timing and completion. Assigned AI access and actual use remain distinct. |
| 9, Deferred Scope | Consent (FR-20), withdrawal (FR-26) and recovery (FR-31) | Submitted document 2.10.1 | Academic V2 items. Spec 03 proposes some earlier extensions. Not covered here. |
| 6, 8, 9, 11, 12 | Allocation actually used must be preserved | Research protocol (counterbalancing and task order) | Assignment, Definition Reference and lock. Sample sizes and task names in the protocol are examples. |
| 10, 14, 15, 16 | NFR-02, NFR-04, NFR-09 to NFR-11 and NFR-17 to NFR-20 | Submitted document | Server-side checks, limited data exposure, durable saved state, retry safety, valid relationships, Hebrew RTL, keyboard access and actionable messages are applied. V1 does not establish full compliance. |
| 14, 15, 16 | Hebrew accessible interface, privacy, module boundaries | Repository: `ui-ux-guidelines.md`, `research-guardrails.md`, `structure.md`, `tech.md`, `docs/release-scope.md` | As specified. |

Source documents:

- [Submitted literature review and research plan](https://docs.google.com/document/d/18ZaAVA6_HQRMBGYXsH_HMAMuZvjaZc_TF_hP1S2en6k/edit), sections 2.3.3, 2.4, 2.5.1 and 2.10.1. V1 provides basic coverage only.
- [Extended planning draft](https://docs.google.com/document/d/1gTI_1iPGR83H8NAHPTfr0rQYwz9cHD5L6GELOgia3WQ/edit), sections 2.3(a) and 3.3, which explain manual allocation and later corrections.
- [Research protocol](https://docs.google.com/document/d/1n4kTdmb1PyIYDz2f5mcpGSJffrZ2f7SX88iaIGGWAPc/edit), on counterbalancing and task order.
- [V1 scope, responsibilities and development method](https://docs.google.com/document/d/1Z3KU7QbZ99jTNlQ6EQYIvfEQdB2T5QQeGSbRWC74BO4/edit). The later work split places Participants with Maor. The academic document's earlier proposed split differs. `docs/release-scope.md` still labels the lead assignment as pending Yehli's confirmation.
- Repository: `AGENTS.md`, `.kiro/steering/`, `docs/release-scope.md`, `contracts/README.md`, `contracts/participant-entry-and-assignment.md`, `contracts/experiment-definition-access.md`, `contracts/shared-conventions.md`, `contracts/runtime-results-access.md`, `contracts/runtime-activity-context.md`, Spec 01 and Spec 03 requirements.
- Spec 04 and Spec 05 requirements, merged to `main` as provisional baselines (PR 5 and PR 9).
- Reviews of Specs 01 and 03 on GitHub: [Spec 01, PR 7](https://github.com/maorliv/ai-digital-divide-research/pull/7) and [Spec 03, PR 4](https://github.com/maorliv/ai-digital-divide-research/pull/4).
- Yehli's reviews of [Spec 01](https://github.com/maorliv/ai-digital-divide-research/pull/7#pullrequestreview-6425622896) and [Spec 02](https://github.com/maorliv/ai-digital-divide-research/pull/8#pullrequestreview-6426217509).

### Verification Status

- The Google documents and the GitHub pull request pages could not be retrieved while the first draft was prepared (authentication was required or the page was not found). The section and FR citations are unverified here.
- Specs 01, 03, 04 and 05 were read from the repository on `main` at `c3c0354` for the alignment revision. Merge alone grants no approval. `docs/integration-plan.md` does not exist yet.
- Cross-spec assumptions in this document are baselines and alignment proposals, not joint approvals. Where an Agreed contract covers an item, the contract prevails.
