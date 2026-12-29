# Contract: Runtime Activity Context

**Status:** Agreed (2026-12-22, Maor and Yehli; DG-09 closed 2026-12-24: Runtime mounts `ChatPanel`, which draws the only mock label; DG-10 closed 2026-12-29: the committed-state authorization read is the decision point, and the stale-tab display is a documented limitation)
**Owner:** `runtime`
**Consumers:** `ai_interaction`
**V1 scope:** Full V1 only. Minimum V1 has no chat, so `runtime` exposes no AI functionality in any condition and `ai_interaction` exposes no chat endpoint.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors and DTOs.

This contract states settled interface guarantees. Items that the cross-spec alignment drafted as proposals are part of the agreed interface with this approval. Implementation decisions are separated as `shared-conventions.md`, decision 11, describes.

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
- `activity_active` is true only while the activity is in progress. The two values are independent and all four combinations are valid. A participant has at most one `in_progress` activity. `activity_active` turns false when the transaction that confirms the submission commits. The activity's end timestamp is the receipt time of that submission (`runtime-results-access.md`) and is earlier than the commit, so a chat request can be authorized in between (open decision 3).
- `ai_interaction` owns the chat component, the replaceable synthetic response source, history retrieval and the per-request enforcement. It serves a request only when identification and a fresh activity context from that same request both succeed and show access allowed and the activity active. It never uses a cached or earlier result.
- Any failure, whether a refusal or a technical failure, denies the request. A refusal and a technical failure stay distinguishable to the client.
- A request whose authorization read of committed state showed the activity active is not stopped because the activity ends before its exchange is stored. That read is the decision point. The receipt time of the chat request is not, and no re-check happens at commit. A request whose read follows the commit of the confirming submission is refused. No chat content is served after authorization fails, and nothing reopens the chat. Client display is suppressed only from the moment the client has learned that the activity or access ended (by a Refusal, by Runtime unmounting the panel or by an activity change). A second browser tab that has not yet learned of the completion can still display a response that was authorized before the commit. This is a documented limitation of the synthetic demo, and no synchronization mechanism between tabs is required unless both developers agree to add one. Submission never waits for chat. A message timestamp is not proof of authorization or delivery. Being authorized and stored does not show that the content was delivered or read. How such records are treated in analysis is open (open decision 3).
- The chat component that `ai_interaction` provides draws the single visible Hebrew label that marks the chat as mocked. `runtime` decides availability, mounts `ChatPanel` (owned by `ai_interaction`, taking only `activityId`) and draws no label of its own. `ChatPanel` reads the credential through `shared/api` (`shared-conventions.md`, decision 10).
- The dependency direction is `ai_interaction` to `runtime` only. `runtime` does not import `ai_interaction`. The result describes assigned access. Actual use is recorded only by `ai_interaction` (`ai-interaction-records-access.md`).
- The operation is read-only and returns no task content, output or chat content.

### Failure cases

- `NotAssigned`: the participant has no locked assignment.
- `ActivityNotFound`: `activity_id` is not on the participant's path.

## Decisions

- A refused chat request returns a defined refusal to the client. It is not stored as an AI interaction.
- If the participation screens of Spec 03, PD-6 ever enter the release (they are not in V1), `activity_active` is false for a participant who withdrew and before consent is recorded.

## Open decisions

1. Recording of refused attempts. **Resolved for V1:** no refused attempt is recorded (Decisions above). **Assigned to Spec 04 (OD-6, RD-4), with the supervisors:** whether `runtime` or `ai_interaction` records refused attempts for analysis. This is a research-protocol decision, required before any real participant.
2. Start and end semantics of an activity. **Assigned to Spec 03 (A1 and A2), with the supervisors.** V1 implements, as an explicit provisional assumption behind single capture points, a server start after content retrieval and before return and an end at the receipt of the valid submission that is finally confirmed. The supervisors approve or change these boundaries before the real study. Changing them changes no operation of this contract.
3. A chat request that overlaps the end of an activity. **Resolved at the interface level** by the behavior above: an exchange whose committed-state authorization read preceded the commit is recorded, no content is served after a refusal, and the client suppresses late display once it knows that the activity or access ended (a stale second tab can display an already-authorized response before it knows, Spec 04 R7 and test F-9). A timestamp comparison with the activity end is a hint and not a proof. **Assigned to Spec 04 (OD-1 and RD-1), with the supervisors:** how such records are identified and treated in analysis, decided before the real study.
