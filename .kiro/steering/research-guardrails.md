---
inclusion: always
---

# Research Guardrails

Scientific and data-integrity constraints that apply across all implementation work. When a guardrail conflicts with a convenience shortcut, the guardrail wins. Do not implement evaluation features in V1 merely because they appear here; these rules govern the final system.

## Condition Enforcement and Measurement Consistency

- Enforce the assigned experimental condition and execution path at the server. Prevent leakage of AI assistance into no-AI conditions and unintended differences between comparable conditions.
- The exact allowed tools, timing boundaries, and task protocol are defined by the approved research spec; do not invent them.
- Use authoritative **server-side timestamps** for all research measurement. Define start/end semantics consistently in the relevant spec. Separate elapsed duration from any optional active-time metric. Distinguish technical interruption from participant behavior. Client timers are not authoritative.
- Log assigned condition separately from actual AI interaction records. Measurement and traceability rules for the assigned-access versus actual-use distinction are authoritative here; see `product.md` for domain vocabulary.
- Where protocol requires standardized prepared AI responses, preserve the exact delivered response and relevant interaction records. Do not silently substitute live responses.

## Data Integrity and Resilience

- Prevent unjustified data loss and duplicate submissions or measurements on retry, refresh, or interruption. Confirmed submissions must remain durable, including in V1.
- Distinguish incomplete participation, timeout, and technical failure. Do not silently fabricate missing values or mark a submission as complete when it is not.
- Exact recovery and autosave features depend on release scope; see `docs/release-scope.md`.
- Persist related state transitions consistently. Retain raw research outputs separately from derived values. Preserve sufficient linkage across: experiment, participant, assigned path, task/variant, condition, submission, and evaluation.

## Traceability and Versioning

- Preserve the configuration actually experienced by each participant. Prevent later definition edits from silently changing the meaning of collected data.
- Separate experiment definitions from recorded execution data.
- Choose the snapshot or versioning mechanism during design, not in steering.
- When real AI is introduced and protocol requires it, record relevant model, prompt, and response provenance. Distinguish actual usage from available access.

## Privacy and Ethics

- **V1 uses synthetic/demo data only**; see `docs/release-scope.md` for the synthetic-data restriction per release. Real participant involvement requires ethics approvals, authorized access, appropriate secure storage, and approved research-data handling — to be confirmed before any real participants are involved.
- Minimize identifiers and sensitive data. Use participant codes or pseudonymous identifiers where appropriate. This is a data minimization principle, not a claim of full anonymity.
- Do not expose raw participant data to unapproved external services.
- Research logging and evaluation access must be consistent with the approved protocol.
- Do not claim compliance or approval that has not been verified.

## Evaluation Independence

- Separate submissions from evaluations. Support blinding of group, condition, and participant background as specified by the protocol.
- Avoid evaluator leakage through metadata or UI.
- Human and LLM evaluation are distinct sources; treat them as such.
- Deterministic weighted-score calculation is application code, not an LLM judgment. Rubric definitions and weights belong to specs and protocol documents.
