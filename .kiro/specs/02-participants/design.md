# Design Document

## Overview

**Status:** Provisional. First design of Spec 02, revised after the PR #13 review. It is written against `main` at commit `9f0e59e` (PR #10, the cross-spec alignment, merged) and against the Spec 01 design of PR #11 at head `bab1c76`, which has since been merged as a provisional design and is not an agreement. Nothing here is approved. The contracts were Provisional when this was written and are now `Agreed` (2026-12-22). `contract-state.json` holds only `null` hashes until a developer records the reviewed hashes. The items under "Shared decisions" that no contract carries need the approvals listed there. Yehli approved merging this design as a provisional baseline. That is not final design approval, not approval of any shared contract or research decision, and not authorization to implement unresolved shared decisions. This document changes no requirements, contract, steering file, synchronization metadata or other spec.

This document designs the `participants` module and its researcher-facing frontend feature for the Full V1 target of `docs/release-scope.md`. The module owns participant records, participant codes, the researcher actions that assign, reassign and unassign a path, participant identification after entry, and the irreversible lock of an assignment. It consumes Spec 01 only through the Experiments service interface and is consumed by Runtime (entry, identification, assignment, lock), AI Interaction (identification) and Monitoring (roster).

### Sources and review input applied

| Source | What it contributes | How this design uses it |
| --- | --- | --- |
| Spec 02 requirements and PR #8 review | Provisional baseline. Yehli recommended deferring bulk creation and researcher cancellation and prioritizing Minimum V1 | Both are excluded from this design (MR-1, DD-4) |
| PR #10 review (merged) | Yehli supports the read-only preview, the whole-definition confirmation and the atomic freeze and assignment. XD-2 may proceed as an explicit provisional assumption. XD-12 defers bulk creation and cancellation. Inline comment on XD-1: the frozen state, issues and definition information shown with the warning must belong to the same snapshot as the confirmation | The warning is drawn only from the preview response (DD-2) |
| PR #11 review (Spec 01 design, open, head `bab1c76`) | Yehli and Codex: the preview must be a consistent snapshot. The shared-transaction convention must not undo a successful Runtime lock when a later step fails (Spec 03 criterion 1.7). Align the allowed callers of `get_definition_labels`. Prioritize the reliable end-to-end flow over optional researcher-interface enhancements. The Spec 01 design now proposes, without merging them, per-operation transaction boundaries (U-2), a read that verifies (`revision`, `frozen_at`) before and after its loads and retries up to three times with a retryable `ExperimentBusy` (U-21), and paths ordered by `(created_at, id)` | The lock owns its transaction (DD-1). The warning comes from one preview, and a busy preview shows no warning (DD-2). This design never calls `get_definition_labels` (DD-6). Researcher enhancements are tiered below the core flow |
| PR #13 review (this design) | Yehli approves merging this design as a provisional baseline, supports DD-1, DD-2, DD-11 and DD-16, and supports DD-3 and DD-5 as provisional assumptions for synthetic V1 only. He asks for four corrections before dependent implementation: explicit transaction boundaries per operation (DD-1), a separation of researcher storage, transport and participant-side credential storage (DD-3, RC-14), distinct confirmed, intervening and unknown outcomes (P3, P19, criterion 1.8, DD-12), and the request identifier lifecycle (DD-11). The review is not final design approval, not contract approval and records no contract hash | Applied in DD-1, DD-3, DD-11, DD-12, "Outcomes of a write", P3 and P18 to P24, RC-14 to RC-17 and the conflict list. Every shared choice stays open for joint review |
| Spec 03 criteria 1.3 to 1.10 | Runtime calls `resolve_entry`, `identify_participant` and `lock_assignment` at defined moments | Interface and error behavior in "Components and interfaces" |
| Spec 05 (merged baseline) | Needs the roster, the stored `definition_ref` and an unknown-versus-empty distinction | `list_participants` shape (DD-6), deep link proposal (DD-7) |

### Design principles

- **One owner per fact.** Participants stores who is assigned to which path and whether that is locked. It never stores or infers progress, timing, completion or use of AI. A lock is not evidence that an activity started.
- **Small, explicit transaction boundaries.** Every operation has a stated owner, `Session`, lock set and commit point (table "Transaction ownership"). Creation, assignment and lock are three separate `participants` transactions. The freeze joins the assignment transaction only, and the lock commits before it returns. No rule is derived from who owns the written data, because the assignment transaction also writes Experiments-owned data.
- **One writer for the lock-protected columns.** Every researcher write to the assignment passes through one row-locked function that refuses a locked row. The lock function is the only code that sets `locked_at`.
- **No history, no cancellation, no automation in V1.** The current assignment is the stored fact. Seams for later additions are named but not built.
- **Proportion.** The design is tiered (see "Delivery tiers and cut order") so that the entry and lock spine that Runtime needs comes first, as the 24 December 2026 prototype date requires.

### Release boundaries of this design

| Capability | This design | Basis |
| --- | --- | --- |
| Create one participant, with or without a path, in one dialog, with create-another | Yes | Requirements 1, 2 |
| Assign, reassign, unassign before the lock | Yes | Requirements 4 to 8 |
| Freeze warning with confirmation | Yes | Requirement 5 |
| Entry, identification, get assignment, lock, roster listing | Yes | Requirements 10 to 13 |
| Researcher cancellation | **No, deferred to V2** | Yehli, PR #8 and PR #10 (XD-12). Requirement 9 is conditional on its inclusion |
| Bulk creation | **No, deferred to V2** | Same. The create-another action covers the need |
| Assignment history | **No, deferred to V2** | MR-1 |
| Automatic allocation | **No, deferred to V2** | Requirements OD-1. Allocation is a researcher decision |

Because cancellation is excluded, requirement text says to treat every participant as not cancelled. No `cancelled_at` column, no `ParticipantCancelled` error and no seventh Monitoring state exist in this design.

### Assumptions this design rests on

| # | Assumption | Source and status |
| --- | --- | --- |
| AS-1 | Spec 01 provides `get_assignment_preview` (with `path_name` per path, paths ordered by `(created_at, id)`, one consistent snapshot of content **and frozen state**, and a retryable `ExperimentBusy` when no snapshot is reached after three attempts) and `commit_assignment`, as proposed in the Spec 01 design of PR #11 (head `bab1c76`, U-2, U-4, U-21) | Spec 01 recommendations, merged with PR #11 as a provisional design and not jointly approved. Yehli supports the direction (PR #10) and asked for the consistent snapshot and the transaction clarification (PR #11). Participants uses these guarantees only as stated there, and treats a busy preview as no preview |
| AS-2 | The Spec 01 table `execution_paths` keeps `UNIQUE(id, experiment_id)` so that a composite foreign key can bind a participant's path to the participant's experiment | Spec 01 design, constraint table. A cross-module foreign key is allowed by `structure.md` and grants no read access |
| AS-3 | Identifiers are UUIDs behind one shared alias | Spec 01 U-16. Carried by the Agreed `shared-conventions.md`, open decision 1 (2026-12-22) |
| AS-4 | The credential assumption of XD-2: opaque, identity-only, grants no activity access, issued only by `resolve_entry` | XD-2 is carried by the Agreed `participant-entry-and-assignment.md` (Credential, 2026-12-22). The signed 24-hour form is Maor's recommendation (MR-3, DD-3) |
| AS-5 | No researcher login in V1. Researcher endpoints sit under one route area | XD-13. Synthetic demonstrations only. Routing approval proposed in `docs/decisions.md`, DEC-001 |
| AS-6 | Researcher cancellation is not in V1 | Yehli's recommendation, XD-12. `docs/release-scope.md` lists neither cancellation nor bulk creation, so no scope change is needed |
| AS-7 | The participant client keeps the opaque credential in `sessionStorage`. The storage belongs to Runtime and the shared API layer, not to the researcher feature | Spec 03 PA-4 (head `cfbd204`). The Agreed contracts (`participant-entry-and-assignment.md`, open decision 1, and `shared-conventions.md`, decision 10) permit it for synthetic V1 only |
| AS-8 | The researcher interface may keep the three-field pending creation metadata in the tab's `sessionStorage` for synthetic V1 | Decided 2026-12-27 (DG-06): approved for synthetic V1 only. It is not part of any contract. The page-memory behavior stays only for a tab where storage is unavailable (DD-11) |

## Evaluation of Maor's recommendations

The planning recommendations are proposals, not joint agreements. The verdict below records the engineering judgment applied to each. Where the judgment adds a condition or a deviation, the consequence is in the section named in the last column.

| # | Recommendation | Verdict | Judgment | Detail |
| --- | --- | --- | --- | --- |
| MR-1 | Store the current assignment in `participants`. Derive status from assignment and lock fields. Defer history, bulk creation, cancellation and automatic allocation | Adopt, with two small additions | Research data exists only after the lock, and the lock freezes the assignment, so a history of pre-lock corrections has low research value. Deferral also matches Yehli's PR #8 and #10 positions. Added: `assigned_at` (required by criterion 15.3) for the current assignment only. Nothing records earlier assignments. Operational logs are not a substitute, because they are not research records and may not hold research content. The deviation from requirement OD-16, which recommended recording every change, is a known gap stated in DD-4 | Data models, DD-4 |
| MR-2 | UUID identifiers. Globally unique random six-digit codes stored as strings | Adopt, with a flagged risk | UUIDs follow the Spec 01 alias. A six-digit code is easy for a participant to type but is guessable. With 100 participants about 1 in 10,000 random guesses hits a valid code, so a few thousand attempts have a realistic chance. That is acceptable for the synthetic demonstration (XD-13) and blocks any real participant. The database check allows 6 to 12 digits so that lengthening needs no migration. Collisions are resolved by retry under a unique constraint. Limiting entry attempts is owned by the Runtime entry route and is not part of V1 (DD-5) | DD-5, Error handling |
| MR-3 | Signed 24-hour identity-only credentials without a token table | Adopt, as an HMAC-SHA256 token using only the standard library | A table adds nothing while cancellation and withdrawal are out of scope, because activity access is decided per request by Runtime. The cost is that a credential cannot be revoked before it expires, and a changed secret invalidates every credential. Re-entry with the code restores the session, so this is acceptable. A new dependency (JWT or itsdangerous) is avoided because the payload is two fields | DD-3 |
| MR-4 | Adopt Spec 01's shared transaction, definition reference, consistent assignment preview, freeze confirmation and shell revalidation | Adopt, with one correction | The assignment transaction is owned by Participants and joined by `commit_assignment`. The correction is that the same convention must not be applied to `lock_assignment`: Spec 03 criterion 1.7 and criterion 11.11 of this spec require the lock to survive a later Runtime failure, so the lock commits its own transaction (DD-1). The warning is built only from the preview response, never mixed with other experiment data (DD-2) | Architecture, DD-1, DD-2 |
| MR-5 | Preserve separate creation and assignment transactions, retry safety, irreversible locking and concurrency guarantees | Adopt, and make the mechanisms explicit | Creation commits before assignment starts. Retry safety uses a client-supplied request identifier scoped to the experiment, stored with the requested path so that a reused identifier is detected. A replayed creation only returns the existing participant and never re-runs the assignment (DD-11). Repeating an assignment that already holds is a no-op success, a precondition on the expected current path stops delayed or concurrent writes, including the second transaction of a combined creation, from overwriting newer ones (DD-16), and the lock is idempotent. Serialization uses one `FOR UPDATE` on the participant row in every write. Irreversibility is enforced by one writer and by tests. A database trigger is not added (DD-13) | Architecture, Correctness properties |
| MR-6 | Researcher interface: Participants tab, clickable summary filters, searchable roster, path filter, copyable codes, allocation bars, counts beside path choices, no recommended path, single creation dialog with optional assignment and create-another, reassignment, unassignment, freeze warnings, proposed Monitoring deep links. Never infer execution from locking | Adopt, tiered | Counts per path are functionally needed because allocation is manual, so they are in the core. Filters, search and create-another are cheap over one client-side roster model. Allocation bars and deep links are optional enhancements and are the first items cut, in line with Yehli's priority for the end-to-end flow. No default path is preselected, no path is ordered by fill level and no imbalance coloring exists, so the interface cannot suggest an allocation | Researcher interface, Delivery tiers |

## Architecture

### Component view

```mermaid
flowchart LR
    subgraph FE[Frontend: features/participants]
        Tab[ParticipantsTab]
        Dlg[Create and assign dialogs]
        Model[rosterModel.ts: filters and counts]
    end
    subgraph BE[Backend module participants]
        Router[router.py: researcher HTTP]
        Mgmt[management.py: create, assign, unassign, roster]
        Svc[service.py: cross-module interface]
        Cred[credentials.py: sign and verify]
        Codes[codes.py: code generation]
        Models[models.py]
    end
    DB[(PostgreSQL)]
    Exp[experiments.service]
    Run[runtime]
    AI[ai_interaction]
    Mon[monitoring]
    Shell[Experiment shell, Spec 01]

    Tab --> Model
    Tab --> Router
    Dlg --> Router
    Dlg -->|revalidate after assignment| Shell
    Router --> Mgmt
    Mgmt --> Codes
    Mgmt -->|preview, commit in own transaction| Exp
    Svc --> Cred
    Svc --> Models
    Mgmt --> Models
    Models --> DB
    Run -->|resolve_entry, get_assignment, lock_assignment| Svc
    Run -->|identify_participant| Svc
    AI -->|identify_participant| Svc
    Mon -->|list_participants| Svc
```

### Backend layout

Files follow `structure.md` and the Spec 01 layout. Only `service.py` and the DTOs in `schemas.py` are visible to other modules.

| File | Responsibility |
| --- | --- |
| `router.py` | Researcher HTTP under `/api/v1/researcher/...`. Sync `def` endpoints. Maps domain exceptions to responses. Each route commits explicitly as its last step before it builds a success response |
| `management.py` | Researcher use cases: create, assign, unassign, roster overview, assignment preview for the dialog. Contains the single assignment writer |
| `service.py` | Cross-module interface: `resolve_entry`, `identify_participant`, `get_assignment`, `lock_assignment`, `list_participants` |
| `credentials.py` | Issue and verify the signed credential. Pure functions over a secret and the injectable clock |
| `codes.py` | Generate a six-digit code with `secrets.randbelow`. Takes a source of randomness so tests can force collisions |
| `models.py`, `schemas.py`, `errors.py` | SQLAlchemy model, Pydantic schemas and DTOs, domain exceptions |
| `seed.py` | Synthetic participants (criterion 15.6). Uses the service functions, never raw updates, so invariants hold |

`participants` imports `experiments.service` and its DTOs only. It reads no `experiments` table. `core/` supplies the `Session` factory and the injectable clock.

### Transaction ownership

Each operation has one owner of its transaction, one `Session`, one set of locks and one commit point. The table states them side by side so that they can be reviewed together. It follows the Agreed `shared-conventions.md`, decision 9 (DD-1). It does not derive a rule from who owns the data that is written: the assignment transaction also writes Experiments-owned data.

| Operation | Owner and `Session` | Locks held | Commit point | If a later step fails, or the outcome is unknown |
| --- | --- | --- | --- | --- |
| Create participant | `participants`, researcher request, own `Session`. Transaction 1 inserts the row with `ON CONFLICT (experiment_id, creation_request_id) DO NOTHING` | The unique-key insert only | Once, by `participants`, before any assignment starts. A replay finds the row and ends there without an assignment step | A confirmed rollback leaves nothing and returns a definite error. An unknown commit returns `CREATION_NOT_CONFIRMED` and asserts no record, and no assignment starts. A confirmed creation is never undone by what follows (criterion 1.8) |
| Assign, reassign (also the second transaction of a combined creation) | `participants`, researcher request, one `Session`. It locks the participant row, checks the lock and the expected path, calls `experiments.commit_assignment(db, ...)` with this `Session` and writes the assignment | Participant row, then experiment row (inside `commit_assignment`), until the commit or rollback | Once, by `participants`. The freeze, if one is needed, and the assignment become visible together. If the experiment was already frozen the commit writes nothing | A confirmed rollback leaves neither. An unknown commit (`ASSIGNMENT_NOT_CONFIRMED`) leaves both stored or neither, and no rollback is assumed. `experiments` never commits, rolls back or closes this `Session` |
| Unassign | `participants`, researcher request, one `Session` | Participant row | Once, by `participants`. No call to Experiments | A confirmed rollback leaves the assignment. An unknown commit uses `ASSIGNMENT_NOT_CONFIRMED`. Unassignment never changes the freeze (criterion 8.3) |
| Lock, requested by Runtime (`lock_assignment`) | `participants`, **its own short `Session`**, never the caller's | Participant row, inside that short transaction only | Once, by `participants`, **before** it returns the values | Nothing in Runtime can undo it. If the commit outcome is unknown no values are returned and the caller gets a technical error. A retry returns the same values or locks now |
| Path retrieval after the lock (Runtime calls `experiments.get_execution_path`) | Runtime's `Session`, read only. Runtime holds no local row lock when it calls `lock_assignment`, uses only the `experiment_id`, `assigned_path_id` and `definition_ref` returned by the lock, and fetches the path before any local write | None. Reads never lock | None | A retrieval failure returns an error, starts no activity and leaves the assignment locked. The retry is the idempotent lock, which returns the same values (criteria 11.9 and 11.11, Spec 03 criteria 1.5 and 1.7). The lock is not evidence of a start |
| Start of the first activity | Runtime, a local write transaction opened only after the path was retrieved (Spec 03) | Runtime's own rows | Once, by Runtime | Outside this module. A failure leaves the assignment locked and no activity started |
| Reads (`resolve_entry`, `get_assignment`, `list_participants`) | The caller's `Session`, read only | None | None | A read that fails raises an error and is never an empty result |
| `identify_participant` | None. Verifies the credential in memory | None | None | `InvalidCredential` |

