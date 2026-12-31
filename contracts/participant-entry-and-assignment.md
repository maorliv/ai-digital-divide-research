# Contract: Participant Entry and Assignment

**Status:** Agreed (2026-12-22, Maor and Yehli; DG-05 closed 2026-12-24 for synthetic V1 only: signed identity-only credential, bearer header; DG-13 closed 2026-12-31: `participant_id` is unique across experiments and never reused, as "Identity" states)
**Owner:** `participants`
**Consumers:** `runtime` (entry, assignment, lock), `ai_interaction` (participant identification), `monitoring` (participant listing)
**V1 scope:** Minimum V1 and Full V1. Researcher cancellation is deferred and not built in V1 (Spec 02, DD-4). Every cancellation clause below is a seam that applies only if a later joint decision puts cancellation in the release through a change of `docs/release-scope.md`.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors, DTOs and absent versus empty.

This contract states settled interface guarantees. Items that the cross-spec alignment drafted as proposals are part of the agreed interface with this approval. Implementation decisions are separated as `shared-conventions.md`, decision 11, describes.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `resolve_entry` | read | `runtime` | `participant_code` | `participant_id`, `credential` and the current assignment: `experiment_id`, `assigned_path_id`, `definition_ref`, `locked` (bool) |
| `identify_participant` | read | `runtime`, `ai_interaction` | `credential` | `participant_id` |
| `get_assignment` | read | `runtime` | `participant_id` | `experiment_id`, `assigned_path_id`, `definition_ref`, `locked` |
| `lock_assignment` | **write** | `runtime` | `participant_id` | The locked assignment: `experiment_id`, `assigned_path_id`, `definition_ref`, `locked_at` (the stored server time of the first lock, timezone-aware UTC) |
| `list_participants` | read | `monitoring` | `experiment_id` | Per participant, ordered by creation time and then `participant_id`: `participant_id`, `participant_code`, and for an assigned participant `assigned_path_id` with the stored `definition_ref`. Where cancellation is in the release, also a `cancelled` indicator. |

Creating a participant and creating, changing or removing an assignment are researcher actions inside `participants`. So are cancellation and the combined creation with an assignment. They are not cross-module operations.

### Behavior and invariants

- **Identity.** Participants are identified by a pseudonymous code and an opaque `participant_id`. A `participant_id` is unique across all experiments, is never reused, and belongs to exactly one experiment. A code is unique across all experiments and resolves to one participant without the experiment as input. No other identifying data crosses this boundary. `runtime` stores only `participant_id` and never queries `participants` tables.
- **Credential.** The `credential` is opaque to every consumer and carries identity only. Only `resolve_entry` issues it, and only for a participant who exists, has an assignment and is not cancelled. Backend consumers (`runtime`, `ai_interaction`, `monitoring`) receive it only as a request value that they pass to `identify_participant`. They never issue, parse, validate or persist it, and they do not log it. Under the synthetic-V1 working policy (open decision 1), the participant client may keep it in `sessionStorage` and send it as a bearer header through the shared API layer on later participant requests. That client-side storage and transport is permitted for synthetic V1 only and is not a backend consumer behavior. `identify_participant` returns the participant it identifies and nothing else. It does not prove an assignment, a lock or that the participant is not cancelled, and it grants no activity access. Activity access is decided per request by `runtime` from the assignment and its lock. Reassignment, unassignment and cancellation do not invalidate a credential, and a later entry does not invalidate an earlier one. Form, lifetime and protection against guessing are open decision 1.
- **Assignment writes.** `participants` stores the path the researcher requested and only the `definition_ref` returned by `commit_assignment` (`experiment-definition-access.md`), in the same unit of work as the assignment, for a first assignment and for every reassignment. The researcher sees a freeze warning before the first assignment of an experiment that is not frozen. Repeating an assignment whose result already holds returns the current state as a success.
- **Combined creation.** When a researcher creates a participant and assigns a path in one action on an experiment that is not frozen, the warning comes first, and cancelling it creates nothing. The creation and the assignment are separate transactions with separate outcomes. A confirmed creation keeps its record, identifier and code whatever the assignment does. After a refused assignment the record is in the state that its confirmed commits left, which is unassigned unless another action assigned or locked it in between. An assignment outcome whose commit is unknown is reported as unknown and never as failed or unassigned. An unknown creation outcome asserts no record, starts no assignment, and is reconciled by repeating the same creation request (same request identifier and requested path).
- **Unassigned participant.** `resolve_entry`, `get_assignment` and `lock_assignment` raise `NoAssignment`. Entry returns no credential. A participant who exists but is unassigned cannot start.
- **Lock.** `runtime` calls `lock_assignment` when the participant asks to start the first activity, never at entry. The call takes no caller session. `participants` commits it in its own short transaction before it returns, and `runtime` holds no local row lock while it calls (`shared-conventions.md`, decision 9). The call is idempotent. A repetition returns the same values and the same stored `locked_at`, which `participants` never regenerates, including after a failure in `runtime`. `runtime` stores the returned `locked_at` as it is and does not generate its own lock time.
- **Serialization.** A lock and a reassignment, unassignment or cancellation of the same participant are applied one after the other, and no acknowledged action contradicts the final state:
  - If a reassignment is applied first, the lock succeeds and returns the reassigned values. Callers use those values, not an earlier `resolve_entry` or `get_assignment` result.
  - If an unassignment is applied first, the lock raises `NoAssignment`, so the start is blocked.
  - Where cancellation is in the release, a cancellation applied first makes the lock raise `ParticipantCancelled`.
  - If the lock is applied first, the competing change is rejected with `AssignmentLocked` and the locked assignment is unchanged.
  - How this is achieved is an implementation detail of `participants`.
