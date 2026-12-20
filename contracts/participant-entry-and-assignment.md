# Contract: Participant Entry and Assignment

**Status:** Provisional
**Owner:** `participants`
**Consumers:** `runtime` (entry, assignment, lock), `ai_interaction` (participant identification), `monitoring` (participant listing)
**V1 scope:** Minimum V1 and Full V1. Researcher cancellation is a Full V1 proposal. Every cancellation clause below applies only where cancellation is in the release.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors, DTOs and absent versus empty.

Operations and fields marked *proposed* were drafted for the cross-spec alignment PR and are not agreed. A consumer may depend on them only after this contract is Agreed. The consumer specs state their fallback until then.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `resolve_entry` | read | `runtime` | `participant_code` | `participant_id`, `credential` and the current assignment: `experiment_id`, `assigned_path_id`, `definition_ref`, `locked` (bool) |
| `identify_participant` | read | `runtime`, `ai_interaction` | `credential` | `participant_id` |
| `get_assignment` | read | `runtime` | `participant_id` | `experiment_id`, `assigned_path_id`, `definition_ref`, `locked` |
| `lock_assignment` | **write** | `runtime` | `participant_id` | The locked assignment: `experiment_id`, `assigned_path_id`, `definition_ref` |
| `list_participants` (changed, proposed) | read | `monitoring` | `experiment_id` | Per participant, in a deterministic order: `participant_id`, `participant_code`, and for an assigned participant `assigned_path_id` with the stored `definition_ref`. Where cancellation is in the release, also a `cancelled` indicator. |

Creating a participant and creating, changing or removing an assignment are researcher actions inside `participants`. So are cancellation and the combined creation with an assignment. They are not cross-module operations.

### Behavior and invariants

- **Identity.** Participants are identified by a pseudonymous code and an opaque `participant_id`. A `participant_id` is unique across all experiments, is never reused, and belongs to exactly one experiment. A code is unique across all experiments and resolves to one participant without the experiment as input. No other identifying data crosses this boundary. `runtime` stores only `participant_id` and never queries `participants` tables.
- **Credential.** The `credential` is opaque to every consumer. Only `resolve_entry` issues it, and only for a participant who exists, has an assignment and is not cancelled. Consumers pass it back unchanged on every later participant request. `identify_participant` returns the participant it identifies and nothing else. It does not prove an assignment, a lock or that the participant is not cancelled, and it grants no activity access. Activity access is decided per request by `runtime` from the assignment and its lock. Reassignment, unassignment and cancellation do not invalidate a credential, and a later entry does not invalidate an earlier one. Form, lifetime and protection against guessing are open decision 1.
- **Assignment writes.** `participants` stores the path the researcher requested and only the `definition_ref` returned by `commit_assignment` (`experiment-definition-access.md`), in the same unit of work as the assignment, for a first assignment and for every reassignment. The researcher sees a freeze warning before the first assignment of an experiment that is not frozen. Repeating an assignment whose result already holds returns the current state as a success.
- **Combined creation.** When a researcher creates a participant and assigns a path in one action on an experiment that is not frozen, the warning comes first, and cancelling it creates nothing. A later assignment failure leaves the created record and its code in place, unassigned.
- **Unassigned participant.** `resolve_entry`, `get_assignment` and `lock_assignment` raise `NoAssignment`. Entry returns no credential. A participant who exists but is unassigned cannot start.
- **Lock.** `runtime` calls `lock_assignment` when the participant asks to start the first activity, never at entry. The call is idempotent and returns the same values on repetition, including after a failure in `runtime`.
- **Serialization.** A lock and a reassignment, unassignment or cancellation of the same participant are applied one after the other, and no acknowledged action contradicts the final state:
  - If a reassignment is applied first, the lock succeeds and returns the reassigned values. Callers use those values, not an earlier `resolve_entry` or `get_assignment` result.
  - If an unassignment is applied first, the lock raises `NoAssignment`, so the start is blocked.
  - Where cancellation is in the release, a cancellation applied first makes the lock raise `ParticipantCancelled`.
  - If the lock is applied first, the competing change is rejected with `AssignmentLocked` and the locked assignment is unchanged.
  - How this is achieved is an implementation detail of `participants`.
- A failure of `runtime` to load the path after an acknowledged lock leaves the assignment locked. A lock does not show that an activity started.
- **Cancellation (proposed).** `ParticipantCancelled` is raised by `resolve_entry`, `get_assignment` and `lock_assignment` for a cancelled participant, whether or not an assignment exists, and takes precedence over `NoAssignment` and over any stored assignment values. `identify_participant` keeps recognizing a credential issued earlier. Entry and the lock refuse it. `list_participants` shows the `cancelled` indicator. Cancellation after a lock is refused. Withdrawal by a participant is a separate fact owned by `runtime`.
- **Listing.** `list_participants` carries no lock field. A known experiment with no participants returns an empty list. An unknown experiment raises `ExperimentNotFound`, which `participants` establishes through `get_assignment_preview` (`experiment-definition-access.md`). `assigned_path_id` and `definition_ref` are absent together for an unassigned participant, and present together otherwise. Whether a cancelled participant keeps them is open decision 4.

### Failure cases

- `UnknownParticipantCode`: no participant has this code, or the code is malformed. The two are not told apart.
- `NoAssignment`: the participant exists, is not cancelled and has no assigned path.
- `ParticipantCancelled` (proposed): the participant was cancelled.
- `InvalidCredential`: the credential is not recognized.
- `ParticipantNotFound`: unknown `participant_id` in `get_assignment` or `lock_assignment`.
- `ExperimentNotFound`: unknown `experiment_id` in `list_participants`.
- `AssignmentLocked`: raised inside `participants` when a researcher action is attempted after the lock.

## Proposed decisions

- One active assignment per participant in V1.
- `participants` owns participant identification for requests after entry, for `runtime` and `ai_interaction` alike.
- `lock_assignment` and `commit_assignment` are the only cross-module writes (`shared-conventions.md`).

## Open decisions

1. Form and lifetime of the credential, and protection against code guessing, bounded by the V1 access-control scope in `release-scope.md`. Real participants need a production decision.
2. Whether `lock_assignment` and the caller's own writes share one transaction (`shared-conventions.md`, open decision 2). Exclusivity above is required either way.
3. Whether a locked assignment may ever be released, for example for a technical failure before any participation. Not allowed unless a research-protocol decision says so.
4. Whether a cancelled participant keeps its assigned path in the listing (Spec 02, OD-7).
5. Whether cancellation and bulk creation are in the release at all (Spec 02, OD-14).