`lock_assignment(participant_id)` therefore takes no session parameter. For the functions of `experiments` the Spec 01 design states the same boundary per operation (its U-2) and says that its "session first" rule covers only Experiments functions. Both documents state the boundary of the Agreed `shared-conventions.md`, decision 9 (2026-12-22).

### Concurrency and the lock

All writes to the assignment columns begin with `SELECT ... FROM participants WHERE id = :id FOR UPDATE` and finish before the next write on that row can start. Two writes to the same participant are applied one after the other, and no acknowledged outcome contradicts the final stored state (criteria 12.1 to 12.6).

| Race | Outcome |
| --- | --- |
| Reassignment applied before the lock | The reassignment succeeds. The lock then returns the reassigned values (criterion 12.2) |
| Unassignment applied before the lock | The lock raises `NoAssignment` and locks nothing (criterion 12.3) |
| Lock applied first | The researcher write raises `AssignmentLocked` and changes nothing (criterion 12.4) |
| Two researcher writes | Applied in one order. The final state equals that order (criterion 12.5) |
| Repeated lock | Returns the same values and the same stored `locked_at`. It writes nothing (criterion 11.2) |
| Lost response on assignment | A repeat for the same unlocked path through the explicit assignment action returns the current assignment as success and writes nothing, so Experiments is not called again (criterion 6.12). That success shows that the target is current. It does not show which request wrote it |
| Delayed or concurrent write with a stale view | An assignment write that states what the writer saw as current (`expected_path_id`: a path identifier, or an explicit null for "unassigned") is checked against the stored path under the row lock. If the stored path differs and the requested state does not already hold, the write fails with `ASSIGNMENT_CHANGED` and changes nothing. An omitted field means no precondition (DD-16) |
| Change between the creation commit and its assignment transaction | The assignment transaction of a new creation request is the same writer with an explicit expected null. If another researcher meanwhile assigned a different path, the request fails with `ASSIGNMENT_CHANGED`. If the participant was locked, it fails with `ASSIGNMENT_LOCKED`. If the same path was assigned, it succeeds without a write. In every case the participant created stays and nothing set by the other researcher is overwritten |
| Replayed creation request | Returns the existing participant in its current state and never runs the assignment step, so it cannot overwrite a later reassignment, unassignment or lock (DD-11) |
| Two creation requests with the same identifier at once | One insert wins on the unique key. The other finds the winner's row and returns it as a replay. A different requested path under the same identifier is refused with `REQUEST_ID_MISMATCH` |
| Connection lost, or no answer, at the `COMMIT` of an assignment write | The outcome is unknown. Freeze and assignment are one transaction, so both are stored or neither is. No rollback is assumed. The state read afterwards is an observation (see "Outcomes of a write"). A retry is only the explicit assignment action with the original expected state, which respects a lock and a competing change |
| Connection lost, or no answer, at the `COMMIT` of a creation | The outcome is unknown. The response asserts no record and no code, and no assignment step starts. The same request (same identifier, same requested path) reconciles it: it replays the committed row, or creates it now |

The lock order is participant row first, then experiment row (inside `commit_assignment`). `lock_assignment` and unassignment never touch the experiment row. Two researchers assigning two participants of one experiment serialize on the experiment row and cannot deadlock, because no code path locks an experiment row before a participant row.

### Outcomes of a write

A response claims only what its evidence supports. The vocabulary below separates four cases for the assignment part (a to d) and keeps the creation outcome apart from the assignment outcome. The same vocabulary applies to standalone assign, reassign and unassign.

| Case | Evidence | Assignment outcome | What the response may claim |
| --- | --- | --- | --- |
| (a) Confirmed rollback, nothing changed by this attempt | Experiments rejected the commit, or the write failed and `ROLLBACK` completed, or the server answered the `COMMIT` statement with an error, which means it rolled the transaction back | `refused`, with the rejection code, or `ASSIGNMENT_NOT_SAVED` for a confirmed write failure | This attempt wrote nothing and froze nothing |
| (b) Another writer's change | The check under the participant row lock found a lock, or a stored path that differs from `expected_path_id` while the requested state does not hold | `refused`, with `ASSIGNMENT_LOCKED` or `ASSIGNMENT_CHANGED` | This attempt wrote nothing. The participant may be assigned, reassigned, unassigned or locked by another action. The response never says "unassigned" or "unchanged" without an observation |
| (c) Uncertain commit | The connection was lost, or `COMMIT` got no answer (an error raised by the call does not by itself prove a rollback) | `unknown`, with `ASSIGNMENT_NOT_CONFIRMED` | Neither success nor failure. Freeze and assignment are both stored or neither. The code is the one of Spec 02 DD-12 and the outcome is `unknown`, not `failed` |
| (d) Confirmed success | `COMMIT` returned, or the requested path was already current and unlocked (criterion 6.12) | `assigned` | The target state holds. An already-current target does not show that this request wrote it |

Rules:

- **Creation outcome.** Separate from the assignment outcome: `created` (the creation commit is confirmed), a replay (`replayed`, 200), or `CREATION_NOT_CONFIRMED` (503, unknown). An unknown creation asserts no record and shows no code, and no assignment step starts. Once a creation is confirmed the record, its identifier and its code are preserved whatever the assignment part does.
- **Observed state is not proof.** After an outcome the interface reads the current participant state and labels it as an observation. The observation says what is stored now. It does not say which request produced it, because another researcher may have written the same path. After `unknown`, an observed assignment to the requested path is consistent with success and is not proof of it.
- **No blind resend.** After `unknown`, the interface refreshes the roster and the preview and offers the explicit assignment action. It never replays the creation request to reassign.
- **Explicit retry.** The retry sends the original `expected_path_id` (an explicit null for a participant that was shown as unassigned). Under the participant row lock it respects the lock (`ASSIGNMENT_LOCKED`), a competing change (`ASSIGNMENT_CHANGED`) and the confirmation rules, and it treats only an already-current, unlocked target as an idempotent success (criterion 6.12).
- **Limit.** The precondition compares stored paths. A change that returns to the same path between two reads (assign A, another researcher sets B and then A again) is not detected. A version counter would detect it (DD-16, alternative not adopted).
- **Classification.** A failure raised by the database server for a statement is a confirmed rollback of that transaction. A broken connection, a timeout or a missing reply is unknown. The code that classifies must not treat a generic commit exception as a rollback.

Criterion 1.8 and the combined-creation clause of the contract said that the participant stays "unassigned". That holds only for case (a) or an unchanged state. The final cross-spec alignment amended criteria 1.8, 1.11, 14.4 and 14.12, edge case E2 and the contract clause (RC-15, RC-17) to separate the creation outcome from the assignment outcome and to report an unknown commit as unknown.

### Credential

The credential is `v1.` followed by the unpadded base64url of a JSON payload and the unpadded base64url of its HMAC-SHA256 signature, joined with dots. The payload holds `sub` (the participant id), `iat` and `exp` (seconds from the injectable clock) and the version. The signing secret comes from the environment variable `PARTICIPANT_CREDENTIAL_SECRET`, which must be at least 32 bytes. The application refuses to start without it outside tests.

- Verification checks the version, recomputes the signature, compares with `hmac.compare_digest`, then checks `exp`. Any failure raises `InvalidCredential`, without saying which check failed.
- Lifetime is 24 hours from issue. There is no refresh. A participant whose credential expired enters again with the code, and Runtime resumes saved progress (criterion 10.12).
- The credential carries identity only. It proves nothing about assignment, lock or activity access, which Runtime decides per request (criterion 10.17).
- Reassignment and unassignment do not invalidate it (criterion 10.18). Rotating the secret invalidates all credentials, which is an operator action.
- `identify_participant` does not query the database. A participant row that no longer exists would surface at the next `get_assignment` as `ParticipantNotFound`.
- The credential and the code never appear in operational logs (criterion 15.4).

The format is a small custom construction on standard primitives. The tests listed under "Testing strategy" cover tampering, truncation, wrong version, expiry and a payload from another secret.

#### Where the code and the credential may travel and rest

Three surfaces are kept apart. The first is a rule about the researcher feature. The second is a rule about every transmission. The third is a provisional policy for the participant client that Runtime and the shared API layer own.

| Surface | Rule |
| --- | --- |
| Researcher browser persistence | The researcher feature writes no participant code, credential, confirmation token, participant record or roster search text to `localStorage`, `sessionStorage`, IndexedDB, cookies, the URL, router state or history state. It shows codes only in the roster and in creation responses, rendered on the page. The one provisional exception is the pending creation metadata of an unresolved creation: the experiment identifier, the `request_id` and the requested path identifier (or null), kept in the `sessionStorage` of the same tab and nothing else (DD-11, "Pending creation metadata") |
| Shared transport and logs | A code appears only in the body of the Runtime entry request. The credential appears only in the body of the entry response and then in a request header (the bearer header of Spec 04 OD-14). A code or a credential never appears in a URL path, a query string, router or history state, an error detail, a log line or an access log. Server request logging omits request bodies and credential headers |
| Participant-side storage (provisional, synthetic V1) | Spec 03 PA-4 keeps the opaque credential in the participant tab's `sessionStorage`, in code owned by Runtime and the shared API layer. Decided 2026-12-27 (DG-06): approved for synthetic V1 only (AS-7, DD-3). A new decision is required before any real participant. It is a bearer value: anyone who can run script in that page can read it, and a stateless credential cannot be revoked before it expires. It is not placed in `localStorage` |

An invalid, missing or expired credential raises `InvalidCredential`, and the consumer denies access. Re-entry with the code and the resumption of saved progress belong to Runtime. Spec 04 calls `identify_participant` with the value it received and its backend never parses, issues, validates or persists a credential. The participant client storage and bearer transport of the synthetic-V1 policy are separate and permitted.

### Code generation

`codes.py` draws a number with `secrets.randbelow(10**6)` and formats it as six digits with leading zeros, stored as text. Each attempt inserts inside a savepoint (`begin_nested`) so that a unique violation does not abort the creation transaction. The insert uses `ON CONFLICT (experiment_id, creation_request_id) DO NOTHING`, so a duplicate request identifier is never mistaken for a code collision. Only a violation of the code constraint triggers a new draw. The loop stops after 10 attempts with `CodeSpaceExhausted` (a server error). With one million codes this occurs only after the space is nearly full, which no V1 demonstration approaches.

Entry input is normalized by trimming surrounding whitespace and accepting only a string of ASCII digits whose length equals the code-length constant (six in V1). Anything else is `UnknownParticipantCode`, so a malformed code and an unknown code are indistinguishable (criterion 10.2).

## Components and interfaces

### Cross-module service interface

Signatures are logical. Code and OpenAPI become authoritative once they exist. Errors are the named domain exceptions of the contract. All return DTOs from `schemas.py` and never ORM objects.

| Function | Kind | Result and errors |
| --- | --- | --- |
| `resolve_entry(db, participant_code)` | read | `EntryResult`: `participant_id`, `credential`, `experiment_id`, `assigned_path_id`, `definition_ref`, `locked`. `UnknownParticipantCode`. `NoAssignment`, with no credential, for an unassigned participant |
| `identify_participant(credential)` | pure | `participant_id` (`EntityId`). `InvalidCredential` |
| `get_assignment(db, participant_id)` | read | `AssignmentView`: `experiment_id`, `assigned_path_id`, `definition_ref`, `locked`. `ParticipantNotFound`, `NoAssignment` |
| `lock_assignment(participant_id)` | **write, own transaction** | `LockedAssignment`: `experiment_id`, `assigned_path_id`, `definition_ref`, `locked_at` (the stored first-lock time, never regenerated). `ParticipantNotFound`, `NoAssignment`. Idempotent |
| `list_participants(db, experiment_id)` | read | List of `ParticipantListItem`: `participant_id`, `participant_code`, and for an assigned participant `assigned_path_id` together with the stored `definition_ref`. Ordered by `created_at`, then `participant_id`. `ExperimentNotFound`, and `ExperimentBusy` when the existence check could not establish a snapshot (retryable) |

Rules:

- `resolve_entry` and `get_assignment` change nothing. `resolve_entry` computes a credential and writes no row (criterion 10.14).
- `list_participants` has no lock field and no status field (criteria 13.3, 13.6). `assigned_path_id` and `definition_ref` are present together or absent together.
- An unknown experiment is told apart from a known empty one by calling `experiments.get_assignment_preview`, which raises `ExperimentNotFound` for an unknown experiment (`participant-entry-and-assignment.md`, Listing). The preview evaluates every path, which is more work than an existence check needs. The cost is negligible at demonstration scale. A smaller Experiments operation would be an optimization (DD-6).
- `AssignmentLocked` is raised inside `participants` for researcher actions. It is not a cross-module call result.
- `ParticipantCancelled` does not exist in V1 (DD-4).

### Researcher HTTP resources

The base path is `/api/v1/researcher`. The table is illustrative. OpenAPI is authoritative once it exists and is not maintained by hand.

| Resource | Method | Notes |
| --- | --- | --- |
| `/experiments/{experiment_id}/participant-overview` | GET | Roster and per-path facts for the tab: `experiment_id`, `frozen`, per path `path_id`, `path_name`, `assignable` and `issues`, and per participant `participant_id`, `code`, `status`, `assigned_path_id`, `created_at`, `assigned_at`. Contains **no confirmation** |
| `/experiments/{experiment_id}/assignment-preview` | GET | The Experiments preview for the dialogs, including the `confirmation`. This is the only response from which a freeze warning is built |
| `/experiments/{experiment_id}/participants` | POST | Body: `request_id`, optional `path_id`, optional `confirmation`. Creates, then assigns in a second transaction. Responds 201 with `creation: created`, the participant and an `assignment` outcome (`none`, `assigned`, `refused` or `unknown`, see "Outcomes of a write"), 200 with `replayed: true` when the request identifier was already used for this experiment with the same requested path, or 503 `CREATION_NOT_CONFIRMED` when the outcome of the creation commit is unknown |
| `/participants/{participant_id}/assignment` | PUT | Body: `path_id`, optional `expected_path_id` (three meanings, below), optional `confirmation`. Assign or reassign. A success no-op when the current unlocked path already equals `path_id`. A confirmed rollback gives `ASSIGNMENT_NOT_SAVED`. An unknown commit gives 503 `ASSIGNMENT_NOT_CONFIRMED` |
| `/participants/{participant_id}/assignment` | DELETE | Optional `expected_path_id` (three meanings, below). Unassign. A success no-op when the participant is already unassigned. Failure outcomes follow the same vocabulary as the PUT |

**The expected-path precondition has three distinct states.** The field is optional and nullable, and the server tells apart a field that is **omitted** from one that is **present with a null value**:

| Request | Meaning |
| --- | --- |
| `expected_path_id` omitted | No precondition. The write is unconditional and is serialized only by the row lock. The researcher interface never omits it. Seed code and tests may |
| `expected_path_id` present and `null` | The writer saw the participant as unassigned. The write proceeds only if no path is stored |
| `expected_path_id` present with a path identifier | The writer saw that path as current. The write proceeds only if it is still the stored path |

The check runs under the participant row lock, after the lock check and after the "requested state already holds" shortcut: locked gives `ASSIGNMENT_LOCKED`, a requested state that already holds succeeds without writing, and only then a mismatch gives `ASSIGNMENT_CHANGED`. The implementation must read presence from the parsed body (for example the set of fields supplied in Pydantic), because a default of `None` would make an omitted field and an explicit null indistinguishable, and the interface's "unassigned" precondition would silently become "no precondition".

`status` is derived once on the server from the stored fields and takes one of `unassigned`, `assigned`, `locked`. The interface never computes it from other fields. The overview shows no `locked_at`, because the time of the lock is close to a start request and could be misread as the start of an activity.

The request identifier is a client-generated UUID that identifies **one logical submission** of the creation dialog. Every send of that submission, including a retry after a lost reply, carries the same identifier and the same requested path (`path_id`, or null). It is scoped to the experiment in the path. Creation then has these outcomes:

