# Contract: Runtime Results Access

**Status:** Provisional, pending Yehli's review. Not authorized for independent implementation.
**Owner:** `runtime`
**Consumer:** `monitoring`
**V1 scope:** Minimum V1 and Full V1.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors and DTOs. Durations and timestamps follow `tech.md`.

## Interface

Every record carries the configuration the participant experienced: `experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`, in addition to `participant_id` and `activity_id`.

| Operation | Input | Output |
|---|---|---|
| `list_submissions` | optional filters: `experiment_id`, `participant_id` | Per confirmed submission: the experienced-configuration ids above, `submission_id`, `submitted_at`, `duration_ms`, raw output |
| `get_progress` | `participant_id` | Per activity: the experienced-configuration ids above, `state`, start and end timestamps, `duration_ms` when ended, and `partial_output` when present |

## Behavior and invariants

- Read-only. `monitoring` resolves names with `get_definition_labels` and `list_participants`. Results carry ids only.
- `runtime` records the experienced-configuration ids and `definition_ref` from the participant's locked assignment when an activity starts, and never re-resolves them later. Results therefore keep their meaning if definitions change (`research-guardrails.md`).
- Raw outputs are returned as stored, separate from any derived values.
- A submission is confirmed by definition. Incomplete participation, timeout and technical failure are never submissions. They appear as progress `state` (`research-guardrails.md`). The value sets are defined in the runtime spec.
- **Partial output is not lost.** Any output `runtime` has received for an activity that ends as incomplete, timed out or technically failed is retained and returned as `partial_output`. It is never discarded, never presented as a confirmed submission, and never completed with fabricated values. How partial output reaches `runtime` (autosave, recovery) is a release-scope matter and is deferred beyond V1 in `release-scope.md`.

## Failure cases

- `ParticipantNotFound`: no progress exists for `participant_id`.
- An empty list is a valid result, not an error.

## Proposed decisions

- In-progress participants appear through `get_progress`, not `list_submissions`.

## Open decisions

1. Pagination and ordering of `list_submissions`.
2. Exact start/end event semantics behind `duration_ms` (runtime spec and research protocol).
3. Whether `monitoring` needs live updates or on-demand reads only in V1.
4. Whether a submission confirmed after a time limit carries an extra flag (runtime spec).
