# Contract: Runtime Results Access

**Status:** Provisional
**Owner:** `runtime`
**Consumers:** `monitoring`
**V1 scope:** Minimum V1 and Full V1. No operation differs between the two.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors, DTOs and absent versus empty. Durations and timestamps follow `tech.md`.

Fields and rules marked *proposed* were drafted for the cross-spec alignment PR and are not agreed. `monitoring` depends on them only after this contract is Agreed. Spec 05 states its fallback until then.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `list_submissions` | read | `monitoring` | optional filters `experiment_id`, `participant_id` | Per confirmed submission: `experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`, `participant_id`, `activity_id`, `submission_id`, `submitted_at`, `duration_ms`, raw output |
| `get_progress` (changed, proposed) | read | `monitoring` | `participant_id` | `participant_id`; `activities`, one row per started occurrence; `session_finished_at`, present only after the session finished; `pre_start_failures`, present only where `runtime` records such failures |

A row of `activities` carries `activity_id`, `position`, the experienced configuration (`experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`), `state`, `started_at`, `ended_at`, `duration_ms`, a measurement indicator and `partial_output` when present.

- `state` is one of `in_progress`, `completed`, `timed_out`, `incomplete` or `failed`. The value set is defined in the runtime spec.
- The measurement indicator is `measured`, `in_progress` or `unavailable`, with the cause when `runtime` documents one. A measured zero is a value. A missing value is never zero.

### Behavior and invariants

- Everything is read-only. `monitoring` resolves names and planned order through `experiment-definition-access.md` and the roster through `participant-entry-and-assignment.md`. Results carry ids only.
- **Experienced configuration.** `runtime` records the experienced-configuration ids and `definition_ref` from the participant's locked assignment when an activity starts, and never re-resolves them. A row therefore exists only for an activity that started, and carries no configuration that was merely planned.
- **Completeness (proposed).** A successful `get_progress` returns a row for every started occurrence of the participant. The absence of a row is therefore evidence that the occurrence did not start, but only for a participant that the call verified as known and only together with the absence of contrary evidence. A failed call is never an empty result.
- **Known participant, no progress (proposed).** `runtime` verifies the participant through `get_assignment` (`participant-entry-and-assignment.md`). A returned assignment or `NoAssignment` means the participant is known, and the result has empty `activities` and no `session_finished_at`. `ParticipantNotFound` means the participant is unknown. Where cancellation is in the release, `ParticipantCancelled` means the participant is known and cancelled, and the result carries whatever rows exist, normally none. A technical failure of that verification is raised, not turned into an empty result. No assignment and no earlier entry is needed for membership.
- **Session finished (proposed).** `session_finished_at` is the server time at which `runtime` finished the session after the last confirmed submission. It is separate from the lock and from any count of confirmed submissions. Neither a lock nor four confirmed submissions of four shows that participation is complete.
- **Pre-start failures.** If `runtime` records a technical failure that occurred before an activity started, it appears only in `pre_start_failures`, with no experienced configuration and no timing. It is never a row of `activities`.
- **Consistency.** At one consistent point, an activity is `completed` if and only if exactly one confirmed submission exists for the participant and occurrence, and that submission appears in `list_submissions`. This holds across retries and concurrent submissions. At most one confirmed submission exists for one `participant_id` and `activity_id`, and `activity_id` identifies one occurrence of the participant's path. Two separate reads can still differ by a submission confirmed between them, which is read skew and not a contradiction. A contradiction that persists across a repeated read is a defect.
- **Timing.** A confirmed submission has a start, an end and a `duration_ms`. `submitted_at` is the server time at which the valid request that was finally confirmed was received (Spec 03, A2, provisional). `duration_ms` is stored, never recomputed by a consumer. Any other row has these values only when `runtime` determined them reliably. A value that is absent because the end is not yet reached differs from one that is absent because it is unreliable, and `get_progress` says which. A read failure is an error and says nothing about the measurement.
- **Partial output.** Output that `runtime` received for an activity that ends as incomplete, timed out or technically failed is retained and returned as `partial_output`. It is never discarded, never presented as a confirmed submission, never counted and never completed with fabricated values. Retention is not narrowed to the latest version. Whether every received version is exposed is open (Spec 03, A6). How output reaches `runtime` before the end (autosave, recovery) is deferred beyond V1 in `release-scope.md`.
- Technical interruptions of a submission (Spec 03, 3.23) are not part of V1 results unless a later change adds them with joint approval.
- Raw outputs are returned as stored, separate from derived values.

### Failure cases

- `ParticipantNotFound`: unknown participant in `get_progress`.
- A technical failure of a read is raised and is never reported as an empty list or an empty result.
- Successful empty results: `list_submissions` returns an empty list when no confirmed submission matches. `get_progress` returns empty `activities` for a known participant without progress.

## Proposed decisions

- In-progress participants appear through `get_progress`, not `list_submissions`.
- No `not_started` rows. Planned occurrences that did not start come from the execution path.

## Open decisions

1. Pagination and ordering of `list_submissions`, and a bulk progress read for a roster.
2. Exact start and end event semantics behind `duration_ms` (Spec 03, A1 and A2, with the supervisors).
3. Whether `monitoring` needs more than on-demand reads in V1. The working direction is manual refresh only.
4. Whether a submission confirmed after a time limit carries a flag. Spec 03, A5 proposes rejecting late submissions, which removes the need.
5. How a stopped path is treated when an activity ends in a terminal non-completed state and V1 has no progression or researcher action (Spec 03, A4 and A6).