- **New request.** The server inserts the participant and commits it (the creation part). Only after a confirmed commit does it run the optional assignment in a second transaction. That is the ordinary assignment writer with an explicit `expected_path_id` of null, so it cannot overwrite what another researcher did after the creation committed. The response is 201 with `creation: created`, the participant and its code, and `assignment.outcome` of `none` (no path requested), `assigned`, `refused` or `unknown` (see "Outcomes of a write"). `refused` carries the code: `PATH_NOT_ASSIGNABLE` (with the single reason code), `CONFIRMATION_REQUIRED`, `CONFIRMATION_STALE`, `ASSIGNMENT_CHANGED`, `ASSIGNMENT_LOCKED` or `ASSIGNMENT_NOT_SAVED`. `unknown` carries `ASSIGNMENT_NOT_CONFIRMED`. The response also carries the participant's current stored state, read after the outcome and labelled as an observation, and the interface reloads the overview (criteria 1.11, 4.10).
- **Unknown creation.** If the creation commit is lost or unanswered, the server answers 503 `CREATION_NOT_CONFIRMED`. The body names no participant and no code, and no assignment step has started or will start from this response. The client reconciles by sending the original request again. The retry either finds the committed row and replays it (200, no assignment step, so a requested path is then assigned only by the explicit assignment action), or inserts the row now and continues as a new request.
- **Replay.** The identifier already exists for this experiment and the requested path equals the stored requested path. The server returns 200 with the participant in its **current** state and `replayed: true`. It runs no assignment step, no `commit_assignment` and no write, so it cannot overwrite a later reassignment, unassignment or lock. A replay is not an assignment retry. If the participant is unassigned and the researcher wants the path, the interface offers the explicit assignment action, which uses a fresh preview and confirmation.
- **Reused identifier.** The identifier exists for this experiment with a different requested path. The server refuses with `REQUEST_ID_MISMATCH` and changes nothing. The same identifier under another experiment is an unrelated request, because the key is scoped by experiment. A mismatch is a conflict. It is never a signal to retry: the client does not retry it, does not allocate a new identifier for it and does not create a participant because of it.

**What the client must do with the identifier.** It generates one identifier per logical submission and freezes the identifier and the requested path (including null) at the first send. It reuses both for every retry of that submission. When the outcome is unknown it reconciles with the original request, and it does not allocate a new identifier on a timeout, on closing and reopening the dialog or on a changed path. It uses a fresh identifier only for a new logical submission after a confirmed or definitely rejected outcome. A restored entry is never submitted automatically. Only the researcher's explicit retry action sends the request. The retry is a real request, not a read: it replays the participant if the original had committed (200), and creates it now, with the assignment step, if the original never reached the server or never committed (201). `REQUEST_ID_MISMATCH` is not an unknown outcome. The client shows a conflict message, sends no further request, allocates no identifier and creates nothing, and any new creation is a new explicit submission by the researcher. Assignment recovery is a different operation: the PUT of the explicit assignment action with the original expected state, never a creation retry. While the outcome is unresolved the interface also keeps the three fields in the tab's `sessionStorage` so that a same-tab reload can restore the submission (see "Pending creation metadata"). The server stores only the unique key and the requested path, and nothing about retries.

The first request stores the requested path (or null) beside the identifier. The confirmation is not part of that comparison, because a legitimate retry after a refreshed warning carries a new confirmation.

**Pending creation metadata (approved 2026-12-27 for synthetic V1 only, DG-06).** The aim is to recover an unresolved creation after a same-tab reload, without storing anything that identifies a participant.

- **What is stored.** One `sessionStorage` entry per experiment, under the key `participants:pending-creation:v1:<experiment_id>`. The value is a JSON object with exactly three fields: `experiment_id`, `request_id` and `path_id` (a path identifier, or null). Nothing else is stored: no participant code, credential, confirmation token, participant record, response body, roster search text or timestamp.
- **When it is written.** Before the first send of a submission, so that a reload during the request still finds it. If the write fails, see "Unavailable storage" below.
- **Restore.** When the Participants tab of the experiment loads in the same tab, it reads the key. It accepts the value only if it parses to exactly those three fields, the experiment equals the route's experiment, `request_id` is a UUID and `path_id` is a UUID or null. It then opens the creation dialog in the `unknown` state with a Hebrew notice that an earlier submission did not complete. Restoring only reads, validates and shows the entry. It sends no request, so a reload never creates, replays or assigns anything by itself. The request is sent only when the researcher activates the retry action.
- **Reconcile before any new creation.** While an accepted entry exists, the create action opens the pending submission and nothing else. A new creation, create-another and an edited path stay unavailable until the same request returns 201, a 200 replay or a definite error. Sending that request is the researcher's explicit action, and the result is reported as what it is: 201 means the participant was created by this retry (the original had not committed, or never reached the server) and its assignment outcome is shown, and 200 means the participant already existed from the original request and is shown in its current state, with no assignment step. The interface never describes a 201 as a replay or a 200 as a new creation.
- **What a retry carries.** The same experiment, `request_id` and path. It carries no confirmation token after a reload, because no token is stored. If a preview was fetched in the current page, its fresh confirmation may be attached. If the request creates the participant now and the assignment step then needs a confirmation, that step is `refused` with `CONFIRMATION_REQUIRED`. The participant and code are preserved, and the explicit assignment action takes a fresh preview. If the original request had committed, the retry is a replay and runs no assignment step.
- **When it is cleared.** After a definitive outcome: 201 (the creation is confirmed, whatever the assignment outcome), a 200 replay, or a definite rejection with nothing created (404, 422). On `REQUEST_ID_MISMATCH` the entry is removed, because it can no longer be trusted, and the dialog ends in a conflict message with a refreshed roster. No request follows automatically, no identifier is allocated and nothing is created. A new creation is a new explicit submission by the researcher. It is kept after `CREATION_NOT_CONFIRMED`, a network error, a timeout and a 5xx answer. An `unknown` assignment outcome does not keep it, because the creation is resolved. Assignment recovery is not persisted: after a reload the roster shows the observed state, and the researcher uses the explicit assignment action. If clearing fails, the leftover entry is reconciled by an explicit retry, which returns a 200 replay if the original had committed, and is cleared then.
- **Unavailable storage.** If `sessionStorage` is missing, disabled, full or throws on the write before the first send, the dialog still works from page memory, as in the earlier behavior, and shows a Hebrew notice that recovery after a reload is not available. It does not block creation, because a blocked creation would be a larger loss for a synthetic V1 convenience. A failure to read or clear is treated the same way.
- **Tab closure and scope.** `sessionStorage` belongs to one tab of one origin and is cleared when the tab or window closes. Its restore on a reopened tab is browser-dependent and is not relied on. A closed tab, another tab and another browser have no entry, so a new creation there is a new submission that the server cannot link to the lost one, and a duplicate record can exist and is visible in the roster. A duplicated tab copies the entry. Two tabs may then reconcile the same request, which is safe because the server treats the second as a replay.
- **Stale entries.** There is no timestamp, so there is no time-based expiry: the tab lifetime bounds the age, and reconciliation is a real request, not a read. The retry sends the original request again. If the original had committed, the answer is a 200 replay of the current state with no assignment step. If it never reached the server or never committed, the same request creates the participant now (201) and runs the assignment step with an explicit expected null. In neither case does it create a second participant for the identifier, and in neither case does it overwrite a later reassignment, unassignment or lock. An entry for another experiment is never read, because the key and the stored experiment must match the route. An unparseable value, a value with other fields or a value that fails validation is removed with a Hebrew notice, and no dialog is restored.
- **Status.** This researcher-side persistence is a proposal for joint review. It is the first item to drop, with the fallback to page memory only, if review rejects it.

### Data transfer shape of the preview as used here

`participants` reads the preview fields `experiment_id`, `frozen`, `confirmation`, and for every path `path_id`, `path_name`, `assignable` and `issues` (reason code, optional `activity_id` and `position`). All of these fields must describe one state of the experiment, including `frozen` (DD-2). It needs the path list in a deterministic order, which Spec 01 should fix as creation order with the id as tie-breaker (C-4). `participants` does not interpret the confirmation. It passes the string back unchanged and stores nothing from it.

## Data models

### Entity relationships

```mermaid
erDiagram
    EXPERIMENTS ||--o{ PARTICIPANTS : contains
    EXECUTION_PATHS |o--o{ PARTICIPANTS : assigned_to

    PARTICIPANTS {
        uuid id PK
        uuid experiment_id FK
        text code UK
        uuid assigned_path_id FK
        uuid definition_ref
        timestamptz assigned_at
        timestamptz locked_at
        uuid creation_request_id UK
        uuid creation_requested_path_id
        timestamptz created_at
        timestamptz updated_at
    }
```

`EXPERIMENTS` and `EXECUTION_PATHS` belong to Spec 01. The foreign keys are infrastructure dependencies that `structure.md` allows. They give `participants` no permission to read those tables.

### Constraints

| Constraint | Purpose |
| --- | --- |
| `PRIMARY KEY (id)`, `id` is a UUID generated by the application | Opaque identifier (criterion 1.13). Never reused, because rows are never deleted (criterion 15.8) |
| `experiment_id NOT NULL`, foreign key to `experiments(id)` | A participant belongs to one experiment from creation (criterion 1.3). No code updates the column. A violation on insert becomes `ExperimentNotFound` (criterion 1.7) |
| `UNIQUE (code)`, `CHECK (code ~ '^[0-9]{6,12}$')` | Global uniqueness across experiments and digits only. The range allows a longer code later without a migration (criteria 2.2, 2.7) |
| `FOREIGN KEY (assigned_path_id, experiment_id)` to `execution_paths (id, experiment_id)` | The database refuses a path of another experiment (criterion 4.7, edge case E19). With the default `MATCH SIMPLE` a null path skips the check, which is what an unassigned participant needs |
| `CHECK ((assigned_path_id IS NULL) = (definition_ref IS NULL))` and `CHECK ((assigned_path_id IS NULL) = (assigned_at IS NULL))` | The path, the reference and the assignment time exist together or not at all (criterion 13.1) |
| `CHECK (locked_at IS NULL OR assigned_path_id IS NOT NULL)` | A lock needs an assignment. Unassignment is refused after the lock, so this holds at every step |
| `creation_request_id NOT NULL`, `UNIQUE (experiment_id, creation_request_id)` | Retry safety of creation, scoped to the experiment (DD-11). The same identifier in another experiment is a different request |
| `creation_requested_path_id` (nullable, no foreign key) | The path named by the creating request, kept only to detect a reused identifier. It is never read as an assignment, and it does not change when the assignment changes |
| Index on `(experiment_id, created_at, id)` and on `(assigned_path_id)` | Roster order and per-path counts |

`definition_ref` has no foreign key. It is opaque to this module and is whatever `commit_assignment` returned.

### Derived status and its transitions

The status is not stored. It is computed from three fields:

- `unassigned`: `assigned_path_id` is null.
- `assigned`: a path is set and `locked_at` is null. The researcher can still change it.
- `locked`: `locked_at` is set. Nothing changes the assignment again.

```mermaid
stateDiagram-v2
    [*] --> unassigned: create
    unassigned --> assigned: assign
    assigned --> assigned: reassign
    assigned --> unassigned: unassign
    assigned --> locked: lock
    locked --> locked: lock repeated
```

A participant who is `locked` may or may not have started an activity. Only Runtime records that. Neither the API nor the interface describes `locked` as started, in progress or participating.

### Time

`created_at`, `updated_at`, `assigned_at` and `locked_at` are timezone-aware UTC `timestamptz` values set from the injectable clock, not by database defaults (criterion 15.3). `assigned_at` is set on every successful assignment and reassignment and cleared by unassignment. `locked_at` is set once and never changed.

### Migration and seed

- The model is registered centrally in `backend/app/db_models.py`. The initial migration belongs to the coordinated shared-foundation batch, has one head and needs peer review (schema change).
- The seed builds participants through the service functions after the Experiments seed. It uses fixed `creation_request_id` constants per experiment so a rerun finds its own rows as replays (idempotent, and a replay never touches an assignment that a later step set), and fixed demonstration codes inserted by the seed only. The demonstration set has one unassigned participant, two assigned and changeable participants on different paths and one locked participant. A separate reset command, limited to dev and test databases, removes them (DD-10).

## Key data flows

### Create participant with an optional assignment

```mermaid
sequenceDiagram
    participant UI as Researcher UI
    participant R as router
    participant M as management
    participant E as experiments.service
    participant DB as PostgreSQL

    UI->>R: GET assignment-preview (when a path is chosen)
    R->>E: get_assignment_preview(db, experiment_id)
    E-->>UI: frozen, confirmation, paths with issues
    alt not frozen
        UI->>UI: show freeze warning from this response only
    end
    UI->>R: POST participants (request_id, path_id, confirmation)
    R->>M: create_participant
    M->>DB: BEGIN, INSERT with a new code ON CONFLICT (experiment, request_id) DO NOTHING
    alt identifier already used in this experiment
        M->>DB: ROLLBACK, read the existing row
        alt requested path differs from the stored requested path
            M-->>UI: REQUEST_ID_MISMATCH, nothing changed
        else same request
            M-->>UI: 200 replayed, participant in its current state, no assignment step
        end
    else inserted
        alt COMMIT of the creation answered
            M->>DB: COMMIT
            Note over M,DB: Creation is confirmed, kept whatever the assignment part does
            opt path_id given
                M->>DB: BEGIN, SELECT participant FOR UPDATE (expected path is null)
                alt participant was locked meanwhile
                    M->>DB: ROLLBACK
                    Note over M,DB: assignment refused, ASSIGNMENT_LOCKED, nothing written by this request
                else stored path equals the requested path
                    M->>DB: ROLLBACK
                    Note over M,DB: assignment assigned, nothing written, the target already holds
                else another path was assigned meanwhile
                    M->>DB: ROLLBACK
                    Note over M,DB: assignment refused, ASSIGNMENT_CHANGED, the other assignment is kept
                else still unassigned
                    M->>E: commit_assignment(db, expected_experiment_id, path_id, confirmation)
                    alt rejected by Experiments
                        E-->>M: PathNotAssignable, ConfirmationStale, or other
                        M->>DB: ROLLBACK
                        Note over M,DB: assignment refused with the rejection code
                    else accepted
                        E-->>M: experiment_id, definition_ref
                        M->>DB: set path, definition_ref, assigned_at
                        alt COMMIT answered
                            M->>DB: COMMIT (freeze, if one is needed, and assignment together)
                            Note over M,DB: assignment assigned
                        else write failed and ROLLBACK completed, or COMMIT answered with a rollback
                            Note over M,DB: assignment refused, ASSIGNMENT_NOT_SAVED, neither stored
                        else connection lost or no answer to COMMIT
                            Note over M,DB: assignment unknown, ASSIGNMENT_NOT_CONFIRMED, both stored or neither
                        end
                    end
                end
            end
            M-->>UI: 201 creation confirmed, participant and code, assignment outcome
        else connection lost or no answer to the creation COMMIT
            M-->>UI: 503 CREATION_NOT_CONFIRMED, no record asserted, no code, no assignment step
        end
    end
    UI->>UI: revalidate the experiment shell
```

A replayed request is read-only with respect to the assignment. A reconciliation retry is not always a replay: if the original never committed, the retry creates the participant (201) and runs the assignment step. This matters when a researcher has meanwhile reassigned, unassigned or locked the participant: replaying the original submission must not set the original path again. The participant row is also the answer of a concurrent duplicate. Two simultaneous requests with one identifier race on the unique key, one inserts, and the other sees the conflict, reads the winner's committed row and returns it as a replay. If the winner then rolls back before commit, the loser's insert proceeds as a new request.

An unknown outcome is never turned into a claim. After `CREATION_NOT_CONFIRMED` the interface does not show a participant or a code. It offers the same request again, with the same identifier and requested path, and it blocks edits until that request returns (see the dialog). After an assignment outcome of `unknown` the interface keeps the participant it was told about, reloads the roster and the preview, shows the current state as an observation, and offers the explicit assignment action with the original expected state. The explicit action respects a lock and a competing change. It is not a creation replay and not a blind resend.

### Assign or reassign

```mermaid
sequenceDiagram
    participant UI as Researcher UI
    participant M as management
    participant E as experiments.service
    participant DB as PostgreSQL

    UI->>M: PUT assignment (path_id, expected_path_id present: path or null, confirmation if not frozen)
    M->>DB: BEGIN, SELECT participant FOR UPDATE
    alt participant unknown
        M-->>UI: PARTICIPANT_NOT_FOUND
    else locked_at is set
        M->>DB: ROLLBACK
        M-->>UI: ASSIGNMENT_LOCKED
    else same path already current
        M->>DB: ROLLBACK
        M-->>UI: success, current assignment, nothing written
    else expected_path_id present and differs from the stored path (null included)
        M->>DB: ROLLBACK
        M-->>UI: ASSIGNMENT_CHANGED, nothing written
    else
        M->>E: commit_assignment(db, participant.experiment_id, path_id, confirmation)
        alt rejected (not found, other experiment, not assignable, confirmation)
            M->>DB: ROLLBACK
            M-->>UI: error with code (and reason code)
            UI->>UI: refetch the assignment preview and the overview
        else accepted
            M->>DB: write path, definition_ref, assigned_at
            alt COMMIT answered
                M->>DB: COMMIT
                M-->>UI: success, only after the commit
                UI->>UI: revalidate the experiment shell
            else write failed and ROLLBACK completed, or COMMIT answered with a rollback
                M-->>UI: 500 ASSIGNMENT_NOT_SAVED, confirmed, neither stored
            else connection lost or no answer to COMMIT
                M-->>UI: 503 ASSIGNMENT_NOT_CONFIRMED, outcome unknown
                UI->>UI: refresh overview and preview, observed state only, no blind resend
            end
        end
    end
```