- A failure of `runtime` to load the path after an acknowledged lock leaves the assignment locked, and the retry returns the same values. A lock does not show that an activity started.
- **Cancellation (seam, not in V1).** `ParticipantCancelled` is raised by `resolve_entry`, `get_assignment` and `lock_assignment` for a cancelled participant, whether or not an assignment exists, and takes precedence over `NoAssignment` and over any stored assignment values. `identify_participant` keeps recognizing a credential issued earlier. Entry and the lock refuse it. `list_participants` shows the `cancelled` indicator. Cancellation after a lock is refused. Withdrawal by a participant is a separate fact owned by `runtime`.
- **Listing.** `list_participants` carries no lock field and no status field. A known experiment with no participants returns an empty list. An unknown experiment raises `ExperimentNotFound`, which `participants` establishes through `get_assignment_preview` (`experiment-definition-access.md`). Because the preview can raise `ExperimentBusy`, so can the listing. It is a failed read and never an empty list, and `monitoring` treats it as an unavailable roster. `assigned_path_id` and `definition_ref` are absent together for an unassigned participant, and present together otherwise. Whether a cancelled participant keeps them is open decision 4.

### Failure cases

- `UnknownParticipantCode`: no participant has this code, or the code is malformed. The two are not told apart.
- `NoAssignment`: the participant exists, is not cancelled and has no assigned path.
- `ParticipantCancelled` (seam, not raised in V1): the participant was cancelled.
- `InvalidCredential`: the credential is not recognized.
- `ParticipantNotFound`: unknown `participant_id` in `get_assignment` or `lock_assignment`.
- `ExperimentNotFound`: unknown `experiment_id` in `list_participants`.
- `ExperimentBusy` (from `experiment-definition-access.md`): `list_participants` could not establish a snapshot for its existence check. Retryable.
- `AssignmentLocked`: raised inside `participants` when a researcher action is attempted after the lock.

## Decisions

- One active assignment per participant in V1.
- `participants` owns participant identification for requests after entry, for `runtime` and `ai_interaction` alike. A backend consumer never issues, parses, validates or persists a credential. The participant client's `sessionStorage` and the shared API bearer transport are the only permitted credential handling outside `participants`, for synthetic V1 (open decision 1). An invalid, missing or expired credential denies access, and re-entry and the resumption of saved progress belong to `runtime`.
- A participant code is a string of six ASCII digits in V1, drawn from a cryptographic source. A malformed code and an unknown code are not told apart.
- `lock_assignment` and `commit_assignment` are the only cross-module writes (`shared-conventions.md`).

## Open decisions

1. Credential and code guessing. **Resolved for synthetic V1 at the interface level:** the guarantees under Credential above, client storage in `sessionStorage` and a bearer header through `shared/api` (Spec 03, PA-4, and Spec 04, JD-5). `participants` owns code validation (format and uniqueness). **Implementation decision of Spec 02:** an HMAC-signed, identity-only credential valid for 24 hours, with no table and no revocation (DD-3), reviewed in Spec 02, Batch 4. **Assigned to Spec 03:** the limiting of entry attempts by code, because `runtime` owns the entry route. V1 limits no entry attempts, which is acceptable for synthetic data only, and the limit is mandatory before any real participant (Spec 02, DD-5). **Assigned to Spec 02, with the supervisors and the ethics procedure:** the production credential and access decision, required before any real participant.
2. Transaction boundaries. **Resolved** in `shared-conventions.md`, decision 9: the lock commits its own transaction, and the assignment write is one `participants` transaction.
3. Releasing a lock. **Resolved for V1:** a locked assignment is never released. **Assigned to Spec 02, with the supervisors:** whether a research-protocol decision should allow it, for example after a technical failure before any participation.
4. Listing of a cancelled participant. **Assigned to Spec 02 (OD-7):** whether a cancelled participant keeps its assigned path in the listing. It applies only if cancellation enters the release.
5. Cancellation and bulk creation. **Resolved for V1:** deferred and not built (Spec 02, DD-4). **Assigned to Spec 02 (OD-14):** their requirement text stays a proposal until `docs/release-scope.md` is updated jointly.
