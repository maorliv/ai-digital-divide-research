# Contract: Shared Conventions

**Status:** Agreed (2026-12-22, Maor and Yehli; DG-09 closed 2026-12-24: decision 10, `ChatPanel` takes only `activityId`)
**Owner:** Joint
**Consumers:** all modules

Only conventions not already defined elsewhere. Timestamps, durations (`duration_ms`), error shape of HTTP APIs and module ownership are defined in `tech.md` and `structure.md` and are not repeated here.

## Decisions

1. **Public interface.** Each module exposes its cross-module interface through its `service.py` functions, with typed DTOs from its `schemas.py`. Consumers import nothing else from another module.
2. **No ORM objects across boundaries.** Providers return DTOs only.
3. **Errors.** Providers raise the named domain exceptions listed in each contract. Routers map them to HTTP responses. Consumers do not catch generic exceptions to handle them.
4. **Reads and writes.** Operations are side-effect free unless a contract marks them as writes. The only cross-module writes in these contracts are `lock_assignment` and `commit_assignment`.
5. **Opaque references.** Identifiers and `definition_ref` are opaque to consumers, share one type across modules, and are stored and passed back unchanged.
6. **Unknown ids.** Batch lookups omit unknown ids. Single-id lookups raise the named not-found error. A filter-style list read (`list_submissions`, `list_interactions`) returns an empty list for ids it does not hold, so the caller verifies existence through the owner module.
7. **Absent versus empty.** An optional field is absent when it has no value, and an absent value is never replaced by zero or an empty string. A successful read with no items returns an empty result. A read that failed raises an error and is never an empty result.
8. **Allowed dependency directions.** This list states what is permitted. Contract headers state what is used. Every Owner-Consumer pair in a contract header must appear here, there are no reverse or circular calls, and a new direction is a change to this file:
   - `participants` to `experiments`
   - `runtime` to `participants` and `experiments`
   - `ai_interaction` to `runtime` and `participants`
   - `monitoring` to `experiments`, `participants`, `runtime` and `ai_interaction`

9. **Transaction boundaries and sessions, stated per operation.** No general rule of the form "the caller owns the transaction" or "the owner of the written data owns it" applies, because `commit_assignment` writes data of `experiments` inside a transaction of `participants`.
   - **Reads.** A provider function that reads the database takes the caller's `Session` as its first parameter, never commits, rolls back or closes it, and never locks. This also lets `monitoring` run all of its reads for one load in one read-only snapshot on a session that it owns (Spec 05, MA-4). That snapshot is a convention of the `monitoring` read endpoints and not a guarantee between modules. `identify_participant` verifies a credential in memory and takes no session.
   - **Assignment write.** `participants` runs one short transaction: it locks the participant row, calls `commit_assignment` with its `Session`, writes the assignment and commits once. `experiments` never commits, rolls back or closes that `Session`. `participants` acknowledges only after its commit, reports "not saved" only after a confirmed rollback, and reports an unknown commit outcome as unknown.
   - **Lock.** `lock_assignment(participant_id)` takes no caller session. `participants` runs it in its own short `Session` and commits before it returns, so a later failure in the caller cannot undo it. The caller holds no local row lock when it calls it, uses only the returned values, and opens its own write transaction afterwards.
   - **Own writes.** Every other write is a local transaction of the module that owns the data. No operation spans two modules except the assignment write above.
10. **Frontend composition and release scope (synthetic V1).** `runtime` mounts the `ChatPanel` component that `ai_interaction` exports. It is the only cross-feature component export, it takes only `activityId`, and `structure.md` records it. The backend direction list in decision 8 is unchanged, because `runtime` does not call `ai_interaction`. One shared `release_scope` setting, default `minimum`, selects Minimum or Full V1, and the `ai_interaction` router is registered only for `full`. The participant credential travels as a bearer header through `shared/api`. The client keeps the credential in `sessionStorage` for synthetic V1 only, and backend modules never persist or log it (`participant-entry-and-assignment.md`, open decision 1). These three are agreed with this contract (Spec 04, JD-3 to JD-5). They apply to synthetic V1, and real participants need the production decisions named in `participant-entry-and-assignment.md`, open decision 1.
11. **Settled guarantees and implementation decisions.** Each contract settles its interface guarantees: operations, allowed callers, inputs, outputs, invariants, transaction boundaries and failure cases. How a module meets them (schema, constraints, locking, retry mechanism, algorithms and internal names) is an implementation decision of the owning spec. Such a decision is made in that spec's design and is reviewed in the batch that implements it, with mandatory peer review where `development-workflow.md` requires it. An implementation change that alters a guarantee is a contract change. Research-dependent semantics, such as timing boundaries, stay subject to supervisor approval as each contract states, and changing them never needs an interface change unless a contract says so.

## Open decisions

1. Identifier type and format. **Resolved:** UUIDs behind one shared type alias (Spec 01, U-16), as assumed by the Designs of all five specs. Approved by Maor and confirmed by Yehli in his review of PR #19 on 2026-12-21. The alias is built in the shared foundation (FND-1).
2. Transaction boundaries. **Resolved** by decision 9.
3. How retried client writes, notably submission, avoid duplicates. **Resolved at the interface level:** a retried client write carries a client-generated key per logical request, a database uniqueness guarantee prevents a duplicate submission or interaction record, and an uncertain outcome is reported as unknown and never as not saved (`research-guardrails.md`). The mechanisms are implementation decisions of Spec 03 (PA-3 and B5, with a content hash) and Spec 04 (LD-1, with exact-text comparison), reviewed in their batches. The PostgreSQL concurrency and fault-injection tests are a mandatory gate for accepting the complete submission flow, marking it ready or showing it in a demo. An intermediate increment may merge before the gate only if an uncertain outcome fails closed (returns `submission_outcome_unknown`) and nothing claims that a failed attempt persisted nothing.