After a rejection the interface refreshes before the researcher acts again. `PATH_NOT_ASSIGNABLE`, `PATH_NOT_FOUND` and `PATH_NOT_IN_EXPERIMENT` make the dialog refetch the assignment preview, replace every path choice and every issue with the new response, clear a selected path that is no longer assignable, and discard the old confirmation (criterion 4.8). `CONFIRMATION_REQUIRED` and `CONFIRMATION_STALE` also refetch the preview, show the refreshed warning and require a new confirmation (criteria 5.8, 5.12, 5.13). `ASSIGNMENT_CHANGED` and `ASSIGNMENT_LOCKED` refresh the overview. After a successful assignment the interface revalidates the shell, so the header shows the experiment as read-only.

After `ASSIGNMENT_NOT_CONFIRMED` the dialog keeps the expected state it sent (the path it showed as current, or null), refreshes the overview and a new preview, and shows what is stored now as an observation. It then offers the explicit retry with that same expected state and a confirmation from the new preview. The retry succeeds without a write only if the requested path is already current and unlocked (criterion 6.12). It gives `ASSIGNMENT_LOCKED` after a lock and `ASSIGNMENT_CHANGED` after a competing change, and it overwrites neither.

The same-path no-op does not call Experiments. This is sound because an assignment exists only if the experiment was frozen when it was stored: the same transaction froze it, or an earlier committed assignment already had (property P4). While the experiment is frozen, the interface shows no warning and sends no confirmation (criterion 5.7), and the commit accepts that. A confirmation that is supplied anyway must equal the frozen content.

### Entry and lock

```mermaid
sequenceDiagram
    participant Run as runtime
    participant S as participants.service
    participant E as experiments.service
    participant DB as PostgreSQL

    Run->>S: resolve_entry(db, code)
    alt unknown or malformed
        S-->>Run: UnknownParticipantCode
    else participant unassigned
        S-->>Run: NoAssignment, no credential
    else assigned
        S-->>Run: participant_id, credential, assignment, locked flag
    end
    Note over Run,S: later, when the participant asks to start the first activity.<br/>Runtime holds no local row lock and has written nothing in this request
    Run->>S: lock_assignment(participant_id)
    S->>DB: own Session: BEGIN, SELECT participant FOR UPDATE
    alt no assignment
        S->>DB: ROLLBACK
        S-->>Run: NoAssignment
    else
        S->>DB: set locked_at if null
        S->>DB: COMMIT
        S-->>Run: experiment_id, assigned_path_id, definition_ref (committed before the reply)
    end
    Run->>E: get_execution_path(db, assigned_path_id, definition_ref) with the returned values only
    alt path retrieval fails
        E-->>Run: error
        Run-->>Run: error to the client, no activity started, nothing written
        Note over S,DB: the lock stays committed
        Run->>S: retry lock_assignment(participant_id)
        S-->>Run: the same values, locked_at unchanged
    else path retrieved
        E-->>Run: execution path
        Run->>DB: Runtime local write transaction, opened only now
    end
```

If the commit of the lock itself has an unknown outcome, `lock_assignment` returns no values and raises a technical error. Runtime starts nothing, and its retry either returns the values of a lock that had committed or locks now. The lock is never evidence that an activity started.

## Researcher interface

All text is Hebrew with a right-to-left layout. The feature uses MUI, the shared theme and the shared API layer. It exports its routes. It imports nothing from the experiments feature.

### Frontend structure

```text
frontend/src/features/participants/
  routes.tsx                       route object with tab metadata
  api/participantsApi.ts           wrappers over shared/api
  ParticipantsTab.tsx              page: summary, allocation, roster
  rosterModel.ts                   pure: filters, search, counts, segments
  summary/StatusSummaryFilters.tsx clickable summary
  allocation/AllocationBars.tsx    per-path bars (optional tier)
  roster/ParticipantRoster.tsx     table
  roster/ParticipantRow.tsx        row and actions
  roster/CodeCell.tsx              code with copy button
  dialogs/CreateParticipantDialog.tsx
  dialogs/AssignPathDialog.tsx
  dialogs/PathChoiceList.tsx       choices with counts
  dialogs/FreezeWarningPanel.tsx
  hooks/useParticipantOverview.ts
  hooks/useAssignmentPreview.ts
  hooks/usePendingCreation.ts      three-field sessionStorage metadata (provisional)
  messages.he.ts                   Hebrew text per status and error code
```

The route registers under the Spec 01 shell as `.../experiments/:experimentId/participants` with a `handle` carrying the tab label, as the Spec 01 design describes. The status and path filters live in the URL search parameters (`status` and `path`), so a filtered view survives a reload. These hold an enumerated value and a path identifier only. **The search text is never placed in the URL, in router state, in browser storage or in any request.** It lives in component state and is lost on reload, which is the intended behavior (DD-17).

### Roster and summary

- **Summary filters.** A group of toggle buttons shows the four counts: all, unassigned, assigned and changeable, locked. Each is a button with `aria-pressed`. Activating one filters the roster. Activating it again clears it. Counts are always computed over the whole experiment, not over the filtered view.
- **Search.** One text field filters by a substring of the code. Because codes are six digits, a partial entry is enough. The field has a visible label. The filter runs entirely in the browser over the roster already loaded. The entered text is not sent to the server, so it cannot reach access logs, operational logs, a browser history entry, a referrer header or a shared link.
- **Path filter.** A select with "all paths", every path by name, and "no path".
- **Roster.** A table with the code, a status chip, the path name, the time of creation and the actions. The order is the server order and is stable between refreshes. Status is a chip with an icon and text, so no state is conveyed by color alone.
- **Copyable code.** Each code is shown in a fixed-width style with a copy button. The copy uses the clipboard API where available. The clipboard API needs a secure context. On an insecure demo address the button selects the text instead and shows a short message asking the researcher to copy it. A polite live region announces "הקוד הועתק" on success.
- **Locked rows.** The actions are disabled and a visible line states "נעול, לא ניתן לשינוי". A short note under the table explains that a lock does not show that the participant started.
- **Empty states.** An experiment without participants shows an explanation and the create action. A filter without matches shows how to clear it.

### Allocation

- **Allocation bars.** One bar per path, in the preview's path order, plus one line for participants without a path. Each bar is stacked: locked assignments are solid and changeable assignments are outlined with a hatch pattern. The numbers sit beside the bar as text ("נעולים 2, ניתנים לשינוי 3"). The bar has `role="img"` with the same sentence as its label.
- **No judgment.** The bars show counts only. There are no targets, thresholds, warnings or colors that mean good or bad. The deferred feature of targets and imbalance warnings (FR-18) is not implied.
- **Counts beside path choices.** In both dialogs each path choice shows its name, the number of participants on it and how many of them are locked. The list uses the order of the preview, never an order by fill level. No choice is preselected, highlighted or labeled as recommended. In a reassignment, the participant's current path is marked as current.
- **Not assignable choices.** A path with issues is disabled, and the reason is written under the choice as text in Hebrew from the reason code. Several issues are listed.

### Dialogs

- **Creation dialog.** One dialog with an optional path choice that defaults to "no path". Steps: choose, then (only when a path is chosen and the experiment is not frozen) the freeze warning, then submit. The submission follows the lifecycle below. On a confirmed creation the dialog shows the new code large, with the copy button, and two actions: close, or "יצירת משתתף נוסף". Create-another is available only when the submission is confirmed or definitely rejected. It resets the form, drops the finished submission and generates a new `request_id`, and it does not remember the previous path, so repeated creation never defaults to one path. If the response is a replay, the dialog shows the participant as it is now and, when the participant is unassigned and a path was requested, offers the explicit assignment action. It never presents a replay as a new creation.
- **Submission lifecycle.** The dialog keeps one pending submission: the experiment, the `request_id`, the requested path (null allowed) and a state. The identifier is generated when the dialog opens for a new participant. At the first send, and after the three-field metadata was written to the tab's `sessionStorage` (provisional, "Pending creation metadata"), the identifier and the path are frozen. From then on the path choice, the confirmation step and create-another are disabled. The states are `confirmed` (201 created, or 200 replay), `rejected` (a definite error with nothing created, such as 404 or 422) and `unknown` (no reply, a timeout, a network error, a server error or `CREATION_NOT_CONFIRMED`). While the state is `unknown` the dialog offers only "בדיקה וחזרה על הבקשה", which sends the same request again with the same identifier and the same path (a confirmation from a preview fetched in the current page may be attached, because it is not compared), and closing. Closing keeps the pending submission, and reopening shows it for reconciliation instead of allocating a new identifier. A same-tab reload restores it from the stored metadata and opens the dialog in the `unknown` state with a notice, and sends nothing. Only the researcher's explicit retry action sends the request, and the retry then carries no confirmation. The result is shown as it is: 201 "created now" (the original had not committed) with the assignment outcome, or 200 "the participant already existed" with its current state and no assignment step. `REQUEST_ID_MISMATCH` shows a conflict message, removes the stored entry, sends no further request, allocates no identifier and creates nothing, and a new creation then needs a new explicit submission by the researcher after the roster was refreshed. An edited path and a new creation are blocked until the retry returns 201, a 200 replay or a definite error, and the stored metadata is cleared at that point. After `confirmed` or `rejected`, a changed path or create-another is a new logical submission with a fresh identifier. If storage is unavailable, the dialog keeps the pending submission in page memory only and shows a notice that a reload cannot restore it. Closing the tab, or a browser that clears session storage, loses the metadata. The researcher then sees the roster, which shows whether a participant was created, and a new creation is a new submission that the server cannot link to the lost one, so a duplicate record can exist and is visible. This limit is accepted for synthetic V1.
- **Creation with a refused or unknown assignment.** The dialog states that the participant was created, because the creation is confirmed, and shows the code. For `refused` it says why, using the code and, for `PATH_NOT_ASSIGNABLE`, the reason. For `unknown` it says that it is not known whether the assignment was saved. It shows the participant's current state read after the response as an observation ("מצב נוכחי") and never writes "unassigned" or "unchanged" unless that was observed. It refreshes the roster and the preview and offers "שיוך מחדש", which opens the explicit assignment action for the same record with the original expected state (null for the second transaction). That action is not a creation retry and not a replay, and there is no blind resend (criteria 14.4, 14.12).
- **Assignment dialog.** The same path list. For an unassigned participant it is an assignment, for an assigned one a reassignment. A button removes the assignment after a short confirmation. Both actions always send `expected_path_id`: the path the dialog showed as current, or an explicit null when it showed the participant as unassigned. They never omit it. An `ASSIGNMENT_CHANGED` answer refreshes the roster and tells the researcher in Hebrew that the participant was changed by someone else. `ASSIGNMENT_NOT_CONFIRMED` is shown as an unknown outcome with the stored state as an observation, and the retry keeps the original expected state (see the assignment sequence).
- **Freeze warning.** Shown before the first assignment of an experiment that is not frozen, even when every path is assignable (criterion 5.3). It lists every path that is not assignable with every reason, states that editing the experiment and adding paths become unavailable after assignment, and offers "ביטול וחזרה לעריכה" and "אישור ושיוך" (criteria 5.2, 5.4, 5.11). Cancelling in a combined create-and-assign action creates no record (criterion 1.12).
- **One source for the warning.** The warning, the list of issues, the frozen indication, the path names, the eligibility of each choice and the confirmation all come from the single response of `assignment-preview` that the dialog fetched when it opened or when a rejection forced a refresh. The dialog never takes any of these from the shell or the overview. The participant counts beside the choices come from the roster. They are informational, they play no part in eligibility or in the confirmation, and a path missing from the roster counts as zero. The dialog refetches both together. This makes what the researcher sees and what the confirmation covers describe one state (DD-2). If the preview cannot be established (`EXPERIMENT_BUSY`), the dialog shows a retry message, shows no warning and no issues from older data, disables the confirmation and sends no assignment request. A confirmation is only ever taken from a preview response received after the dialog opened or after the last refresh (P24).
- **Frozen experiments.** When the preview says the experiment is frozen the dialog shows no warning, sends no confirmation and goes straight to the commit (criterion 5.7).
- **Refresh after a rejection.** A `PATH_NOT_ASSIGNABLE`, `PATH_NOT_FOUND` or `PATH_NOT_IN_EXPERIMENT` rejection refetches the preview and re-renders the choices with the current issues, and clears a selection that is no longer assignable. The researcher sees the new reasons as text before choosing again (criteria 4.8, 4.10).
- **Keyboard and focus.** Dialogs trap focus and return it to the control that opened them. Every action works by keyboard with a visible focus indicator (criterion 14.7). Destructive confirmation uses the error color of the theme and a text label.
- **Failed saves** keep the entered data on screen (criterion 14.6). A refused request shows a Hebrew message by error code through the shared error layer. `ASSIGNMENT_LOCKED` refreshes the overview (criterion 14.11).

### Shell revalidation and deep links

- After any successful create-with-assignment, assignment, reassignment or unassignment, and after a failure that reveals changed state, the feature calls `useRevalidator().revalidate()`, which reloads the shell loader of Spec 01. The header then shows "נעול לעריכה" without a manual reload. This mirrors the requirement on Spec 02 recorded in Spec 01 (RC-13, C-6).
- **Monitoring deep link (proposed).** Each assigned row has a link to `.../experiments/:experimentId/monitoring?participant=<participant_id>`, labeled "צפייה בתוצאות". It appears for every assigned row, locked or not, and its label does not imply execution. It needs the `monitoring` route to accept the `participant` parameter, which is a Spec 05 decision (DD-7). Until then the link is omitted.

## Correctness properties

Each property is stated so that a test can check it. "Validates" lists the criteria it supports.

