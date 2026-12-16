# Contract: Participant Entry and Assignment

**Status:** Provisional, pending Yehli's review. Not authorized for independent implementation.
**Owner:** `participants`
**Consumers:** `runtime` (entry, assignment, lock), `ai_interaction` (participant identification), `monitoring` (participant listing)
**V1 scope:** Minimum V1 and Full V1.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors and DTOs.

## Interface

| Operation | Kind | Input | Output |
|---|---|---|---|
| `resolve_entry` | read | `participant_code` | `participant_id`, credential for later requests (form open), and the current assignment: `experiment_id`, `assigned_path_id`, `definition_ref`, `locked` (bool) |
| `identify_participant` | read | credential from a participant request | `participant_id` |
| `get_assignment` | read | `participant_id` | `experiment_id`, `assigned_path_id`, `definition_ref`, `locked` |
| `lock_assignment` | **write** | `participant_id` | The locked assignment: `experiment_id`, `assigned_path_id`, `definition_ref` |
| `list_participants` | read | `experiment_id` | Per participant: `participant_id`, `participant_code`, `assigned_path_id` (for `monitoring`) |

Creating a participant and creating or changing an assignment are researcher actions inside `participants` and are not cross-module operations.

## Behavior and invariants

- `participants` creates or changes an assignment only after `check_path_assignable` succeeds (`experiment-definition-access.md`), and stores the returned `definition_ref` with it.
- Participants are identified by pseudonymous code. No other identifying data crosses this boundary.
- `runtime` stores only `participant_id` and never queries `participants` tables.
- **Locking.** `lock_assignment` is idempotent: repeating it on a locked assignment returns the same values.
  - Locking and reassignment are mutually exclusive. If they race, exactly one succeeds and the outcome is consistent: once a lock has been acknowledged, no reassignment may succeed.
  - A reassignment that wins the race before the lock is reflected in the values `lock_assignment` returns. Callers must use the returned values and not an earlier `get_assignment` or `resolve_entry` result.
  - How exclusivity is achieved is an implementation detail of `participants`.
- `runtime` calls `lock_assignment` before it starts the participant's first activity. The dependency direction stays `runtime` to `participants`.

## Failure cases

- `UnknownParticipantCode`: no participant has this code.
- `InvalidCredential`: the credential is not recognized.
- `ParticipantNotFound`: unknown `participant_id` in `get_assignment` or `lock_assignment`.
- `NoAssignment`: participant exists but has no assigned path.
- `AssignmentLocked`: raised inside `participants` when a reassignment is attempted after the lock.

## Proposed decisions

- One active assignment per participant in V1.
- `participants` owns participant identification for requests after entry, for `runtime` and `ai_interaction` alike.

## Open decisions

1. Form and lifetime of the credential, bounded by the V1 access-control scope in `release-scope.md`.
2. Whether `lock_assignment` and the caller's own writes share one transaction (see `shared-conventions.md` open decision 2). Exclusivity above is required either way.
3. Whether a locked assignment may ever be released, for example for a technical failure before any participation. Not allowed unless a research-protocol decision says so.
