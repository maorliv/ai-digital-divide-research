# Contract: Experiment Definition Access

**Status:** Agreed (2026-12-22, Maor and Yehli; DG-08 closed 2026-12-30: typed content and the `mobile_plan` completeness rule are decided as Spec 01 Design U-5 and U-6 state them; DG-13 closed 2026-12-31: `activity_id` identifies one occurrence in one path and is never shared, as stated below)
**Owner:** `experiments`
**Consumers:** `participants` (assignment preview, eligibility check and assignment commit), `runtime` (execution path and task content), `monitoring` (display labels and the execution path)
**V1 scope:** Minimum V1 and Full V1. No operation differs between the two.

Operation names and shapes are logical, not final code. Once code exists, code and OpenAPI are authoritative and this file references them. Conventions (identifiers, errors, DTOs, absent versus empty) are in `shared-conventions.md`.

This contract states settled interface guarantees. Items that the cross-spec alignment drafted as proposals are part of the agreed interface with this approval. Implementation decisions are separated as `shared-conventions.md`, decision 11, describes.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `get_assignment_preview` | read | `participants` | `experiment_id` | `experiment_id`, `frozen` (bool), `confirmation` (opaque evidence of the whole current definition) and, per path of the experiment, `path_id`, `path_name`, `assignable` (bool) and every issue of the path: reason code, plus `activity_id` and `position` for activity-level issues. Paths are ordered by creation time, then id. All fields describe one consistent snapshot. |
| `check_path_assignable` | read | `participants` | `path_id` | `assignable` (bool). When false, exactly one reason code. When true, `experiment_id`. It returns no `definition_ref`. |
| `commit_assignment` | **write** | `participants` | `expected_experiment_id`, `path_id`, `confirmation` (required while the experiment is not frozen) | `experiment_id`, `definition_ref` |
| `get_execution_path` | read | `runtime`, `monitoring` | `path_id`, `definition_ref` | `experiment_id` and activities ordered by `position`: `activity_id`, `position`, `task_id`, `task_variant_id`, `condition_id`, `ai_access_allowed` (bool) |
| `get_task_variant_content` | read | `runtime` | `task_variant_id`, `definition_ref` | `instructions` (plain text), optional `scenario` (plain text) and `content`, a typed union keyed by `task_type` with a `schema_version`. `plain_text` carries optional `source_materials`. `mobile_plan` carries exactly two offers (Spec 01 Design, U-5) |
| `get_definition_labels` | read | `monitoring` | ids of experiment, task, variant, condition and path; optional `definition_ref` | Display names keyed by id |

### Behavior and invariants

- Every operation except `commit_assignment` is read-only. Consumers never receive ORM objects and never query `experiments` tables.
- V1 paths are linear. `activity_id` identifies one occurrence in one path, is never shared between paths and stays unchanged when other activities are removed or reordered. A variant may occur at several positions of one path, with any condition. Conditions are independent of variants.
- `ai_access_allowed` is the only AI-related fact consumers need from a condition. It states assigned access, not actual use.
- **Definition reference.** `definition_ref` is opaque and immutable in meaning: every read under one reference of an experiment returns the same content, and later edits never change it. Consumers store the reference unchanged, pass it back and never re-resolve a participant's path to the latest definition.
- **Confirmation.** `confirmation` is evidence of the definition state a researcher was shown. It is not a `definition_ref`, is never stored with an assignment and is never accepted by a read operation.
- **Check.** `check_path_assignable` evaluates the current stored path and changes nothing. It issues no reference, because the path may still be edited. An unknown path raises `PathNotFound`. A known path that is not assignable returns one reason code, selected by this precedence: `PATH_HAS_NO_ACTIVITIES`, `REFERENCE_INVALID`, `ACTIVITY_VARIANT_NOT_SELECTED`, `ACTIVITY_CONDITION_NOT_SELECTED`, `VARIANT_CONTENT_INCOMPLETE`.
- **Preview.** `get_assignment_preview` lists every issue of every path, so the researcher sees all issues, and lets `participants` establish that the experiment exists, whether it is frozen, and what the researcher is confirming. `confirmation` changes whenever any content of the experiment changes, including another path. The freeze does not change `confirmation`, so that identical content frozen meanwhile stays confirmable (commit, step 4).
- **Snapshot.** `frozen`, `confirmation`, path names, issues and path order of one preview describe one state of the experiment, covering both the definition content and the frozen state. The freeze warning that `participants` shows must come from that one response and from no other read. If `experiments` cannot establish a snapshot within a bounded number of attempts, the preview and `check_path_assignable` raise the retryable `ExperimentBusy`. A caller treats it as a failed read, never as an empty or assignable result. `participants` then shows no warning, confirms nothing from older data and sends no assignment request.
- **Contents.** `get_execution_path` carries an explicit `position` for each activity, and callers never infer it from array order. Typed content (`task_type`, `schema_version`) is part of the agreed interface. `runtime` fails closed before it starts an activity whose content type it cannot present, and substitutes nothing.
- **Commit.** `commit_assignment` runs these checks in order and stops at the first failure:
  1. The path exists, and belongs to `expected_experiment_id`.
  2. The path is assignable against the current stored definition.
  3. While the experiment is not frozen, `confirmation` is present and equals the confirmation of the entire current definition, including paths other than the requested one. A missing or non-matching value is rejected and freezes nothing. The caller reads a new preview and the researcher confirms again.
  4. While the experiment is frozen, no confirmation is needed. A supplied `confirmation` that equals the confirmation of the frozen content is accepted after steps 1 and 2 are repeated. This covers identical content frozen meanwhile by another assignment, and a retry after a lost response. A supplied value that differs is rejected as stale.