| # | Property | Validates |
| --- | --- | --- |
| P1 | No two participants share a code, including under concurrent creation. A forced collision is retried and the request does not fail because of it. Every code matches the digit pattern and is never derived from the identifier or from input | 2.1 to 2.4, 2.7, E21, E22 |
| P2 | Within one experiment, any number of creation requests with the same `request_id`, including concurrent ones, create exactly one participant. Every later request with that identifier and the same requested path returns that participant in its current state and **never runs an assignment step**, so a replay cannot change, replace or remove a later assignment or lock. The same identifier with a different requested path is refused and changes nothing. The same identifier in another experiment is an unrelated request. A different `request_id` creates another participant | 1.1, E32, OD-13 |
| P3 | Creating a participant never changes the freeze state by itself. Once the creation commit is confirmed, the record, its identifier and its code are preserved whatever the assignment part does. If the assignment part is refused or unknown, the response still names the created participant and states the assignment outcome (P19). It never claims that the participant is unassigned or unchanged without an observation, because another researcher may have assigned or locked it meanwhile. A refused assignment leaves the freeze state as before. An unknown assignment outcome leaves it as before or frozen together with the assignment, never one without the other | 1.5, 1.8, 1.9, 1.11, E2 |
| P4 | The assignment write and the freeze, when the commit performs one, commit or roll back together. If the transaction rolls back after `commit_assignment`, the participant's assignment is as it was before, and the experiment's freeze state is as it was before: an experiment that was not frozen is still not frozen, and one that was already frozen is still frozen. In every committed state, a participant that has an assignment belongs to a frozen experiment. The converse does not hold: a frozen experiment may have participants without an assignment | 6.1, 6.3, 6.5, 6.11, 15.5 |
| P5 | The stored `definition_ref` equals the value returned by the successful `commit_assignment` of that assignment. A value from an earlier read or from a replaced assignment is never stored. The stored path belongs to the participant's experiment, which the database enforces | 6.2, 6.9, 6.10, 6.13, 4.7 |
| P6 | Once `locked_at` is set, `assigned_path_id`, `definition_ref`, `assigned_at` and `locked_at` never change. Reassignment and unassignment raise `AssignmentLocked`. No function clears or rewrites the lock | 7.5, 8.5, 11.3, 11.8, 12.6 |
| P7 | `lock_assignment` is idempotent. A repeat returns the same values and leaves `locked_at` unchanged. The values returned by a first lock are the values current at that moment, never those of a replaced assignment | 11.1, 11.2, 11.4, 11.9, 12.2 |
| P8 | When a lock and a reassignment or unassignment of one participant run concurrently, the final state equals applying them in one order, and no acknowledged result contradicts it. If the lock is first, the other fails with `AssignmentLocked`. If an unassignment is first, the lock raises `NoAssignment` | 12.1 to 12.5, 11.12, E9, E10 |
| P9 | A lock acknowledged to the caller is committed, in its own `Session`, before the call returns. A failure or rollback in the caller afterwards, including a failed `get_execution_path`, does not unlock the assignment, starts no activity, and a retry returns the same values and the same `locked_at`. If the commit of the lock has an unknown outcome, no values are returned and a retry either returns the same values or locks now. Runtime holds no local row lock while it calls `lock_assignment`. The lock is not evidence that an activity started | 11.9, 11.10, 11.11, E16, Spec 03 1.7 |
| P10 | Entry tells the cases apart: unknown or malformed code raises `UnknownParticipantCode` with no hint of which, an unassigned participant raises `NoAssignment` with no credential, an assigned and unlocked participant returns `locked` false and a credential | 10.1 to 10.5, 10.16, E13, E14 |
| P11 | `resolve_entry`, `get_assignment`, `identify_participant` and `list_participants` change no stored data. A refresh or a second entry returns the same values for the same state | 10.14, 12.7, E26 |
| P12 | A credential verifies only if the version, the signature and the expiry are valid. A modified, truncated, expired or foreign-secret credential raises `InvalidCredential`. Verification uses the injectable clock. Reassignment and unassignment do not invalidate a credential, and the credential reveals nothing but the participant id | 10.6, 10.7, 10.17, 10.18 |
| P13 | `list_participants` returns a deterministic order, never a lock or status field, and `assigned_path_id` and `definition_ref` together or neither. An unknown experiment raises an error that differs from the empty list of a known experiment | 13.1, 13.3 to 13.6, 13.10 |
| P14 | The status of every participant is exactly one of unassigned, assigned, locked, derived only from the stored fields. No operation reports a locked participant as started | 13.7, 13.8, 11.10 |
| P15 | A freeze warning, the frozen indication, the issues, the path names, the eligibility of each choice and the confirmation come from one preview response, and the confirmation is sent back unchanged. While the experiment is not frozen, a commit with a missing or stale confirmation creates no assignment and no freeze, and the interface requires a new confirmation. While the experiment is frozen, no warning or confirmation is required: a commit without a confirmation, or with one equal to the frozen content, is accepted, and a supplied confirmation that differs is refused as stale without writing. After any rejection of the commit, the interface replaces its preview with a new one before the researcher acts again. When the preview cannot be established (`EXPERIMENT_BUSY`), no warning, issue or confirmation from older data is used (P24) | 4.8, 5.1, 5.7, 5.8, 5.12 to 5.14, E5, E28 |
| P16 | Repeating an assignment of the current unlocked path, an unassignment of an unassigned participant, or a lock succeeds without writing. A repeat of any of them never creates a second record | 6.12, 8.1, 11.2, OD-13 |
| P17 | The module reads no table owned by another module, imports only the Experiments service interface and its DTOs, and calls no service of Runtime, AI Interaction or Monitoring | 16.1 to 16.3 |
| P18 | The participant record holds no name, contact data or free text. The three surfaces of "Where the code and the credential may travel and rest" stay separate. The researcher feature writes no code, credential, confirmation token, participant record or search text to any browser storage, URL, router or history state. The one provisional exception is the pending creation metadata of an unresolved creation: exactly the experiment identifier, the `request_id` and the requested path identifier (or null), in the `sessionStorage` of the same tab, written before the first send and cleared after a definitive outcome. A participant code or credential never appears in a URL path, a query string, router or history state, an error detail, or any operational or access log. The allowed transmissions are the code in the body of the Runtime entry request, the credential in the entry response body and the credential in a request header afterwards. Server request logging omits request bodies and credential headers. The roster search text is typed in the browser, is never sent to the server and never stored | 15.2, 15.4 |
| P19 | A response claims each part of an action only as far as its evidence goes ("Outcomes of a write"). The creation part reports `created` only after its commit is confirmed. A confirmed rollback leaves nothing and gives a definite error. An unknown creation outcome gives `CREATION_NOT_CONFIRMED`, asserts no record or code and starts no assignment step. The assignment part reports `assigned` only after a confirmed commit or when the target is already current and unlocked, `refused` only when this request definitely changed nothing (a rejection, `ASSIGNMENT_CHANGED`, `ASSIGNMENT_LOCKED` or a confirmed rollback), and `unknown` otherwise. A route with one transaction answers success only after its commit. The stored assignment after `refused` or `unknown` is whatever the confirmed commits left, never a value written by a rolled-back transaction, and the response never says "unassigned" or "unchanged" without an observation | 1.8, 1.11, 6.3, 12.1, 15.5 |
| P20 | The precondition has three distinct states. An assignment write with `expected_path_id` **omitted** is unconditional. With `expected_path_id` present and **null** it proceeds only while no path is stored. With a path identifier it proceeds only while that path is stored. Under the participant row lock the order of checks is: locked refuses, a requested state that already holds succeeds without writing, a precondition mismatch gives `ASSIGNMENT_CHANGED`, and only then does the write run. The second transaction of a combined creation always uses the explicit null, so it can never replace an assignment or pass a lock that another action set after the creation committed. An already-current unlocked target is the only idempotent success. A refused write changes nothing. A change that returns to the same path between two reads is not detected by the precondition (DD-16) | 6.12, 7.5, 12.1, 12.5 |
| P21 | An explicit assignment retry after an unknown outcome sends the original `expected_path_id`, respects the lock and the confirmation rules, and never overwrites a competing assignment, unassignment or lock. There is no unconditional retry. Only an already-current unlocked target succeeds without a write, and that success is not proof that this request wrote it. A replay of the creation request is never an assignment retry | 6.12, 12.1, 12.5, 1.9 |
| P22 | One logical creation submission uses one `request_id` and one requested path (null allowed) for every send. A retry after an unknown outcome reuses both. While the outcome is unknown the interface permits no edited path and no create-another, and it never allocates a new identifier on a timeout, a close, a reopen or a same-tab reload. The provisional three-field metadata in `sessionStorage` restores the submission after a same-tab reload, and a new creation stays unavailable until the restored request is reconciled. If storage is unavailable the dialog works from page memory and says that a reload cannot restore it. The metadata is cleared after a definitive outcome, and a stale, foreign or malformed entry is never trusted, and is removed. A fresh identifier is used only after a confirmed or definitely rejected outcome. A replay returns 200 with the current state, runs no assignment step and no `commit_assignment`, and a changed path under the same identifier gives `REQUEST_ID_MISMATCH`. A restored entry is never submitted automatically: only the researcher's explicit retry sends it. After a retry, 201 (created now, with the assignment outcome) and 200 (already existed, no assignment step) are reported as what they are. `REQUEST_ID_MISMATCH` triggers no automatic retry, no new identifier and no creation | 1.1, E32, OD-13 |
| P23 | An invalid, truncated, expired, missing or foreign-secret credential is denied: `identify_participant` raises `InvalidCredential` and the consumer refuses access. Re-entry and resumption belong to Runtime. `ai_interaction` consumes `identify_participant` and its backend never issues, parses, validates or persists a credential. The researcher feature never holds a credential | 10.6, 10.7, 10.17, 15.4 |
| P24 | When the preview cannot be established (`ExperimentBusy`), no warning, issue list or confirmation derived from older data is shown or used. The confirmation action stays disabled, no assignment request is sent, and the next confirmation comes from a preview response received after the busy answer. `list_participants` and the overview propagate the busy error and never return an empty list | 4.8, 5.1, 5.13, 13.10 |

## Error handling

Domain exceptions live in `errors.py`. The router maps them. Cross-module callers receive the exception itself. Request validation uses the standard FastAPI 422 list shape. Every other domain error uses one object shape, `detail` with a stable upper-snake-case `code`, as proposed in Spec 01 (U-12).

| Error | Raised when | HTTP | Notes |
| --- | --- | --- | --- |
| Validation Error | Malformed identifier, `request_id` or body. Text over a limit | 422 | Names the field. Nothing persisted |
| `ExperimentNotFound` | Unknown experiment on create, preview or list | 404, `EXPERIMENT_NOT_FOUND` | On create the foreign key violation is mapped to this |
| `ParticipantNotFound` | Unknown participant id | 404, `PARTICIPANT_NOT_FOUND` | Also from `get_assignment` and `lock_assignment` |
| `PathNotFound`, `PathNotInExperiment` | The commit rejected the path | 404 `PATH_NOT_FOUND`, 422 `PATH_NOT_IN_EXPERIMENT` | Nothing frozen, assignment unchanged |
| `PathNotAssignable` | The commit re-evaluated the path | 409, `PATH_NOT_ASSIGNABLE`, with `reason_code` | The single reason code of Spec 01. The interface refetches the preview and shows every current issue of every path (criterion 4.8) |
| `ConfirmationRequired`, `ConfirmationStale` | The commit rejected the confirmation | 409, `CONFIRMATION_REQUIRED`, `CONFIRMATION_STALE` | The interface refreshes the preview and asks again |
| `AssignmentLocked` | Reassign or unassign after the lock | 409, `ASSIGNMENT_LOCKED` | The interface refreshes the overview |
| `AssignmentChanged` | `expected_path_id` is present and differs from the stored path (a present null differs from any stored path), and the requested state does not already hold | 409, `ASSIGNMENT_CHANGED`. In a creation response it is the code of a `refused` assignment outcome | The interface refreshes the overview. Nothing written |
| `RequestIdMismatch` | A creation request reuses an identifier of this experiment with a different requested path | 409, `REQUEST_ID_MISMATCH` | Nothing written. A replay with the same path is not an error (200). The client treats the mismatch as a conflict: no automatic retry, no new identifier, no creation |
| Assignment not confirmed | The commit of an assignment write was lost or unanswered, so its outcome is unknown | In a creation response, 201 with `assignment.outcome` `unknown` and code `ASSIGNMENT_NOT_CONFIRMED`. For a standalone assign, reassign or unassign, 503 `ASSIGNMENT_NOT_CONFIRMED` | Freeze and assignment are both stored or neither. The interface shows the state as an observation, refreshes, and offers the explicit retry with the original expected state |
| Assignment not saved | A confirmed rollback after a failed write, or the server answered `COMMIT` with an error | In a creation response, `assignment.outcome` `refused` with `ASSIGNMENT_NOT_SAVED`. Standalone, 500 `ASSIGNMENT_NOT_SAVED` | Nothing was written by this attempt |
| Creation not confirmed | The commit of the participant insert was lost or unanswered | 503 `CREATION_NOT_CONFIRMED` | No record or code is asserted and no assignment step starts. The same request reconciles it |
| `ExperimentBusy` | A lock timeout reached while waiting for the experiment row, or a definition read of Experiments (the preview, proposed in the Spec 01 design as U-21) that did not reach a consistent snapshot in three attempts | 409, `EXPERIMENT_BUSY` | Retryable. A timeout on the participant row uses the same code. The preview endpoint, the overview and `list_participants` propagate it. It carries no partial data, and the dialog never uses stale data to confirm |
| `UnknownParticipantCode`, `NoAssignment`, `InvalidCredential` | Entry, get, lock and identification as above | Not exposed by the researcher routes | Runtime maps them for its screens |
| `CodeSpaceExhausted` | Ten generation attempts collided | 500, generic | Logged with the experiment id only |

Other rules:

- A rejection from `experiments` rolls back the assignment transaction and is never swallowed. Success is sent only after the participant's own commit.
- Logs contain ids, error codes and counts. They never contain participant codes, credentials or any text a researcher typed (criterion 15.4), and no request carries a code in its URL or query string. Operational logs are not used to reconstruct assignments. V1 keeps no assignment history, and the lack is a known gap (DD-4).
- A confirmed creation response always names the created participant and its code, even when the assignment part is `refused` or `unknown`, so a retry uses the same record through the explicit assignment action. An unknown creation names nothing.

## Testing strategy

Tests follow `tech.md`: pytest, real PostgreSQL, injectable clock, synthetic fixtures, no SQLite and no live LLM. No new test dependency is introduced. Until Spec 01 is implemented, tests use a fake `experiments.service` that matches the contract, and they are switched to the real module when it exists.

### Unit tests (`tests/unit/participants/`)

- Code generation: format and zero padding, forced collision then success, ten collisions raise `CodeSpaceExhausted`, input normalization (whitespace, non-digits, wrong length, non-ASCII digits).
- Credential: round trip, tamper at each of the three parts, truncation, wrong version, expiry on the injectable clock at the boundary, signature from a different secret, secret shorter than 32 bytes rejected at startup.
- Status derivation for every combination of the three fields.
- Request-identifier handling and DTO shaping, including that `ParticipantListItem` has no lock or status field.
- Static check for P17: no import of another module except `experiments.service` and its schemas.

### Integration tests (`tests/integration/participants/`, real PostgreSQL)

- Creation: unassigned record with a code, no freeze, concurrent creations yield distinct codes, a missing experiment gives `ExperimentNotFound`.
- Creation replay (P2): create with a path, then reassign to another path, then replay the original request. The stored assignment is the later one. Repeat after unassigning, and after the lock. Each replay returns 200 `replayed` and writes nothing, and `commit_assignment` is not called (checked with a call-counting wrapper on the Experiments service). A replay with a different requested path gives `REQUEST_ID_MISMATCH`. The same identifier in a second experiment creates a second participant. Two threads with a barrier and one identifier create one row, and both receive it. A forced rollback of the winner lets the other request create the row.
- Creation with a refused assignment (P19): a rejected commit gives 201 with `creation: created`, the participant, and assignment outcome `refused` with the code. A write that fails with a completed rollback gives `refused` with `ASSIGNMENT_NOT_SAVED`. An error that the server raises for the creation `COMMIT` returns an error and no row exists.
- Uncertain commits (P3, P19), deterministic, on the real PostgreSQL connection, with two hooks: (i) `pg_terminate_backend` of the writer's backend from a second connection just before `COMMIT` is sent, so the commit never reaches the server, and (ii) a connection wrapper that lets `COMMIT` run on the server and then raises a connection error before the reply, so the reply is lost after the commit. Each hook runs against the creation transaction, the second transaction of a combined creation, a standalone assignment, a reassignment and an unassignment, on a not frozen and on a frozen experiment. From a new session: after (i) nothing is stored (no row, or the previous assignment, and no freeze). After (ii) the participant row, or the assignment together with the freeze, is stored and never only one of them. In both cases the response is `CREATION_NOT_CONFIRMED` or `ASSIGNMENT_NOT_CONFIRMED` with outcome `unknown`, and never `created`, `assigned`, `refused`, "failed" or "unassigned". An unknown creation shows no code and starts no assignment step (zero `commit_assignment` calls, counted with a wrapper). An error that the server raises for the `COMMIT` statement is classified as a confirmed rollback and gives `refused` or a definite error.
- Reconciliation after an unknown outcome (P21, P22): the original creation request sent again returns 200 `replayed` after (ii), with no assignment step and no `commit_assignment`, and creates the row and continues after (i). There is one row in both cases. The retry is sent only by an explicit action, and it is reported as 201 (created now) after (i) and as 200 (already existed) after (ii). An explicit assignment retry with the original expected state (null for the second transaction) returns success without a write after (ii), because the target is current and unlocked, and does not call Experiments. After (i) it assigns as an ordinary assignment. With a competing change between the unknown outcome and the retry, another session's different assignment gives `ASSIGNMENT_CHANGED`, another session's lock gives `ASSIGNMENT_LOCKED`, and an unassignment by another session with an expected null proceeds as a new assignment, each leaving the other session's state. A test documents that another session's change to B and back to A is not detected (DD-16 limit).
- Durable lock after a path failure (P9), as an integration check with a stub Runtime caller that holds no local row lock: it calls `lock_assignment`, then a forced failure in `get_execution_path`, then raises. A new session sees the assignment locked with the original `locked_at`, and a retried lock returns the same values. When the lock's own commit is lost before it reaches the server, the lock raises a technical error and nothing is stored, and a retry locks. When the commit ran and the reply is lost, the retry returns the same values. The Runtime-side assertions (no write before the lock, values only from the lock, no activity started after a path failure) belong to Spec 03.
- Credential and code separation (P18, P23): a request-logging test shows that the entry body and the credential header are not logged and that no URL, query string, error detail or router state contains a code or credential. A static check over the researcher feature finds no write of a code, credential, confirmation token, participant record or search text to browser storage, and the only key it writes is the pending creation key, whose value has exactly the three fields. An invalid, truncated, expired or foreign-secret credential makes `identify_participant` raise `InvalidCredential`. `ai_interaction` has no import that parses or issues a credential.
- Busy preview (P24, DD-2): with a stub or the real Experiments module that raises `ExperimentBusy`, the preview endpoint returns 409 `EXPERIMENT_BUSY`, the dialog shows a retry message and no warning, issue list or confirmation from older data, the confirmation action is disabled and no assignment request is sent. After a later successful preview, the confirmation is the one of that response. `list_participants` and the overview propagate the busy error and never return an empty list.
- Assignment: first assignment freezes, a rejected commit leaves the previous state, a failure after `commit_assignment` (a forced error in the participant write) leaves the assignment as before and the freeze state as before (P4), checked once for an experiment that was not frozen and once for one that was already frozen, same-path repeat writes nothing, reassignment replaces the reference, a path of another experiment is refused by service and by direct SQL (composite foreign key), unassignment keeps the freeze.
- Frozen experiment (P15): assignment without a confirmation succeeds, with an equal confirmation succeeds, with a differing confirmation is refused as stale and writes nothing. On an experiment that is not frozen a missing confirmation is refused and nothing freezes.
- Precondition (P20), over HTTP so that presence is really tested: with the field omitted the write succeeds on a participant that has any path. With an explicit null it succeeds on an unassigned participant and gives `ASSIGNMENT_CHANGED` on an assigned one. With a path identifier it succeeds when that path is stored and gives `ASSIGNMENT_CHANGED` otherwise. A request whose requested state already holds succeeds even with a stale expected value. A locked participant gives `ASSIGNMENT_LOCKED` before any precondition is read. The same three cases for unassign. Two researchers racing on one participant end in one order.
- Combined creation protection (P19, P20): with a barrier between the creation commit and the assignment transaction, another session assigns a different path, then the original request continues and must give assignment outcome `refused` with `ASSIGNMENT_CHANGED`, leave the other path, and keep the created participant and its code. Repeat with a lock in between (`ASSIGNMENT_LOCKED`), with the same path assigned in between (outcome `assigned`, nothing written), and with an assign followed by an unassign in between (the request proceeds, which is equivalent to a researcher assigning the path now).
- Snapshot (DD-2): with the real Experiments module, run previews while another thread edits and another thread freezes. Each preview's `frozen`, `confirmation`, issues and names must describe one state. This test belongs to Spec 01 and runs here as an integration check.
- Lock: first lock stores `locked_at`, repeat keeps it, `NoAssignment` for an unassigned participant, `AssignmentLocked` for each researcher write afterwards, and the lock stays committed when the caller raises right after the call (P9).
- Concurrency (threads with a barrier): lock against reassignment, lock against unassignment, two reassignments, and two assignments of different participants of one experiment (no deadlock, one freeze).
- Entry and listing: each entry outcome, `list_participants` order, no lock field, unknown versus empty experiment.
- Constraint checks with raw SQL: duplicate code, non-digit code, path without reference, lock without path, null `experiment_id`.
- Migration applies cleanly and there is one Alembic head.
- Contract tests: service functions return DTOs and never ORM objects, and reads leave `updated_at` unchanged.

