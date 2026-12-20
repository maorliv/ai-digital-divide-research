# Contract: Runtime Activity Context

**Status:** Provisional
**Owner:** `runtime`
**Consumers:** `ai_interaction`
**V1 scope:** Full V1 only. Minimum V1 has no chat, so `runtime` exposes no AI functionality in any condition and `ai_interaction` exposes no chat endpoint.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors and DTOs.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `get_activity_context` | read | `ai_interaction` | `participant_id`, `activity_id` | `ai_access_allowed` (bool), `activity_active` (bool) |

#### Minimum V1

The operation is not required. No chat request, history request or interaction record exists.

#### Full V1

`ai_interaction` calls the operation once for every chat send, every history read and every retry, after it identified the participant through `identify_participant` (`participant-entry-and-assignment.md`).

### Behavior and invariants

- `runtime` is the authority on the activity view, on activity state and on whether AI access is permitted for the participant's current activity. It derives `ai_access_allowed` from the participant's locked assignment and the `definition_ref` recorded for it (`experiment-definition-access.md`), never from client input and never from the latest definition.
- `activity_active` is true only while the activity is in progress. The two values are independent and all four combinations are valid.
- `ai_interaction` owns the chat component, the replaceable synthetic response source, history retrieval and the per-request enforcement. It serves a request only when identification and a fresh activity context from that same request both succeed and show access allowed and the activity active. It never uses a cached or earlier result.
- Any failure, whether a refusal or a technical failure, denies the request. A refusal and a technical failure stay distinguishable to the client.
- A request authorized at receipt is not stopped because the activity ends before its exchange is stored (open decision 3). No chat content is served after authorization fails, no response is displayed after the activity ended, and nothing reopens the chat. The record's `created_at` can be compared with the activity end timestamp from `runtime`. Being authorized and stored does not show that the content was delivered or read.
- The dependency direction is `ai_interaction` to `runtime` only. `runtime` does not import `ai_interaction`. The result describes assigned access. Actual use is recorded only by `ai_interaction` (`ai-interaction-records-access.md`).
- The operation is read-only and returns no task content, output or chat content.

### Failure cases

- `NotAssigned`: the participant has no locked assignment.
- `ActivityNotFound`: `activity_id` is not on the participant's path.

## Proposed decisions

- A refused chat request returns a defined refusal to the client. It is not stored as an AI interaction.
- Where the proposed Full V1 participation screens exist (Spec 03, PD-6), `activity_active` is false for a participant who withdrew and before consent is recorded.

## Open decisions

1. Whether `runtime` or `ai_interaction` records refused attempts for analysis (a research-protocol question).
2. Start and end semantics of an activity. The provisional proposal is a server start after content retrieval and before return, and an end at the receipt of the valid submission that is finally confirmed (Spec 03, A1 and A2). Supervisors decide before final design of the affected specs.
3. The treatment of a chat request that overlaps the end of an activity (Spec 04, OD-1). Recommendation: record an exchange authorized at receipt, serve no content after the end, and leave identification of late messages to the timestamps.