- A successful commit freezes the experiment if it is not frozen and returns a `definition_ref` under which reads equal those under every earlier reference of that experiment. The freeze and the assignment that `participants` stores succeed or fail together. If `participants` does not persist the assignment, the experiment keeps the frozen or editable state it had before the call. How this is achieved is a Design matter (`shared-conventions.md`).
- No operation unfreezes an experiment. While an experiment is frozen, no cross-module call edits its definition.
- `participants` stores the path the researcher requested and only the `definition_ref` returned by `commit_assignment`, for a first assignment and for every reassignment. It never stores a value from an earlier read.
- Task content never includes a researcher-facing task description, an answer type, a time limit or a model setting. `runtime` provides one editable free-text answer entry for every variant.

### Failure cases

- `PathNotFound`: unknown `path_id` in `check_path_assignable`, `commit_assignment` or `get_execution_path`.
- `ExperimentNotFound`: unknown experiment in `get_assignment_preview` or `commit_assignment`.
- `ExperimentBusy`: raised by `get_assignment_preview` and `check_path_assignable` when no consistent snapshot was reached. Retryable. Nothing is frozen and nothing is returned.
- `PathNotInExperiment`: the path exists but belongs to another experiment than `expected_experiment_id`. Nothing is frozen.
- `PathNotAssignable`: raised by `commit_assignment` with one reason code. The frozen or editable state is unchanged.
- `ConfirmationRequired`, `ConfirmationStale`: raised by `commit_assignment` as described above. Nothing is frozen.
- `DefinitionRefNotFound`: `definition_ref` is not recognized for the requested path or variant.
- `TaskVariantNotFound`: `task_variant_id` is not part of the referenced definition.
- Absent and empty: `scenario` and `source_materials` are absent when the researcher entered none. `get_definition_labels` returns an empty result, not an error, when no requested id is known.

## Decisions

- Consumers refer to definitions only by stable ids plus `definition_ref`.
- `participants` calls `get_assignment_preview` to show the freeze warning and the path issues, and calls `commit_assignment` in the same unit of work as the assignment write. `check_path_assignable` stays read-only and is not a source of references.

## Open decisions

1. Mechanism behind `definition_ref`. **Resolved:** one nullable unique value per experiment, generated at the first successful assignment and immutable afterwards (Spec 01, U-1), as in the Designs of all consumers. Consumers treat it as opaque, so a change of mechanism changes only the stored type. `research-guardrails.md` leaves the mechanism to design. Approved by Maor and confirmed by Yehli in his review of PR #19 on 2026-12-21. The schema that implements it is an implementation decision of Spec 01 and needs peer review in Spec 01, Batch 1.
2. Freeze scope. **Resolved:** the whole definition of an experiment is read-only after its first assignment, so correcting a mistake means building a new experiment (Spec 01, D2 and D7).
3. Reason codes and task content. **Resolved at the interface level:** the reason codes and their precedence above, and typed content keyed by `task_type` with a `schema_version` for `plain_text` and `mobile_plan`. **Assigned to Spec 01:** the field-level schema of each content type and the completeness rule of a `mobile_plan` variant (U-5 to U-7) are implementation decisions of the Spec 01 design, reviewed in Spec 01, Batch 9. Adding a reason code, a task type or anything `runtime` must present is a contract change.
4. Mock chat responses. **Resolved:** `ai_interaction` owns them (Spec 04, A-4), so this contract gains no operation for them.
5. Preview form. **Resolved:** the preview is the service function above, not an HTTP endpoint, and the server checks the confirmation in every commit. Building it with the same read algorithm as the researcher detail is an implementation decision of Spec 01.