### Frontend (Vitest and React Testing Library, only where logic warrants)

- `rosterModel.ts`: filter by status, path and search together, counts over the whole experiment, bar segments, and that sorting never uses fill level.
- Path choice list: no preselected choice, no recommended label, disabled choices carry text reasons, the current path is marked.
- Creation dialog (P22): one `request_id` per logical submission. The path choice, the confirmation and create-another are disabled from the first send. After a timeout or a network error the dialog is `unknown`, offers only the same-request retry, and keeps the identifier and the path across close and reopen. The retry sends the same identifier and path (a new confirmation may be attached). An edited path and create-another are impossible until the retry returns 201, a 200 replay or a definite error. After a confirmed or definitely rejected outcome, a changed path or create-another generates a fresh identifier. A replay response is shown as the participant as it is now and never as a new creation. A `refused` or `unknown` assignment keeps the participant and code visible, shows the current state as an observation, and offers the explicit assignment action, which sends the original expected state and is never a creation retry. A same-tab reload restores the pending submission from the three-field metadata (see the next item).
- Pending creation metadata (P18, P22), provisional, with a fake `sessionStorage` in the component tests and a real server for the replay cases:
  - The storage write happens before the first request (call order is spied), and the value has exactly the keys `experiment_id`, `request_id` and `path_id`, with a null path stored as null.
  - Same-tab reload: unmount and remount with the same storage. The dialog opens in the `unknown` state with the notice, the create action only opens it, no new identifier is generated (the identifier generator is spied), and the retry sends the same identifier and path and no confirmation.
  - While the entry exists, a new creation, create-another and an edited path are unavailable.
  - The entry is cleared after 201, a 200 replay, 404 and 422, and kept after `CREATION_NOT_CONFIRMED`, a network error, a timeout and a 5xx answer. After a 201 whose assignment outcome is `unknown`, it is cleared and nothing about the assignment is stored.
  - Explicit action only: after a reload with a valid entry, the number of requests sent is zero until the retry action is activated, and one request is sent per activation.
  - 201 versus 200: with hook (i) the retry returns 201, and the dialog says that the participant was created now and shows the assignment outcome. With hook (ii) it returns 200, and the dialog says that the participant already existed, shows its current state and shows no assignment outcome. Neither is shown as the other.
  - `REQUEST_ID_MISMATCH` (a stored entry whose path differs from the one the server holds for that identifier): the dialog shows the conflict message, sends no second request, never calls the identifier generator, creates no participant, removes the entry, and a new creation starts only after an explicit researcher action with a fresh identifier.
  - After a 201 with a code in the body, the storage holds no code, credential, confirmation token, participant identifier or record.
  - Unavailable storage: a storage that throws on write, on read or on remove leaves creation working from page memory, shows the notice, never crashes, and a failed clear leaves an entry that reconciles to a 200 replay and is then cleared.
  - Malformed, foreign or oversized values (invalid JSON, extra fields, another experiment, a non-UUID identifier) are ignored and removed with a notice, and no dialog is restored.
  - Stale entry, against the real server: a restored request whose creation committed long ago returns 200 with the participant's current state, even after a reassignment, runs no assignment step (zero `commit_assignment` calls) and is cleared. A restored request that had not committed returns 201 and continues, and with an experiment that is not frozen its assignment step is `refused` with `CONFIRMATION_REQUIRED` while the participant and code stay.
  - Duplicated tab: two tabs holding the same entry both retry, one row exists and both clear.
  - Tab closure: a fresh tab has no entry, so creation is allowed with a new identifier. The test documents that this can duplicate a participant and that the server cannot prevent it.
- Warning flow: built from the preview response only. A frozen preview shows no warning and sends no confirmation. A stale-confirmation error triggers a new preview and a new confirmation. A `PATH_NOT_ASSIGNABLE` error refetches the preview, replaces the issues, clears a selection that is no longer assignable and drops the old confirmation (criterion 4.8).
- After a successful assignment the shell loader is revalidated.
- Assignment, unassignment and creation dialogs always send `expected_path_id` (an explicit null for an unassigned participant) and never omit it.
- Filter state round trip through the URL search parameters holds only `status` and `path`. Typing in the search field changes neither the URL, nor the history state, nor storage, and sends no request. A static check over the feature finds no use of the search text in an API call or a logging call.

### Manual checklist items (for the V1 demo checklist)

- Create a participant without a path, copy the code, assign a path, see the freeze warning, confirm, and see the header change to read-only without a reload.
- Enter the code in Runtime, reassign before the lock, see the new path, start the first activity, then confirm that the row shows locked and that reassign and unassign are unavailable.
- Create several participants with create-another and confirm that no path is preselected.
- Keyboard-only pass over the roster, the dialogs and the filters. Screen reader pass over the status chips and the bars. Zoom to 200 percent.
- Confirm that no text on the page says a locked participant started.

### Regression tests

| Risk | Test |
| --- | --- |
| A lock is undone by a later Runtime failure | Call `lock_assignment`, raise in the caller, assert the row is locked in a new session |
| A retried creation duplicates a participant | Same `request_id` twice, and concurrently, one row |
| A replayed creation overwrites a later assignment | Create with a path, reassign, unassign and lock in turn, replay each time, assert the later state is untouched and the Experiments commit was not called |
| A reused request identifier is accepted silently | Same identifier with another requested path is refused. Same identifier in another experiment is independent |
| A refused assignment freezes the experiment | Force a rejection and a post-commit failure with a completed rollback on a non-frozen experiment, assert it is still not frozen, checked from a new session. Repeat on a frozen experiment and assert it is still frozen and the assignment is unchanged. An unknown commit is covered by the uncertain-commit hooks: both stored or neither |
| A stale view overwrites a newer assignment | Stale `expected_path_id` gives `ASSIGNMENT_CHANGED` |
| An omitted precondition is treated as an expected null, or the reverse | HTTP tests for omitted, null and path-valued `expected_path_id` on assign and unassign |
| The second transaction of a combined creation overwrites an intervening change | Barrier test: another session assigns or locks between the two transactions, the request fails with the matching code and the other state survives |
| A legitimate entry or credential transmission is blocked, or a code leaks into a log | Request-logging test: the entry body and credential header are not logged, and no URL or query string contains a code or credential |
| The preview mixes states | Concurrent edit and freeze during preview, each response is internally consistent |
| Eligibility stays stale after a rejection | Component test: a `PATH_NOT_ASSIGNABLE` answer triggers a preview refetch and the new reasons replace the old |
| The search text leaks | The URL, history state, storage and network requests are unchanged while typing a code fragment |
| A path of another experiment is stored | Direct SQL and service attempt, both refused |
| The warning is built from mixed data | The dialog test feeds a stale overview and a newer preview and asserts only the preview is shown |
| Locked participants are described as started | A text scan of `messages.he.ts` for the forbidden wording, and the status chip test |
| A recommended path appears | The path list test asserts equal visual treatment of every enabled choice |
| An unknown commit is reported as failed or as unassigned | Hooks (i) and (ii) of the uncertain-commit test: the outcome is `unknown` and no response claims "unassigned" |
| A retry allocates a new identifier or sends an edited path | Dialog test and HTTP retry test: same identifier and path, and `REQUEST_ID_MISMATCH` for a changed path |
| A reload submits a creation automatically | The explicit-action test: zero requests after mount |
| A 201 after a retry is described as a replay, or a 200 as a creation | The 201-versus-200 test with hooks (i) and (ii) |
| `REQUEST_ID_MISMATCH` triggers a retry, a new identifier or a creation | The mismatch test: one request, no generator call, no row |
| An unknown creation starts an assignment | Call-counting wrapper: zero `commit_assignment` calls and no code in the response |
| An unconditional assignment retry overwrites a competing change | The competing-change cases after an unknown outcome |
| The lock does not survive a path failure | Durable-lock check with the stub caller |
| A code or credential lands in storage, a URL or a log | Static, logging and URL checks |
| A pending creation is lost on a reload and a duplicate follows | The same-tab reload test: same identifier and path, no new identifier |
| Pending metadata leaks a participant code, credential or confirmation | The storage content test and the static check over the researcher feature |
| Unavailable or corrupt storage breaks creation or restores a wrong request | The unavailable-storage and malformed-value tests |
| A busy preview confirms older data | Busy-preview test |

## Requirement traceability

| Requirement | Design elements |
| --- | --- |
| 1 Creation | `create_participant`, creation transaction, experiment-scoped request identifier with stored requested path and its lifecycle, replay that never assigns, unknown creation that asserts nothing, foreign key, immediate-assignment outcome vocabulary (P2, P3, P19, P22) |
| 2 Codes | `codes.py`, `UNIQUE (code)`, retry in a savepoint, `resolve` by code alone |
| 3 Bulk creation | Not designed. Deferred to V2. Create-another covers the need |
| 4 Path selection | Preview-based path list, disabled choices with reasons, server re-check in the commit, preview refetch after every rejection (4.8, P15) |
| 5 Freeze warning | Preview-only warning, no warning or confirmation while frozen, confirmation passed unchanged, refresh on stale (P15) |
| 6 Atomic assignment | Participants-owned transaction joined by `commit_assignment`, stored reference, same-path no-op, `expected_path_id` precondition (P4, P20) |
| 7 Reassignment | Same writer, row lock, `AssignmentLocked` after the lock |
| 8 Unassignment | Writer without a call to Experiments, no freeze change |
| 9 Cancellation | Not designed. Deferred to V2 (DD-4) |
| 10 Entry and identification | `resolve_entry`, `identify_participant`, `get_assignment`, credential |
| 11 Lock | `lock_assignment` with its own short `Session`, committed before it returns, idempotent, one-way, durable after a Runtime path failure (P7, P9) |
| 12 Concurrency | `FOR UPDATE` on the participant row, outcome table |
| 13 Listing and status | `list_participants`, derived status, no lock field |
| 14 Researcher interface | Participants tab, dialogs, roster, bars, Hebrew messages |
| 15 Data handling | No personal fields, timestamps from the clock, no code or credential in URLs, researcher storage beyond the three-field pending creation metadata, or logs, participant-side credential storage as a separate provisional policy, seed, route area (P18, P23) |
| 16 Module boundary | `service.py` only, imports, composite foreign key as the only cross-table link |

Edge cases E1 to E35 map as in the testing section. Cases that concern cancellation (E10 in part, E11, E31, E35) and bulk creation (E23 to E25) are out of this design's scope.

## Cross-spec dependencies and contract implications

### Contracts

No contract file is edited by this design. The Agreed contracts (2026-12-22) carry the items below, and the text states what remains.

| Contract | Needed change or confirmation | Approval |
| --- | --- | --- |
| `participant-entry-and-assignment` | Credential form and lifetime (open decision 1): signed, 24 hours, identity only, opaque to consumers and validated only through `identify_participant`. Participant-side storage and transport remain a joint policy (DD-3, provisionally `sessionStorage` under Spec 03 PA-4, synthetic V1 only). `lock_assignment(participant_id)` owns and commits its short transaction in its own `Session` before it returns, and its caller holds no local row lock. Code format: six ASCII digits as a string. `ParticipantCancelled` and the cancellation indicator are not part of V1. `list_participants` order and shape. Unknown versus empty experiment through the preview. The Agreed "Combined creation" clause separates the creation outcome from the assignment outcome and does not promise "unassigned" (RC-17) | Carried by the Agreed contract. Mandatory peer review of the implementation |
| `experiment-definition-access` | The preview must be one consistent snapshot of the definition content and of the frozen state, return `path_name`, fix a deterministic path order, and be callable inside the caller's transaction. A revision check alone does not cover the frozen state, because the freeze does not change the revision. The Spec 01 design at `bab1c76` proposes a (`revision`, `frozen_at`) read, a path order of `(created_at, id)` and a retryable `ExperimentBusy` after three discarded attempts. The failure cases of `get_assignment_preview` include `ExperimentBusy` and this module maps it. They are agreed guarantees of the Agreed contract (2026-12-22). Participants uses no other operation, including no `get_definition_labels`. `commit_assignment` joins the caller's session and never commits, rolls back or closes it | Carried by the Agreed contract. The mechanism is Spec 01 U-2, U-4 and U-21 |
| `shared-conventions` | Open decision 2: transaction boundaries are stated per operation (Spec 01 U-2, DD-1). The assignment write is a short `participants` transaction that calls `commit_assignment` with its `Session`, and the lock commits its own short transaction in a separate `Session` before it returns. No general rule such as "the owner of the written data owns the transaction" is adopted. Decision 4 names both writes. Open decision 1: identifier type | Carried by the Agreed contract (2026-12-22) |
| `runtime-activity-context`, `runtime-results-access`, `ai-interaction-records-access` | No change from this design. Spec 02 does not track `runtime-results-access` | None |

After approval of Design, the lead reviews against the changed contracts and a developer records state with the documented script. This design records nothing, and under `contracts/README.md` rule 5 a contract PR does not edit other specs' `contract-state.json`.

### Other specs

| Spec | Dependency or effect |
| --- | --- |
| 01 Experiments | Provides the preview and the commit. Needs: a preview whose content, issues, names, confirmation and frozen flag are one snapshot (DD-2), `path_name`, a deterministic path order, `UNIQUE(id, experiment_id)` on `execution_paths`, the shell loader and `handle` metadata for the tab, and a shared home for Hebrew reason messages. The Spec 01 design at `bab1c76` proposes these guarantees (U-2, U-4, U-21) with a retryable `ExperimentBusy`. The Agreed `experiment-definition-access.md` carries the guarantees and `ExperimentBusy` (2026-12-22). Needs from Spec 02: the shell revalidation after assignment, the `Session` it passes, no swallowed rejection, and success only after its own commit |
| 03 Runtime | Calls `resolve_entry`, `identify_participant` and `lock_assignment(participant_id)` without a session. Holds no local row lock when it calls the lock, uses only the returned locked assignment to fetch the path, and starts its own local write transaction afterwards. A path retrieval failure starts nothing and leaves the lock, and the retry is the idempotent lock. Owns re-entry and resumption after `InvalidCredential`, and the participant-side credential storage (PA-4, provisionally `sessionStorage`). Must validate the code as six digits. Owns the entry route and therefore the limiting of entry attempts, which is not part of V1 and is required before any real participant (DD-5). Treats the lock as separate from the start of an activity |
| 04 AI Interaction | Calls `identify_participant(credential)` only and its backend never issues, parses, validates or persists a credential (Spec 04 OD-14). The participant client `sessionStorage` and shared API transport of the synthetic-V1 policy are separate and permitted. An invalid, missing or expired credential is refused, and re-entry belongs to Runtime. A credential that verifies proves identity and nothing else. Spec 04 must still ask Runtime for activity access |
| 05 Monitoring | Calls `list_participants`. Without cancellation there is no seventh state and no cancelled indicator. May accept the `participant` query parameter for deep links. Falls back to its documented fallbacks until the extended listing is approved |

### Research notes

- The allocation actually used is preserved by the stored path and definition reference, and an acknowledged lock freezes it. The interface shows counts and never suggests a path, so allocation stays a researcher decision (OD-1). Balanced random allocation, if the protocol wants it, is a V2 design.
- A six-digit code is a demonstration label. It must be replaced or protected before any real participant (OD-5, XD-13).
- Locking is not participation. Statistics of participation come from Runtime evidence through Monitoring.

## Proposed requirement changes

None is applied here. They are proposals for `requirements.md` after the relevant approvals.

