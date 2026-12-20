# Design Document

## Overview

**Status:** Provisional. First design of Spec 02, written against `main` at commit `9f0e59e` (PR #10, the cross-spec alignment, merged) and against the Spec 01 design of the open PR #11. Nothing here is approved. Every contract is still Provisional, no `contract-state.json` is recorded, and the items under "Shared decisions" need the approvals listed there. This document changes no requirements, contract, steering file, synchronization metadata or other spec.

This document designs the `participants` module and its researcher-facing frontend feature for the Full V1 target of `docs/release-scope.md`. The module owns participant records, participant codes, the researcher actions that assign, reassign and unassign a path, participant identification after entry, and the irreversible lock of an assignment. It consumes Spec 01 only through the Experiments service interface and is consumed by Runtime (entry, identification, assignment, lock), AI Interaction (identification) and Monitoring (roster).

### Sources and review input applied

| Source | What it contributes | How this design uses it |
| --- | --- | --- |
| Spec 02 requirements and PR #8 review | Provisional baseline. Yehli recommended deferring bulk creation and researcher cancellation and prioritizing Minimum V1 | Both are excluded from this design (MR-1, DD-4) |
| PR #10 review (merged) | Yehli supports the read-only preview, the whole-definition confirmation and the atomic freeze and assignment. XD-2 may proceed as an explicit provisional assumption. XD-12 defers bulk creation and cancellation. Inline comment on XD-1: the frozen state, issues and definition information shown with the warning must belong to the same snapshot as the confirmation | The warning is drawn only from the preview response (DD-2) |
| PR #11 review (Spec 01 design, open) | Yehli and Codex: the preview must be a consistent snapshot. The shared-transaction convention must not undo a successful Runtime lock when a later step fails (Spec 03 criterion 1.7). Align the allowed callers of `get_definition_labels`. Prioritize the reliable end-to-end flow over optional researcher-interface enhancements | The lock owns its transaction (DD-1). This design never calls `get_definition_labels` (DD-6). Researcher enhancements are tiered below the core flow |
| Spec 03 criteria 1.3 to 1.10 | Runtime calls `resolve_entry`, `identify_participant` and `lock_assignment` at defined moments | Interface and error behavior in "Components and interfaces" |
| Spec 05 (merged baseline) | Needs the roster, the stored `definition_ref` and an unknown-versus-empty distinction | `list_participants` shape (DD-6), deep link proposal (DD-7) |

### Design principles

- **One owner per fact.** Participants stores who is assigned to which path and whether that is locked. It never stores or infers progress, timing, completion or use of AI. A lock is not evidence that an activity started.
- **Small, explicit transaction boundaries.** Creation, assignment and lock are three separate transactions, each owned by this module. The freeze joins the assignment transaction. The lock commits before it returns.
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
| AS-1 | Spec 01 provides `get_assignment_preview` (with `path_name` per path, a deterministic path order and one consistent snapshot of content **and frozen state**) and `commit_assignment`, as in the Spec 01 design plus the snapshot guarantee of DD-2 | Spec 01 U-2, U-4. Maor's recommendations. Yehli supports the direction (PR #10) and asked for the consistent snapshot and the transaction clarification (PR #11). Not formally approved |
| AS-2 | The Spec 01 table `execution_paths` keeps `UNIQUE(id, experiment_id)` so that a composite foreign key can bind a participant's path to the participant's experiment | Spec 01 design, constraint table. A cross-module foreign key is allowed by `structure.md` and grants no read access |
| AS-3 | Identifiers are UUIDs behind one shared alias | Spec 01 U-16. Maor's recommendation, pending joint approval |
| AS-4 | The credential assumption of XD-2: opaque, identity-only, grants no activity access, issued only by `resolve_entry` | Yehli: XD-2 may proceed as an explicit provisional assumption (PR #10). The signed 24-hour form is Maor's recommendation (MR-3, DD-3) |
| AS-5 | No researcher login in V1. Researcher endpoints sit under one route area | XD-13. Synthetic demonstrations only. Both developers must approve the routing |
| AS-6 | Researcher cancellation is not in V1 | Yehli's recommendation, XD-12. `docs/release-scope.md` lists neither cancellation nor bulk creation, so no scope change is needed |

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

Each write operation of this module has one owner of its transaction. The table states it once so that the three can be reviewed side by side.

| Operation | Transaction owner | Boundary | Why |
| --- | --- | --- | --- |
| Create participant | `participants`, researcher request | Own transaction, committed before any assignment starts. A replay of the same request finds the existing row and ends here without an assignment step. The second transaction of a new request is an ordinary assignment (next row) that expects the participant to be still unassigned | A failed assignment must leave the record and its code in place (criterion 1.8). A replay must not overwrite later work (DD-11). Neither may the second transaction (DD-16) |
| Assign, reassign | `participants`, researcher request | One transaction: lock the participant row, check the lock and the expected current path, call `experiments.commit_assignment(db, ...)` with this session, write the assignment, commit once. If the experiment was already frozen the commit freezes nothing and the transaction only writes the assignment | The freeze, when the commit performs one, and the assignment succeed or fail together (criteria 6.1, 6.3, 6.11) |
| Unassign | `participants`, researcher request | One transaction on the participant row. No call to Experiments | Unassignment never changes the freeze (criterion 8.3) |
| Lock | `participants`, **its own session**, not the caller's | A short transaction opened inside `lock_assignment` and committed before it returns | An acknowledged lock stays effective if Runtime fails later (criteria 11.9, 11.11, Spec 03 criterion 1.7) |
| Reads (`resolve_entry`, `get_assignment`, `list_participants`) | The caller's session, read-only | No writes, no locks | Consistent with the Spec 01 read convention |
| `identify_participant` | None | Verifies the credential in memory. No database access | Hot path for chat and submission requests |

`lock_assignment(participant_id)` therefore takes no session parameter. This differs from the "session first" rule of the Spec 01 design and is raised as DD-1.

### Concurrency and the lock

All writes to the assignment columns begin with `SELECT ... FROM participants WHERE id = :id FOR UPDATE` and finish before the next write on that row can start. Two writes to the same participant are applied one after the other, and no acknowledged outcome contradicts the final stored state (criteria 12.1 to 12.6).

| Race | Outcome |
| --- | --- |
| Reassignment applied before the lock | The reassignment succeeds. The lock then returns the reassigned values (criterion 12.2) |
| Unassignment applied before the lock | The lock raises `NoAssignment` and locks nothing (criterion 12.3) |
| Lock applied first | The researcher write raises `AssignmentLocked` and changes nothing (criterion 12.4) |
| Two researcher writes | Applied in one order. The final state equals that order (criterion 12.5) |
| Repeated lock | Returns the same values and the same stored `locked_at`. It writes nothing (criterion 11.2) |
| Lost response on assignment | A repeat for the same unlocked path returns the current assignment as success and writes nothing, so Experiments is not called again (criterion 6.12) |
| Delayed or concurrent write with a stale view | An assignment write that states what the writer saw as current (`expected_path_id`: a path identifier, or an explicit null for "unassigned") is checked against the stored path under the row lock. If the stored path differs and the requested state does not already hold, the write fails with `ASSIGNMENT_CHANGED` and changes nothing. An omitted field means no precondition (DD-16) |
| Change between the creation commit and its assignment transaction | The assignment transaction of a new creation request is the same writer with an explicit expected null. If another researcher meanwhile assigned a different path, the request fails with `ASSIGNMENT_CHANGED`. If the participant was locked, it fails with `ASSIGNMENT_LOCKED`. If the same path was assigned, it succeeds without a write. In every case the participant created stays and nothing set by the other researcher is overwritten |
| Replayed creation request | Returns the existing participant in its current state and never runs the assignment step, so it cannot overwrite a later reassignment, unassignment or lock (DD-11) |
| Two creation requests with the same identifier at once | One insert wins on the unique key. The other finds the winner's row and returns it as a replay. A different requested path under the same identifier is refused with `REQUEST_ID_MISMATCH` |

The lock order is participant row first, then experiment row (inside `commit_assignment`). `lock_assignment` and unassignment never touch the experiment row. Two researchers assigning two participants of one experiment serialize on the experiment row and cannot deadlock, because no code path locks an experiment row before a participant row.

### Credential

The credential is `v1.` followed by the unpadded base64url of a JSON payload and the unpadded base64url of its HMAC-SHA256 signature, joined with dots. The payload holds `sub` (the participant id), `iat` and `exp` (seconds from the injectable clock) and the version. The signing secret comes from the environment variable `PARTICIPANT_CREDENTIAL_SECRET`, which must be at least 32 bytes. The application refuses to start without it outside tests.

- Verification checks the version, recomputes the signature, compares with `hmac.compare_digest`, then checks `exp`. Any failure raises `InvalidCredential`, without saying which check failed.
- Lifetime is 24 hours from issue. There is no refresh. A participant whose credential expired enters again with the code, and Runtime resumes saved progress (criterion 10.12).
- The credential carries identity only. It proves nothing about assignment, lock or activity access, which Runtime decides per request (criterion 10.17).
- Reassignment and unassignment do not invalidate it (criterion 10.18). Rotating the secret invalidates all credentials, which is an operator action.
- `identify_participant` does not query the database. A participant row that no longer exists would surface at the next `get_assignment` as `ParticipantNotFound`.
- The credential and the code never appear in operational logs (criterion 15.4).

The format is a small custom construction on standard primitives. The tests listed under "Testing strategy" cover tampering, truncation, wrong version, expiry and a payload from another secret.

### Code generation

`codes.py` draws a number with `secrets.randbelow(10**6)` and formats it as six digits with leading zeros, stored as text. Each attempt inserts inside a savepoint (`begin_nested`) so that a unique violation does not abort the creation transaction. The insert uses `ON CONFLICT (experiment_id, creation_request_id) DO NOTHING`, so a duplicate request identifier is never mistaken for a code collision. Only a violation of the code constraint triggers a new draw. The loop stops after 10 attempts with `CodeSpaceExhausted` (a server error). With one million codes this occurs only after the space is nearly full, which no V1 demonstration approaches.

Entry input is normalized by trimming surrounding whitespace and accepting only a string of ASCII digits whose length equals the code-length constant (six in V1). Anything else is `UnknownParticipantCode`, so a malformed code and an unknown code are indistinguishable (criterion 10.2).

## Components and interfaces

### Cross-module service interface

Signatures are logical. Code and OpenAPI become authoritative once they exist. Errors are the named domain exceptions of the contract. All return DTOs from `schemas.py` and never ORM objects.

| Function | Kind | Result and errors |
| --- | --- | --- |
| `resolve_entry(db, participant_code)` | read | `EntryResult`: `participant_id`, `credential`, `experiment_id`, `assigned_path_id`, `definition_ref`, `locked`. `UnknownParticipantCode`. `NoAssignment`, with no credential, for an unassigned participant |
| `identify_participant(credential)` | pure | `ParticipantIdentity`: `participant_id`. `InvalidCredential` |
| `get_assignment(db, participant_id)` | read | `AssignmentView`: `experiment_id`, `assigned_path_id`, `definition_ref`, `locked`. `ParticipantNotFound`, `NoAssignment` |
| `lock_assignment(participant_id)` | **write, own transaction** | `LockedAssignment`: `experiment_id`, `assigned_path_id`, `definition_ref`. `ParticipantNotFound`, `NoAssignment`. Idempotent |
| `list_participants(db, experiment_id)` | read | List of `ParticipantListItem`: `participant_id`, `participant_code`, and for an assigned participant `assigned_path_id` together with the stored `definition_ref`. Ordered by `created_at`, then `participant_id`. `ExperimentNotFound` |

Rules:

- `resolve_entry` and `get_assignment` change nothing. `resolve_entry` computes a credential and writes no row (criterion 10.14).
- `list_participants` has no lock field and no status field (criteria 13.3, 13.6). `assigned_path_id` and `definition_ref` are present together or absent together.
- An unknown experiment is told apart from a known empty one by calling `experiments.get_assignment_preview`, which raises `ExperimentNotFound` for an unknown experiment (contract text of `participant-entry-and-assignment`). The preview evaluates every path, which is more work than an existence check needs. The cost is negligible at demonstration scale. A smaller Experiments operation would be an optimization (DD-6).
- `AssignmentLocked` is raised inside `participants` for researcher actions. It is not a cross-module call result.
- `ParticipantCancelled` does not exist in V1 (DD-4).

### Researcher HTTP resources

The base path is `/api/v1/researcher`. The table is illustrative. OpenAPI is authoritative once it exists and is not maintained by hand.

| Resource | Method | Notes |
| --- | --- | --- |
| `/experiments/{experiment_id}/participant-overview` | GET | Roster and per-path facts for the tab: `experiment_id`, `frozen`, per path `path_id`, `path_name`, `assignable` and `issues`, and per participant `participant_id`, `code`, `status`, `assigned_path_id`, `created_at`, `assigned_at`. Contains **no confirmation** |
| `/experiments/{experiment_id}/assignment-preview` | GET | The Experiments preview for the dialogs, including the `confirmation`. This is the only response from which a freeze warning is built |
| `/experiments/{experiment_id}/participants` | POST | Body: `request_id`, optional `path_id`, optional `confirmation`. Creates, then assigns in a second transaction. Responds 201 with the participant and an `assignment` outcome, or 200 with `replayed: true` when the request identifier was already used for this experiment (below) |
| `/participants/{participant_id}/assignment` | PUT | Body: `path_id`, optional `expected_path_id` (three meanings, below), optional `confirmation`. Assign or reassign. A success no-op when the current unlocked path already equals `path_id` |
| `/participants/{participant_id}/assignment` | DELETE | Optional `expected_path_id` (three meanings, below). Unassign. A success no-op when the participant is already unassigned |

**The expected-path precondition has three distinct states.** The field is optional and nullable, and the server tells apart a field that is **omitted** from one that is **present with a null value**:

| Request | Meaning |
| --- | --- |
| `expected_path_id` omitted | No precondition. The write is unconditional and is serialized only by the row lock. The researcher interface never omits it. Seed code and tests may |
| `expected_path_id` present and `null` | The writer saw the participant as unassigned. The write proceeds only if no path is stored |
| `expected_path_id` present with a path identifier | The writer saw that path as current. The write proceeds only if it is still the stored path |

The check runs under the participant row lock, after the lock check and after the "requested state already holds" shortcut: locked gives `ASSIGNMENT_LOCKED`, a requested state that already holds succeeds without writing, and only then a mismatch gives `ASSIGNMENT_CHANGED`. The implementation must read presence from the parsed body (for example the set of fields supplied in Pydantic), because a default of `None` would make an omitted field and an explicit null indistinguishable, and the interface's "unassigned" precondition would silently become "no precondition".

`status` is derived once on the server from the stored fields and takes one of `unassigned`, `assigned`, `locked`. The interface never computes it from other fields. The overview shows no `locked_at`, because the time of the lock is close to a start request and could be misread as the start of an activity.

The request identifier is a client-generated UUID, new for every submission of the creation dialog and reused only for a retry of that same submission. It is scoped to the experiment in the path. Creation then has three outcomes:

- **New request.** The server inserts the participant, commits, and only then runs the optional assignment. The second transaction is the ordinary assignment writer with an explicit `expected_path_id` of null, so it cannot overwrite what another researcher did after the creation committed: an intervening different assignment gives `ASSIGNMENT_CHANGED`, an intervening lock gives `ASSIGNMENT_LOCKED`, and an intervening assignment of the same path is a success without a write. The response is 201 with the participant and `assignment.outcome` of `none` (no path requested), `assigned` or `failed`. A failed outcome includes the error code and, for `PATH_NOT_ASSIGNABLE`, the single reason code (criteria 1.11, 4.10). The participant and code are always in the response once created (criterion 1.8). If the assignment transaction fails in a way that does not prove whether it committed, such as a lost connection at commit, the outcome is `failed` with the code `ASSIGNMENT_NOT_CONFIRMED`, and the interface reloads the overview to show the stored state.
- **Replay.** The identifier already exists for this experiment and the requested path equals the stored requested path. The server returns 200 with the participant in its **current** state and `replayed: true`. It runs no assignment step, no `commit_assignment` and no write. If the participant is still unassigned and the researcher wants the path, the interface offers the explicit assignment action, which uses a fresh preview and confirmation.
- **Reused identifier.** The identifier exists for this experiment with a different requested path. The server refuses with `REQUEST_ID_MISMATCH` and changes nothing. The same identifier under another experiment is an unrelated request, because the key is scoped by experiment.

The first request stores the requested path (or null) beside the identifier. The confirmation is not part of that comparison, because a legitimate retry after a refreshed warning carries a new confirmation.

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
        M->>DB: COMMIT
        Note over M,DB: Creation is committed before assignment starts
        opt path_id given
            M->>DB: BEGIN, SELECT participant FOR UPDATE (expected path is null)
            alt participant was locked meanwhile
                M->>DB: ROLLBACK
                Note over M,DB: outcome failed, ASSIGNMENT_LOCKED, nothing overwritten
            else stored path equals the requested path
                M->>DB: ROLLBACK
                Note over M,DB: outcome assigned, nothing written
            else another path was assigned meanwhile
                M->>DB: ROLLBACK
                Note over M,DB: outcome failed, ASSIGNMENT_CHANGED, nothing overwritten
            else still unassigned
                M->>E: commit_assignment(db, expected_experiment_id, path_id, confirmation)
                alt rejected
                    E-->>M: PathNotAssignable, ConfirmationStale, or other
                    M->>DB: ROLLBACK
                else accepted
                    E-->>M: experiment_id, definition_ref
                    M->>DB: set path, definition_ref, assigned_at
                    M->>DB: COMMIT (freeze, if one is needed, and assignment together)
                end
            end
        end
        M-->>UI: 201 participant and assignment outcome, each part reported only after its own commit
    end
    UI->>UI: revalidate the experiment shell
```

A replayed request is read-only with respect to the assignment. This matters when a researcher has meanwhile reassigned, unassigned or locked the participant: replaying the original submission must not set the original path again. The participant row is also the answer of a concurrent duplicate. Two simultaneous requests with one identifier race on the unique key, one inserts, and the other sees the conflict, reads the winner's committed row and returns it as a replay. If the winner then rolls back before commit, the loser's insert proceeds as a new request.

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
            M->>DB: COMMIT
            M-->>UI: success, only after the commit
            UI->>UI: revalidate the experiment shell
        end
    end
```

After a rejection the interface refreshes before the researcher acts again. `PATH_NOT_ASSIGNABLE`, `PATH_NOT_FOUND` and `PATH_NOT_IN_EXPERIMENT` make the dialog refetch the assignment preview, replace every path choice and every issue with the new response, clear a selected path that is no longer assignable, and discard the old confirmation (criterion 4.8). `CONFIRMATION_REQUIRED` and `CONFIRMATION_STALE` also refetch the preview, show the refreshed warning and require a new confirmation (criteria 5.8, 5.12, 5.13). `ASSIGNMENT_CHANGED` and `ASSIGNMENT_LOCKED` refresh the overview. After a successful assignment the interface revalidates the shell, so the header shows the experiment as read-only.

The same-path no-op does not call Experiments. This is sound because an assignment exists only if the experiment was frozen when it was stored: the same transaction froze it, or an earlier committed assignment already had (property P4). While the experiment is frozen, the interface shows no warning and sends no confirmation (criterion 5.7), and the commit accepts that. A confirmation that is supplied anyway must equal the frozen content.

### Entry and lock

```mermaid
sequenceDiagram
    participant Run as runtime
    participant S as participants.service
    participant DB as PostgreSQL

    Run->>S: resolve_entry(db, code)
    alt unknown or malformed
        S-->>Run: UnknownParticipantCode
    else participant unassigned
        S-->>Run: NoAssignment, no credential
    else assigned
        S-->>Run: participant_id, credential, assignment, locked flag
    end
    Note over Run,S: later, when the participant asks to start the first activity
    Run->>S: lock_assignment(participant_id)
    S->>DB: own session: BEGIN, SELECT participant FOR UPDATE
    alt no assignment
        S->>DB: ROLLBACK
        S-->>Run: NoAssignment
    else
        S->>DB: set locked_at if null
        S->>DB: COMMIT
        S-->>Run: experiment_id, assigned_path_id, definition_ref
    end
    Run->>Run: get_execution_path may still fail
    Note over Run,DB: The lock stays committed whatever happens in Runtime
```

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

- **Creation dialog.** One dialog with an optional path choice that defaults to "no path". Steps: choose, then (only when a path is chosen and the experiment is not frozen) the freeze warning, then submit. The `request_id` is generated when the dialog opens and kept for retries of that same submission. On success the dialog shows the new code large, with the copy button, and two actions: close, or "יצירת משתתף נוסף". Create-another resets the form, generates a new `request_id` and keeps the dialog open. It does not remember the previous path, so repeated creation never defaults to one path. If the response is a replay, the dialog shows the participant as it is now and, when the participant is unassigned and a path was requested, offers the explicit assignment action. It never presents a replay as a new creation.
- **Creation with a failed assignment.** The dialog states that the participant was created, shows the code, says why the assignment failed, and offers "שיוך מחדש", which opens the assignment dialog for the same record (criteria 14.4, 14.12).
- **Assignment dialog.** The same path list. For an unassigned participant it is an assignment, for an assigned one a reassignment. A button removes the assignment after a short confirmation. Both actions always send `expected_path_id`: the path the dialog showed as current, or an explicit null when it showed the participant as unassigned. They never omit it. An `ASSIGNMENT_CHANGED` answer refreshes the roster and tells the researcher in Hebrew that the participant was changed by someone else.
- **Freeze warning.** Shown before the first assignment of an experiment that is not frozen, even when every path is assignable (criterion 5.3). It lists every path that is not assignable with every reason, states that editing the experiment and adding paths become unavailable after assignment, and offers "ביטול וחזרה לעריכה" and "אישור ושיוך" (criteria 5.2, 5.4, 5.11). Cancelling in a combined create-and-assign action creates no record (criterion 1.12).
- **One source for the warning.** The warning, the list of issues, the frozen indication, the path names, the eligibility of each choice and the confirmation all come from the single response of `assignment-preview` that the dialog fetched when it opened or when a rejection forced a refresh. The dialog never takes any of these from the shell or the overview. The participant counts beside the choices come from the roster. They are informational, they play no part in eligibility or in the confirmation, and a path missing from the roster counts as zero. The dialog refetches both together. This makes what the researcher sees and what the confirmation covers describe one state (DD-2).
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
| P3 | Creating a participant never changes the freeze state. If the immediate assignment fails for any reason, the participant stays unassigned with its identifier and code, and the freeze state is as before | 1.5, 1.8, 1.9, 1.11, E2 |
| P4 | The assignment write and the freeze, when the commit performs one, commit or roll back together. If the transaction rolls back after `commit_assignment`, the participant's assignment is as it was before, and the experiment's freeze state is as it was before: an experiment that was not frozen is still not frozen, and one that was already frozen is still frozen. In every committed state, a participant that has an assignment belongs to a frozen experiment. The converse does not hold: a frozen experiment may have participants without an assignment | 6.1, 6.3, 6.5, 6.11, 15.5 |
| P5 | The stored `definition_ref` equals the value returned by the successful `commit_assignment` of that assignment. A value from an earlier read or from a replaced assignment is never stored. The stored path belongs to the participant's experiment, which the database enforces | 6.2, 6.9, 6.10, 6.13, 4.7 |
| P6 | Once `locked_at` is set, `assigned_path_id`, `definition_ref`, `assigned_at` and `locked_at` never change. Reassignment and unassignment raise `AssignmentLocked`. No function clears or rewrites the lock | 7.5, 8.5, 11.3, 11.8, 12.6 |
| P7 | `lock_assignment` is idempotent. A repeat returns the same values and leaves `locked_at` unchanged. The values returned by a first lock are the values current at that moment, never those of a replaced assignment | 11.1, 11.2, 11.4, 11.9, 12.2 |
| P8 | When a lock and a reassignment or unassignment of one participant run concurrently, the final state equals applying them in one order, and no acknowledged result contradicts it. If the lock is first, the other fails with `AssignmentLocked`. If an unassignment is first, the lock raises `NoAssignment` | 12.1 to 12.5, 11.12, E9, E10 |
| P9 | A lock acknowledged to the caller is committed before the call returns. A failure or rollback in the caller afterwards does not unlock the assignment, and a retry returns the same values | 11.9, 11.11, E16, Spec 03 1.7 |
| P10 | Entry tells the cases apart: unknown or malformed code raises `UnknownParticipantCode` with no hint of which, an unassigned participant raises `NoAssignment` with no credential, an assigned and unlocked participant returns `locked` false and a credential | 10.1 to 10.5, 10.16, E13, E14 |
| P11 | `resolve_entry`, `get_assignment`, `identify_participant` and `list_participants` change no stored data. A refresh or a second entry returns the same values for the same state | 10.14, 12.7, E26 |
| P12 | A credential verifies only if the version, the signature and the expiry are valid. A modified, truncated, expired or foreign-secret credential raises `InvalidCredential`. Verification uses the injectable clock. Reassignment and unassignment do not invalidate a credential, and the credential reveals nothing but the participant id | 10.6, 10.7, 10.17, 10.18 |
| P13 | `list_participants` returns a deterministic order, never a lock or status field, and `assigned_path_id` and `definition_ref` together or neither. An unknown experiment raises an error that differs from the empty list of a known experiment | 13.1, 13.3 to 13.6, 13.10 |
| P14 | The status of every participant is exactly one of unassigned, assigned, locked, derived only from the stored fields. No operation reports a locked participant as started | 13.7, 13.8, 11.10 |
| P15 | A freeze warning, the frozen indication, the issues, the path names, the eligibility of each choice and the confirmation come from one preview response, and the confirmation is sent back unchanged. While the experiment is not frozen, a commit with a missing or stale confirmation creates no assignment and no freeze, and the interface requires a new confirmation. While the experiment is frozen, no warning or confirmation is required: a commit without a confirmation, or with one equal to the frozen content, is accepted, and a supplied confirmation that differs is refused as stale without writing. After any rejection of the commit, the interface replaces its preview with a new one before the researcher acts again | 4.8, 5.1, 5.7, 5.8, 5.12 to 5.14, E5, E28 |
| P16 | Repeating an assignment of the current unlocked path, an unassignment of an unassigned participant, or a lock succeeds without writing. A repeat of any of them never creates a second record | 6.12, 8.1, 11.2, OD-13 |
| P17 | The module reads no table owned by another module, imports only the Experiments service interface and its DTOs, and calls no service of Runtime, AI Interaction or Monitoring | 16.1 to 16.3 |
| P18 | The participant record holds no name, contact data or free text. A participant code or credential is never placed in a URL path, a query string, router or history state, browser storage written by the researcher feature, an error message, or any operational log or access log. Codes appear in the researcher interface only in the roster and creation responses and are rendered on the page. The legitimate transmissions stay allowed: the participant types the code into the Runtime entry request body, and `resolve_entry` returns the credential, which the client then sends in a request header or body on later requests. Server request logging must omit request bodies and credential headers. The roster search text is typed in the browser, is never sent to the server and never stored | 15.2, 15.4 |
| P19 | A response reports each part of an action as done only after that part's own transaction committed. A route with one transaction answers success only after its commit, and a failed commit gives an error with the stored state unchanged. For creation with an optional assignment, the creation part reports `created` only after its commit. If it does not commit, nothing exists and the response is an error. If it does commit and the assignment part is rejected (including by `ASSIGNMENT_CHANGED` or `ASSIGNMENT_LOCKED` after an intervening action) or cannot be confirmed, the response is still a 201 that names the created participant and an assignment outcome of `failed`. The stored assignment is then whatever the intervening action left, never a value written by the failed second transaction | 1.8, 1.11, 6.3, 12.1, 15.5 |
| P20 | The precondition has three distinct states. An assignment write with `expected_path_id` **omitted** is unconditional. With `expected_path_id` present and **null** it proceeds only while no path is stored. With a path identifier it proceeds only while that path is stored. Under the participant row lock the order of checks is: locked refuses, a requested state that already holds succeeds without writing, a precondition mismatch gives `ASSIGNMENT_CHANGED`, and only then does the write run. The second transaction of a combined creation always uses the explicit null, so it can never replace an assignment or pass a lock that another action set after the creation committed. A refused write changes nothing | 6.12, 7.5, 12.1, 12.5 |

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
| `AssignmentChanged` | `expected_path_id` is present and differs from the stored path (a present null differs from any stored path), and the requested state does not already hold | 409, `ASSIGNMENT_CHANGED`. In a creation response it is the code of a failed assignment outcome | The interface refreshes the overview. Nothing written |
| `RequestIdMismatch` | A creation request reuses an identifier of this experiment with a different requested path | 409, `REQUEST_ID_MISMATCH` | Nothing written. A replay with the same path is not an error (200) |
| Assignment not confirmed | The assignment transaction of a creation request ended without proof of commit or rollback | 201 with `assignment.outcome` `failed` and code `ASSIGNMENT_NOT_CONFIRMED` | The participant exists. The interface reloads the overview |
| `ExperimentBusy` | A lock timeout reached while waiting for the experiment row | 409, `EXPERIMENT_BUSY` | Retryable. A timeout on the participant row uses the same code |
| `UnknownParticipantCode`, `NoAssignment`, `InvalidCredential` | Entry, get, lock and identification as above | Not exposed by the researcher routes | Runtime maps them for its screens |
| `CodeSpaceExhausted` | Ten generation attempts collided | 500, generic | Logged with the experiment id only |

Other rules:

- A rejection from `experiments` rolls back the assignment transaction and is never swallowed. Success is sent only after the participant's own commit.
- Logs contain ids, error codes and counts. They never contain participant codes, credentials or any text a researcher typed (criterion 15.4), and no request carries a code in its URL or query string. Operational logs are not used to reconstruct assignments. V1 keeps no assignment history, and the lack is a known gap (DD-4).
- The creation response always names the created participant, even when the assignment failed, so a retry uses the same record through the explicit assignment action.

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
- Creation with a failing assignment (P19): a rejected commit and a commit that raises at the transaction end both return 201 with the participant and outcome `failed`, and the participant exists unassigned. A failure of the creation transaction itself returns an error and no row exists.
- Assignment: first assignment freezes, a rejected commit leaves the previous state, a failure after `commit_assignment` (a forced error in the participant write) leaves the assignment as before and the freeze state as before (P4), checked once for an experiment that was not frozen and once for one that was already frozen, same-path repeat writes nothing, reassignment replaces the reference, a path of another experiment is refused by service and by direct SQL (composite foreign key), unassignment keeps the freeze.
- Frozen experiment (P15): assignment without a confirmation succeeds, with an equal confirmation succeeds, with a differing confirmation is refused as stale and writes nothing. On an experiment that is not frozen a missing confirmation is refused and nothing freezes.
- Precondition (P20), over HTTP so that presence is really tested: with the field omitted the write succeeds on a participant that has any path. With an explicit null it succeeds on an unassigned participant and gives `ASSIGNMENT_CHANGED` on an assigned one. With a path identifier it succeeds when that path is stored and gives `ASSIGNMENT_CHANGED` otherwise. A request whose requested state already holds succeeds even with a stale expected value. A locked participant gives `ASSIGNMENT_LOCKED` before any precondition is read. The same three cases for unassign. Two researchers racing on one participant end in one order.
- Combined creation protection (P19, P20): with a barrier between the creation commit and the assignment transaction, another session assigns a different path, then the original request continues and must give outcome `failed` with `ASSIGNMENT_CHANGED` and leave the other path. Repeat with a lock in between (`ASSIGNMENT_LOCKED`), with the same path assigned in between (outcome `assigned`, nothing written), and with an assign followed by an unassign in between (the request proceeds, which is equivalent to a researcher assigning the path now).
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
- Creation dialog: create-another resets the form and the path and generates a new `request_id`. A retry of one submission reuses its identifier. A failed assignment keeps the participant visible and offers the explicit assignment action. A replay response is shown as the participant's current state and never as a new creation.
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
| A failed assignment freezes the experiment | Force a rejection and a post-commit failure on a non-frozen experiment, assert it is still not frozen. Repeat on a frozen experiment and assert it is still frozen and the assignment is unchanged |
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

## Requirement traceability

| Requirement | Design elements |
| --- | --- |
| 1 Creation | `create_participant`, creation transaction, experiment-scoped request identifier with stored requested path, replay that never assigns, foreign key, immediate-assignment outcome (P2, P3, P19) |
| 2 Codes | `codes.py`, `UNIQUE (code)`, retry in a savepoint, `resolve` by code alone |
| 3 Bulk creation | Not designed. Deferred to V2. Create-another covers the need |
| 4 Path selection | Preview-based path list, disabled choices with reasons, server re-check in the commit, preview refetch after every rejection (4.8, P15) |
| 5 Freeze warning | Preview-only warning, no warning or confirmation while frozen, confirmation passed unchanged, refresh on stale (P15) |
| 6 Atomic assignment | Participants-owned transaction joined by `commit_assignment`, stored reference, same-path no-op, `expected_path_id` precondition (P4, P20) |
| 7 Reassignment | Same writer, row lock, `AssignmentLocked` after the lock |
| 8 Unassignment | Writer without a call to Experiments, no freeze change |
| 9 Cancellation | Not designed. Deferred to V2 (DD-4) |
| 10 Entry and identification | `resolve_entry`, `identify_participant`, `get_assignment`, credential |
| 11 Lock | `lock_assignment` with its own transaction, idempotent, one-way |
| 12 Concurrency | `FOR UPDATE` on the participant row, outcome table |
| 13 Listing and status | `list_participants`, derived status, no lock field |
| 14 Researcher interface | Participants tab, dialogs, roster, bars, Hebrew messages |
| 15 Data handling | No personal fields, timestamps from the clock, no code in URLs, storage or logs, seed, route area (P18) |
| 16 Module boundary | `service.py` only, imports, composite foreign key as the only cross-table link |

Edge cases E1 to E35 map as in the testing section. Cases that concern cancellation (E10 in part, E11, E31, E35) and bulk creation (E23 to E25) are out of this design's scope.

## Cross-spec dependencies and contract implications

### Contracts

No contract file is edited by this design. The changes below are requested for disclosure and for a later, jointly approved contract PR.

| Contract | Needed change or confirmation | Approval |
| --- | --- | --- |
| `participant-entry-and-assignment` | Credential form and lifetime (open decision 1): signed, 24 hours, identity only. `lock_assignment(participant_id)` owns and commits its transaction. Code format: six ASCII digits as a string. `ParticipantCancelled` and the cancellation indicator are not part of V1. `list_participants` order and shape. Unknown versus empty experiment through the preview | Joint. Mandatory peer review |
| `experiment-definition-access` | The preview must be one consistent snapshot of the definition content and of the frozen state, return `path_name`, fix a deterministic path order, and be callable inside the caller's transaction. A revision check alone does not cover the frozen state, because the freeze does not change the revision. Participants uses no other operation, including no `get_definition_labels`. `commit_assignment` joins the caller's session | Joint, with Spec 01 U-2 and U-4 |
| `shared-conventions` | Open decision 2: the transaction is owned by the module that owns the written data. A cross-module write either joins the owner's session (`commit_assignment`) or commits its own (`lock_assignment`). Decision 4 names both writes. Open decision 1: identifier type | Joint. Needed before the shared foundation |
| `runtime-activity-context`, `runtime-results-access`, `ai-interaction-records-access` | No change from this design. Spec 02 does not track `runtime-results-access` | None |

After approval of Design, the lead reviews against the changed contracts and a developer records state with the documented script. This design records nothing, and under `contracts/README.md` rule 5 a contract PR does not edit other specs' `contract-state.json`.

### Other specs

| Spec | Dependency or effect |
| --- | --- |
| 01 Experiments | Provides the preview and the commit. Needs: a preview whose content, issues, names, confirmation and frozen state are one snapshot (DD-2, a change to the Spec 01 snapshot mechanism, which is a revision check only), `path_name`, a deterministic path order, `UNIQUE(id, experiment_id)` on `execution_paths`, the shell loader and `handle` metadata for the tab, and a shared home for Hebrew reason messages. Needs from Spec 02: the shell revalidation after assignment |
| 03 Runtime | Calls `resolve_entry`, `identify_participant` and `lock_assignment(participant_id)` without a session. Must send an `InvalidCredential` participant back to code entry and resume saved progress. Must validate the code as six digits. Owns the entry route and therefore the limiting of entry attempts, which is not part of V1 and is required before any real participant (DD-5). Treats the lock as separate from the start of an activity |
| 04 AI Interaction | Calls `identify_participant(credential)` only. A credential that verifies proves identity and nothing else. Spec 04 must still ask Runtime for activity access |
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
| RC-14 | Restate the logging and transport rule: codes and credentials never in URLs, query strings, storage, errors or logs, while entry and credential transmission in request bodies and headers is allowed | 15.4, 10.17 |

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

### DD-1. Transaction boundary of the lock

- **Problem:** Spec 01 proposes that cross-module calls take the caller's `Session` and that the owning module never commits. For the assignment this is right. Applied to `lock_assignment`, a Runtime rollback after a failed `get_execution_path` would undo the lock, which contradicts Spec 03 criterion 1.7 and Spec 02 criterion 11.11 (raised by Yehli on PR #11).
- **Alternatives:** (a) `lock_assignment` opens and commits its own transaction and takes no session; (b) it takes the caller's session and Runtime must commit immediately after it; (c) it takes the caller's session and commits it itself.
- **Recommendation:** (a). The rule for the convention becomes: the module that owns the written data owns the transaction. `commit_assignment` joins the transaction of Participants, which owns the assignment. `lock_assignment` commits its own.
- **Rationale:** (b) depends on a caller's discipline for a research-integrity invariant. (c) commits unrelated work of the caller. (a) keeps durability inside the module that is responsible for it, at the cost of one extra short connection.
- **Affects:** `shared-conventions` (decision 4, open decision 2), `participant-entry-and-assignment`, Spec 01 design (U-2 text), Spec 03 call sites.
- **Owners:** Maor and Yehli.
- **Approval status:** Maor's recommendation, responding to Yehli's PR #11 comment. Joint approval needed before the shared foundation. Mandatory peer review.

### DD-2. The warning comes from one preview, which must be a consistent snapshot

- **Problem:** The researcher must confirm the definition they were shown. If the warning mixes data from different reads, or the preview itself is assembled from queries at different moments, the confirmation can cover a state other than the one displayed (Yehli on PR #10, XD-1; Codex and Yehli on PR #11).
- **Alternatives:** (a) the dialog uses only the response of `assignment-preview`, and Experiments guarantees that response is one snapshot; (b) the dialog reuses the shell's experiment detail for display; (c) the confirmation is bound to a value the client computes.
- **Recommendation:** (a). The overview used by the roster carries no confirmation, so no confirmation can be taken from a different read. The guarantee asked of Spec 01 is stated as a property, not a mechanism: **the `frozen` flag, the confirmation, the path names and the issues of one preview describe one state of the experiment, covering both the definition content and the frozen state.**
- **Why revision alone is not enough:** the Spec 01 design bumps `revision` on every content edit and deliberately not on the freeze, so that a confirmation stays valid when identical content freezes meanwhile. A loader that verifies only `revision` before and after loading cannot see a freeze that happens between its queries, and could return `frozen: false` together with content read after the freeze. The dangerous direction is impossible (a frozen experiment never becomes unfrozen, so `frozen: true` is never stale). The remaining error is a freeze warning shown for an experiment that was already frozen, which still violates the snapshot property Yehli asked for.
- **Mechanisms for Spec 01 to choose from:** (1) verify the pair (`revision`, `frozen_at`) before and after the load and retry, which is sound because both only move forward; (2) read the experiment row with a shared lock first, so edits and commits wait for the preview; (3) add a separate snapshot counter that both edits and the freeze increase, used only for this check and never as the confirmation. Participants prefers (1) as the least intrusive. Running the preview at a stricter isolation level is not available to Experiments, because the isolation level can only be set before the first statement of the caller's transaction.
- **Rationale:** (b) is what criterion 4.9 currently allows and is the risk Yehli named. (c) moves a server rule to the client. The mechanism belongs in Experiments, which owns the revision and the freeze. Participants adds an integration check against the real module (see Testing strategy).
- **Affects:** Spec 01 (snapshot loader, its design text on the revision check, the preview test), requirements 4.9 and 5.x here (RC-7), contract `experiment-definition-access`.
- **Owners:** Maor (Specs 01 and 02), Yehli reviews.
- **Approval status:** Maor's recommendation. Yehli asked for a consistent snapshot (PR #10 and PR #11). The extension to the frozen state and the mechanism are not yet in the Spec 01 design, need a change there, and need peer review and Yehli's approval.

### DD-3. Signed, stateless, identity-only credential

- **Problem:** Entry must hand Runtime a credential that AI Interaction and Runtime can verify per request (XD-2, OD-8). The form is open, and V1 has no login.
- **Alternatives:** (a) HMAC-signed token with the participant id and an expiry, no table; (b) a random opaque token stored in a table, revocable; (c) the participant id itself as the credential; (d) a standard JWT through a library.
- **Recommendation:** (a), 24 hours, standard library only, secret in the environment.
- **Rationale:** (b) adds a table, cleanup and a lookup on every chat request for revocation that V1 does not need, because cancellation and withdrawal are out of scope. (c) never expires. (d) adds a dependency for two fields. The cost of (a) is that a credential cannot be revoked and that a changed secret logs everyone out. Re-entry by code covers both.
- **Affects:** `participant-entry-and-assignment` (open decision 1), Spec 03 (handling of `InvalidCredential`, resume after re-entry), Spec 04 (identification only), `.env.example` placeholder for the secret.
- **Owners:** Maor and Yehli.
- **Approval status:** Maor's recommendation. Yehli accepted XD-2 as an explicit provisional assumption (PR #10). The concrete form needs joint approval and peer review.

### DD-4. Deferrals: cancellation, bulk creation, history, automatic allocation

- **Problem:** The requirements list cancellation and bulk creation as optional Full V1 proposals and recommend recording every assignment change (OD-16). Time is short.
- **Alternatives:** (a) defer all four to V2 and keep seams; (b) build cancellation and bulk creation; (c) build a history table.
- **Recommendation:** (a). Seams: a nullable `cancelled_at` column and a `ParticipantCancelled` error can be added by one migration. Bulk creation reuses the creation function in a loop under one transaction. History would be a table written by the single assignment writer.
- **Rationale:** Yehli recommended deferring bulk creation and cancellation twice (PR #8, PR #10). Research data exists only after the lock, and the lock is final, so pre-lock changes have little research value.
- **Known gap, stated plainly:** V1 stores only the current assignment and the time it was made. An earlier assignment, a removal and the order of corrections are not recoverable. This deviates from the OD-16 recommendation. Operational logs are not a mitigation: they are not research records, they must not hold research content, and they are not durable or complete enough to audit an allocation. If the supervisors or the protocol require an audit trail before the pilot, a history table written by the single assignment writer must be added in the same transaction.
- **Affects:** Requirements 3, 9, 13.2, 14.2, OD-7, OD-9, OD-14, OD-16, contract `participant-entry-and-assignment` (cancellation clauses), Spec 03 criteria that mention cancelled participants, Spec 05 seventh state and Requirement 19.
- **Owners:** Maor and Yehli.
- **Approval status:** The deferral of bulk creation and cancellation matches Yehli's stated recommendation (a developer position, not a formal approval of this design). Deferral of history is Maor's recommendation. Joint approval for the requirement and contract edits.

### DD-5. Six-digit codes and their risk

- **Problem:** A participant must type the code. A short numeric code is guessable, and entry has no authentication.
- **Alternatives:** (a) six random digits, globally unique; (b) a longer alphanumeric code; (c) six digits plus rate limiting at entry.
- **Recommendation:** (a) for V1, with the database check allowing 6 to 12 digits and the length held in one constant. Lengthening the code or adding letters is a V2 choice.
- **Ownership and scope of attempt limiting (single statement for this document):** `participants` owns the code and the size of the code space. The **entry route is owned by Runtime** (Spec 03), so enforcing a limit on entry attempts by code belongs there or to shared infrastructure, not to this module. The limit applies to entry attempts by code only. It does not apply to `identify_participant`, because a signed credential cannot be guessed, and it does not apply to researcher routes, which never look a participant up by code. **V1 has no such limit.** It is recorded as a known gap in the XD-13 list, it is acceptable only for synthetic demonstrations, and it is required before any real participant. No spec has accepted this ownership yet, so it is an unresolved item (C-6).
- **Rationale:** The demonstration uses synthetic data (XD-13). Typing six digits is quick for a participant. With 100 participants the chance that one random guess hits a code is about 1 in 10,000, so a few thousand guesses are a real risk, which is why real use is blocked until a limit exists.
- **Affects:** Spec 03 entry validation and the entry route, `participant-entry-and-assignment` (code format), XD-13 known-gaps list.
- **Owners:** Maor (code format and size), Yehli (entry route and its limit, pending his acceptance).
- **Approval status:** Maor's recommendation. Joint approval. Research and ethics approval before any real participant.

### DD-6. Roster listing shape and the existence check

- **Problem:** Monitoring needs the roster with the stored reference. The contract distinguishes an unknown experiment from an empty one, and Participants may not read the experiments table.
- **Alternatives:** (a) `list_participants` without status, with the existence check through the preview; (b) include a status or lock field; (c) add a small `experiment_exists` operation in Experiments.
- **Recommendation:** (a). The researcher interface gets its richer overview from a researcher endpoint of this module, not from the cross-module listing. A cheaper existence operation (c) is a later optimization.
- **Rationale:** (b) would let a lock be read as participation (criterion 13.3). (c) is a contract change for a cost that is negligible at demonstration scale.
- **Affects:** `participant-entry-and-assignment` (listing), Spec 05 fallbacks (XD-3), Spec 01 (preview must be callable for this purpose). The call to `get_definition_labels` is avoided altogether, which sidesteps the allowed-callers question raised in PR #11.
- **Owners:** Maor (Specs 02 and 05), Yehli reviews.
- **Approval status:** Maor's recommendation. Yehli supported the extended roster in PR #10 (XD-3). Joint approval of the contract.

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
- **Approval status:** Maor's recommendations (Spec 01 U-1 and U-16). Joint approval before the shared foundation.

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
| DD-11 | Retry safety of creation | A client `request_id`, NOT NULL and unique within the experiment, stored with the requested path. A repeat returns the existing participant in its current state (200, `replayed`) and runs no assignment step. A different requested path under the same identifier is refused. Concurrent duplicates resolve through `ON CONFLICT DO NOTHING` on the unique key. Alternative rejected: re-running the assignment on replay, which lets an old request overwrite a later reassignment, unassignment or lock. A global key was rejected because it would tie unrelated experiments together | Maor | Peer review. Resolves OD-13 for creation |
| DD-12 | Create and assign in one request | One endpoint that runs two transactions in order and reports an outcome for each, including `ASSIGNMENT_NOT_CONFIRMED` when the commit state is unknown. The record exists even when the assignment fails. The retry of a failed assignment is the explicit assignment action, never a replay of the creation | Maor | Peer review |
| DD-13 | Database trigger for irreversible lock | Not added. One writer, a `CHECK` that a lock needs an assignment, and tests enforce it. A trigger adds a hidden migration-time behavior | Maor | Peer review. Revisit if review asks for defense in depth |
| DD-14 | Roster size | No pagination. All participants of an experiment in one response, expected below 500 for V1. Revisit when bulk creation returns | Maor | None beyond peer review |
| DD-15 | Interface neutrality | No preselected path, no ordering by fill level, no imbalance coloring, no recommendation text | Maor | Research confirmation that this wording and layout are neutral |
| DD-16 | Expected-path precondition on assignment writes | Assign and unassign accept an optional, nullable `expected_path_id` with three distinct states: omitted (no precondition), present null (expects unassigned) and present path (expects that path). The interface and the second transaction of a combined creation always send it. A mismatch gives `ASSIGNMENT_CHANGED` unless the requested state already holds. A repeat of the current path stays a success. This stops a delayed duplicate request, a second researcher's older view or an intervening action from being overwritten, at the cost of one field and one error. Alternative considered: a version counter on the participant, which would also catch an assign-then-unassign in between. It was not chosen because that sequence leaves the participant in the state the creation left, and applying the requested path afterward equals a researcher assigning it now | Maor | Peer review. **P0**: the row lock keeps each write consistent but cannot tell that a writer acted on an outdated view, and the second transaction of a combined creation depends on this check |
| DD-17 | Roster search text and codes in URLs | The search is client-side only. It is not in the URL, router state, storage, any request or any log. Only the `status` and `path` filters are in the URL. The Monitoring deep link uses the participant identifier, never the code | Maor | Peer review |
| DD-18 | Lock time in the researcher response | `locked_at` is stored and not exposed in V1, to avoid reading it as a start time | Maor | Peer review |

## Remaining conflicts for cross-spec alignment

These stay unresolved until the owners approve the changes. Work that depends on them should not start before approval.

| # | Conflict | Documents involved | Needed to resolve |
| --- | --- | --- | --- |
| C-1 | Lock owns its transaction, while the Spec 01 design and `shared-conventions` propose the caller's `Session` for cross-module calls | Spec 01 design U-2, `shared-conventions`, Spec 03 call sites | Joint approval of DD-1 and a wording change in the Spec 01 design |
| C-2 | Cancellation and bulk creation are in the requirements as Full V1 proposals and in contract text, and are excluded here | Spec 02 Requirements 3, 9, 13.2, 14.2, contract clauses, Spec 03 and 05 cancellation references, `docs/release-scope.md` (silent) | Joint approval of DD-4. Edits to requirements and contracts in a separate PR |
| C-3 | Criterion 4.9 allows reuse of Spec 01's researcher data for the warning. The design forbids it | Spec 02 4.9, Spec 01 criterion 18.6 | Joint approval of DD-2 and RC-7 |
| C-4 | The preview must be one consistent snapshot of content and frozen state, carry `path_name` and fix a path order. The Spec 01 design verifies the revision only, which cannot see a freeze, and does not state the order | Spec 01 design (snapshot loader, preview), contract preview output | Spec 01 updates its design with one of the mechanisms in DD-2. Joint approval |
| C-5 | Credential form, lifetime and handling of an expired credential | `participant-entry-and-assignment` open decision 1, Spec 03 entry, Spec 04 OD-14 | Joint approval of DD-3. Spec 03 states the re-entry behavior |
| C-6 | Six-digit code and no limit on entry attempts. This design assigns the limit to the Runtime entry route, scoped to entry attempts by code, absent in V1 and required before any real participant. No spec has accepted that ownership | Spec 03 entry route, XD-13 known gaps | DD-5 approval and Yehli's acceptance of the ownership, or another named owner |
| C-7 | Roster listing has no status and no cancellation indicator, and uses the preview for the existence check | Contract listing text, Spec 05 CG-2, XD-3 | Joint approval of DD-6. Spec 05 keeps its fallbacks meanwhile |
| C-8 | Monitoring deep link parameter | Spec 05 route | Spec 05 decision (DD-7) |
| C-9 | Shared location of Hebrew reason messages | Spec 01 feature, `shared/` | Joint approval of DD-8 |
| C-10 | Seed order and reset command do not exist | `tech.md`, Spec 01 U-20 | Coordinated shared foundation (DD-10) |
| C-11 | Composite foreign key needs `UNIQUE(id, experiment_id)` on `execution_paths` | Spec 01 constraint table | Spec 01 keeps the constraint. Listed in the shared foundation |
| C-12 | Shell revalidation after assignment is a requirement on this spec that no requirement text states | Spec 01 RC-13 and C-6 | RC-9 here, and the Spec 01 criterion |

## Items for pull request disclosure

- The design is provisional and implements none of its content. No contract, steering file, requirements file, `contract-state.json` or other spec was changed, and no `record` command was run.
- Maor's recommendations are separate from joint agreements. The deferral of bulk creation and cancellation matches Yehli's stated recommendation. The credential form, the code format, the lock transaction, the preview-only warning and the listing shape are Maor's recommendations pending joint approval.
- The design deviates from three requirement texts and records the deviation: cancellation and bulk creation are not designed (Requirements 3 and 9), no assignment history is stored and the lack is a known gap that logging does not cover (OD-16, DD-4), and criterion 4.9 is tightened so that the warning uses the preview only.
- A replayed creation request returns the existing participant and never re-runs the assignment, so it cannot overwrite later work (DD-11). Assignment writes, including the second transaction of a combined creation, carry an expected-path precondition with three distinct states, and it is P0 (DD-16).
- The Spec 01 snapshot mechanism must also cover the frozen state. Its current revision check cannot detect a freeze (DD-2, C-4).
- Roster search stays in the browser and never reaches a URL, storage, request or log (DD-17).
- Limiting entry attempts is owned by the Runtime entry route, is absent in V1 and is required before any real participant. No spec has accepted that yet (DD-5, C-6).
- The lock owns its transaction, which refines the Spec 01 convention that PR #11 asked to clarify (DD-1).
- Six-digit codes can be guessed. The design is acceptable for synthetic demonstrations only (DD-5).
- A signed credential cannot be revoked before it expires (DD-3).
- The Spec 01 preview must be a consistent snapshot with `path_name`, a stable order and a composite-foreign-key target, or the Participants flow must be reviewed again.
- Spec 03 needs requirements for expired credentials, six-digit validation and, before any real participant, the limiting of entry attempts at its entry route. Spec 05 must decide the deep link parameter.
- Allocation bars and deep links are optional and are the first items cut. Minimum V1 remains the official fallback and needs only the P0 tier.
