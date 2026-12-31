# Contract: Runtime Results Access

**Status:** Agreed (2026-12-22, Maor and Yehli; DG-13 closed 2026-12-31: at most one confirmed submission for one `participant_id` and `activity_id`, as "Consistency" states)
**Owner:** `runtime`
**Consumers:** `monitoring`
**V1 scope:** Minimum V1 and Full V1. No operation differs between the two.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors, DTOs and absent versus empty. Durations and timestamps follow `tech.md`.

This contract states settled interface guarantees. Items that the cross-spec alignment drafted as proposals are part of the agreed interface with this approval. Implementation decisions are separated as `shared-conventions.md`, decision 11, describes.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `list_submissions` | read | `monitoring` | optional filters `experiment_id`, `participant_id` | Per confirmed submission: `experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`, `participant_id`, `activity_id`, `submission_id`, `submitted_at`, `duration_ms`, raw output |
| `get_progress` | read | `monitoring` | `participant_id` | `participant_id`; `activities`, one row per started occurrence; `session_finished_at`, present only after the session finished; `pre_start_failures`, present only where `runtime` records such failures |

A row of `activities` carries `activity_id`, `position`, the experienced configuration (`experiment_id`, `path_id`, `definition_ref`, `task_variant_id`, `condition_id`), `state`, `started_at`, `ended_at`, `duration_ms`, a measurement indicator and `partial_output` when present.

- `state` is one of `in_progress`, `completed`, `timed_out`, `incomplete` or `failed`. The value set is defined in the runtime spec.
- The measurement indicator is `measured`, `in_progress` or `unavailable`, with the cause when `runtime` documents one. A measured zero is a value. A missing value is never zero.

### Behavior and invariants

- Everything is read-only. `monitoring` resolves names and planned order through `experiment-definition-access.md` and the roster through `participant-entry-and-assignment.md`. Results carry ids only.
- **Experienced configuration.** `runtime` records the experienced-configuration ids and `definition_ref` from the participant's locked assignment when an activity starts, and never re-resolves them. A row therefore exists only for an activity that started, and carries no configuration that was merely planned.
- **Completeness.** A successful `get_progress` returns a row for every started occurrence of the participant. The absence of a row is therefore evidence that the occurrence did not start, but only for a participant that the call verified as known and only together with the absence of contrary evidence. A failed call is never an empty result.
- **Known participant.** `runtime` verifies the participant through `get_assignment` (`participant-entry-and-assignment.md`), which it calls with the caller's `Session`. A returned assignment or `NoAssignment` means the participant is known. `ParticipantNotFound` means the participant is unknown. Where cancellation is in the release, `ParticipantCancelled` means the participant is known and cancelled. The verification establishes membership only. After it succeeds, `get_progress` returns the rows that exist and the recorded `session_finished_at`, if present. The result has empty `activities` and no `session_finished_at` only when `runtime` holds no progress for that participant, which is normal for a participant who never started. A technical failure of the verification is raised, not turned into an empty result. No assignment and no earlier entry is needed for membership.
- **Session finished.** `session_finished_at` is the server time at which `runtime` finished the session after the last confirmed submission. It is separate from the lock and from any count of confirmed submissions. Neither a lock nor four confirmed submissions of four shows that participation is complete.
- **Pre-start failures.** If `runtime` records a technical failure that occurred before an activity started, it appears only in `pre_start_failures`, with no experienced configuration and no timing. It is never a row of `activities`.
- **Linkage.** `participant_id` is unique across experiments and never reused (`participant-entry-and-assignment.md`). Every row and every confirmed submission carries `participant_id` and `activity_id`. A started occurrence has its row whether or not a confirmed submission exists, so a consumer can link other records, such as recorded chat, to a started occurrence without a submission.
- **Consistency.** At one consistent point, an activity is `completed` if and only if exactly one confirmed submission exists for the participant and occurrence, and that submission appears in `list_submissions`. This holds across retries and concurrent submissions. At most one confirmed submission exists for one `participant_id` and `activity_id`, and `activity_id` identifies one occurrence of the participant's path. Two separate reads can still differ by a submission confirmed between them, which is read skew and not a contradiction. A contradiction that persists across a repeated read is a defect.
- **Timing.** A confirmed submission has a start, an end and a `duration_ms`. `submitted_at` is the server time at which the valid request that was finally confirmed was received (Spec 03, A2, a boundary that needs research approval, open decision 2). `duration_ms` is stored, never recomputed by a consumer. Any other row has these values only when `runtime` determined them reliably. A value that is absent because the end is not yet reached differs from one that is absent because it is unreliable, and `get_progress` says which. A read failure is an error and says nothing about the measurement.
- **Partial output.** Output that `runtime` received for an activity that ends as incomplete, timed out or technically failed is retained and returned as `partial_output`. It is never discarded, never presented as a confirmed submission, never counted and never completed with fabricated values. Retention is not narrowed to the latest version. Whether every received version is exposed is open (Spec 03, A6). How output reaches `runtime` before the end (autosave, recovery) is deferred beyond V1 in `release-scope.md`.
- Technical interruptions of a submission (Spec 03, 3.23) are not part of V1 results unless a later change adds them with joint approval.
- Raw outputs are returned as stored, separate from derived values.

### Failure cases

- `ParticipantNotFound`: unknown participant in `get_progress`.
- A technical failure of a read is raised and is never reported as an empty list or an empty result.
- Successful empty results: `list_submissions` returns an empty list when no confirmed submission matches. `get_progress` returns empty `activities` for a known participant without progress.

## Decisions

- In-progress participants appear through `get_progress`, not `list_submissions`.
- No `not_started` rows. Planned occurrences that did not start come from the execution path.

## Open decisions

1. Pagination, ordering and bulk reads. **Resolved for V1:** no pagination and no bulk progress read, and `monitoring` reads the whole result. **Assigned to Spec 05 (MA-8, CG-7) as consumer and Spec 03 as provider:** pagination and ordering of `list_submissions` and a bulk progress read for a roster, after the demonstration and before real data volumes. Adding them is a contract change.
2. Start and end event semantics behind `duration_ms`. **Assigned to Spec 03 (A1 and A2), with the supervisors:** V1 uses the provisional boundaries, and the supervisors approve or change them before the real study. The fields of this contract do not change.
3. Monitoring refresh. **Resolved for V1:** on-demand reads with manual refresh only. **Assigned to Spec 05:** any push or polling behavior, which needs a contract change if it adds an operation.
4. Late submissions. **Resolved for V1:** V1 enforces no time limit (AD-1, `release-scope.md`), so no submission is late and no flag exists. **Assigned to Spec 03 (A5), with the supervisors:** whether late submissions are rejected or flagged once time limits are enforced (V2).
5. Stopped path. **Assigned to Spec 03 (A4 and A6), with the supervisors:** how a path is treated when an activity ends in a terminal non-completed state. V1 reaches no such state (Spec 03, PA-11), and the dead end stays a known gap until that research decision.
