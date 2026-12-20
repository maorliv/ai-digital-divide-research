# Contract: Shared Conventions

**Status:** Provisional
**Owner:** Joint
**Consumers:** all modules

Only conventions not already defined elsewhere. Timestamps, durations (`duration_ms`), error shape of HTTP APIs and module ownership are defined in `tech.md` and `structure.md` and are not repeated here.

## Proposed decisions

1. **Public interface.** Each module exposes its cross-module interface through its `service.py` functions, with typed DTOs from its `schemas.py`. Consumers import nothing else from another module.
2. **No ORM objects across boundaries.** Providers return DTOs only.
3. **Errors.** Providers raise the named domain exceptions listed in each contract. Routers map them to HTTP responses. Consumers do not catch generic exceptions to handle them.
4. **Reads and writes.** Operations are side-effect free unless a contract marks them as writes. The only cross-module writes in these contracts are `lock_assignment` and the proposed `commit_assignment`.
5. **Opaque references.** Identifiers and `definition_ref` are opaque to consumers, share one type across modules, and are stored and passed back unchanged.
6. **Unknown ids.** Batch lookups omit unknown ids. Single-id lookups raise the named not-found error. A filter-style list read (`list_submissions`, `list_interactions`) returns an empty list for ids it does not hold, so the caller verifies existence through the owner module.
7. **Absent versus empty.** An optional field is absent when it has no value, and an absent value is never replaced by zero or an empty string. A successful read with no items returns an empty result. A read that failed raises an error and is never an empty result.
8. **Allowed dependency directions.** This list states what is permitted. Contract headers state what is used. Every Owner-Consumer pair in a contract header must appear here, there are no reverse or circular calls, and a new direction is a change to this file:
   - `participants` to `experiments`
   - `runtime` to `participants` and `experiments`
   - `ai_interaction` to `runtime` and `participants`
   - `monitoring` to `experiments`, `participants`, `runtime` and `ai_interaction`

## Open decisions

1. Identifier type and format (UUID or integer).
2. Whether cross-module service calls share the caller's database session and transaction or use their own. Resolve before the shared foundation batch. The exclusivity required by `lock_assignment` applies either way. `commit_assignment` needs one shared unit of work with the assignment write, so that the freeze and the assignment succeed or fail together.
3. How retried client writes, notably submission, avoid duplicates (for example an idempotency key). The requirement is in `research-guardrails.md`. The mechanism is a `runtime` design decision and needs peer review.