| # | Change | Affects |
| --- | --- | --- |
| RC-1 | Move researcher cancellation to Deferred Scope (V2) and remove it from the release-boundary table and from the Full V1 listing criteria | Introduction, Requirement 9, 13.2, 14.2, E10, E11, E31, E35, OD-7, OD-9 |
| RC-2 | Move bulk creation to Deferred Scope (V2). State create-another as the Full V1 substitute | Introduction, Requirement 3, 14.2, E23 to E25 |
| RC-3 | State the code format: six ASCII digits stored as a string, drawn from a cryptographic source | New criterion in Requirement 2 |
| RC-4 | State the credential form: signed, identity-only, 24 hours, no storage of credentials | Requirement 10 (10.17, 10.18), OD-8 |
| RC-5 | State that an acknowledged lock is committed before `lock_assignment` returns, independent of the caller's transaction | New criterion in Requirement 11 (11.9, 11.11 state the behavior, not the mechanism) |
| RC-6 | Protect individual creation with a Request Identifier scoped to the experiment. A repeated request returns the existing participant in its current state and runs no assignment step. A reused identifier with a different requested path is refused. Concurrent duplicates create one participant | New criteria in Requirement 1, 6.12, OD-13 |
| RC-7 | Replace 4.9 so that the frozen indication, the issues, the path names and the confirmation of the warning come from the Assignment Preview only, as one snapshot of content and frozen state. State that after a rejection of an assignment the interface refreshes eligibility from a new preview | 4.8, 4.9, 5.2, 5.13, CG-9 |
| RC-8 | Researcher interface criteria for the Participants tab: summary filters, search, path filter, copyable code, allocation bars with text counts, counts beside path choices, no preselected or recommended path, create-another, no wording that a locked participant started, optional Monitoring link | Requirement 14, 13.7, 13.8 |
| RC-9 | Add a criterion that the interface revalidates the experiment shell after a successful assignment | Requirement 14, matches Spec 01 RC-13 |
| RC-10 | Record the decision to store only the current assignment and `assigned_at` in V1, and list the lack of assignment history as a known gap. Operational logs are not a history | OD-16, Deferred Scope |
| RC-11 | State the order of `list_participants` as creation time, then identifier | 13.5 |
| RC-12 | Add a precondition on the current path to assign and unassign actions, with an omitted value meaning no precondition and an explicit null meaning an unassigned participant, so a write based on an outdated view is refused. State that the assignment step of a combined creation uses it | New criteria in Requirements 1, 6 and 12 |
| RC-13 | State that the roster search text is handled in the browser only and never appears in a URL, storage, log or request | Requirement 14, 15.4 |
| RC-14 | Restate the code and credential rule as three separate surfaces. (1) The researcher feature persists no code, credential, confirmation token, participant record or search text in any browser storage, URL, router state or history state. The only provisional exception is the pending creation metadata (experiment identifier, request identifier, requested path identifier or null) in `sessionStorage`. (2) A code and a credential never appear in a URL, query string, router state, error detail or log. The entry request body, the entry response body and the credential request header are the allowed transmissions. (3) The participant-side credential storage is a jointly agreed policy of Runtime and the shared API layer, provisionally `sessionStorage` (Spec 03 PA-4), for synthetic V1 only. Invalid or expired credentials deny access, and re-entry is owned by Runtime | 15.4, 10.17 |
| RC-15 | Replace criteria 1.8, 1.11, 14.4 and 14.12 so that they separate the creation outcome from the assignment outcome and use the four cases of "Outcomes of a write". A confirmed creation keeps its record, identifier and code. After a refused assignment the record is in the state its confirmed commits left it. An unknown commit outcome is reported as unknown and never as failed or unassigned. The retry is the explicit assignment action | 1.8, 1.9, 1.11, 14.4, 14.12, E2 |
| RC-16 | Define the request identifier lifecycle: one identifier and one requested path per logical submission, the same pair for every send, an unknown creation (`CREATION_NOT_CONFIRMED`) asserts no record and starts no assignment, edits and a new submission are blocked until an unknown outcome is reconciled, and a fresh identifier is used only after a confirmed or definitely rejected outcome. Provisionally, the three fields of an unresolved submission are kept in the same tab's `sessionStorage`, restored after a reload, reconciled before a new creation and cleared after a definitive outcome. A restored entry is submitted only by an explicit researcher action, the retry's 201 and 200 are reported distinctly, and `REQUEST_ID_MISMATCH` triggers neither a retry nor a creation | New criteria in Requirements 1 and 14, OD-13, E32 |
| RC-17 | Contract text, proposed only: amend the "Combined creation" clause of `participant-entry-and-assignment` so that a later assignment failure leaves the created record and its code in place in the state its confirmed commits left, and so that an unknown commit outcome is reported as unknown | Applied: the Agreed `participant-entry-and-assignment.md` carries the amended clause (2026-12-22) |

## Delivery tiers and cut order

