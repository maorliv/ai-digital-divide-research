# Contract: AI Interaction Records Access

**Status:** Agreed (2026-12-22, Maor and Yehli)
**Owner:** `ai_interaction`
**Consumers:** `monitoring`
**V1 scope:** Full V1 only. Interactions in V1 come from the mocked chat. No real LLM calls. Minimum V1 has no chat, creates no records and `monitoring` does not call this contract.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors, DTOs and absent versus empty. Timestamps follow `tech.md`.

This contract states settled interface guarantees. Items that the cross-spec alignment drafted as proposals are part of the agreed interface with this approval. Implementation decisions are separated as `shared-conventions.md`, decision 11, describes.

## V1 Contract

### Interface

| Operation | Kind | Allowed callers | Input | Output |
| --- | --- | --- | --- | --- |
| `list_interactions` | read | `monitoring` | `participant_id`, optional `activity_id` | Messages ordered by `sequence` within each activity: `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender` (participant or assistant), `content`, `created_at` |

### Behavior and invariants

- Read-only and append-only from the consumer's view. `content` is the exact persisted text. A record shows that a message was persisted. It does not show that the participant received, displayed or read it, and no field claims otherwise.
- Records do not embed the assigned condition or any configuration. `monitoring` obtains the assigned condition and experienced configuration from `runtime-results-access.md`, and names and planned order from `experiment-definition-access.md`. This keeps assigned access separate from actual use (`research-guardrails.md`).
- **Empty and failed reads.** An empty list means only that no message is recorded for the given ids. It does not show that the ids are valid, and unknown ids also return an empty list. A failed read is raised and is never an empty list. `monitoring` therefore verifies the participant and the occurrence before it reads an empty list as no recorded messages.
- **Linkage.** A record carries `participant_id` and `activity_id` and no experiment id. `monitoring` joins records to a roster participant and an occurrence on these two ids, relying on three guarantees that the agreed contracts state:
  - `participant_id` is unique across all experiments and never reused (`participant-entry-and-assignment.md`);
  - each `activity_id` identifies one occurrence of one path (`experiment-definition-access.md`);
  - at most one confirmed submission exists for one `participant_id` and `activity_id` (`runtime-results-access.md`).

  If any of them is ever withdrawn, `monitoring` withholds every message whose join is ambiguous, and the alternative is a record key scoped by experiment, which is a change to this contract. `monitoring` never joins by participant code or by timestamp.
- **Pairing and failed attempts (synthetic V1).** For synthetic Full V1 a participant message and its answer are persisted in one transaction. In one activity, a participant message has an odd `sequence` and its answer has the next even `sequence`, so every recorded participant message has its recorded answer directly after it. A failed turn leaves no record and loses the prompt of that turn. Both developers support this for synthetic data (Yehli in PR #10, Maor in the PR #14 review). Missing history therefore never shows that no chat was attempted, and `monitoring` never says that a response was generated, lost or failed. Retaining unanswered prompts, if the supervisors require it before real participants, is a later contract extension with an explicit pairing link or marker (open decision 1).
- **Mocked chat.** Assistant messages in V1 come from a mocked synthetic source. A message that the source designated as unrelated and its redirect are ordinary records, with no extra field.
- Ordering across activities comes from the planned order in `experiment-definition-access.md`, not from `runtime`. Records are returned grouped by `activity_id` and in `sequence` order within an activity. The order of the groups carries no meaning, and consumers group by `activity_id`.
- **`created_at`.** A participant message carries the time at which the request was received. An assistant message carries the time at which the response existed. `sequence` is the authority on order, and `created_at` is not proof of authorization or delivery (`runtime-activity-context.md`).
- **Mock disclosure.** `monitoring` states that the chat is mocked wherever it shows history. The chat component of `ai_interaction` draws the single participant-facing label.

### Failure cases

- `InteractionStoreError`: the read failed technically. It is never an empty list, and `monitoring` shows the history as unavailable with a retry.
- No other named domain failure. Unknown ids return an empty list.

## Decisions

- Interactions are linked to a participant and an activity by id only, with no copy of runtime data.

## Open decisions

1. Failed prompts. **Resolved for synthetic Full V1:** atomic persisted pairs, as above. **Assigned to Spec 04 (RD-2) and Spec 05 (OD-9), with the supervisors:** whether lost failed prompts are acceptable or unanswered prompts must be kept, decided before any real participant.
2. Link to a submission. **Resolved for V1:** records link only through `activity_id`, under the guarantees above. **Assigned to Spec 04 (OD-7) and Spec 05:** a direct link to a submission, which would be a contract change.
3. Provenance fields (model, prompt, response source). **Assigned to Spec 04, for V2:** `research-guardrails.md` requires them when real AI is introduced, which is after V1, and their protocol use needs research approval.
4. Pagination and record-size limits. **Resolved for V1:** none, and a consumer reads the whole list. Message length is bounded inside `ai_interaction` as an implementation decision of Spec 04. **Assigned to Spec 04 (OD-12) as provider and Spec 05 as consumer:** pagination and size limits for real data, before real data volumes. Adding them is a contract change.
