# Contract: Runtime Activity Context

**Status:** Provisional, pending Yehli's review. Not authorized for independent implementation.
**Owner:** `runtime`
**Consumer:** `ai_interaction`
**V1 scope:** Full V1 only. Minimum V1 has no chat, so `runtime` simply exposes no AI functionality in any condition.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors and DTOs.

## Interface

| Operation | Input | Output |
|---|---|---|
| `get_activity_context` | `participant_id`, `activity_id` | `ai_access_allowed` (bool), `activity_active` (bool) |

## Behavior and invariants

- `ai_interaction` obtains `participant_id` through `identify_participant` (`participant-entry-and-assignment.md`), never from client-supplied ids alone.
- `runtime` is the authority on whether AI access is permitted for the participant's current activity. It derives the answer from the participant's locked assignment and the `definition_ref` recorded for it (`experiment-definition-access.md`), not from client input and not from the latest definition.
- `ai_interaction` must call this operation on every chat request and refuse when `ai_access_allowed` is false or `activity_active` is false.
- Dependency direction is `ai_interaction` to `runtime` only. `runtime` does not import `ai_interaction`.
- The result describes assigned access. Actual use is recorded only by `ai_interaction` (`ai-interaction-records-access.md`).

## Failure cases

- `NotAssigned`: participant has no locked assignment.
- `ActivityNotFound`: `activity_id` is not on the participant's path.

## Proposed decisions

- A refused chat request returns a defined refusal to the client, and the refusal is not stored as an AI interaction.

## Open decisions

1. Whether `runtime` records refused attempts for analysis (a research-protocol question).
2. Start and end semantics of an activity, which determine `activity_active` (defined in the runtime spec and research protocol).
