# Requirements Document

## Introduction

**Status:** Provisional. Revised 2026-12-19 after review decisions and again for the cross-spec alignment PR. [Yehli approved this provisional baseline in the PR 7 review](https://github.com/maorliv/ai-digital-divide-research/pull/7#pullrequestreview-6425622896), and supported the first-assignment freeze and a common free-text answer editor owned by Runtime. That review does not approve the shared-contract items. The matching contract text is drafted as provisional in the alignment PR under a one-time joint exception for that PR, and the contracts were Provisional then. They are now `Agreed` (2026-12-22, Maor and Yehli), and the items below that they carry are settled by them. Other items marked "joint approval" are not settled until both developers approve them. Items marked "Maor-approved" are decided for Spec 01 but still go through normal peer review.

This document specifies Spec 01, Experiments, for release V1 (an initial end-to-end prototype using synthetic data only). The Experiments module owns experiment definitions: experiments, tasks, task variants, conditions, execution paths and their ordered activities. It lets a researcher configure a study without code changes, and it provides read-only definition data to the Participants, Runtime and Monitoring modules through the `experiment-definition-access` contract.

The study compares how access to an LLM chat affects task performance among young adults in marginalized situations and young adults from the general population. Participants perform comparable versions of everyday tasks under different AI-access conditions. Study-specific scenarios, population sizes and task orders are therefore configuration data and are not hardcoded.

V1 scope, in short: a researcher creates, lists, views and edits experiment definitions and builds several linear paths by hand (including counterbalanced orders). The module reports whether each path may be assigned. The first successful participant assignment freezes that experiment's definition. Everything else from the research requirements is under Deferred Scope.

Other modules are only referenced: assignment belongs to Participants, the participant experience (including free-text answer entry), timing and progression belong to Runtime, mock chat responses and chat behavior belong to AI Interaction, and result reading belongs to Monitoring.

How to read this document:

- Acceptance criteria are numbered N.M, where N is the requirement and M the criterion.
- Open Decisions (D1 to D14) are grouped into research, cross-module contract and design decisions. Potential Contract Gaps (G1 to G8) are listed after them. This spec changes no steering document and no release scope. The contract text for the gaps was drafted in the alignment PR and is now part of the Agreed contracts (2026-12-22). Unresolved cross-spec decisions are consolidated in `docs/open-decisions.md`.
- Mechanisms (storage, versioning, endpoints, DTO field names) belong to design. Names that appear here (error names, reason codes, the assignment commit operation) are logical, as in the contracts, and code and OpenAPI become authoritative once they exist.

## Glossary

| Term | Definition |
| --- | --- |
| Experiments Module | The backend module `experiments` together with its researcher-facing frontend feature. It owns the entities in this glossary. |
| Researcher Interface | The Hebrew right-to-left web screens of the Experiments Module used by a Researcher. |
| Experiments Service Interface | The typed service functions through which other modules use the Experiments Module. It returns DTOs, never persistence objects. |
| Researcher | A user who configures experiments. |
| Experiment | A configured study. It contains tasks, task variants, conditions and execution paths. |
| Task | A research activity type (for example comparing cellular plans), belonging to exactly one experiment. It has a name and an optional Task Description. It is not a development task. |
| Task Description | Optional researcher-facing text that describes a Task. It is never part of Variant Content and is never shown to participants. |
| Task Variant | A specific version of a task, belonging to exactly one task. It holds all participant-facing content of that task version. |
| Variant Content | Participant instructions, a scenario and content specific to the task type. For `plain_text`, the scenario and source materials are optional. For `mobile_plan`, the scenario and two offers are required for assignability (19.2–19.3). |
| Condition | An experimental condition applied to an activity. In V1 it is either AI access or no AI access and carries an `ai_access_allowed` flag. |
| Activity | One step of one Execution Path. It refers to at most one Task Variant and one Condition while a Draft, and has a position. Its `activity_id` is not shared with any other path. |
| Execution Path | A linear, ordered sequence of Activities. A Researcher may define several per Experiment. |
| Draft | Definition content saved while incomplete. A blank name is not a Draft state and is rejected under criterion 1.3. Missing required Variant Content (6.8, 19.3) or a missing variant or Condition selection for an activity makes a definition incomplete. Missing optional content does not. An incomplete definition is not invalid. |
| Invalid Reference | A reference to an entity that does not exist or belongs to a different experiment. It is invalid, not merely incomplete. |
| Validation Error | A rejection of a request because its input breaks a field rule (blank name, duplicate name, text over its maximum length, Invalid Reference). It identifies the field and the rule broken, uses the standard FastAPI `detail`/422 shape and changes nothing. |
| Read-Only Rejection | A rejection of a change request because the target experiment is a Frozen Experiment. It is a different error from a Validation Error and changes nothing. |
| Assignable | A path state in which the Experiments Module reports that Participants may assign it, as defined in Requirement 9. |
| Reason Code | A machine-readable code that states why a path is not Assignable. |
| Assignability Result | The result of an assignability check, returned to the Participants Module. It carries the experiment identifier for an Assignable path and one Reason Code otherwise, and never a Definition Reference. It never raises an error for a known path that is not Assignable. |
| Validation Report | The complete list of issues of one path, each with a Reason Code and, for activity-level issues, the affected Activity. It is shown to the Researcher. |
| Assignment Commit | The write operation (`commit_assignment`) of the Experiments Service Interface that the Participants Module calls in the same unit of work as storing an assignment (recommendation D1). It takes the expected experiment, the path and, while the experiment is not frozen, the Assignment Confirmation. It returns the authoritative Definition Reference that is stored with the assignment. |
| Assignment Confirmation | Opaque evidence of the entire definition state a Researcher was shown before the First Assignment. It covers every path, task, variant and Condition of the experiment. It is not a Definition Reference and is never stored with an assignment. |
| Assignment Preview | A read-only result for the Participants Module: whether the experiment exists and is a Frozen Experiment, every issue of every path, and the Assignment Confirmation (Requirement 18). |
| First Assignment | The first assignment of any participant to any path of an Experiment that is successfully persisted. |
| Frozen Experiment | An Experiment whose definition became read-only because of its First Assignment. Only that experiment is affected. |
| Definition Reference | An opaque reference issued by the Experiments Module that identifies the definition state a participant was assigned. Consumers store it unchanged and pass it back. The authoritative one is returned by the Assignment Commit. |
| Participants Module | The module that creates participants and assignments and calls the Experiments Service Interface for assignability and Assignment Commit. |
| Runtime Module | The module that presents activities and records submissions, timing and progress. |
| Monitoring Module | The module that reads collected results and uses display labels. |
| AI Interaction Module | The module that owns the mock chat and its responses in Full V1. |
| Synthetic Data | Invented demonstration data. V1 contains no real participant data. |

## Requirements

### Requirement 1: Experiment creation and draft saving

**User Story:** As a Researcher, I want to create an experiment and save it before it is complete, so that I can build a study configuration over several sessions.

#### Acceptance Criteria

1.1 WHEN a Researcher submits a new experiment with a non-blank name, THE Experiments Module SHALL persist the experiment and return its identifier.

1.2 WHEN a Researcher saves an experiment whose definition is incomplete, THE Experiments Module SHALL persist it as a Draft.

1.3 IF a Researcher submits an experiment, task, task variant or path with a blank or whitespace-only name, THEN THE Experiments Module SHALL reject the request with a Validation Error that identifies the name field.

1.4 THE Experiments Module SHALL NOT provide experiment duplication or experiment deletion in V1.

1.5 THE Experiments Module SHALL keep experiment definitions separate from recorded execution data.

### Requirement 2: Experiment listing and viewing

**User Story:** As a Researcher, I want to list and view experiments, so that I can find a study and inspect its full configuration.

#### Acceptance Criteria

2.1 WHEN a Researcher requests the experiment list, THE Experiments Module SHALL return every experiment with its identifier, its name and whether it is a Frozen Experiment.

2.2 WHEN a Researcher requests the experiment list and no experiment exists, THE Experiments Module SHALL return an empty list.

2.3 WHEN a Researcher opens an experiment, THE Experiments Module SHALL return its tasks, task variants, conditions and paths, with each path's activities in position order.

2.4 WHEN a Researcher opens an experiment, THE Experiments Module SHALL return the Validation Report of each path.

2.5 IF a Researcher requests an experiment that does not exist, THEN THE Experiments Module SHALL return a not-found error.

### Requirement 3: Editing before freeze

**User Story:** As a Researcher, I want to edit an experiment until participants are assigned to it, so that I can refine the configuration before data collection.

#### Acceptance Criteria

3.1 WHILE an experiment is not a Frozen Experiment, THE Experiments Module SHALL accept valid edits to its name, tasks, task variants, paths and activities.

3.2 WHEN a Researcher saves a valid edit, THE Experiments Module SHALL persist it and return the updated definition.

3.3 WHILE an experiment is not a Frozen Experiment, THE Experiments Module SHALL accept a valid edit that makes a previously Assignable path not Assignable.

### Requirement 4: Atomic assignment commit and freeze

**User Story:** As a Researcher, I want an experiment's definition to freeze exactly when a participant is successfully assigned, so that collected data keeps the meaning it had and a failed assignment never blocks further editing.

#### Acceptance Criteria

4.1 WHEN the Participants Module requests an Assignment Commit for a path, THE Experiments Module SHALL re-evaluate the assignability of that path against the current stored definition.

4.2 IF the path is not Assignable at an Assignment Commit, THEN THE Experiments Module SHALL reject the commit with the single Reason Code defined in Requirement 9 and SHALL leave the experiment in the frozen or editable state it had before the request.

4.3 WHEN the path is Assignable at an Assignment Commit, THE Experiments Module SHALL return the experiment identifier and the authoritative Definition Reference, which the Participants Module stores with the assignment, and SHALL make the experiment a Frozen Experiment, in the same unit of work as the assignment that the Participants Module persists.

4.4 IF the Participants Module does not persist the assignment after requesting an Assignment Commit, THEN THE Experiments Module SHALL leave the experiment in the frozen or editable state it had before the request.

4.5 WHILE an experiment is a Frozen Experiment, WHEN the Participants Module requests an Assignment Commit for any of its paths, THE Experiments Module SHALL re-evaluate assignability and, if the path is Assignable, SHALL return a Definition Reference under which reads return the same content as under every earlier reference of that experiment.

4.6 WHILE an experiment is a Frozen Experiment, IF a request creates, modifies or removes any content of that experiment, THEN THE Experiments Module SHALL reject it with a Read-Only Rejection and leave the definition unchanged.

4.7 WHILE an experiment is a Frozen Experiment, THE Experiments Module SHALL continue to accept edits to other experiments that are not Frozen Experiments and the creation of new experiments.

4.8 THE Experiments Module SHALL return identical content for every read made under a Definition Reference of the same experiment.

4.9 THE Experiments Module SHALL enforce the Frozen Experiment state on the server, independently of the Researcher Interface.

4.10 IF a definition edit and an Assignment Commit of the same experiment are processed concurrently, THEN THE Experiments Module SHALL produce one consistent outcome in which content returned under the issued Definition Reference equals the content evaluated at the Assignment Commit.

4.11 WHILE an experiment is a Frozen Experiment, THE Experiments Module SHALL continue to evaluate the Assignability Result of its paths, so that Participants can change an assignment before Runtime locks it.

4.12 THE Experiments Module SHALL NOT provide a way to return a Frozen Experiment to an editable state in V1.

4.13 IF the path of an Assignment Commit does not exist, or belongs to an experiment other than the expected experiment named in the request, THEN THE Experiments Module SHALL reject the commit and SHALL leave the experiment in the frozen or editable state it had before the request.

4.14 WHILE an experiment is not a Frozen Experiment, WHEN the Participants Module requests an Assignment Commit, THE Experiments Module SHALL require an Assignment Confirmation that equals the confirmation of the entire current definition, including paths other than the requested path, and IF it is missing or does not match, THEN THE Experiments Module SHALL reject the commit with a named rejection, SHALL NOT freeze the experiment and SHALL NOT issue a Definition Reference.

4.15 WHILE an experiment is a Frozen Experiment, WHEN an Assignment Commit supplies an Assignment Confirmation that equals the confirmation of the frozen content, THE Experiments Module SHALL re-evaluate assignability and, if the path is Assignable, SHALL proceed under criterion 4.5. IF the supplied confirmation differs from the frozen content, THEN THE Experiments Module SHALL reject the commit as stale. IF none is supplied, THEN THE Experiments Module SHALL proceed under criterion 4.5.

4.16 THE Experiments Module SHALL NOT accept an Assignment Confirmation as a Definition Reference in any read operation, and SHALL NOT return a Definition Reference as a confirmation.

4.17 WHEN the same Assignment Commit is repeated for an unchanged experiment, for example after a lost response, THE Experiments Module SHALL return a Definition Reference under which reads return the same content, as criteria 4.5 and 4.8 require.

### Requirement 5: Task management

**User Story:** As a Researcher, I want to define tasks as activity types, so that I can describe the kinds of activities participants perform without mixing in version-specific content.

#### Acceptance Criteria

5.1 WHEN a Researcher creates a task with a non-blank name and an optional Task Description in an experiment that is not a Frozen Experiment, THE Experiments Module SHALL persist the task as belonging to that experiment.

5.2 WHEN a Researcher edits a task of an experiment that is not a Frozen Experiment, THE Experiments Module SHALL persist the change.

5.3 THE Experiments Module SHALL associate every task with exactly one experiment.

5.4 THE Experiments Module SHALL hold participant-facing content only in Task Variants, and SHALL NOT return a Task Description as part of Variant Content.

5.5 IF a task name equals the name of another task of the same experiment after trimming surrounding whitespace and ignoring letter case, THEN THE Experiments Module SHALL reject the request with a Validation Error that identifies the name field.

5.6 THE Experiments Module SHALL accept any task name and content that satisfies input validation, without application logic that depends on a specific study scenario.

### Requirement 6: Task variant management

**User Story:** As a Researcher, I want to define several variants of a task with their own text content, so that comparable versions of a task can be used in different paths without code changes.

#### Acceptance Criteria

6.1 WHEN a Researcher creates a task variant with a non-blank name for a task of an experiment that is not a Frozen Experiment, THE Experiments Module SHALL persist its Variant Content according to the task type (13.5, 19.2).

6.2 WHEN a Researcher edits a task variant of an experiment that is not a Frozen Experiment, THE Experiments Module SHALL persist the change.

6.3 THE Experiments Module SHALL allow several task variants for one task.

6.4 THE Experiments Module SHALL associate every task variant with exactly one task.

6.5 THE Experiments Module SHALL store Variant Content without any Condition attribute, so that a variant's content is independent of the AI-access condition assigned to it.

6.6 THE Experiments Module SHALL store and return each text field of Variant Content as plain text exactly as entered, including line breaks and Hebrew and mixed-direction text.

6.7 THE Experiments Module SHALL NOT store a response type, file-upload setting or time limit for a task variant in V1.

6.8 IF a task variant has blank participant instructions or fails the `mobile_plan` completeness rule in 19.3, THEN THE Experiments Module SHALL accept it as a Draft and SHALL include it as incomplete variant content in the Validation Report of every path that uses it.

6.9 IF a task variant name equals the name of another variant of the same task after trimming surrounding whitespace and ignoring letter case, THEN THE Experiments Module SHALL reject the request with a Validation Error that identifies the name field.

6.10 THE Experiments Module SHALL accept the same variant name in different tasks.

6.11 THE Experiments Module SHALL NOT treat a missing Task Description or other optional fields as an issue of a task variant or of a path that uses it. For `plain_text`, scenario and source materials are optional. For `mobile_plan`, a scenario is required for assignability (19.3) and source materials do not apply.

### Requirement 7: AI-access conditions

**User Story:** As a Researcher, I want AI access to be a condition I choose for each activity, so that the same task content can be used with and without AI.

#### Acceptance Criteria

7.1 THE Experiments Module SHALL provide every experiment with an AI-access Condition and a no-AI-access Condition, each with an identifier, a Hebrew display name and an `ai_access_allowed` value (true for AI access, false for no AI access).

7.2 THE Experiments Module SHALL derive the `ai_access_allowed` value of an activity only from the Condition that the activity refers to.

7.3 THE Experiments Module SHALL NOT store mock chat responses, prepared prompts, model names or model parameters.

7.4 THE Experiments Module SHALL NOT call the AI Interaction Module.

### Requirement 8: Path construction

**User Story:** As a Researcher, I want to build several linear paths by hand, so that I can counterbalance task order and conditions across participant groups.

#### Acceptance Criteria

8.1 WHEN a Researcher creates a path with a non-blank name in an experiment that is not a Frozen Experiment, THE Experiments Module SHALL persist an empty linear path.

8.2 IF a path name equals the name of another path of the same experiment after trimming surrounding whitespace and ignoring letter case, THEN THE Experiments Module SHALL reject the request with a Validation Error that identifies the name field.

8.3 WHEN a Researcher adds an activity to a path, THE Experiments Module SHALL persist it with a new `activity_id` and a position within that path, with the task variant and the Condition either selected or not yet selected.

8.4 WHEN a Researcher selects a task variant or a Condition for an activity, THE Experiments Module SHALL persist the selection as that activity's reference.

8.5 WHEN a Researcher removes an activity from a path, THE Experiments Module SHALL remove it, keep the `activity_id` of the remaining activities unchanged and keep their positions consecutive.

8.6 WHEN a Researcher reorders the activities of a path, THE Experiments Module SHALL persist the new order and keep every `activity_id` unchanged.

8.7 THE Experiments Module SHALL issue each `activity_id` for one step of one path only.

8.8 IF a request selects a task variant or Condition that does not exist or belongs to a different experiment than the path, THEN THE Experiments Module SHALL reject it with a Validation Error and persist nothing.

8.9 THE Experiments Module SHALL allow one task variant to be used by several paths, and several times within one path, with any Condition.

8.10 THE Experiments Module SHALL NOT generate, balance or randomize paths automatically.

8.11 THE Experiments Module SHALL support only task activities in V1.

### Requirement 9: Path assignability for Participants

**User Story:** As the Participants Module, I want a single clear answer on whether a path may be assigned, so that no participant is given a path that cannot be executed.

#### Acceptance Criteria

9.1 WHEN the Participants Module requests the assignability of a path, THE Experiments Module SHALL evaluate the current stored state of that path and return an Assignability Result that states whether the path is Assignable.

9.2 WHEN a path is Assignable, THE Experiments Module SHALL return in the Assignability Result the experiment identifier and SHALL NOT return a Definition Reference, because the path may still be edited and the only authoritative reference is the one returned by the Assignment Commit (criterion 4.3).

9.3 WHEN a path is not Assignable, THE Experiments Module SHALL return exactly one Reason Code in the Assignability Result and SHALL NOT raise an error.

9.4 WHEN a path is not Assignable, THE Experiments Module SHALL select the returned Reason Code as the applicable code that ranks first in this fixed precedence: `PATH_HAS_NO_ACTIVITIES`, `REFERENCE_INVALID`, `ACTIVITY_VARIANT_NOT_SELECTED`, `ACTIVITY_CONDITION_NOT_SELECTED`, `VARIANT_CONTENT_INCOMPLETE`.

9.5 IF a path has no activities, THEN THE Experiments Module SHALL treat the code `PATH_HAS_NO_ACTIVITIES` as applicable to the path.

9.6 IF an activity of a path has no task variant selected, THEN THE Experiments Module SHALL treat the code `ACTIVITY_VARIANT_NOT_SELECTED` as applicable to the path.

9.7 IF an activity of a path has no Condition selected, THEN THE Experiments Module SHALL treat the code `ACTIVITY_CONDITION_NOT_SELECTED` as applicable to the path.

9.8 IF an activity of a path holds an Invalid Reference, THEN THE Experiments Module SHALL treat the code `REFERENCE_INVALID` as applicable to the path.

9.9 IF a task variant used by a path is incomplete under 6.8 or 19.3, THEN THE Experiments Module SHALL treat the code `VARIANT_CONTENT_INCOMPLETE` as applicable to the path.

9.10 WHEN the same stored path state is evaluated repeatedly, THE Experiments Module SHALL return the same Reason Code each time.

9.11 IF the requested path does not exist, THEN THE Experiments Module SHALL raise a path-not-found error.

9.12 WHILE one path of an experiment is not Assignable, THE Experiments Module SHALL still report any other path of that experiment that meets the criteria above as Assignable.

9.13 THE Experiments Module SHALL NOT require a separate publish step before a path can be Assignable.

9.14 THE Experiments Module SHALL evaluate assignability without changing stored definition data.

9.15 IF the Experiments Module cannot establish one consistent state of the experiment for an assignability check, THEN it SHALL raise a retryable busy error, SHALL return no Assignability Result and SHALL NOT report the path as Assignable or as not Assignable (`experiment-definition-access.md`, failure cases, and Spec 01 U-21).

### Requirement 10: Path validation report for the Researcher

**User Story:** As a Researcher, I want to see every problem of a path and which activities are affected, so that I can fix a path in one pass.

#### Acceptance Criteria

10.1 WHEN a Researcher opens a path, THE Experiments Module SHALL return the Validation Report of that path listing every issue, each with its Reason Code.

10.2 WHEN an issue concerns an activity, THE Experiments Module SHALL include in the Validation Report the `activity_id` and the position of every affected activity.

10.3 THE Experiments Module SHALL derive the Validation Report and the Assignability Result from the same rules, so that a path is Assignable if and only if its Validation Report is empty.

10.4 WHEN a path has several issues, THE Experiments Module SHALL list all of them in the Validation Report, while the Assignability Result carries only the Reason Code selected under criterion 9.4.

### Requirement 11: Definition reference

**User Story:** As a Researcher, I want each participant's configuration to be fixed at assignment, so that later reads reflect what the participant experienced.

#### Acceptance Criteria

11.1 THE Experiments Module SHALL issue each Definition Reference as an opaque value of the identifier type shared across modules.

11.2 THE Experiments Module SHALL treat the Definition Reference returned by an Assignment Commit as the authoritative reference stored with the assignment, and SHALL accept it in every read operation.

11.3 WHEN a read operation receives a Definition Reference, THE Experiments Module SHALL return the definition as it was under that reference.

11.4 IF a Definition Reference is not recognized for the requested path or task variant, THEN THE Experiments Module SHALL raise a definition-reference-not-found error.

11.5 THE Experiments Module SHALL return the same results for repeated reads under the same Definition Reference.

### Requirement 12: Execution path access for consumers

**User Story:** As the Runtime Module, I want the ordered activities of a path as they were at assignment, so that I can execute the participant's path under the assigned conditions; as the Monitoring Module, I want the same order, so that I can show results in the original activity order.

#### Acceptance Criteria

12.1 WHEN a consumer module that the contract permits requests the execution path for a path identifier and a Definition Reference, THE Experiments Module SHALL return the experiment identifier and the path's activities. The Monitoring Module is such a consumer (`experiment-definition-access.md`, Agreed 2026-12-22, and D11).

12.2 THE Experiments Module SHALL return, for each activity, its `activity_id`, position, task identifier, task variant identifier, Condition identifier and `ai_access_allowed` value.

12.3 THE Experiments Module SHALL return the activities in ascending position order.

12.4 IF the requested path does not exist, THEN THE Experiments Module SHALL raise a path-not-found error.

12.5 IF the path does not belong to the definition identified by the Definition Reference, THEN THE Experiments Module SHALL raise a definition-reference-not-found error.

12.6 THE Experiments Module SHALL return DTOs and no persistence objects.

### Requirement 13: Task variant content access for Runtime

**User Story:** As the Runtime Module, I want the participant-facing content of a task variant, so that I can present the task the participant must perform.

#### Acceptance Criteria

13.1 WHEN the Runtime Module requests task variant content for a task variant identifier and a Definition Reference, THE Experiments Module SHALL return the Variant Content as it was under that reference.

13.2 THE Experiments Module SHALL NOT include Condition information or a Task Description in the returned Variant Content.

13.3 IF the task variant is not part of the referenced definition, THEN THE Experiments Module SHALL raise a task-variant-not-found error.

13.4 IF a Definition Reference is not recognized for the requested task variant, THEN THE Experiments Module SHALL raise a definition-reference-not-found error.

13.5 THE Experiments Module SHALL return participant instructions and content identified by `task_type` and `schema_version`. For `plain_text`, it SHALL return the scenario and source materials when provided. For `mobile_plan`, it SHALL return the required scenario and the two offers defined in 19.2. The Experiments Module SHALL NOT return a researcher-facing description, an answer type, a time limit or a model setting. Runtime therefore provides one editable free-text answer entry for every variant.

### Requirement 14: Display labels for Monitoring

**User Story:** As the Monitoring Module, I want display names for definition entities, so that I can show results in readable form.

#### Acceptance Criteria

14.1 WHEN the Monitoring Module requests display labels for a set of experiment, task, task variant, Condition and path identifiers, THE Experiments Module SHALL return the display name of each known identifier keyed by identifier.

14.2 THE Experiments Module SHALL omit unknown identifiers from the labels result and SHALL NOT raise an error for them.

14.3 WHERE a Definition Reference is supplied with a labels request, THE Experiments Module SHALL return labels as they were under that reference.

14.4 THE Experiments Module SHALL return only display names in a labels result.

### Requirement 15: Module boundary

**User Story:** As a developer, I want the module boundary respected, so that the Experiments Module can evolve independently and consumers cannot corrupt the definition.

#### Acceptance Criteria

15.1 THE Experiments Module SHALL expose definition data to other modules only through the Experiments Service Interface.

15.2 THE Experiments Module SHALL NOT read or write tables owned by another module.

15.3 THE Experiments Module SHALL NOT depend on the service interface of any other module in V1.

15.4 THE Experiments Module SHALL NOT expose a cross-module operation that modifies definition data, other than the Assignment Commit once jointly approved.

### Requirement 16: Researcher interface

**User Story:** As a Researcher, I want a Hebrew, accessible interface for managing experiments, so that I can configure a study without technical help.

#### Acceptance Criteria

16.1 THE Researcher Interface SHALL present all labels, messages and validation errors in Hebrew with a right-to-left layout.

16.2 THE Researcher Interface SHALL provide screens to create, list, view and edit experiments, tasks, task variants, paths and activities.

16.3 WHEN a path is not Assignable, THE Researcher Interface SHALL show every issue of its Validation Report as a Hebrew message defined for the Reason Code, together with the position of each affected activity.

16.4 THE Researcher Interface SHALL provide a keyboard-operable way to add, remove and reorder activities that does not depend on dragging.

16.5 WHEN the server rejects a request, THE Researcher Interface SHALL show a Hebrew message that names the rejected field for a Validation Error, or states that the experiment is read-only for a Read-Only Rejection, through the shared error-handling mechanism.

16.6 IF saving fails, THEN THE Researcher Interface SHALL keep the entered data on screen.

16.7 THE Researcher Interface SHALL render each text field of Variant Content as plain text with line breaks preserved.

16.8 WHILE an experiment is a Frozen Experiment, THE Researcher Interface SHALL show that its definition is read-only and SHALL NOT offer editing controls for it.

### Requirement 17: Data handling and validation

**User Story:** As a research lead, I want definition data handled safely, so that synthetic V1 data is consistent and no sensitive content leaks.

#### Acceptance Criteria

17.1 THE Experiments Module SHALL validate all inputs on the server, including required names, field types and a maximum length for every text field, accepting text of exactly the maximum length and rejecting longer text with a Validation Error.

17.2 IF a multi-step change to a path (including reordering) fails part way, THEN THE Experiments Module SHALL leave the stored path as it was before the change.

17.3 THE Experiments Module SHALL record creation and last-modification times of definition entities as timezone-aware UTC timestamps, using an injectable clock.

17.4 THE Experiments Module SHALL NOT write Variant Content or other researcher-entered text into operational logs.

17.5 THE Experiments Module SHALL NOT store participant identifiers or participant-generated content.

17.6 THE Experiments Module SHALL provide Synthetic Data example definitions through the shared seed mechanism for demonstration and tests.

### Requirement 18: Assignment preview for Participants

**User Story:** As the Participants Module, I want one read that gives the server-side facts a researcher needs before assigning, so that the freeze warning and the Assignment Commit rest on the stored definition.

#### Acceptance Criteria

18.1 WHEN the Participants Module requests the Assignment Preview of an experiment, THE Experiments Module SHALL return the experiment identifier, whether it is a Frozen Experiment, the Assignment Confirmation of its entire current definition and, for every path in a deterministic order (creation time, then identifier), the path identifier, the path name, whether it is Assignable and every issue of that path with its Reason Code and the `activity_id` and position of each affected activity. All of these values SHALL describe one consistent state of the experiment, covering both its definition content and its frozen state. IF the Experiments Module cannot establish such a state, THEN it SHALL return a retryable busy error and no preview data (alignment edit, Spec 02 DD-2, Spec 01 U-4 and U-21).

18.2 IF the experiment does not exist, THEN THE Experiments Module SHALL raise an experiment-not-found error.

18.3 THE Experiments Module SHALL evaluate the Assignment Preview without changing stored definition data, SHALL NOT make the experiment a Frozen Experiment and SHALL NOT return a Definition Reference.

18.4 THE Experiments Module SHALL change the Assignment Confirmation whenever any content of the experiment changes, including content of a path other than the one a Researcher selected.

18.5 THE Experiments Module SHALL derive the issues of the Assignment Preview from the same rules as the Validation Report (criterion 10.3).

18.6 WHERE the data of criteria 2.1, 2.3 and 2.4 suffices for a display other than the Freeze Warning, a design MAY reuse it. The Assignment Preview remains the only source of the Freeze Warning (frozen indication, path names, issues), of the Assignment Confirmation and of the existence check for the Participants Module (alignment edit: Spec 02 criterion 4.9).

### Requirement 19: Interactive mobile-plan task type (mandatory Full V1)

**Status:** Mandatory Full V1 deliverable, a working engineering decision by Maor, recorded in `docs/release-scope.md`. The typed-content interface is carried by the Agreed contract (2026-12-22). Content limits, the completeness rule and the form design are in the Design (U-5 to U-9, U-15). Concrete stimulus text needs research approval before real use.

**User Story:** As a Researcher, I want to configure a task of two competing mobile-plan offers with their details, so that participants see a realistic comparison task.

#### Acceptance Criteria

19.1 THE Experiments Module SHALL support a task type `mobile_plan` beside `plain_text`, fixed when the task is created. The type SHALL fix the structure of its variants and SHALL NOT fix their content (criterion 5.6).

19.2 THE Experiments Module SHALL store the Variant Content of a `mobile_plan` variant as exactly two offers, each with company, plan name, advertised price, data allowance, optional marketing text and details for four fixed tabs (plan details, domestic browsing, clarifications, countries), and SHALL return it through `get_task_variant_content` as typed content with `task_type` and `schema_version`.

19.3 THE Experiments Module SHALL report a `mobile_plan` variant as incomplete (`VARIANT_CONTENT_INCOMPLETE`) while its instructions, scenario, two offers or the required fields of an offer are blank, and SHALL still save it as a draft.

19.4 THE Researcher Interface SHALL provide a dedicated form to configure the offers and their details in Hebrew right-to-left layout.

19.5 THE Experiments Module SHALL reject unknown keys in typed content, so that no tracking or hidden field can be stored.

## Edge Cases

Each edge case is covered by the listed acceptance criteria.

| # | Edge case | Expected behavior | Criteria |
| --- | --- | --- | --- |
| E1 | Name contains only whitespace | Rejected with a field-specific Validation Error | 1.3 |
| E2 | Experiment saved with no tasks, variants or paths | Saved as a Draft; listed and viewable | 1.2, 2.3 |
| E3 | Path uses a variant whose instructions are blank | Path saved; not Assignable; report names the affected activities | 6.8, 9.9, 10.2 |
| E4 | Last activity removed from a path | Path stays saved and becomes not Assignable | 8.5, 9.5 |
| E5 | Edit before freeze breaks an Assignable path | Edit accepted; path becomes not Assignable | 3.3, 9.5 to 9.9 |
| E6 | Stale browser tab sends an edit after the experiment froze | Read-Only Rejection; definition unchanged | 4.6, 4.9 |
| E7 | Edit and Assignment Commit race | One consistent outcome; reads under the reference equal the evaluated content | 4.10 |
| E8 | Participant reassigned before lock to another path of a Frozen Experiment | Assignability re-evaluated; same content returned under the reference | 4.5, 4.11 |
| E9 | Same variant used twice in one path, or under both conditions | Allowed | 8.9 |
| E10 | Crafted request links an activity to another experiment's variant or condition | Validation Error; nothing persisted | 8.8 |
| E11 | Activity added without a variant or condition | Saved as a Draft, not a Validation Error; path reports "not selected" | 8.3, 9.6, 9.7 |
| E12 | Unknown path id, unknown Definition Reference, or a reference from another experiment | Named not-found errors, never an empty success | 9.11, 11.4, 12.4, 12.5 |
| E13 | Labels requested for a mix of known and unknown ids | Known ids returned, unknown omitted | 14.1, 14.2 |
| E14 | Text contains markup-like characters, is very long, or mixes Hebrew and English | Stored and returned unchanged as plain text, or rejected only by the length limit | 6.6, 17.1 |
| E15 | Transaction fails while reordering | Previous order retained | 17.2 |
| E16 | Save request fails in the browser | Entered data stays on screen | 16.6 |
| E17 | Duplicate task or path names in an experiment, or variant names in a task, including names that differ only in case or surrounding whitespace | Validation Error; the same variant name in two different tasks is allowed | 5.5, 6.9, 6.10, 8.2 |
| E18 | First experiment ever created | Empty list before, one item after | 2.1, 2.2 |
| E19 | Assignment commit is rejected, or requested but the assignment is not persisted | Experiment keeps the frozen or editable state it had before | 4.2, 4.4 |
| E20 | Path has several issues | Participants gets one Reason Code by fixed precedence; Researcher sees all issues and affected activities | 9.3, 9.4, 10.1, 10.4 |
| E21 | One experiment is frozen while another is being edited | The other experiment stays editable | 4.7 |
| E22 | Variant has instructions but no scenario, source materials or Task Description | For `plain_text`, these omissions do not block assignment. For `mobile_plan`, the missing scenario permits draft saving but blocks assignment with `VARIANT_CONTENT_INCOMPLETE` | 6.8, 6.11, 9.9, 19.3 |
| E23 | Another path is edited after the Researcher saw the freeze warning | The Assignment Commit is rejected as stale and freezes nothing; the Researcher confirms a refreshed warning | 4.14, 18.4 |
| E24 | Assignment Commit repeated after a lost response, or identical content frozen meanwhile by another assignment | Assignability is re-evaluated and a Definition Reference with the same content is returned | 4.15, 4.17 |
| E25 | Assignment Commit names a path of another experiment | Rejected; nothing frozen | 4.13 |

## Deferred Scope

The release scope governs V1. The following research capabilities and related behaviors are not part of this spec in V1. FR identifiers are those of the submitted research document and are used for source identification only.

| Item | Source | V1 treatment |
| --- | --- | --- |
| Experiment duplication and deletion | FR-04 | Deferred; no target release stated |
| Population groups and participation targets | FR-05 | Deferred |
| Active enforcement of task time limits, and storing a time limit on a variant | FR-06 | Deferred to V2; Runtime owns timing |
| File-upload or specialized response types; rich text or media in variant content | FR-06 | Deferred; every V1 answer is free text |
| Deleting tasks and variants | FR-06 | Deferred; V1 supports create and edit only |
| Activity types other than tasks: questionnaires, explanations, practice, breaks | FR-07 | Deferred |
| Questionnaire configuration | FR-08 | Deferred; the main questionnaire is not a V1 or V2 deliverable per `docs/release-scope.md` |
| Evaluation criteria, scores and weights | FR-09 | Deferred |
| Researcher-configured prepared prompts and initial AI responses | FR-10 | Deferred; mock responses belong to the AI Interaction Module in Full V1 |
| Full detection of incomplete or conflicting definitions | FR-11 | Deferred to V2; V1 evaluates path assignability only |
| Trial runs that do not mix test outputs with study data | FR-12 | Deferred |
| Advanced configuration versioning | FR-13 | Deferred to V2; V1 uses the freeze in Requirement 4 |
| Model and model-parameter selection | FR-14 | Deferred; no real LLM in V1 |
| Researcher-configurable welcome and closing content | Spec 01 decision | Deferred to V2; any fixed screens belong to Runtime |
| Consent and withdrawal handling | Research and Runtime work | Not decided in this spec (D10) |
| Automatic path generation, balancing or randomization | Spec 01 decision | Deferred |
| Reusing tasks or variants across experiments | Spec 01 decision | Deferred; V1 entities belong to one experiment |
| Unfreezing a Frozen Experiment | Spec 01 decision | Not provided in V1 (D7) |
| Researcher authentication and authorization | `docs/release-scope.md` | See D6 |
| Standardized rental-contract task with a flawed AI response | `docs/release-scope.md` | Deferred; would be ordinary task content once its protocol is approved |

## Cross-Spec Notes

These notes record obligations that fall on other specs. This spec does not define or implement them. The leads of those specs should confirm them in review.

- **Spec 02 (Participants, pre-assignment freeze warning):** Before the first assignment to an experiment, the researcher-facing assignment flow should warn that assignment freezes the experiment's definition, and should identify the paths of that experiment that are incomplete (not Assignable), because they cannot be completed after the freeze, and should let the researcher cancel or continue. Spec 02 obtains the frozen indication, the issues of every path and the Assignment Confirmation from the Assignment Preview (Requirement 18, D12), and may reuse the data of criteria 2.1, 2.3 and 2.4 for display. Spec 02 must also call the Assignment Commit in the same unit of work as its assignment write, store the requested path with the authoritative Definition Reference the commit returns, and never store a reference from an earlier read (D1).
- **Spec 03 (Runtime, shared free-text answer editor):** Experiments stores no response type (criterion 6.7). Every V1 activity therefore relies on Runtime providing one common editable free-text answer entry for any task variant. Spec 03 states it as criterion 10.26 (alignment edit, provisional).
- **Spec 05 (Monitoring):** Original activity order comes from the execution path, not from labels (D11). The Agreed contract (2026-12-22) lets `monitoring` call `get_execution_path`.

## Open Decisions

Approvers: Maor leads Spec 01 and Specs 02 and 05; Yehli leads Specs 03 and 04. "Joint approval" means both developers approve a change to a shared contract, per `development-workflow.md`. "Research approval" means the research or supervisor approval that document requires.

### Research Decisions

#### D7. Unfreezing a Frozen Experiment

- **Status:** Maor-approved recommendation. Research approval needed only if release is ever proposed.
- **Recommendation:** A Frozen Experiment is never released in V1 (criterion 4.12), including when the participant's assignment is changed or not yet locked.
- **Rationale:** Simple and safe, and matches the decision that the freeze does not lock the participant's assignment. A release rule for technical failures would be a research-protocol decision.

#### D9. Repeating a variant inside one path

- **Status:** Maor-approved.
- **Decision:** Allowed (criterion 8.9). The platform does not decide research validity of a design; the Researcher does.
- **Rationale:** Counterbalanced and within-participant designs stay configurable. Research approval is needed only if the protocol forbids a pattern and the platform is expected to enforce it.

#### D10. Welcome, closing, consent and withdrawal content

- **Status:** Not decided. Needs alignment between Specs 01, 03 and the research protocol.
- **Recommendation:** Out of scope for Spec 01. Any fixed screens belong to Runtime. Researcher-configurable content is deferred to V2. Spec 03 (PD-2, PD-3) proposes configurable welcome, consent and closing content for Full V1. This spec keeps it deferred and recommends postponing it before sacrificing the mock chat and its history (`docs/open-decisions.md`, XD-12). The base completion message of Spec 03 does not depend on it.
- **Rationale:** Prioritizes the synthetic demonstration. Consent and withdrawal require research approval before real participants.

### Cross-Module Contract Decisions

All items in this group need joint approval of Maor and Yehli unless stated otherwise. An item that the Agreed contracts of 2026-12-22 carry is settled by them, and its status line says so.

#### D1. Atomic assignment commit and freeze

- **Status:** Carried by the Agreed `experiment-definition-access.md` (commit, 2026-12-22). It replaces the earlier recommendation.
- **Question:** How does the Experiments Module learn that the First Assignment happened without reading or calling Participants?
- **Recommendation:** Keep the assignability check read-only. Add one write operation, the Assignment Commit, that Participants calls in the same unit of work in which it stores the assignment (initial assignment and reassignment alike). The operation re-validates assignability, freezes the experiment on success and returns the authoritative Definition Reference, which Participants stores with the assignment. A rejected commit, or an assignment that is not persisted, leaves the experiment in the frozen or editable state it had before (criteria 4.2 to 4.4). The assignability check returns no reference (criterion 9.2). The commit also takes the expected experiment and, while the experiment is not frozen, a confirmation of the whole definition (criteria 4.13 to 4.15). Consolidated in `docs/open-decisions.md`, XD-1.
- **Rationale:** Freezing on a successful check would let a failed assignment lock the definition. Freezing and assigning together also remove the gap between check and storage that an edit could exploit (G2). Experiments cannot read Participants' data, and the allowed dependency directions forbid Experiments from calling Participants.
- **Contract implications:** See G1.

#### D2. Adding paths to a Frozen Experiment

- **Status:** Recommendation. Maor approves. Yehli's PR 7 review supported the first-assignment freeze, and the Agreed contract (`experiment-definition-access`, open decision 2, resolved 2026-12-22) carries it.
- **Recommendation:** No. The whole definition of a Frozen Experiment is read-only in V1 (criterion 4.6).
- **Rationale:** Simplest rule to state and test. The consequence is that, with duplication deferred, fixing a mistake after the First Assignment means creating a new experiment by hand. An alternative is allowing new paths only, which adds a rule.

#### D3. Reason Codes and precedence

- **Status:** Review decision for Spec 01 (one code to Participants, all issues to the Researcher). The Agreed contract (2026-12-22) carries the code set, its precedence and the Participants-facing shape.
- **Decision:** The Assignability Result carries exactly one Reason Code. The Validation Report shown to the Researcher lists every issue and the affected activities (Requirement 10).
- **Code set and precedence (highest first, criterion 9.4):** `PATH_HAS_NO_ACTIVITIES`, `REFERENCE_INVALID`, `ACTIVITY_VARIANT_NOT_SELECTED`, `ACTIVITY_CONDITION_NOT_SELECTED`, `VARIANT_CONTENT_INCOMPLETE`. Each code applies when its condition holds (criteria 9.5 to 9.9) and the highest-ranked applicable code is returned. A non-existent path raises an error and does not return a code.
- **Rationale:** Participants needs only a deterministic reason to refuse an assignment, and the researcher needs the full picture to fix a path in one pass. The existing contract already says "a reason code" in the singular. `REFERENCE_INVALID` is mainly a safeguard, because criterion 8.8 rejects invalid references on save.

#### D4. Shape of task and variant content

- **Status:** Recommendation. Maor and Yehli (Runtime renders the content).
- **Recommendation:** Task: name and optional researcher-facing Task Description, never shown to participants. Every variant has a name and requires participant instructions for assignability. A `plain_text` variant may include a scenario and a single block of source materials. A `mobile_plan` variant requires a scenario and two offers for assignability (19.2–19.3). The answer type is always free text, owned by Runtime, so no response type is carried.
- **Rationale:** Participant-facing content has one home, the variant, so the same task can be used with different variants without duplication. Covers examples such as different cellular offers and customer needs per variant. The DTO should be extensible so structured materials can be added later without breaking consumers.

#### D5. How Conditions are modeled

- **Status:** Recommendation. Maor approves; Yehli informed, since `condition_id` appears in several contracts.
- **Recommendation:** Two Condition records per experiment, created with the experiment, with fixed Hebrew display names and `ai_access_allowed` true or false. No Researcher editing of Conditions in V1. Activities reference `condition_id`, never a hardcoded boolean.
- **Rationale:** V1 needs only AI and no-AI. Keeping Conditions as records preserves the contract's `condition_id` and the seam for other designs.

#### D6. Researcher access control in V1

- **Status:** Recommendation. Joint approval proposed in `docs/decisions.md`, DEC-001 (DG-04). It takes effect on merge under the verbal approval exception documented in PR #20. The missing authorization is `docs/known-gaps.md`, KG-01.
- **Recommendation:** No login in V1, because `docs/release-scope.md` defers production authentication (`docs/open-decisions.md`, XD-13). Group researcher endpoints under a distinct researcher route area so server-side authorization can be added later without reshaping them. Report the gap in the V1 known-gaps list.
- **Rationale:** `tech.md` requires server-side authorization appropriate to the release, and the release scope limits V1 to synthetic-demo needs.

#### D11. Monitoring reads the original activity order

- **Status:** Carried by the Agreed contract (2026-12-22), which lists `monitoring` as a caller of `get_execution_path` (G6).
- **Decision:** Monitoring obtains the original activity order through `get_execution_path`, using the `definition_ref` stored with each result, and not through labels.
- **Rationale:** The operation already returns ordered activities for a fixed definition. It avoids a new operation and keeps labels limited to display names. The cost is a contract change that adds Monitoring as a user of this operation.

#### D12. Frozen indication for the pre-assignment warning

- **Status:** Revised in the alignment PR and carried by the Agreed contract (preview, 2026-12-22). It replaces the earlier deferral to Spec 02.
- **Decision:** Keep the Assignability Result unchanged. Add one read-only Assignment Preview (Requirement 18) for the server-side evidence that Spec 02 lacks: existence, frozen state, the issues of every path and the whole-definition confirmation. Display may reuse the data of criteria 2.1, 2.3 and 2.4 where it suffices.
- **Rationale:** Spec 02 (CG-2, CG-9, CG-10 and OD-10) showed the need. One read avoids several lookups across tables and keeps the warning and the commit on the same stored definition.

### Implementation Decisions Deferred to Design

#### D8. Name uniqueness mechanism

- **Status:** The rule is Maor-approved (criteria 5.5, 6.9, 6.10, 8.2). The mechanism is a design matter.
- **Deferred:** Database constraint versus service check, and exact normalization of names. The requirements fix only trimming of surrounding whitespace and case-insensitive comparison. Tasks and paths are unique within an experiment; variants within a task.
- **Rationale for the rule:** Unambiguous names in the Researcher Interface and in Monitoring labels.

#### D13. Definition Reference mechanism

- **Deferred to design:** A value constant per experiment once frozen, or a version identifier, or another mechanism. Requirements fix only the behavior in Requirement 11 and criteria 4.5 and 4.8. The mechanism must preserve the opaque reference field so consumers do not change if the mechanism does.
- **Approval:** Peer review (affects shared models and migrations); resolve before the shared foundation batch.

#### D14. Other design choices

- **Deferred to design:** Error names and HTTP status mapping (including the Read-Only Rejection), maximum text lengths, position numbering base, concurrency control for criterion 4.10, endpoint and DTO field names, and how the Validation Report is delivered.

## Potential Contract Gaps

These gaps were found against `contracts/experiment-definition-access.md` and the contracts that interact with it, as they were on `main` before the alignment PR. This spec modifies no contract, steering or shared file, and the handling below is now part of the Agreed contracts (2026-12-22). Each gap needed the owner (Maor) to propose a change in a PR and each consumer lead to approve it, following `contracts/README.md`. That PR lists the specs made stale, derived from the tracked contracts: Specs 02, 03 and 05 for `experiment-definition-access`, and Specs 02, 03, 04 and 05 for `participant-entry-and-assignment` and `shared-conventions`.

| # | Gap | Affected consumers | Proposed handling |
| --- | --- | --- | --- |
| G1 | No operation tells Experiments that the First Assignment happened, and Experiments may not read or call Participants. `check_path_assignable` is read-only and a check is not a successful assignment. Requirement 4 cannot be implemented. | Participants | Add the Assignment Commit (D1), which returns the authoritative `definition_ref` stored with the assignment. See the implications table below. |
| G2 | The interval between `check_path_assignable` and storing the assignment is unprotected: an edit in that interval could change what the returned Definition Reference stands for. | Participants | Resolved by D1: re-validate and freeze in the same unit of work as the assignment write. |
| G3 | No operation lists an experiment's paths with their names and assignability. A researcher assigning a participant needs this choice, and `get_definition_labels` needs ids. | Participants (Spec 02) | Covered by the Assignment Preview (Requirement 18, D12). |
| G4 | Reason codes and the shape of task content are undefined. The contract's singular "a reason code" matches D3. | Participants, Runtime | See D3 and D4. Record agreed shapes in the contract or reference code and OpenAPI once they exist. |
| G5 | The contract does not say whether `check_path_assignable` raises `PathNotFound` for an unknown path or returns a non-assignable result. | Participants | Confirm criterion 9.11: an error for unknown paths. |
| G6 | Monitoring receives `activity_id` in results, but the labels operation takes no activity ids and the contract header names Monitoring only for display labels. | Monitoring (Spec 05) | Decision D11: Monitoring uses `get_execution_path` with the stored `definition_ref`. The Agreed contract header and interface table now name `monitoring` for both display labels and the execution path (2026-12-22). Labels stay unchanged. |
| G7 | Open decisions 1 to 3 of the contract (reference mechanism, edits after First Assignment, reason codes and content shape) remain open, and decision 1 blocks the shared foundation batch. Open decision 4 (mock response source) is answered by criterion 7.3: the source stays in AI Interaction. | Participants, Runtime, Monitoring | Resolve D1 to D4 in cross-spec design review, then close open decision 4 in an approved contract change. |
| G8 | The Assignability Result does not state whether an experiment is already frozen, which Spec 02 needs for the pre-assignment warning. | Participants (Spec 02) | Covered by the Assignment Preview (D12, Requirement 18). The Assignability Result stays unchanged. |

Implications of D1 (G1 and G2) for the three affected contracts, now carried by the Agreed contracts (2026-12-22):

| Contract | Implication |
| --- | --- |
| `experiment-definition-access` | Its statement that the interface is read-only needs an exception for the Assignment Commit. Add the operation (input: the expected experiment, `path_id` and the confirmation while the experiment is not frozen; output: `experiment_id` and `definition_ref`; named rejections, one carrying a single Reason Code) and the Assignment Preview. Define the freeze invariant and the guarantee that reads under any `definition_ref` of a frozen experiment are identical. Revise its proposed decision that Participants stores the `definition_ref` returned by the check: the reference returned by the commit is the authoritative one stored, and the check returns no reference. Update open decisions 1 and 2. |
| `participant-entry-and-assignment` | Its rule that Participants creates or changes an assignment "only after `check_path_assignable` succeeds" changes to: calls the Assignment Commit in the same unit of work as the assignment write, for first assignment and reassignment, and stores the `definition_ref` returned by the commit. A failed assignment rolls back the freeze. Its open decision 2 on transaction sharing is affected. |
| `shared-conventions` | Decision 4 names `lock_assignment` as the only cross-module write, so the Assignment Commit becomes a second one. Open decision 2 (shared or separate transaction) must be resolved in favor of one shared unit of work for this call. The dependency direction `participants` to `experiments` is already allowed. |

Contract synchronization: `contract-state.json` for this spec was created with `init` (`modules`: `experiments`; tracked contracts `experiment-definition-access` and `shared-conventions`; all hashes `null`). The initial review is recorded by a developer with `record` after this spec is reviewed against the Agreed contracts (`contracts/README.md`, rules 2 and 3), so `contract-state.json` holds the current values and this paragraph is history. The alignment PR changed contract texts and edited no state file (rule 5).

## Research and Source Traceability

Mapping from requirements to original research sources. FR identifiers are those of the submitted research document (section 2.3.3(b) for configuration requirements, section 2.10.1 for release mapping). Section-level citations come from the Spec 01 source list; the linked documents were not re-read when this draft was prepared, so the section mapping should be confirmed during peer review.

| Requirements | Research capability | Source | V1 treatment |
| --- | --- | --- | --- |
| 1, 2, 3 | Create, edit experiments (FR-04) | Submitted document 2.3.3(b), 2.10.1 | Create, list, view, edit; duplication and deletion deferred |
| 5, 6 | Tasks and variants with instructions, source materials, response type (FR-06) | Submitted document 2.3.3(b); research plan 2.3.2 to 2.3.3 | Text content, free-text answers; time limits deferred |
| 7, 8 | Ordered activities and conditions (FR-07) | Submitted document 2.3.3(b); extended draft 2.1, 3.2 | Task activities with AI or no-AI conditions only |
| 7.3 | Prepared prompts and responses (FR-10) | Submitted document 2.3.3(b), 2.10.1 | Excluded; AI Interaction owns mock responses |
| 9, 10 | Detect incomplete or conflicting definitions (FR-11) | Submitted document 2.3.3(b), 2.10.1 | Minimal path assignability and validation report only |
| 4, 11, 12, 13, 14 | Preserve the configuration used to collect data (FR-13) | Submitted document 2.3.3(b), 2.10.1; `research-guardrails.md` (Traceability and Versioning) | Freeze at first successful assignment plus Definition Reference |
| Introduction, 5.6, 8.8 to 8.10 | Counterbalanced orders, no hardcoded study content | Submitted document 2.1, 2.3.1 to 2.3.3, 2.5.1, 2.6.1 to 2.6.2; extended draft 1.5, 10.1 to 10.2 | Researcher-defined paths, no automatic balancing |
| 15, 16, 17 | Hebrew accessible UI, module boundaries, synthetic data | Repository: `ui-ux-guidelines.md`, `structure.md`, `tech.md`, `research-guardrails.md`, `docs/release-scope.md` | As specified |

The academic submission places full FR-11 and FR-13 in V2. Their minimal V1 form here exists to uphold the repository contracts and research guardrails (path assignability and stable definition references).

Source documents:

- [Submitted research document, sections 2.1, 2.3.1 to 2.3.3, 2.5.1, 2.6.1 to 2.6.2, 2.10.1](https://docs.google.com/document/d/18ZaAVA6_HQRMBGYXsH_HMAMuZvjaZc_TF_hP1S2en6k/edit)
- [Research plan, sections 2.3.2 to 2.3.3](https://docs.google.com/document/d/1n4kTdmb1PyIYDz2f5mcpGSJffrZ2f7SX88iaIGGWAPc/edit)
- [Extended draft, sections 1.5, 2.1, 3.2, 10.1 to 10.2](https://docs.google.com/document/d/1gTI_1iPGR83H8NAHPTfr0rQYwz9cHD5L6GELOgia3WQ/edit)
- [V1 scope, responsibilities and development methodology, sections 1 to 4 and 6](https://docs.google.com/document/d/1Z3KU7QbZ99jTNlQ6EQYIvfEQdB2T5QQeGSbRWC74BO4/edit)
- [Runtime requirements review comment (PR 4)](https://github.com/maorliv/ai-digital-divide-research/pull/4#issuecomment-7865005872)
- [Yehli's review of this spec (PR 7)](https://github.com/maorliv/ai-digital-divide-research/pull/7#pullrequestreview-6425622896)
- [AI Interaction review, OD-9 (PR 5)](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4987369499) and [OD-11 (PR 5)](https://github.com/maorliv/ai-digital-divide-research/pull/5#discussion_r4987369501)
- Repository: `AGENTS.md`, `.kiro/steering/`, `docs/release-scope.md`, `contracts/experiment-definition-access.md`, `contracts/participant-entry-and-assignment.md`, `contracts/runtime-activity-context.md`, `contracts/runtime-results-access.md`, `contracts/shared-conventions.md`

Cross-spec coordination assumptions (baselines on `main`. Where an Agreed contract covers an item, the contract prevails. Other items are not joint approvals):

- Runtime takes activity order, variant content and assigned AI access from this module, using the assignment's Definition Reference and not the latest configuration. Runtime owns the activity view, answer entry, timing and progression.
- AI Interaction keeps mock responses and chat behavior. Runtime decides chat availability from the assigned condition, and AI Interaction performs its own server-side authorization. This module supplies the condition through the existing path-definition boundary and has no dependency on AI Interaction.