The prototype date is 24 December 2026 and the demonstration is 7 January 2027 (`docs/release-scope.md`). Little time remains, and Yehli asked to put the reliable end-to-end flow before optional researcher-interface enhancements (PR #11). Minimum V1 is the official fallback and needs only P0.

| Tier | Content | If time runs out |
| --- | --- | --- |
| P0, Minimum V1 spine | Table and constraints, code generation, credential, `resolve_entry`, `identify_participant`, `get_assignment`, `lock_assignment` with its own transaction, `list_participants`, create with an experiment-scoped request identifier, assign, reassign and unassign with the three-state expected-path precondition (also protecting the second transaction of a combined creation), freeze warning with confirmation, preview-only warning with preview refetch after every rejection, overview endpoint with the derived status, a roster table with code and status chips, creation dialog with optional path, assignment dialog with disabled reasons and counts beside choices, shell revalidation, Hebrew errors, seed | Not cut. Runtime and Monitoring depend on it |
| P1, Full V1 usability | Copy button, search by code, clickable status summary, path filter, create-another, URL-held filters | Cut order: path filter, URL-held filters, clickable summary, create-another, search. Plain counts text and the roster remain |
| P2, optional enhancements | Allocation bars, Monitoring deep links | Cut first. Bars duplicate the counts that already sit beside the path choices. Links need a Spec 05 decision |
| V2 | Assignment history, bulk creation, researcher cancellation, automatic allocation and balancing, code regeneration, credential revocation and real access control. Limiting of entry attempts is not in V1 either and must exist before any real participant (DD-5) | Not designed |

Backend work for P0 comes first because Specs 03, 04 and 05 call it. The researcher interface can be built in parallel once the endpoints are fixed.

## Shared decisions

Each decision below is a recommendation of Maor that affects another spec or a shared contract. None is a formal approval and none is a joint agreement unless stated. Owners follow the spec table of `docs/release-scope.md`. "Peer review" is the mandatory review of `development-workflow.md`.

### DD-1. Explicit transaction boundary for each operation

- **Problem:** `shared-conventions` open decision 2 asks for one answer for cross-module calls. The assignment write needs one transaction in which the freeze and the assignment succeed or fail together. The lock must survive a later Runtime failure (Spec 03 criterion 1.7, Spec 02 criteria 11.9 and 11.11, raised by Yehli on PR #11 and PR #13). A general rule, whether "the caller owns the transaction" or "the owner of the written data owns it", fits neither case: `commit_assignment` also writes Experiments-owned data inside a Participants transaction.
- **Alternatives:** (a) state the boundary per operation, as in "Transaction ownership"; (b) one convention in which every cross-module write uses the caller's `Session` and the caller commits right after the lock; (c) the lock takes the caller's session and commits it itself; (d) a general ownership rule.
- **Recommendation:** (a). The assignment write is a short `participants` transaction that locks the participant row, then calls `commit_assignment` with its `Session`, so the experiment row is locked second. The freeze and the assignment commit together, and `participants` acknowledges only after its commit. A separately committed participant creation is preserved. The lock is a separate short `participants` transaction in its own `Session` that commits before it returns. Runtime holds no local row lock when it calls it, uses only the returned values to fetch the path, and then starts its own local write transaction. A path retrieval failure returns an error, starts nothing, leaves the lock durable and allows an idempotent retry with the same values. The lock is not evidence that an activity started.
- **Rationale:** (b) makes a research-integrity invariant depend on the discipline of every caller. (c) commits unrelated work of the caller. (d) is wrong for `commit_assignment`. (a) keeps durability inside the module that is responsible for it, at the cost of one extra short connection.
- **Affects:** `shared-conventions` (decision 4, open decision 2), `participant-entry-and-assignment`, Spec 01 design (U-2, proposed at `bab1c76`), Spec 03 call sites (PA-2).
- **Owners:** Maor and Yehli.
- **Approval status:** Maor's recommendation. Yehli supports the independent, durably committed lock (PR #13). The boundaries are stated in the Agreed `shared-conventions.md`, decision 9 (2026-12-22). Mandatory peer review of the implementation.

### DD-2. The warning comes from one preview, which must be a consistent snapshot

- **Problem:** The researcher must confirm the definition they were shown. If the warning mixes data from different reads, or the preview itself is assembled from queries at different moments, the confirmation can cover a state other than the one displayed (Yehli on PR #10, XD-1; Codex and Yehli on PR #11).
- **Alternatives:** (a) the dialog uses only the response of `assignment-preview`, and Experiments guarantees that response is one snapshot; (b) the dialog reuses the shell's experiment detail for display; (c) the confirmation is bound to a value the client computes.
- **Recommendation:** (a). The overview used by the roster carries no confirmation, so no confirmation can be taken from a different read. The guarantee asked of Spec 01 is stated as a property, not a mechanism: **the `frozen` flag, the confirmation, the path names and the issues of one preview describe one state of the experiment, covering both the definition content and the frozen state.**
- **Why revision alone is not enough:** the Spec 01 design bumps `revision` on every content edit and deliberately not on the freeze, so that a confirmation stays valid when identical content freezes meanwhile. A loader that verifies only `revision` before and after loading cannot see a freeze that happens between its queries, and could return `frozen: false` together with content read after the freeze. The dangerous direction is impossible (a frozen experiment never becomes unfrozen, so `frozen: true` is never stale). The remaining error is a freeze warning shown for an experiment that was already frozen, which still violates the snapshot property Yehli asked for.
- **Mechanisms:** the Spec 01 design now proposes mechanism (1) as U-21: it verifies the pair (`revision`, `frozen_at`) before and after the loads, discards the attempt on a mismatch and retries, which is sound because both only move forward. After three discarded attempts it raises a retryable `ExperimentBusy` and returns nothing, and it orders paths by `(created_at, id)`. This is the mechanism of the merged Spec 01 design (PR #11, `bab1c76`). The Agreed contract carries `ExperimentBusy` and the snapshot guarantee (2026-12-22). The alternatives were (2) a shared lock on the experiment row first and (3) a separate snapshot counter. A stricter isolation level is not available to Experiments, because it can only be set before the first statement of the caller's transaction.
- **If no snapshot is reached:** a busy preview is no preview. The dialog shows a retry message, shows no warning, issue or confirmation from older data, disables the confirmation and sends no assignment request. The next confirmation comes from a preview received after the busy answer (P24). `list_participants` uses the preview for its existence check, so it can also raise `ExperimentBusy`. That is a read that fails and never an empty list (`shared-conventions` decision 7), and the cost is flagged to Spec 05.
- **Rationale:** (b) is what criterion 4.9 currently allows and is the risk Yehli named. (c) moves a server rule to the client. The mechanism belongs in Experiments, which owns the revision and the freeze. Participants adds an integration check against the real module (see Testing strategy).
- **Affects:** Spec 01 (snapshot loader, its design text on the revision check, the preview test), requirements 4.9 and 5.x here (RC-7), contract `experiment-definition-access`.
- **Owners:** Maor (Specs 01 and 02), Yehli reviews.
- **Approval status:** Maor's recommendation. Yehli supports DD-2, including the frozen-state snapshot guarantee (PR #13), and asked for the consistent snapshot on PR #10 and PR #11. The Agreed `experiment-definition-access.md` carries the snapshot guarantee and `ExperimentBusy` (2026-12-22). The mechanism is Spec 01 U-21, an implementation decision that needs peer review there.

### DD-3. Signed, stateless, identity-only credential

- **Problem:** Entry must hand Runtime a credential that AI Interaction and Runtime can verify per request (XD-2, OD-8). The form is open, and V1 has no login.
- **Alternatives:** (a) HMAC-signed token with the participant id and an expiry, no table; (b) a random opaque token stored in a table, revocable; (c) the participant id itself as the credential; (d) a standard JWT through a library.
- **Recommendation:** (a), 24 hours, standard library only, secret in the environment.
- **Rationale:** (b) adds a table, cleanup and a lookup on every chat request for revocation that V1 does not need, because cancellation and withdrawal are out of scope. (c) never expires. (d) adds a dependency for two fields. The cost of (a) is that a credential cannot be revoked and that a changed secret logs everyone out. Re-entry by code covers both.
- **Storage and transport (separate from the form).** Three surfaces are kept apart (see "Where the code and the credential may travel and rest"). The researcher feature persists no code, credential, confirmation token, participant record or search text in browser storage, URLs or router state. The provisional pending creation metadata of DD-11 holds none of these. A code or credential never reaches a URL, query string, error detail or log, and the entry body, the entry response body and a request header are the allowed transmissions. The participant-side storage is the opaque credential in `sessionStorage` under Spec 03 PA-4, owned by Runtime and the shared API layer, for synthetic V1 only and subject to joint agreement. It is a bearer value that cannot be revoked before it expires. Invalid or expired credentials deny access, and re-entry and resumption belong to Runtime. Spec 04 consumes `identify_participant` and never issues or parses a credential.
- **Affects:** `participant-entry-and-assignment` (open decision 1), Spec 03 (handling of `InvalidCredential`, resume after re-entry), Spec 04 (identification only), `.env.example` placeholder for the secret.
- **Owners:** Maor and Yehli.
- **Approval status:** Maor's recommendation. Yehli accepted XD-2 as an explicit provisional assumption (PR #10) and supports DD-3 as a provisional assumption for synthetic V1 only (PR #13). The Agreed `participant-entry-and-assignment.md` (open decision 1) carries the interface guarantees, the `sessionStorage` and the bearer transport for synthetic V1. The signed 24-hour form is an implementation decision of this spec, reviewed in Batch 4.

### DD-4. Deferrals: cancellation, bulk creation, history, automatic allocation

- **Problem:** The requirements list cancellation and bulk creation as optional Full V1 proposals and recommend recording every assignment change (OD-16). Time is short.
- **Alternatives:** (a) defer all four to V2 and keep seams; (b) build cancellation and bulk creation; (c) build a history table.
- **Recommendation:** (a). Seams: a nullable `cancelled_at` column and a `ParticipantCancelled` error can be added by one migration. Bulk creation reuses the creation function in a loop under one transaction. History would be a table written by the single assignment writer.
- **Rationale:** Yehli recommended deferring bulk creation and cancellation twice (PR #8, PR #10). Research data exists only after the lock, and the lock is final, so pre-lock changes have little research value.
- **Known gap, stated plainly:** V1 stores only the current assignment and the time it was made. An earlier assignment, a removal and the order of corrections are not recoverable. This deviates from the OD-16 recommendation. Operational logs are not a mitigation: they are not research records, they must not hold research content, and they are not durable or complete enough to audit an allocation. If the supervisors or the protocol require an audit trail before the pilot, a history table written by the single assignment writer must be added in the same transaction.
- **Affects:** Requirements 3, 9, 13.2, 14.2, OD-7, OD-9, OD-14, OD-16, contract `participant-entry-and-assignment` (cancellation clauses), Spec 03 criteria that mention cancelled participants, Spec 05 seventh state and Requirement 19.
- **Owners:** Maor and Yehli.
- **Approval status:** The deferral of bulk creation and cancellation matches Yehli's stated recommendation (a developer position, not a formal approval of this design). Deferral of history is Maor's recommendation. The Agreed contract records cancellation and bulk creation as deferred and not built in V1 (open decision 5), and their requirement text stays a proposal until `docs/release-scope.md` is updated jointly (OD-14).

### DD-5. Six-digit codes and their risk

- **Problem:** A participant must type the code. A short numeric code is guessable, and entry has no authentication.
- **Alternatives:** (a) six random digits, globally unique; (b) a longer alphanumeric code; (c) six digits plus rate limiting at entry.
- **Recommendation:** (a) for V1, with the database check allowing 6 to 12 digits and the length held in one constant. Lengthening the code or adding letters is a V2 choice.
- **Ownership and scope of attempt limiting (single statement for this document):** `participants` owns the code and the size of the code space. The **entry route is owned by Runtime** (Spec 03), so enforcing a limit on entry attempts by code belongs there or to shared infrastructure, not to this module. The limit applies to entry attempts by code only. It does not apply to `identify_participant`, because a signed credential cannot be guessed, and it does not apply to researcher routes, which never look a participant up by code. **V1 has no such limit.** It is recorded as a known gap in the XD-13 list, it is acceptable only for synthetic demonstrations, and it is required before any real participant. Maor decided, as a working engineering decision, that Runtime owns entry-attempt limiting and `participants` owns code validation (C-6 closed). Yehli's review of PR #16 confirms it.
- **Rationale:** The demonstration uses synthetic data (XD-13). Typing six digits is quick for a participant. With 100 participants the chance that one random guess hits a code is about 1 in 10,000, so a few thousand guesses are a real risk, which is why real use is blocked until a limit exists.
- **Affects:** Spec 03 entry validation and the entry route, `participant-entry-and-assignment` (code format), XD-13 known-gaps list.
- **Owners:** Maor (code format and size), Yehli (entry route and its limit, pending his acceptance).
- **Approval status:** The Agreed contract carries the six-digit string code and assigns the limiting of entry attempts to Spec 03 (open decision 1). Research and ethics approval before any real participant.

### DD-6. Roster listing shape and the existence check

- **Problem:** Monitoring needs the roster with the stored reference. The contract distinguishes an unknown experiment from an empty one, and Participants may not read the experiments table.
- **Alternatives:** (a) `list_participants` without status, with the existence check through the preview; (b) include a status or lock field; (c) add a small `experiment_exists` operation in Experiments.
- **Recommendation:** (a). The researcher interface gets its richer overview from a researcher endpoint of this module, not from the cross-module listing. A cheaper existence operation (c) is a later optimization.
- **Rationale:** (b) would let a lock be read as participation (criterion 13.3). (c) is a contract change for a cost that is negligible at demonstration scale. Because the existence check uses the preview, a busy preview (proposed in Spec 01 U-21) makes `list_participants` raise `ExperimentBusy`, a read that fails and never an empty result. Spec 05 must handle it.
- **Affects:** `participant-entry-and-assignment` (listing), Spec 05 fallbacks (XD-3), Spec 01 (preview must be callable for this purpose). The call to `get_definition_labels` is avoided altogether, which sidesteps the allowed-callers question raised in PR #11.
- **Owners:** Maor (Specs 02 and 05), Yehli reviews.
- **Approval status:** Maor's recommendation. Yehli supported the extended roster in PR #10 (XD-3). The Agreed contract (2026-12-22) carries the listing shape and `ExperimentNotFound` through the preview.

### DD-7. Shell, route, revalidation and Monitoring deep link

- **Problem:** The Participants tab lives inside the Spec 01 shell. An assignment changes what the shell must show. Monitoring may want to open a participant directly.
- **Alternatives:** (a) feature-owned child route, shell loader, revalidation through the router, a `participant` query parameter on the Monitoring route; (b) a shared store; (c) no link.
- **Recommendation:** (a), as already proposed in Spec 01 (U-13). The deep link is proposed and optional.
- **Rationale:** One fetch, no cross-feature import, no new library. The link label never implies execution.
- **Affects:** Spec 01 shell, Spec 05 route and parameter, researcher route area (XD-13).
- **Owners:** Maor.
- **Approval status:** Maor's recommendation. Joint approval of the route convention. The link needs Spec 05's agreement.

### DD-8. Shared Hebrew messages for reason codes

- **Problem:** Both the path editor (Spec 01) and the path choice list (Spec 02) show the same reason codes in Hebrew. A feature may not import another feature.
- **Alternatives:** (a) one small module under `shared/` that both import; (b) each feature keeps its own copy; (c) the server returns Hebrew text.
- **Recommendation:** (a). The messages are text, not rules, so sharing them does not duplicate eligibility logic.
- **Rationale:** (b) risks drifting wording for the same issue. (c) puts presentation language into the API.
- **Affects:** `shared/` (shared infrastructure), Spec 01 design.
- **Owners:** Maor.
- **Approval status:** Maor's recommendation. Joint approval because `shared/` is shared. Fallback is (b), which costs five strings.

### DD-9. Adoption of identifiers, the reference mechanism and the composite foreign key

- **Problem:** The module needs agreed identifier types and the shape of the Spec 01 tables it points at.
- **Alternatives:** (a) UUID alias, `definition_ref` as an opaque UUID, composite foreign key to `execution_paths (id, experiment_id)`; (b) integer ids; (c) no database link to the path.
- **Recommendation:** (a).
- **Rationale:** The composite key moves "path of another experiment" from a service check to a database guarantee. The cost is that Spec 01 must keep its unique constraint.
- **Affects:** Spec 01 design (constraint table, U-1, U-16), `shared-conventions` open decision 1.
- **Owners:** Maor and Yehli.
- **Approval status:** Maor's recommendations (Spec 01 U-1 and U-16), carried by the Agreed contracts (`experiment-definition-access.md` and `shared-conventions.md`, open decision 1).

### DD-10. Seed and reset

- **Problem:** Requirement 15.6 needs synthetic participants, and seeds of different modules depend on each other.
- **Alternatives:** (a) the module seed runs after the Experiments seed through service functions, is idempotent by fixed request identifiers, and a separate reset touches only dev and test databases; (b) raw inserts.
- **Recommendation:** (a), as in Spec 01 (U-20).
- **Rationale:** Raw inserts could create states the service forbids, such as a lock without an assignment.
- **Affects:** The shared seed command, which does not exist yet.
- **Owners:** Maor and Yehli.
- **Approval status:** Maor's recommendation. Joint approval as shared infrastructure.

## Other design decisions

| ID | Decision | Recommendation | Owner | Approval needed |
| --- | --- | --- | --- | --- |
| DD-11 | Retry safety of creation and the request identifier lifecycle | A client `request_id` identifies one logical submission, is NOT NULL and unique within the experiment, and is stored with the requested path (null allowed). Every send of one submission, including a retry after a lost reply or an unknown outcome, keeps the same identifier and the same requested path. The interface freezes both at the first send. While the outcome is unknown it blocks an edited path, create-another and a new identifier, also on timeout, close and reopen, until the original request is reconciled. A new submission after a confirmed or definitely rejected outcome gets a fresh identifier. The server returns 200 `replayed` with the current state for the same identifier and path, runs no assignment step and no `commit_assignment`, refuses a changed path with `REQUEST_ID_MISMATCH`, and returns 503 `CREATION_NOT_CONFIRMED`, which asserts no record, when its own creation commit is unknown. Provisionally, the unresolved metadata (experiment identifier, `request_id` and requested path identifier or null, and nothing else) is kept in the same tab's `sessionStorage` from before the first send, restored after a same-tab reload, reconciled before any new creation and cleared after a definitive outcome. It never accompanies a participant code, credential, confirmation token or participant record. If storage is unavailable the dialog falls back to page memory with a notice. Closing the tab, or a browser that clears session storage, loses it, and a later creation can then duplicate a participant visibly (accepted for synthetic V1). A stale or malformed entry is never trusted. A restored entry is never sent automatically, and the retry is the researcher's explicit action. Reconciliation is a real request that can create the participant, and its 201 (created now) and 200 (already existed) are reported as what they are. `REQUEST_ID_MISMATCH` triggers no automatic retry, no new identifier and no creation. Joint review may drop this researcher-side persistence, which leaves the page-memory behavior. Explicit assignment recovery (the PUT with the original expected state) is a different operation from a creation retry. Concurrent duplicates resolve through `ON CONFLICT DO NOTHING` on the unique key. Alternatives rejected: re-running the assignment on replay, which lets an old request overwrite a later reassignment, unassignment or lock, a global key, persisting more than the three fields (the code, the participant record or a confirmation), `localStorage` persistence, which survives tab closure and is shared across tabs, and a server-side pending-request table | Maor | Peer review. Resolves OD-13 for creation. Yehli (PR #13) asked to align the dialog with the HTTP interface and to add a retry test, which this revision does. The researcher-side persistence is a provisional proposal that needs joint review |
| DD-12 | Create and assign in one request, and the outcome vocabulary | One endpoint that runs two transactions in order and reports a separate outcome for each part. Creation: `created`, a replay, or `CREATION_NOT_CONFIRMED` (unknown, no record asserted, no assignment step). Assignment: `none`, `assigned`, `refused` with a code (rejection, `ASSIGNMENT_CHANGED`, `ASSIGNMENT_LOCKED`, `ASSIGNMENT_NOT_SAVED`) or `unknown` with `ASSIGNMENT_NOT_CONFIRMED`. The code `ASSIGNMENT_NOT_CONFIRMED` stays and its outcome is `unknown`, not `failed`. A confirmed creation is preserved. The response separates the outcome from the observed current state, which is not proof of what committed. Standalone assign, reassign and unassign use the same vocabulary. The retry of an assignment is the explicit assignment action with the original expected state, never a replay of the creation. Gaps, stated and not applied: criterion 1.8 and the combined-creation clause of the contract say "unassigned" (RC-15, RC-17) | Maor | Peer review. Yehli (PR #13) asked to distinguish confirmed rollback, intervening changes and unknown commits |
| DD-13 | Database trigger for irreversible lock | Not added. One writer, a `CHECK` that a lock needs an assignment, and tests enforce it. A trigger adds a hidden migration-time behavior | Maor | Peer review. Revisit if review asks for defense in depth |
| DD-14 | Roster size | No pagination. All participants of an experiment in one response, expected below 500 for V1. Revisit when bulk creation returns | Maor | None beyond peer review |
| DD-15 | Interface neutrality | No preselected path, no ordering by fill level, no imbalance coloring, no recommendation text | Maor | Research confirmation that this wording and layout are neutral |
| DD-16 | Expected-path precondition on assignment writes | Assign and unassign accept an optional, nullable `expected_path_id` with three distinct states: omitted (no precondition), present null (expects unassigned) and present path (expects that path). The interface and the second transaction of a combined creation always send it. A mismatch gives `ASSIGNMENT_CHANGED` unless the requested state already holds. A repeat of the current path stays a success. This stops a delayed duplicate request, a second researcher's older view or an intervening action from being overwritten, at the cost of one field and one error. Alternative considered: a version counter on the participant, which would also catch an assign-then-unassign in between. It was not chosen because that sequence leaves the participant in the state the creation left, and applying the requested path afterward equals a researcher assigning it now. The precondition compares stored paths only, so a change that returns to the same path between two reads is not detected, and an unknown assignment outcome is never resolved by the precondition alone (see "Outcomes of a write") | Maor | Peer review. **P0**: the row lock keeps each write consistent but cannot tell that a writer acted on an outdated view, and the second transaction of a combined creation depends on this check |
| DD-17 | Roster search text and codes in URLs | The search is client-side only. It is not in the URL, router state, storage, any request or any log. Only the `status` and `path` filters are in the URL. The Monitoring deep link uses the participant identifier, never the code | Maor | Peer review |
| DD-18 | Lock time in the researcher response | `locked_at` is stored and not exposed in V1, to avoid reading it as a start time | Maor | Peer review |

## Remaining conflicts for cross-spec alignment

These stay unresolved until the owners approve the changes. Work that depends on them should not start before approval.

| # | Conflict | Documents involved | Needed to resolve |
| --- | --- | --- | --- |
| C-1 | Transaction boundaries differ by operation: the lock commits its own transaction and the assignment write joins the Participants transaction. `shared-conventions.md` decision 9 (Agreed 2026-12-22) states the boundary per operation, and the lock commits its own transaction (`participant-entry-and-assignment.md`) | Spec 01 design U-2 (proposed, `bab1c76`), `shared-conventions`, Spec 03 call sites (PA-2) | Carried by the Agreed contracts |
| C-2 | Cancellation and bulk creation are in the requirements as Full V1 proposals and in contract text, and are excluded here | Spec 02 Requirements 3, 9, 13.2, 14.2, contract clauses, Spec 03 and 05 cancellation references, `docs/release-scope.md` (silent) | Joint approval of DD-4. Edits to requirements and contracts in a separate PR |
| C-3 | Criterion 4.9 allows reuse of Spec 01's researcher data for the warning. The design forbids it | Spec 02 4.9, Spec 01 criterion 18.6 | Joint approval of DD-2 and RC-7 |
| C-4 | The preview must be one consistent snapshot of content and frozen state, carry `path_name` and fix a path order. The Spec 01 design at `bab1c76` proposes a (`revision`, `frozen_at`) read, three attempts, the order `(created_at, id)` and `ExperimentBusy`. It is in the merged Spec 01 design and in the Agreed contract (2026-12-22), and Spec 01 Requirement 18.1 states it | Spec 01 design (U-4, U-21), contract preview output and failure cases | Carried by the Agreed contract. The mechanism is Spec 01 U-21 |
| C-5 | Credential form, lifetime and handling of an expired credential, and the participant-side storage (`sessionStorage`, PA-4) and transport policy | `participant-entry-and-assignment` open decision 1, Spec 03 entry and PA-4, Spec 04 OD-14 | Joint approval of DD-3. Spec 03 states the re-entry and storage behavior. The shared-API bearer transport for synthetic V1 was accepted by Maor (delegated authority) |
| C-6 | Six-digit code and no limit on entry attempts. This design assigns the limit to the Runtime entry route, scoped to entry attempts by code, absent in V1 and required before any real participant. No spec has accepted that ownership | Spec 03 entry route, XD-13 known gaps | Closed: Runtime owns the limit, `participants` owns code validation. Deferred beyond synthetic V1 and mandatory before real participants |
| C-7 | Roster listing has no status and no cancellation indicator, and uses the preview for the existence check | Contract listing text, Spec 05 CG-2, XD-3 | Carried by the Agreed contract (Listing) |
| C-8 | Monitoring deep link parameter | Spec 05 route | Spec 05 decision (DD-7) |
| C-9 | Shared location of Hebrew reason messages | Spec 01 feature, `shared/` | Joint approval of DD-8 |
| C-10 | Seed order and reset command do not exist | `tech.md`, Spec 01 U-20 | Coordinated shared foundation (DD-10) |
| C-11 | Composite foreign key needs `UNIQUE(id, experiment_id)` on `execution_paths` | Spec 01 constraint table | Spec 01 keeps the constraint. Listed in the shared foundation |
| C-12 | Shell revalidation after assignment is a requirement on this spec that no requirement text states | Spec 01 RC-13 and C-6 | RC-9 here, and the Spec 01 criterion |
| C-13 | Criteria 1.8, 1.11 and the combined-creation clause of the contract say "unassigned" and do not separate creation from assignment outcomes or an unknown commit | Spec 02 criteria 1.8, 1.9, 1.11, 14.4, 14.12, contract `participant-entry-and-assignment` | Applied to criteria 1.8, 1.11, 14.4, 14.12, E2 and the contract clause in the final alignment (RC-15, RC-17). The contract clause is `Agreed` (2026-12-22). The DD-12 outcome vocabulary is an implementation decision of this spec, reviewed in the batch that implements it |
| C-14 | The request identifier lifecycle and the unknown-creation response `CREATION_NOT_CONFIRMED` have no requirement text, and the researcher-side `sessionStorage` of the pending metadata is a provisional proposal | Spec 02 OD-13, E32 | RC-16 and joint approval of DD-11 |

## Items for pull request disclosure

- The design is provisional and implements none of its content. No contract, steering file, requirements file, `contract-state.json` or other spec was changed, and no `record` command was run.
- Maor's recommendations are separate from joint agreements. The deferral of bulk creation and cancellation matches Yehli's stated recommendation. The credential form, the code format, the lock transaction, the preview-only warning and the listing shape are Maor's recommendations. The Agreed contracts (2026-12-22) carry the code format, the lock transaction, the listing shape and the credential guarantees.
- The design deviates from three requirement texts and records the deviation: cancellation and bulk creation are not designed (Requirements 3 and 9), no assignment history is stored and the lack is a known gap that logging does not cover (OD-16, DD-4), and criterion 4.9 is tightened so that the warning uses the preview only.
- A replayed creation request returns the existing participant and never re-runs the assignment, so it cannot overwrite later work (DD-11). Assignment writes, including the second transaction of a combined creation, carry an expected-path precondition with three distinct states, and it is P0 (DD-16).
- The Spec 01 design at `bab1c76` proposes a (`revision`, `frozen_at`) snapshot read with three attempts and a retryable `ExperimentBusy` (U-21). It is the mechanism of the merged Spec 01 design (PR #11). The Agreed contract carries `ExperimentBusy` and the snapshot guarantee. A busy preview shows no warning and confirms nothing older (DD-2, P24).
- Roster search stays in the browser and never reaches a URL, storage, request or log (DD-17).
- Limiting entry attempts is owned by the Runtime entry route, is absent in V1 and is required before any real participant (DD-5, C-6, decided by Maor as a working engineering decision).
- Transaction boundaries are stated per operation (DD-1): the assignment write is a short Participants transaction joined by `commit_assignment`, and the lock commits its own short transaction before it returns. Runtime holds no local row lock when it calls it. It is stated in the Agreed `shared-conventions.md`, decision 9.
- Six-digit codes can be guessed. The design is acceptable for synthetic demonstrations only (DD-5).
- A signed credential cannot be revoked before it expires (DD-3).
- The Spec 01 preview must be a consistent snapshot with `path_name`, a stable order and a composite-foreign-key target, and a busy preview must be handled, or the Participants flow must be reviewed again.
- Spec 03 needs requirements for expired credentials, six-digit validation and, before any real participant, the limiting of entry attempts at its entry route. Spec 05 must decide the deep link parameter.
- Allocation bars and deep links are optional and are the first items cut. Minimum V1 remains the official fallback and needs only the P0 tier.
- Outcomes are separated (DD-12): creation from assignment, and a confirmed rollback, another writer's change, an uncertain commit and a confirmed success from each other. An unknown commit is reported as unknown, never as failed or unassigned. Criteria 1.8 and 1.11 and the combined-creation contract clause were corrected in the final alignment (RC-15, RC-17), and the contract clause is `Agreed` (2026-12-22).
- The request identifier belongs to one logical submission. Retries reuse it and the requested path, and edits and new creations are blocked while an outcome is unknown. Provisionally, only the experiment identifier, the request identifier and the requested path (or null) are kept in the same tab's `sessionStorage`, restored after a reload and cleared after a definitive outcome. Closing the tab loses them and can lead to a visible duplicate in synthetic V1 (DD-11, RC-16).
- The researcher feature stores no code, credential, confirmation token, participant record or search text. The only provisional exception is the three-field pending creation metadata. The participant-side `sessionStorage` credential of Spec 03 PA-4 is approved for synthetic V1 only (DG-06, 2026-12-27). Spec 04 never issues or parses a credential (DD-3, RC-14).
- The proposed tests in this document are not executed. No code exists yet.
