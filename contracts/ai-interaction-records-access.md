# Contract: AI Interaction Records Access

**Status:** Provisional, pending Yehli's review. Not authorized for independent implementation.
**Owner:** `ai_interaction`
**Consumer:** `monitoring`
**V1 scope:** Full V1 only. Interactions in V1 come from the mocked chat; no real LLM calls.

Operation names and shapes are logical, not final code. See `shared-conventions.md` for identifiers, errors and DTOs. Timestamps follow `tech.md`.

## Interface

| Operation | Input | Output |
|---|---|---|
| `list_interactions` | `participant_id`, optional `activity_id` | Ordered messages: `interaction_id`, `participant_id`, `activity_id`, `sequence`, `sender` (participant or assistant), `content`, `created_at` |

## Behavior and invariants

- Read-only and append-only from the consumer's view. Messages are returned exactly as delivered.
- Records do not embed the assigned condition. `monitoring` obtains the assigned condition and experienced configuration for the same `participant_id` and `activity_id` from `runtime-results-access.md`, and names from `experiment-definition-access.md`. This keeps assigned access separate from actual use (`research-guardrails.md`).
- An empty list means no recorded use. It is not an error.

## Failure cases

- None specific. Unknown ids return an empty list.

## Proposed decisions

- Interactions are linked to a participant and an activity by id only, with no copy of runtime data.

## Open decisions

1. Provenance fields (model, prompt, response source). Guardrails require them only when real AI is introduced, which is after V1.
2. Whether records link directly to a submission or only through `activity_id`.
