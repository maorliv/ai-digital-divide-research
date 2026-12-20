# Contract: AI Interaction Records Access

**Status:** Provisional
**Owner:** `ai_interaction`
**Consumers:** `monitoring`
**V1 scope:** Full V1 only. Interactions in V1 come from the mocked chat. No real LLM calls. Minimum V1 has no chat, creates no records and `monitoring` does not call this contract.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors, DTOs and absent versus empty. Timestamps follow `tech.md`.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `list_interactions` | read | `monitoring` | `participant_id`, optional `activity_id` | Messages ordered by `sequence` within each activity: `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender` (participant or assistant), `content`, `created_at` |

### Behavior and invariants

- Read-only and append-only from the consumer's view. `content` is the exact persisted text. A record shows that a message was persisted. It does not show that the participant received, displayed or read it, and no field claims otherwise.
- Records do not embed the assigned condition or any configuration. `monitoring` obtains the assigned condition and experienced configuration from `runtime-results-access.md`, and names and planned order from `experiment-definition-access.md`. This keeps assigned access separate from actual use (`research-guardrails.md`).
- **Empty and failed reads.** An empty list means only that no message is recorded for the given ids. It does not show that the ids are valid, and unknown ids also return an empty list. A failed read is raised and is never an empty list. `monitoring` therefore verifies the participant and the occurrence before it reads an empty list as no recorded messages.
- **Linkage (conditional, proposed).** A record carries `participant_id` and `activity_id` and no experiment id. `monitoring` may join records to a roster participant and an occurrence on these two ids only if three guarantees hold:
  - `participant_id` is unique across all experiments and never reused (`participant-entry-and-assignment.md`);
  - each `activity_id` identifies one occurrence of one path (`experiment-definition-access.md`);
  - at most one confirmed submission exists for one `participant_id` and `activity_id` (`runtime-results-access.md`).

  Without them, `monitoring` withholds every message whose join is ambiguous, and the alternative is a record key scoped by experiment, which is a change to this contract. `monitoring` never joins by participant code or by timestamp.
- **Pairing and failed attempts (open decision 1).** The working direction for synthetic Full V1 is that a participant message and its answer are persisted together, so every recorded participant message has a recorded answer directly after it. A failed attempt then leaves no record, which loses failed prompts. If a stored participant message may remain without an answer, the contract must also guarantee how an answer is paired with its message. Without a pairing guarantee `monitoring` shows the ordered records only, and with one it may state only that no reply is recorded as of the read.
- **Mocked chat.** Assistant messages in V1 come from a mocked synthetic source. A message that the source designated as unrelated and its redirect are ordinary records, with no extra field.
- Ordering across activities comes from the planned order in `experiment-definition-access.md`, not from `runtime`. Records are returned in `sequence` order within an activity.

### Failure cases

- No named domain failure. Unknown ids return an empty list. A technical failure is raised.

## Proposed decisions

- Interactions are linked to a participant and an activity by id only, with no copy of runtime data.

## Open decisions

1. Atomic persisted pairs (Spec 04, OD-2 and OD-3) or storing an unanswered participant message with a reliable pairing guarantee (Spec 05, CG-8). Neither is approved.
2. Whether records link directly to a submission or only through `activity_id`. The working direction is the second, under the guarantees above.
3. Provenance fields (model, prompt, response source). Guardrails require them only when real AI is introduced, which is after V1.
4. Ordering across activities and pagination, and a scoped provider key if the linkage guarantees are not agreed.
