# Contract: Experiment Definition Access

**Status:** Provisional, pending Yehli's review. Not authorized for independent implementation.
**Owner:** `experiments`
**Consumers:** `participants` (assignment validity), `runtime` (execution path and task content), `monitoring` (display labels)
**V1 scope:** Minimum V1 and Full V1.

Operation names and shapes are logical, not final code. Once code exists, code and OpenAPI are authoritative and this file references them. Conventions (identifiers, errors, DTOs) are in `shared-conventions.md`.

## Interface

| Operation | Input | Output |
|---|---|---|
| `check_path_assignable` | `path_id` | `assignable` (bool). When false, a reason code. When true, also `experiment_id` and `definition_ref`. |
| `get_execution_path` | `path_id`, `definition_ref` | `experiment_id` and an ordered list of activities: `activity_id`, `position`, `task_id`, `task_variant_id`, `condition_id`, `ai_access_allowed` (bool) |
| `get_task_variant_content` | `task_variant_id`, `definition_ref` | Content the participant needs to perform the task. Shape defined in the experiments spec. |
| `get_definition_labels` | ids of experiment, task, variant, condition, path; optional `definition_ref` | Display names keyed by id (read-only, for `monitoring`). Unknown ids are omitted. |

## Behavior and invariants

- Read-only. Consumers never receive ORM models and never query `experiments` tables.
- V1 paths are linear: one ordered sequence of activities per path. `activity_id` identifies one step of one path and is not shared between paths.
- `definition_ref` is an opaque reference issued by `experiments` that identifies the definition state a participant was assigned. Operations that take it return the definition as it was under that reference, and later edits never change that result. The mechanism that provides this is not fixed here (see open decision 1). Under a simple mechanism the value may be constant, but the field stays so consumers do not change.
- Consumers store `definition_ref` unchanged and pass it back. They never re-resolve a participant's path to the latest definition.
- `ai_access_allowed` is the only AI-related fact consumers need from a condition. It states assigned access, not actual use.

## Failure cases

- `PathNotFound`: `path_id` does not exist.
- `DefinitionRefNotFound`: `definition_ref` is not recognized for the requested path or variant.
- `TaskVariantNotFound`: `task_variant_id` is not part of the referenced definition.

`check_path_assignable` reports non-assignable paths through its result, not through an error. Reason codes are defined in the experiments spec.

## Proposed decisions

- Consumers refer to definitions only by stable ids plus `definition_ref`.
- `participants` calls `check_path_assignable` before creating or changing an assignment and stores the returned `definition_ref` with the assignment, so the configuration is fixed at assignment time.

## Open decisions

1. Mechanism behind `definition_ref` (immutable versions, immutability after first assignment, or another). `research-guardrails.md` leaves it to design. Needs peer review and must be resolved at cross-spec review, before shared models and migrations.
2. Whether a path may be edited after its first assignment. Follows from decision 1.
3. Reason codes for non-assignable paths, and the shape of task content.
4. Whether mock chat responses for the AI condition are configured here (per variant) or fixed inside `ai_interaction`. A configured source would add an operation.
