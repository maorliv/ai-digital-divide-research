# Design Document

## Overview

**Status:** Provisional. First design of Spec 01, written against the repository at commit `b0f1fc0` (the cross-spec alignment of PR #10). Nothing here is approved. All contracts were Provisional when this was written and are now `Agreed` (2026-12-22). `contract-state.json` holds only `null` hashes until a developer records the reviewed hashes. The items in "Open decisions" need the approvals listed there. This document changes no requirements, contract, steering file, synchronization metadata or other spec.

This document designs the `experiments` module and its researcher-facing frontend feature for the Full V1 target of `docs/release-scope.md`. The contract `experiment-definition-access` states that no operation differs between Minimum V1 and Full V1, and the mock chat belongs to AI Interaction (criterion 7.3). The Full V1 effect on this spec is therefore limited to the `ai_access_allowed` fact that Runtime and AI Interaction already consume.

The module owns the experiment definition: experiment, condition, task, task variant, execution path and activity. It lets a researcher configure a study without code changes, evaluates path assignability, freezes an experiment at its first successful assignment, and gives other modules read-only definition data through typed service functions.

### Design principles

- **One write gateway.** Every researcher edit goes through one row-locked, frozen-checked, revision-bumping gateway. The freeze is a separate operation, the assignment commit, which takes the same row lock but is not an edit and does not change `revision`. Together they make Requirement 4 true, and they are deliberately the smallest pieces of shared machinery in the module.
- **One rule set.** A single pure function evaluates a path. The assignability result, the validation report, the assignment preview and the commit re-check all derive from it.
- **Fixed structure, configurable content.** Task types are code (a content model, a completeness rule, an authoring form, a presentation). Everything a participant reads is stored data.
- **No history in V1.** The freeze plus one stored reference per experiment satisfies Requirement 11. Versioned definitions are left to V2 behind the opaque `definition_ref`.
- **Proportion.** The design is tiered (see "Delivery tiers and cut order"). The spine that Minimum V1 needs is separated from the items that Full V1 or the proposed additions add.

### Assumptions this design rests on

| # | Assumption | Source and status |
| --- | --- | --- |
| AS-1 | Mobile-plan task content as described in "Provisional assumption: mobile-plan task content" | Verbal agreement with Yehli. The Agreed contract carries the typed content interface (2026-12-22), and the field-level schema is a decision of this spec. Conflicts with existing text |
| AS-2 | Transaction boundaries are fixed per operation (U-2). The assignment write is a short `participants` transaction that calls `experiments.commit_assignment` with its own SQLAlchemy `Session`, so the freeze and the assignment share one transaction. `lock_assignment` is a separate short `participants` transaction that commits before it returns, and Runtime holds no local row lock when it calls it | `shared-conventions` decision 9 (Agreed 2026-12-22) states the boundary per operation, as U-2 does. Spec 02 DD-1 and Spec 03 criterion 1.7 are consistent with it |
| AS-3 | `get_assignment_preview`, `commit_assignment`, the whole-definition confirmation and the dropped reference from the check are part of the Agreed `experiment-definition-access.md`, with `path_name` for each path of the preview (U-4) | XD-1. The Agreed contract (2026-12-22) carries all of them |
| AS-4 | `monitoring` may call `get_execution_path` | XD-3. Agreed: `experiment-definition-access.md` lists `monitoring` as an allowed caller (2026-12-22) |
| AS-5 | Identifiers are UUIDs behind one type alias | `shared-conventions` open decision 1 |
| AS-6 | No researcher login in V1. Researcher endpoints sit under a distinct route area | XD-13, D6. Routing approval proposed in `docs/decisions.md`, DEC-001 |

## Evaluation of the planning decisions

The six planning decisions are proposals. This table states the verdict after checking each against the requirements and open decisions. Details follow in the sections named in the last column.

| # | Proposal | Verdict | Reason | Detail |
| --- | --- | --- | --- | --- |
| PD-A | Model experiment, task, variant, condition, path and activity as separate logical entities | Adopt | Matches the ownership table, the contract fields and criteria 5.3, 6.4, 8.7. Conditions stay records, as D5 recommends | Data models |
| PD-B | Freeze at the first successful assignment | Adopt | Already fixed by Requirement 4 and supported by Yehli (XD-1). Stored as `frozen_at`. No status enum, so no new lifecycle state. The freeze is not an edit and does not change `revision` | Freeze and concurrency |
| PD-C | Unique `definition_ref` on Experiment, no historical versioning | Adopt with one change | The column is nullable and set at the freeze, not at creation. A reference that exists before the freeze would resolve reads against a definition that can still change, which breaks criterion 11.3 | Definition reference |
| PD-D | Shared SQLAlchemy transaction coordinated by Participants, for the assignment write only | Adopt, with constraints | It is the only option that satisfies criteria 4.3 and 4.4 without letting `experiments` call `participants`. The assignment lock is a different operation with its own boundary (U-2) | Freeze and concurrency |
| PD-E | Experiment revisions and row-level locking | Adopt both, plus a small optional extra | A row lock on the experiment serializes edits and the commit (criterion 4.10). An experiment-wide `revision` is the cheapest sound confirmation (criteria 4.14, 18.4). Per-editor `version` numbers guard lost updates between two researchers and are the first thing to cut | Freeze and concurrency |
| PD-F | Centralize path validation, derive eligibility and report from the same rules | Adopt | Required by criteria 10.3 and 18.5. One pure function over an in-memory snapshot makes the equivalence a testable property | Path rules |

## Provisional assumption: mobile-plan task content

### Statement of the assumption

This design assumes that task-specific content was agreed verbally with Yehli as follows. It is designed against this assumption. The Agreed contract carries the typed content interface, and the field-level schema is a decision of this spec, reviewed in Batch 9.

- A `Task` has a `task_type`. V1 supports `plain_text` (the baseline of the current requirements) and `mobile_plan`.
- A `TaskVariant` stores its content as structured JSONB validated through Pydantic.
- A `mobile_plan` variant holds participant instructions, a scenario and exactly two configurable fictional offers.
- Each offer has a company, a plan name, an advertised price, a data allowance, marketing text and four content tabs: plan details, domestic browsing, clarifications and countries.
- Participants can copy text naturally. The system does not transfer task materials to AI and does not track tab navigation.
- Spec 01 owns content authoring, validation and persistence. Spec 03 owns participant presentation and execution.

### Conflicts with existing approved or provisional text

The conflict is mainly about the shape of content. The text itself stays plain text in both models.

| Source | Existing text | Effect of the assumption |
| --- | --- | --- |
| Spec 01 Glossary, "Variant Content" | Plain-text instructions, optional scenario, optional source materials | The shape becomes type-dependent. `source_materials` belongs to `plain_text` only |
| Spec 01 criteria 6.1, 6.6 | Variant Content is instructions, scenario and source materials, stored as plain text exactly as entered | Still true for every string. The container changes |
| Spec 01 criteria 6.8, 9.9, 6.11, glossary "Draft", E22 | A variant is incomplete only when instructions are blank. Scenario and other optional content never make it incomplete | For `mobile_plan`, completeness also requires the scenario, exactly two offers, and in each offer the company, plan name, price, data allowance and plan details (U-6). Same reason code. Incomplete drafts are still saved |
| Spec 01 criteria 13.1, 13.5 (optional `scenario`) | Scenario is optional in the returned content | The DTO field stays optional. For `mobile_plan`, a variant that passes assignability always has a scenario |
| Spec 01 criterion 5.6 | No application logic that depends on a specific study scenario | A dedicated `mobile_plan` type is scenario-shaped code. Mitigation: the type fixes structure only. All wording and numbers are data |
| Spec 01 criteria 13.1, 13.5 | Content returned as instructions, optional scenario and optional source materials | The returned DTO becomes a typed union |
| Spec 01 criteria 16.2, 16.7 | Generic screens. Content rendered as plain text with line breaks | Adds a dedicated authoring form. Plain-text rendering stays |
| Spec 01 D4 | Recommended a flat content shape with an extensible DTO | Superseded by the assumption. D4 already asked for extensibility without breaking consumers |
| Spec 01 Deferred Scope | Rich text or media in variant content deferred | Still deferred. Structured text fields are not rich text |
| Contract `experiment-definition-access`, `get_task_variant_content` | Output is `instructions`, optional `scenario`, optional `source_materials` | Output shape changes. The Agreed contract (open decision 3) carries the typed union and assigns the field-level schema to this spec |
| Contract `experiment-definition-access`, behavior | Task content never includes a description, answer type, time limit or model setting | Unchanged and still holds |
| Spec 03 criteria 5.1, 5.2 | Runtime retrieves content and delivers it without semantic modification | Runtime must choose a presentation by task type. Rendering by type is not a modification |
| Spec 03 D2 | Shape of variant content is an open decision for `experiments` | Answered provisionally by this design |
| Spec 03 criteria 10.3, 10.26 | Same layout across conditions. One free-text answer entry for every variant | Unchanged. The presentation must not differ by condition |
| `product.md` and `tech.md`, "configurable, not hardcoded" | Study parameters live in definitions, not in application logic | The type fixes a presentation structure. Content stays configurable. Disclose in the PR |

### Fixed presentation structure and configurable content

The three screenshots show a plan card with a details dialog. They are used only for information hierarchy. No brand, wording, price or offer from them is reproduced. All seed and example content is invented.

| Element | Fixed by the task type (code) | Configurable by the researcher (data) |
| --- | --- | --- |
| Variant | Instructions and scenario areas. Always exactly two offers, in stored order | Instruction text, scenario text, variant name |
| Offer card | Layout: company, marketing text, plan name, data allowance, advertised price, one button that opens details | Company, plan name, advertised price text, data allowance text, marketing text |
| Details dialog | Title is the plan name. Exactly four tabs in a fixed order and with fixed Hebrew labels: plan details, domestic browsing, clarifications, countries | Body text of the first three tabs |
| Countries tab | A scrollable list. No search in V1 | The list of country names, one entry per line |
| Behavior | Text is selectable and copyable. The button only opens details and implies no purchase | Nothing |
| Not present | No tab-navigation tracking, no copy button, no transfer to chat, no company branding, no country search, no letter-range filter, no separate fine-print field | Nothing |

Points that need a decision are in the open decisions (U-6 completeness, U-8 presentation ownership, U-9 empty tabs).

Price and data allowance are free text, not numbers. The system never computes with them, and analysis is external.

The order of the two offers is part of the stimulus and can bias choices. Presentation must keep the stored order and must not randomize it. A researcher counterbalances offer order through separate variants and paths. This is a research note for Spec 03 and the protocol.

### Support for future task types

Adding a dedicated type later requires no schema migration:

1. A Pydantic content model with `task_type` and `schema_version` literals.
2. One entry in the backend task-type registry (content model and completeness function).
3. One authoring form in the frontend editor registry.
4. One presentation component in Spec 03.
5. Seed data and tests.

`task_type` is fixed when a task is created, because all variants of a task must be structurally comparable. Old `schema_version` models must stay readable while any frozen data uses them.

## Architecture

### Component view

```mermaid
flowchart LR
    subgraph FE[Frontend: features/experiments]
        Shell[ExperimentShell and header]
        TasksTab[Tasks and variants tab]
        PathsTab[Paths tab]
        Forms[Variant form registry]
    end
    subgraph API[Backend module experiments]
        Router[router.py: researcher HTTP]
        Authoring[authoring.py: edit use cases and write gateway]
        Service[service.py: cross-module interface]
        Def[definition.py: consistent snapshot read and confirmation]
        Rules[path_rules.py: pure rules]
        Types[task_types.py: content models and completeness]
        Models[models.py]
    end
    DB[(PostgreSQL)]
    Part[participants]
    Run[runtime]
    Mon[monitoring]

    Shell --> Router
    TasksTab --> Router
    PathsTab --> Router
    Forms -.types from OpenAPI.-> Router
    Router --> Authoring
    Authoring --> Def
    Authoring --> Types
    Service --> Def
    Def --> Rules
    Rules --> Types
    Def --> Models
    Authoring --> Models
    Models --> DB
    Part -->|preview, check, commit, labels| Service
    Run -->|execution path, variant content| Service
    Mon -->|labels, execution path| Service
```

### Backend layout

Files follow `structure.md`. Only `service.py` and the DTOs in `schemas.py` are visible to other modules.

| File | Responsibility |
| --- | --- |
| `router.py` | Researcher HTTP under `/api/v1/researcher/...`. Sync `def` endpoints. Maps domain exceptions to responses |
| `authoring.py` | Researcher edit use cases. Contains the write gateway |
| `service.py` | Cross-module interface: preview, check, commit, execution path, variant content, labels |
| `definition.py` | Owns the shared read algorithm for every multi-query read of a mutable definition ("Consistent reads of a mutable definition"). Loads an experiment into an in-memory snapshot, builds the confirmation and DTOs from the accepted snapshot only |
| `path_rules.py` | Pure function that evaluates a path against a snapshot |
| `task_types.py` | Registry of task types: Pydantic content model and completeness function per type |
| `models.py`, `schemas.py`, `errors.py` | SQLAlchemy models, Pydantic schemas and DTOs, domain exceptions |
| `seed.py` | Synthetic example definitions (criterion 17.6). Placement follows the shared seed mechanism once it exists |

`authoring.py` is separate from `service.py` so that the cross-module surface stays small and reviewable. Consumers import `service.py` and DTOs only. `core/` supplies the `Session` dependency and the injectable clock. `experiments` imports no other module (criterion 15.3).

### Freeze and concurrency

#### Two writers of the experiment row

Exactly two code paths write to `experiments` or its definition tables. They are different operations and are kept apart in code.

| | Authoring gateway (`authoring.py`) | Assignment commit (`service.commit_assignment`) |
| --- | --- | --- |
| Caller | Researcher routes of this module | `participants`, inside its own transaction |
| What it writes | Definition content: experiment name, tasks, variants, paths, activities | `frozen_at` and `definition_ref`, once, on the first successful commit |
| Frozen experiment | Rejects with `ExperimentFrozen` | Accepts. It is idempotent and returns the existing reference |
| `revision` | Increases on every successful edit | Never changes it |
| Row lock | `FOR UPDATE` on the experiment row | `FOR UPDATE` on the experiment row |
| Transaction | Owned by the researcher request. The route commits explicitly before it answers | Owned by the short assignment transaction of `participants`. The function joins that `Session` and never commits, rolls back or closes it |

The authoring gateway is the context manager `editable_experiment(db, experiment_id)`:

1. `SET LOCAL lock_timeout = '5s'`, then `SELECT ... FROM experiments WHERE id = :id FOR UPDATE` with `populate_existing`, so the row is current under READ COMMITTED.
2. Raise `ExperimentNotFound` if absent. Raise `ExperimentFrozen` if `frozen_at` is set. The frozen check precedes all service-level validation.
3. Run the change. Compare `version` of the edited entity with the request (optional guard, below).
4. Increase `experiments.revision`, set `updated_at` from the injectable clock, flush.

No other code path writes definition content. A test enumerates every definition-editing router function and every `authoring` function and asserts that each passes through the gateway (property P3). The commit is not a definition edit and is tested separately (P1, P2, P6).

Each researcher route commits explicitly, as the last step before it builds its response, so a failed commit can never be reported as success. The design does not rely on the teardown timing of a `yield` dependency, which has changed between FastAPI versions.

#### Why a row lock and a revision

| Option | Result |
| --- | --- |
| Row lock on `experiments` (adopted) | Edits, the freeze and the commit serialize per experiment. After a commit, a waiting edit sees `frozen_at` and fails. After an edit, a waiting commit sees the new `revision` and fails its confirmation. This satisfies criterion 4.10 with a few lines |
| `revision` counter (adopted) | A single integer that changes whenever any definition content changes, including other paths (criterion 18.4). Cheap to compare under the lock |
| Content hash of the whole definition | No bump discipline needed, but needs a canonical serialization of every entity and field. Kept as the fallback if a missed bump is ever found. The gateway makes a missed bump unlikely |
| Full versioned snapshots | Gives history, which no V1 requirement needs. Rejected for V1 (PD-C) |
| Optimistic `version` on task, variant and path rows (adopted, optional) | Stops one researcher overwriting another's save of the same path or variant. Coarse experiment-wide `revision` would reject unrelated edits, so a separate per-row integer is used. Compared under the lock, not via the ORM version feature |

The freeze sets `frozen_at` and `definition_ref` and does not increase `revision`, because it changes no definition content. A confirmation read before a concurrent freeze of identical content therefore still matches, which criterion 4.15 and the contract require. A researcher edit after the freeze is impossible, so `revision` stays constant for the rest of the experiment's life. Because the freeze does not move `revision`, a check of `revision` alone cannot see a freeze that happens during a read. Multi-query reads therefore verify the pair (`revision`, `frozen_at`), see "Consistent reads of a mutable definition".

#### Confirmation

The confirmation is the opaque string `<experiment_id>:<revision>`, built from the `revision` of the accepted snapshot of a read, or from the `revision` read under the row lock at a commit. It is evidence for the researcher's warning, not a security token, so it is not signed. It is never stored with an assignment and is never accepted by a read (criteria 4.16, 18.4). It does not contain `frozen_at`, so it stays equal across a freeze of identical content (criteria 4.15, 4.17).

#### Consistent reads of a mutable definition

**Scope.** `definition.py` provides one read algorithm, `read_definition(db, experiment_id)`. The assignment preview, the researcher detail (`GET /experiments/{id}`), `check_path_assignable` and any other read that needs several queries of a definition that may still change use it. It returns an immutable in-memory snapshot, and every DTO of such a read is built from that snapshot alone.

| Read | Mechanism |
| --- | --- |
| Assignment preview, researcher detail, `check_path_assignable` | `read_definition`, no lock, with the retry below |
| Validation report after a path save, and the snapshot of `commit_assignment` | Same queries in one pass, with no pair check. The caller already holds the experiment row lock (`editable_experiment`, or step 2 of the commit), and every writer takes that lock first, so no write can commit between the queries |
| `get_execution_path`, `get_task_variant_content` | Reads under a `definition_ref`. The experiment is frozen and immutable, so no retry is needed. They take no lock |
| `get_definition_labels` | Not covered. Each name stands alone, and the result makes no claim that the names describe one state |

**Algorithm.** The caller's `Session` and the default READ COMMITTED isolation are kept. The algorithm never changes the isolation level, which cannot be done after a transaction has started. For attempt 1 to `MAX_READ_ATTEMPTS` (3):

1. Read the experiment row with one column-only query. It returns the pair (`revision`, `frozen_at`) and the experiment-level display fields of the result, which are `name` and `updated_at`. No later query reads the experiment again, so these fields never come from a different moment than the loads. If the row is absent, raise `ExperimentNotFound` immediately and do not retry. For `check_path_assignable`, an unknown path raises `PathNotFound` before the pair is read.
2. Load all inputs with fresh queries, each fully materialized with `.all()`: conditions, tasks, variants, paths and activities of the experiment. Every query selects plain columns and builds frozen dataclasses. No ORM entity is loaded, so the session identity map cannot return state from an earlier read, from the caller's earlier work or from an earlier attempt. No relationship is accessed afterwards, so nothing is loaded lazily. Activities and variants carry `experiment_id`, so each query covers all paths at once.
3. Read the pair again with the same column-only query. Only the pair is compared. The other columns of this second read are ignored.
4. If both pairs are equal, accept: the snapshot carries the row read in step 1 (the pair, `name` and `updated_at`) and the algorithm returns. Otherwise discard the whole attempt, with its rows, and start again from step 1.

If the third attempt also fails, the algorithm raises the retryable `ExperimentBusy` and returns nothing. It never returns a partial DTO, a validation issue computed from mixed rows, a confirmation or a `frozen` flag. A caller that gets `ExperimentBusy` shows a "try again" message and reads again. The error and its meaning for a read are a flagged alignment item (U-21).

**Query count.** One attempt runs exactly seven statements: two experiment-row reads (the first also carries the display fields) and five loads. Adding the display fields adds no statement. The count does not depend on the number of paths, activities or variants. At most 21 statements run in total, plus the one path lookup that `check_path_assignable` runs first. Path evaluation runs afterwards in memory.

**Why an accepted snapshot is consistent.**

- Every content change increments `revision` in the same transaction as the change (authoring gateway, step 4), and the transaction commits atomically. A writer that has not committed is invisible under READ COMMITTED, and a committed writer is visible together with its new `revision`.
- `revision` never decreases, and it changes only with content. The freeze is one-way, so `frozen_at` goes from null to a value once and never changes again. Conditions are created with the experiment and never edited, so the pair also covers them.
- Suppose a content commit C is visible to one of the five loads but not to the first pair read. C committed after the first pair read, so its `revision` is higher than the first pair's. The second pair read starts after the load that saw C, so it sees C and a `revision` at least as high. The pairs differ and the attempt is discarded.
- Equal `revision` values therefore mean that no content commit happened between the first and the second pair read. Every load saw exactly the content of the first pair read.
- The experiment `name` and `updated_at` change only through the authoring gateway, which bumps `revision` in the same transaction. They are part of the content that the equal pair covers, so the name shown with the issues and the confirmation is the name of the same state. A rename between the first read and the loads makes the pairs differ and discards the attempt.
- Equal `frozen_at` values mean that the experiment did not become frozen in that window. Since the freeze never reverses, a null at the second read means the experiment was unfrozen throughout, and a value at the first read means it was frozen throughout. A freeze that happens during the load, with the same `revision`, makes the pairs differ, so the attempt is retried and the `frozen` flag of the accepted snapshot is correct. The retry after a freeze reads the same content, so the confirmation is the same string as before.
- All fields of the DTO come from the accepted snapshot: names, `frozen`, the `confirmation` built from its `revision`, the issues, `assignable` and the counts. The warning of Spec 02 uses this one preview and no other read.
- Paths are ordered by `(created_at, id)`, with the id as a stable tie-breaker, and tasks and variants by the same key. Activities are ordered by `position`. Repeated reads of an unchanged definition return the same order.
- Guarantee limit: the snapshot is consistent within one call. Two separate requests have no shared snapshot. The commit decides, under the row lock, whether what the researcher confirmed is still current (criteria 4.14, 18.4).

**Interaction with the commit.** The commit compares the confirmation with the `revision` it reads under the row lock. A preview that was accepted at revision 7 and a commit that finds revision 8 gives `ConfirmationStale`. A freeze of identical content after the preview does not change the confirmation, so the commit proceeds on the frozen branch (criterion 4.15).

#### Assignment commit in one transaction

`commit_assignment(db, ...)` joins the short transaction of the assignment write in `participants`, which locks the participant row first and then calls it with that `Session` (U-2). It never calls `commit`, `rollback` or `close`. The lock on the experiment row is held until `participants` commits or rolls back, which is short. The freeze and the assignment persist together or neither does. `participants` reports success only after its commit. A separately committed participant creation is not part of this transaction and is preserved when the assignment fails. The assignment lock requested by Runtime is a different operation with its own boundary (see "Transaction boundaries per operation").

```mermaid
sequenceDiagram
    participant UI as Researcher UI
    participant P as participants
    participant E as experiments.service
    participant DB as PostgreSQL

    UI->>P: open assignment dialog
    P->>E: get_assignment_preview(db, experiment_id)
    E-->>P: frozen, confirmation, issues per path
    P-->>UI: freeze warning and path issues
    UI->>P: confirm assignment of a path
    P->>DB: BEGIN (short assignment transaction), lock participant FOR UPDATE
    P->>E: commit_assignment(db, expected_experiment_id, path_id, confirmation)
    E->>DB: read path (no lock)
    alt path unknown or in another experiment
        E-->>P: PathNotFound or PathNotInExperiment
        P->>DB: ROLLBACK
    else path belongs to the expected experiment
        E->>DB: SELECT experiment FOR UPDATE
        E->>DB: load snapshot (one pass, row lock held)
        E->>E: evaluate_path (in memory, no queries)
        alt path not assignable
            E-->>P: PathNotAssignable(reason)
            P->>DB: ROLLBACK
        else not frozen and confirmation missing
            E-->>P: ConfirmationRequired
            P->>DB: ROLLBACK
        else not frozen and confirmation differs
            E-->>P: ConfirmationStale
            P->>DB: ROLLBACK
        else frozen and supplied confirmation differs
            E-->>P: ConfirmationStale
            P->>DB: ROLLBACK
        else accepted
            Note over E,DB: Not frozen, matching confirmation: set frozen_at and definition_ref.<br/>Frozen, confirmation missing or equal: no write, existing reference.
            E-->>P: experiment_id, definition_ref
            P->>DB: INSERT or UPDATE assignment
            alt COMMIT returns success
                P->>DB: COMMIT (freeze, if any, and assignment together)
                P-->>UI: success, sent only after the commit returned
                UI->>UI: revalidate the experiment shell
            else assignment write fails, or COMMIT is answered with a rollback
                P->>DB: ROLLBACK (confirmed, the proposed freeze disappears with it)
                P-->>UI: error, confirmed not saved
            else connection lost or no answer to COMMIT
                P-->>UI: ASSIGNMENT_NOT_CONFIRMED, outcome unknown
                Note over P,DB: No rollback is assumed. Freeze and assignment are both stored or neither is.<br/>A new session verifies, or the assignment is retried only under its expected-path precondition.
            end
        end
    end
```

Rules of the commit, in the order the contract requires:

1. The path exists (`PathNotFound`) and belongs to `expected_experiment_id` (`PathNotInExperiment`). A path never changes experiment, so the first read needs no lock.
2. Lock the experiment row and load the snapshot with fresh queries in one pass. The lock excludes every writer, so no pair check or retry is needed (see "Consistent reads of a mutable definition").
3. Evaluate the path. If it has an issue, raise `PathNotAssignable` with the one reason code of highest precedence.
4. If the experiment is not frozen: a missing confirmation raises `ConfirmationRequired`, a different one raises `ConfirmationStale`. Otherwise set `frozen_at` from the clock and generate `definition_ref`.
5. If the experiment is already frozen: a supplied confirmation that differs from the current one raises `ConfirmationStale`, and nothing is written. A missing or equal confirmation is accepted without any write, and the existing `definition_ref` is returned. This covers a retry after a lost response and a confirmation taken before another assignment froze identical content.
6. Return `experiment_id` and `definition_ref`.

A path that is not assignable is rejected before any confirmation is examined. This is why a frozen experiment with a stale confirmation and a broken path reports `PathNotAssignable`.

A rejection happens before any write, so a rejected commit leaves nothing to undo. After an accepted commit, `participants` can end the transaction in one of three ways, and the design keeps them apart:

| Outcome | Evidence | What `participants` reports | State |
| --- | --- | --- | --- |
| Committed | `COMMIT` returned successfully | Success, only now | Freeze (if any) and assignment are both stored |
| Confirmed rollback | The assignment write failed and `participants` issued `ROLLBACK` that completed, or the database answered `COMMIT` with a rollback (for example a deferred constraint failure) | A definite error: nothing was saved | Neither is stored. The proposed freeze never became visible to another session (criterion 4.4). This is not an unfreeze under criterion 4.12. An experiment that was already frozen stays frozen with the same reference |
| Unknown | The connection was lost, or `COMMIT` got no answer | `ASSIGNMENT_NOT_CONFIRMED` (the code of Spec 02 DD-12), never success and never "not saved" | Atomicity still holds, because the freeze and the assignment are in one transaction: both are stored or neither is. Which one is not known to the caller |

Rollback is never assumed after a lost connection, because the server may have processed the `COMMIT` before the connection broke. The unknown state is resolved only by the steps below, and none of them assumes a result:

- **Verify in a new session.** `participants` reads the assignment and its stored `definition_ref`. The assignment present with the requested path means it committed, and the freeze is then present with it. A different path, a different reference, or no assignment is not proof that this attempt failed or succeeded. The original transaction may still be resolving, or a competing researcher action may have been applied. The caller keeps the outcome unknown and does not act on it.
- **Retry the assignment, under conditions.** Experiments only makes `commit_assignment` safe to repeat: on a frozen experiment it writes nothing and returns the same `definition_ref` (criterion 4.17). That does not make an assignment retry unconditional. The decision belongs to `participants`, which repeats the assignment only as the explicit assignment action, with the `expected_path_id` precondition of Spec 02 DD-16 that states what the researcher last saw as current. Under the participant row lock it then applies these rules:
  - The stored assignment already equals the requested path and is not locked: return it as a success and write nothing (Spec 02 criterion 6.12).
  - The stored path differs and the requested state does not hold, because of an intervening reassignment or unassignment: fail with `ASSIGNMENT_CHANGED` and change nothing. A competing assignment is never overwritten.
  - The assignment is locked: fail with `ASSIGNMENT_LOCKED` and change nothing, including after an unknown outcome. If the lock happened first, the lock result stands.
  - The stored state matches the precondition (still unassigned, or still the path that was expected): the retry runs as an ordinary assignment, with a normal `commit_assignment`. The `confirmation` is the one of the preview that the researcher confirmed. If the definition changed meanwhile, `ConfirmationStale` or `PathNotAssignable` applies as usual, and the researcher confirms again.
- **Not a creation replay.** A combined creation request that is replayed with the same `creation_request_id` returns the existing participant in its current state, runs no assignment step and calls no `commit_assignment` (Spec 02 DD-11). Recovery of an unknown assignment outcome is therefore never done by replaying the creation. It is the separate assignment retry above. If the unknown outcome came from the second transaction of a combined creation, the participant record stays, and the retry is the explicit assignment action.

The researcher interface shows the unknown outcome as "unknown, check and try again" and refreshes the preview and the roster, because the experiment may now be frozen and the participant may now be assigned. It never offers a blind resend.

Constraints on the joined assignment transaction, to be stated to the `participants` design:

- `participants` must not catch a rejection from `experiments` and continue to commit its assignment.
- `participants` acknowledges the assignment only after its own commit has returned.
- `participants` reports "not saved" only after a confirmed rollback. After a lost connection or an unanswered `COMMIT` it reports the unknown outcome and assumes neither state.
- `experiments` must not call `commit`, `rollback` or `close` on the session it receives.
- Lock order is participant row, then experiment row. `experiments` never locks anything of `participants`, so no cycle exists.
- The transaction does nothing slow between the call and its commit, because it holds the experiment row lock.
- A lock timeout maps to the retryable `EXPERIMENT_BUSY` error.

Alternatives considered and rejected: a separate transaction in `experiments` with compensation (cannot unfreeze, breaks 4.4 and 4.12), and `experiments` calling `participants` (forbidden dependency direction). A database trigger that rejects writes to frozen rows is not added in V1. The gateway and the tests enforce the rule, and a trigger adds migration cost. It can be added if review asks for defense in depth.

#### Transaction boundaries per operation

The transaction boundary is stated for each operation. No general rule about callers or about the owner of the written data is adopted, because `commit_assignment` also writes Experiments-owned data inside a Participants transaction. The table lists the cross-module operations that involve this module, and the lock that Runtime requests from `participants` for contrast. The mechanism is a proposal that needs joint approval (U-2). Specs 02 and 03 are not edited here.

| Operation | Transaction owner and `Session` | Locks held during the call | Commit point | If a later step fails |
| --- | --- | --- | --- | --- |
| Assignment write (Spec 02) | A short transaction of `participants`. It locks the participant row, then calls `commit_assignment` with its `Session`, writes the assignment and commits | Participant row, then experiment row, until the commit or rollback | Once, by `participants`. The freeze and the assignment become visible together | A confirmed rollback by `participants` removes the proposed freeze and the assignment write. A lost connection or an unanswered `COMMIT` is an unknown outcome (`ASSIGNMENT_NOT_CONFIRMED`): both are stored or neither, and a new-session check or a guarded assignment retry (`expected_path_id`, lock state) resolves it, and never an unconditional resend. A separately committed participant creation stays |
| Assignment lock requested by Runtime (`participants`, Spec 02 and 03) | `participants` opens a separate short `Session`, locks the assignment and commits **before** it returns. It takes no session of the caller. Runtime holds no local row lock while it calls | The participant row, inside that short transaction only | Once, by `participants`, before the acknowledgement | Nothing in Runtime can undo it. The assignment stays locked |
| Path retrieval after the lock (Runtime calls `get_execution_path`) | The caller's `Session`, read only. The read uses only the `experiment_id`, `assigned_path_id` and `definition_ref` returned by the lock | None. Reads never lock | None | An error is returned, no activity starts and the assignment stays locked. A retry repeats the idempotent lock, gets the same values and repeats the read (Spec 02 criteria 11.9, 11.11, Spec 03 criteria 1.5, 1.7) |
| Runtime start of the first activity | A local write transaction of Runtime, opened only after the path was retrieved | Runtime's own rows | Once, by Runtime | A failure leaves the assignment locked and no activity started. The lock is not evidence of a start (Spec 02 criterion 11.10, Spec 03 criterion 1.7) |
| Researcher edit | The researcher route of `experiments` | Experiment row | Once, by the route, before it answers | Rollback, nothing persisted |
| Multi-query definition read | The caller's `Session`, read only | None | None | `ExperimentBusy` after three discarded attempts, nothing returned |

```mermaid
sequenceDiagram
    participant RT as runtime
    participant P as participants
    participant E as experiments.service
    participant DB as PostgreSQL

    Note over RT: Participant asks to start the first activity.<br/>Runtime holds no local row lock.
    RT->>P: lock_assignment(participant_id)
    P->>DB: own Session: BEGIN, lock participant row, set locked
    P->>DB: COMMIT
    P-->>RT: locked assignment (experiment_id, assigned_path_id, definition_ref)
    RT->>E: get_execution_path(db, assigned_path_id, definition_ref)
    alt path retrieval fails
        E-->>RT: error
        RT-->>RT: error to the client, no activity started
        Note over P,DB: The assignment stays locked in the database
        RT->>P: retry: lock_assignment(participant_id)
        P-->>RT: same values, idempotent
    else path retrieved
        E-->>RT: execution path
        RT->>DB: local write transaction: participation and activity rows
        RT->>DB: COMMIT
    end
```

Verification, from a new session each time:

- After `commit_assignment` with a forced failure in the assignment write, and again with a database-reported rollback at `COMMIT`, a new session sees the experiment not frozen with a null `definition_ref` and the previous assignment unchanged. The same test on an already frozen experiment sees it still frozen with the same reference. Both are confirmed rollbacks.
- After a lost connection at `COMMIT`, the result is the unknown outcome, and a new session sees either both the freeze and the assignment or neither, never one of them. The test asserts that pairing for both ways the connection can be lost (before the server processes `COMMIT`, and after it commits but before the answer arrives), and that an assignment retry with the same `expected_path_id` ends in the committed state with one assignment record and one `definition_ref`. A retry never overwrites a competing change: after the unknown outcome, an intervening reassignment gives `ASSIGNMENT_CHANGED` and keeps the other path, an intervening lock gives `ASSIGNMENT_LOCKED` and keeps the locked values, and a replayed combined creation returns the existing participant and runs no assignment step.
- After `lock_assignment` and a forced failure in `get_execution_path`, a new session sees the assignment locked. The retried lock returns the same values.
- Tests for these lock rows belong to Specs 02 and 03. They are listed under "Tests proposed for Specs 02 and 03".

#### Definition reference

`experiments.definition_ref` is a nullable UUID with a unique constraint, set once at the freeze. A check constraint requires `frozen_at` and `definition_ref` to be both null or both set.

- Reads under a reference resolve the experiment by `definition_ref` and require the requested path, variant, task or condition to belong to it. Otherwise they raise `DefinitionRefNotFound` or `TaskVariantNotFound`.
- A frozen experiment is immutable, so every read under its reference returns identical content (criteria 4.8, 11.5).
- Consumers see only an opaque UUID. If V2 allows new definition versions, a version table can be added behind the same field.

This resolves Spec 01 D13. Contract open decision 1 is resolved in the Agreed contract with this mechanism, and the schema that implements it needs peer review in Batch 1.

### Path rules

`path_rules.evaluate_path(snapshot, path_id) -> list[PathIssue]` is pure. It receives plain data and does no queries. `definition.py` loads the snapshot with the fixed number of queries of the shared read algorithm ("Consistent reads of a mutable definition"), and evaluation then runs in memory on the accepted snapshot only. The same function therefore serves the researcher detail, the preview, the check and the commit re-check, and a request that evaluates many paths adds no queries. An issue is never computed from rows of a discarded attempt, so a variant and an activity that were both committed by one edit cannot produce a spurious `REFERENCE_INVALID`.

| Rule | Code | Issue carries | Condition |
| --- | --- | --- | --- |
| R1 | `PATH_HAS_NO_ACTIVITIES` | Path only | Path has no activity |
| R2 | `REFERENCE_INVALID` | `activity_id`, `position` | A variant or condition id is not in the experiment's snapshot |
| R3 | `ACTIVITY_VARIANT_NOT_SELECTED` | `activity_id`, `position` | Activity has no variant |
| R4 | `ACTIVITY_CONDITION_NOT_SELECTED` | `activity_id`, `position` | Activity has no condition |
| R5 | `VARIANT_CONTENT_INCOMPLETE` | `activity_id`, `position` | The activity's variant fails the completeness function of its task type |

Derived results:

- `validation_report = issues`, ordered by position, then by code precedence.
- `assignable = (issues == [])` (criterion 10.3).
- `reason_code = min(issue codes by the fixed precedence)`. The precedence list is the one in criterion 9.4 and is a constant next to the rules.
- The assignment preview calls the same function for every path of the experiment (criterion 18.5).
- Rule R2 cannot trigger on stored data, because composite foreign keys reject such references (see Data models). It stays as a defense against schema drift and is tested on hand-built snapshots.

The completeness function lives in `task_types.py` and returns the list of missing field keys. The path rule only asks whether that list is empty. The researcher payload exposes the same list on each variant, so the form can mark missing required fields without a second copy of the rule.

### Frontend structure

One React application. `features/experiments` exports its routes. `app/` composes them with the routes of other features, so the experiments feature never imports the participants or monitoring features.

```text
frontend/src/features/experiments/
  routes.tsx                       route objects with tab metadata
  api/experimentsApi.ts            wrappers over shared/api
  shell/experimentLoader.ts        route loader that fetches the experiment detail
  hooks/useExperiment.ts           reads the shell's loader data, exposes reload
  hooks/useUnsavedChangesGuard.ts  router blocker plus beforeunload
  messages/reasonMessages.he.ts    Hebrew text per reason code and error code
  list/ExperimentListPage.tsx
  shell/ExperimentShell.tsx        header, tabs, Outlet
  shell/ExperimentHeader.tsx
  tasks/TasksTab.tsx               master and detail
  tasks/TaskVariantList.tsx
  tasks/TaskEditor.tsx
  tasks/VariantEditor.tsx          picks a form from the registry
  tasks/variant-forms/registry.ts
  tasks/variant-forms/PlainTextVariantForm.tsx
  tasks/variant-forms/MobilePlanVariantForm.tsx
  paths/PathsTab.tsx
  paths/PathList.tsx
  paths/PathEditor.tsx
  paths/ActivityRow.tsx
  paths/ValidationReportPanel.tsx
  paths/PathComparisonMatrix.tsx   proposed
```

Routes, all under the researcher area:

| URL | Content |
| --- | --- |
| `/researcher/experiments` | Experiment list |
| `/researcher/experiments/:experimentId` | Shell, redirects to `tasks` |
| `.../tasks`, `.../tasks/new`, `.../tasks/:taskId`, `.../tasks/:taskId/variants/new`, `.../tasks/:taskId/variants/:variantId` | Tasks tab with the selected item in the editor |
| `.../paths`, `.../paths/new`, `.../paths/:pathId` | Paths tab |
| `.../participants` | Route exported by Spec 02 |
| `.../monitoring` | Route exported by Spec 05 |

The shell builds its tabs from the `handle` metadata of its child routes, so a tab appears when a feature registers a route. The Participants and Monitoring features read `experimentId` from the URL and do their own fetching. Tab URLs for those two features need agreement with Specs 02 and 05 (U-13).

**Shell data and refresh (U-13).** The shell route owns a React Router data-router `loader` that fetches the experiment detail. The header (name, editability status, assignable-path counts) renders from that loader data. The routes of every feature live under the shell, so any of them can refresh it without importing the experiments feature:

- Editors of this feature call the `reload` of `useExperiment` after each successful save.
- The Participants feature calls the router's `useRevalidator().revalidate()` after an assignment succeeds. A first assignment freezes the experiment, so without this the header would keep showing "ניתן לעריכה" and the editors would keep their editing controls until a manual reload. This is a requirement on Spec 02's UI.
- Forms keep local state keyed by entity id. A revalidation replaces the server data but does not reset a form with unsaved changes. If the reloaded entity is frozen, the form switches to read-only and keeps its text on screen.
- A browser tab that never refreshes is still safe, because the server rejects its edit with `EXPERIMENT_FROZEN`.

There is no new state library. A loader plus revalidation is enough for data of this size.

## Components and interfaces

### Cross-module service interface

Signatures are logical. Code and OpenAPI become authoritative once they exist. Every function of this module takes the caller's `Session` first and none of them commits, rolls back or closes it. This says nothing about the functions of other modules, whose boundaries are in "Transaction boundaries per operation". Reads never lock. All return DTOs from `schemas.py`.

| Function | Kind | Result and errors |
| --- | --- | --- |
| `get_assignment_preview(db, experiment_id)` | read | `AssignmentPreview`: `experiment_id`, `frozen`, `confirmation`, per path `path_id`, `path_name`, `assignable`, `issues` (code, optional `activity_id` and `position`), with the paths ordered by `(created_at, id)`. All fields describe one accepted snapshot. `ExperimentNotFound`, and `ExperimentBusy` when the snapshot could not be established (U-21) |
| `check_path_assignable(db, path_id)` | read | `AssignabilityResult`: `assignable`, then `experiment_id` or exactly one `reason_code`. No reference. `PathNotFound`, and `ExperimentBusy` as for the preview |
| `commit_assignment(db, expected_experiment_id, path_id, confirmation)` | write | `AssignmentCommitResult`: `experiment_id`, `definition_ref`. `PathNotFound`, `PathNotInExperiment`, `PathNotAssignable`, `ConfirmationRequired`, `ConfirmationStale` |
| `get_execution_path(db, path_id, definition_ref)` | read | `ExecutionPath`: `experiment_id` and activities ordered by `position`, each with `activity_id`, an explicit `position` field, `task_id`, `task_variant_id`, `condition_id`, `ai_access_allowed`. Consumers never infer the position from array order. `PathNotFound`, `DefinitionRefNotFound` |
| `get_task_variant_content(db, task_variant_id, definition_ref)` | read | `TaskVariantContent`, see below. `TaskVariantNotFound`, `DefinitionRefNotFound` |
| `get_definition_labels(db, request, definition_ref=None)` | read | Display names keyed by id. Unknown ids omitted. `request` holds one optional id list per entity kind |

`get_assignment_preview` is a separate function built with the same read algorithm, snapshot and rules as the researcher detail. This is the form that contract open decision 5 resolves. It is not an HTTP endpoint. `participants` exposes the data to its own UI. It carries `path_name` for each path (U-4), so the assignment dialog can list the paths from one read taken with the confirmation. A separate labels call would read names at a different moment than the confirmation, and a rename between the two would show a name the researcher did not confirm.

The guarantee of the preview is: `frozen`, `confirmation`, the path names, the issues, `assignable` and the path order all come from one accepted snapshot of the experiment, covering the definition content and the frozen state (Spec 02 DD-2, Codex and Yehli on PR #11, Yehli on PR #10 XD-1). The freeze warning of Spec 02 must use this response and no other read, such as the researcher detail. The guarantee holds within one call only. `participants` passes the `confirmation` back unchanged, and the commit verifies it again under the row lock.

`check_path_assignable` stays on the current stored definition, takes no lock and uses the same read algorithm. After the commit it still works for a frozen experiment (criterion 4.11).

`ExecutionPath` does not repeat task data beyond `task_id`. The `task_id` is derived from the activity's variant.

### Task content DTO

`TaskVariantContent` has `instructions`, optional `scenario`, and `content`, a discriminated union keyed by `task_type`.

```python
class PlainTextContent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_type: Literal["plain_text"] = "plain_text"
    schema_version: Literal[1] = 1
    source_materials: str | None = Field(None, max_length=SOURCE_MAX)

class MobilePlanTabs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_details: str = Field("", max_length=TAB_MAX)
    domestic_browsing: str = Field("", max_length=TAB_MAX)
    clarifications: str = Field("", max_length=TAB_MAX)
    countries: list[CountryName] = Field(default_factory=list, max_length=COUNTRIES_MAX)

class MobilePlanOffer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company: str = Field("", max_length=SHORT_MAX)
    plan_name: str = Field("", max_length=SHORT_MAX)
    advertised_price: str = Field("", max_length=SHORT_MAX)
    data_allowance: str = Field("", max_length=SHORT_MAX)
    marketing_text: str = Field("", max_length=MARKETING_MAX)
    tabs: MobilePlanTabs = Field(default_factory=MobilePlanTabs)

class MobilePlanContent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_type: Literal["mobile_plan"] = "mobile_plan"
    schema_version: Literal[1] = 1
    offers: list[MobilePlanOffer] = Field(min_length=2, max_length=2)

TaskContent = Annotated[PlainTextContent | MobilePlanContent, Field(discriminator="task_type")]
```

Notes:

- `extra="forbid"` rejects unknown keys. A tracking or hidden field cannot be added through the API.
- Shape validation (types, lengths, exactly two offers, blank country entries rejected) is separate from completeness. A draft with empty offer fields or an empty scenario is valid and incomplete (glossary: incomplete is not invalid). The researcher can therefore save work in progress, and the path report names the variant as incomplete until the required fields are filled.
- The new-variant form starts with two empty offers.
- Strings are stored exactly as entered, including line breaks and mixed-direction text (criterion 6.6). Completeness checks use a stripped copy.
- Proposed length limits, to be confirmed (U-15): names 120, task description 2,000, instructions 10,000, scenario 5,000, source materials 20,000, short offer fields 120, marketing text 1,000, tab text 5,000, 300 countries of at most 100 characters. Text of exactly the limit is accepted, longer text is rejected (criterion 17.1). Length counts Unicode code points as Python `len` does.

An invented example of stored content, with fictional values only:

```json
{
  "task_type": "mobile_plan",
  "schema_version": 1,
  "offers": [
    {
      "company": "אופק סלולר",
      "plan_name": "גל 200",
      "advertised_price": "29 ש״ח לחודש",
      "data_allowance": "200GB",
      "marketing_text": "טקסט שיווקי לדוגמה",
      "tabs": {
        "plan_details": "פירוט לדוגמה",
        "domestic_browsing": "מדיניות גלישה לדוגמה",
        "clarifications": "הבהרות לדוגמה",
        "countries": ["יוון", "קפריסין"]
      }
    },
    { "company": "…", "plan_name": "…", "advertised_price": "…", "data_allowance": "…", "marketing_text": "", "tabs": {} }
  ]
}
```

### Task-type registry

```python
@dataclass(frozen=True)
class TaskTypeSpec:
    key: str
    content_model: type[BaseModel]
    missing_fields: Callable[[str, str | None, BaseModel], list[str]]  # instructions, scenario, content

TASK_TYPES = {"plain_text": ..., "mobile_plan": ...}
```

- `plain_text` requires non-blank instructions (existing criteria 9.9, 6.8).
- `mobile_plan` requires non-blank instructions, a non-blank scenario, exactly two offers, and in each offer a non-blank company, plan name, advertised price, data allowance and plan details (U-6). Marketing text, domestic browsing, clarifications and countries are optional. An incomplete variant is still saved as a draft.
- Missing fields are reported as stable keys such as `instructions`, `scenario`, `offers.0.company` and `offers.1.tabs.plan_details`.
- A write whose `content.task_type` differs from the task's type is a Validation Error. On read, content that no longer validates raises `StoredContentInvalid`, which is logged without content and is never rendered as partial data. The Agreed contract lists no such error for `get_task_variant_content`, so across the module boundary the failure is an unlisted technical failure of the read, on which consumers do not branch (`shared-conventions.md`, decision 3). Listing the name would be a contract change.

### Researcher HTTP resources

The base path is `/api/v1/researcher`. This table is illustrative. OpenAPI is the authoritative list once it exists, and it is not maintained by hand.

| Resource | Methods | Notes |
| --- | --- | --- |
| `/experiments` | GET, POST | List with `id`, `name`, `frozen`, `updated_at`. Create also creates the two conditions |
| `/experiments/{id}` | GET, PATCH | Detail, see below. PATCH renames |
| `/experiments/{id}/tasks` | POST | Name, optional description, `task_type` |
| `/tasks/{id}` | PATCH | Name and description. `task_type` is immutable |
| `/tasks/{id}/variants` | POST | Name, instructions, scenario, `content` |
| `/variants/{id}` | PATCH | Same fields. `content` must match the task type |
| `/experiments/{id}/paths` | POST | Creates an empty path |
| `/paths/{id}` | PUT | Replaces name and the whole ordered activity list. Returns the path and its report |
| `/paths/{id}/duplicate` | POST | Proposed |

`GET /experiments/{id}` returns the experiment `name` and `updated_at` (taken from the first statement of the snapshot, without an extra query), the conditions, the tasks with their variants (each with `missing_fields`), the paths with their activities, per path the `assignable` flag and issues, and a summary with `path_count` and `assignable_path_count`. All of it comes from one accepted snapshot of the shared read algorithm, so the frozen flag, the variants, the activities and the issues describe one state. If no snapshot is established after three attempts, the route answers 409 `EXPERIMENT_BUSY` and returns no partial body. It never returns `definition_ref` or the confirmation. The researcher UI needs neither.

Path save semantics:

- The request lists activities in the desired order. An item with an existing `activity_id` keeps it, an item without one is new, an existing activity that is absent is removed. Positions are 1-based and derive from array order.
- This single replace satisfies criteria 8.3 to 8.6, makes the save atomic (criterion 17.2), and matches the explicit save in the interface. Unknown or duplicated `activity_id`, or a reference to another experiment, is a Validation Error and nothing is persisted (criterion 8.8).
- Position uniqueness is a deferrable unique constraint, so a reorder inside one transaction does not collide.
- The task is not stored on an activity. A variant determines its task. A task chosen in the editor without a variant is kept only in the unsaved form and is saved as "variant not selected". This keeps one source of truth and costs the researcher one re-selection after a reload.

## Data models

### Entity relationships

```mermaid
erDiagram
    EXPERIMENTS ||--|{ CONDITIONS : has
    EXPERIMENTS ||--o{ TASKS : has
    EXPERIMENTS ||--o{ EXECUTION_PATHS : has
    TASKS ||--o{ TASK_VARIANTS : has
    EXECUTION_PATHS ||--o{ ACTIVITIES : orders
    TASK_VARIANTS |o--o{ ACTIVITIES : used_by
    CONDITIONS |o--o{ ACTIVITIES : applied_by

    EXPERIMENTS {
        uuid id PK
        text name
        int revision
        timestamptz frozen_at
        uuid definition_ref UK
    }
    CONDITIONS {
        uuid id PK
        uuid experiment_id FK
        text key
        text display_name
        bool ai_access_allowed
    }
    TASKS {
        uuid id PK
        uuid experiment_id FK
        text name
        text name_key
        text description
        text task_type
    }
    TASK_VARIANTS {
        uuid id PK
        uuid task_id FK
        uuid experiment_id FK
        text name
        text name_key
        text instructions
        text scenario
        jsonb content
    }
    EXECUTION_PATHS {
        uuid id PK
        uuid experiment_id FK
        text name
        text name_key
    }
    ACTIVITIES {
        uuid id PK
        uuid path_id FK
        uuid experiment_id FK
        int position
        uuid task_variant_id FK
        uuid condition_id FK
    }
```

All tables also carry `created_at` and `updated_at` as `timestamptz` UTC, set from the injectable clock (criterion 17.3). Tasks, variants and paths also carry an integer `version` for the optional lost-update guard. Table and column names are snake_case. Tables are plural.

### Constraints

| Table | Constraint | Purpose |
| --- | --- | --- |
| `experiments` | `UNIQUE(definition_ref)`. `CHECK((frozen_at IS NULL) = (definition_ref IS NULL))` | One reference per experiment. Frozen and referenced together |
| `conditions` | `UNIQUE(id, experiment_id)`, `UNIQUE(experiment_id, key)`, `CHECK(key IN ('ai', 'no_ai'))`, `CHECK(ai_access_allowed = (key = 'ai'))` | Composite target for foreign keys. At most one AI and one no-AI row, and the flag always matches the key |
| `tasks` | `UNIQUE(id, experiment_id)`, `UNIQUE(experiment_id, name_key)` | Criterion 5.5 |
| `task_variants` | `FOREIGN KEY(task_id, experiment_id)` to `tasks`. `UNIQUE(id, experiment_id)`. `UNIQUE(task_id, name_key)`. `CHECK(jsonb_typeof(content) = 'object')` | Variant belongs to one task and one experiment. Criteria 6.9, 6.10 |
| `execution_paths` | `UNIQUE(id, experiment_id)`, `UNIQUE(experiment_id, name_key)` | Criterion 8.2 |
| `activities` | `FOREIGN KEY(path_id, experiment_id)` to `execution_paths`. `FOREIGN KEY(task_variant_id, experiment_id)` to `task_variants`. `FOREIGN KEY(condition_id, experiment_id)` to `conditions`. `UNIQUE(path_id, position) DEFERRABLE INITIALLY DEFERRED`. `CHECK(position >= 1)` | Same-experiment references enforced by the database. Reorder in one transaction |

Notes on the choices:

- **Composite foreign keys.** An activity cannot point at another experiment's variant or condition even if the service is wrong (edge case E10). With the default `MATCH SIMPLE`, a null variant or condition skips the check, which is what a draft activity needs. The cost is a redundant `experiment_id` column on variants and activities.
- **`name_key`.** The service stores the trimmed name in `name` and `casefold()` of the trimmed, NFC-normalized name in `name_key`. A unique constraint on the key makes uniqueness race-free, and an `IntegrityError` on that constraint becomes a field-specific Validation Error. Database `lower()` is locale-dependent, so a functional index is avoided. This resolves D8 provisionally.
- **Exactly two conditions.** The unique key and the `CHECK` constraints allow at most two rows per experiment. They do not guarantee that both exist. Existence is enforced by creation: `create_experiment` inserts the experiment and both condition rows in one transaction, and it is the only code that inserts a condition. No authoring function edits or removes a condition (criterion 7.1, decision D5). `definition.py` also checks, when it loads a snapshot, that both conditions are present and raises `StoredDefinitionInvalid` otherwise, so a missing row can never be read as an experiment without a no-AI option. A database trigger is not added, since an experiment row without conditions can only come from a bug or manual SQL. Regression tests are listed under "Regression tests".
- **Consecutive positions** are kept by the service, not by a constraint, and are tested.
- **`task_type`** is plain text validated against the registry, with no `CHECK`. A new type needs code anyway, and a `CHECK` would force a migration for each type.
- **`content`** is `jsonb NOT NULL`, validated by Pydantic on every write and on every read. JSONB gives no database-level integrity for offers. This is accepted because analysis is external, nothing queries inside the content, and a normalized offer table would multiply migrations and snapshot logic for each future type. `schema_version` inside the JSON carries future evolution.
- **No deletes.** V1 offers no deletion of experiments, tasks or variants. Activities are deleted only through the path save, and no other module references them with a foreign key to a row that can disappear while the experiment is frozen.
- **Cross-module foreign keys** from `participants` to `experiments.id` or `execution_paths.id` are allowed by `structure.md`. They do not grant read access.

### Migrations and seed data

- Models are registered centrally in `backend/app/db_models.py`. The initial migration for these tables belongs to the coordinated shared-foundation batch, with one head, and needs peer review (schema change, `definition_ref`).
- The synthetic seed creates one experiment with the two conditions, one `mobile_plan` task with two fully fictional variants, one small `plain_text` task, and two counterbalanced paths. It is idempotent and separate from the reset command. It contains no real company names and no real offers.

## Key data flows

### Researcher edit

```mermaid
sequenceDiagram
    participant UI as Researcher UI
    participant R as router
    participant A as authoring
    participant DB as PostgreSQL

    UI->>R: PUT /paths/{id} (version, name, activities)
    R->>A: save_path(db, path_id, payload)
    A->>DB: lock experiment row
    alt frozen
        A-->>R: ExperimentFrozen
        R-->>UI: 409 EXPERIMENT_FROZEN
    else version differs
        A-->>R: EditConflict
        R-->>UI: 409 EDIT_CONFLICT
    else valid
        A->>DB: apply diff, bump revision and version, flush
        A->>DB: load snapshot (one pass, row lock held)
        A->>A: evaluate_path (in memory)
        R->>DB: COMMIT
        R-->>UI: 200 path with report, only after the commit succeeded
    end
    Note over R,DB: One commit per request. Any error, including a failed commit, rolls back the whole save and returns an error
```

### Reading under a reference

`runtime` calls `get_execution_path(path_id, definition_ref)`, then `get_task_variant_content(task_variant_id, definition_ref)` for the activity it starts. Both resolve the experiment by `definition_ref` and verify membership. The reads take no lock and always return the same data, because the experiment is frozen.

### Researcher interface behavior

- **Experiment list.** Name, an editability chip with text ("ניתן לעריכה" or "נעול לעריכה") and an icon, so state is not carried by color alone. An empty state and a create action.
- **Persistent header.** Experiment name, the editability chip, and "N מתוך M מסלולים ניתנים לשיוך" from the detail summary. A frozen experiment adds a short explanation that its first assignment made it read-only.
- **Tabs.** MUI `Tabs` rendered as router links, so each tab has a URL and keyboard support.
- **Tasks tab.** In an RTL layout the first DOM child sits at the inline start, which is the right side. The task and variant list comes first in the DOM and the editor second. Logical CSS properties are used, never `left` or `right`.
- **Mobile-plan form.** Sections: variant name, instructions, scenario, then "הצעה 1" and "הצעה 2". Each offer has its five fields and a "פרטי ההצעה" group with the three tab texts and a countries text area (one country per line, with a live count). The order of offers is the order shown to participants, and the form says so. Fields that are required for assignment are marked and use `missing_fields` from the server after each save. The form uses MUI outlined fields and the shared theme. Offer cards are visually separated, and the form keeps its values when the shell revalidates.
- **No participant-view preview in V1.** Runtime owns the presentation component (U-8), and `experiments` does not import from `runtime`. A preview would need the component promoted to `shared/`, which is a post-V1 option.
- **Path editor.** A row per activity: task select, then a variant select filtered to that task, then an AI toggle (two buttons: with AI, without AI, each with visible text, mapped to the experiment's two conditions), then move up, move down and remove buttons. An add button appends a row. Changing the task clears the variant and says so inline.
- **Keyboard ordering.** Move buttons have labels such as "העבר את פעילות 2 למעלה". After a move, focus stays on the moved row's button, and a polite live region announces the new position. Up and down arrows are vertical, so they are not mirrored in RTL.
- **Inline validation.** After each save the server report is shown beside the affected rows and in a summary panel, each issue with a Hebrew message for its code and the activity position. While the form has unsaved changes the panel is labeled as the state of the last save. Unselected fields get a plain "not yet selected" hint, which is a display cue and not a validity decision. The authoritative rules stay on the server.
- **Explicit saving and unsaved changes.** Save is a button. Forms keep their state when a save fails (criterion 16.6). A router blocker and `beforeunload` ask before leaving a form with changes.
- **Frozen experiment.** The same forms render read-only, with no save, add, remove or reorder controls (criterion 16.8). A stale tab that saves anyway receives `EXPERIMENT_FROZEN`, shows the Hebrew read-only message, keeps the input and refreshes the header.
- **Errors.** All errors pass through the shared API layer. A central map turns codes and 422 field locations into Hebrew messages that name the field.
- **Plain text rendering.** All content is rendered as React text with preserved line breaks. No HTML is interpreted. Fields with mixed Hebrew and Latin text use `dir="auto"`.
- **Accessibility target** is WCAG 2.2 AA, verified manually before any claim is made.

### Proposed additions to the interface

| Addition | Value | Cost | Tier |
| --- | --- | --- | --- |
| Path duplication (`POST /paths/{id}/duplicate`) | Counterbalanced paths are near copies. Copy creates a new path named after the source with the suffix "– עותק" (numbered if taken) with new `activity_id` values in the same experiment while it is not frozen | About one service function and one button | P2 |
| Read-only comparison matrix | Rows are paths, columns are positions, cells show variant name and condition text. Derived on the client from the detail, so no backend change. Helps check counterbalancing before the freeze | One component and a unit test for the derivation | P2 |

These are not in the requirements. They need requirement text before implementation (see "Proposed requirement changes"). Neither adds a lifecycle state, publishing or automatic balancing.

## Correctness properties

Each property is stated so a test can check it. "Validates" lists the criteria it supports.

| # | Property | Validates |
| --- | --- | --- |
| P1 | For any successful `commit_assignment`, `experiments` has not committed, rolled back or closed the joined `Session`. Until the caller's `COMMIT` is processed, a new session sees `frozen_at` and `definition_ref` unchanged. After a confirmed rollback (a completed `ROLLBACK`, or a `COMMIT` that the database answers with a rollback), a new session sees them null (or unchanged if already frozen) and the assignment as before. After the caller's commit, the freeze and the assignment are visible together. When the `COMMIT` outcome is unknown because the connection was lost, the freeze and the assignment are still both visible or both absent, and no rollback is assumed: the caller reports the unknown outcome, and a repeated `commit_assignment` of the same path on a frozen experiment returns the same `definition_ref`. Whether `participants` may repeat the assignment is its own precondition check (`expected_path_id`, lock state, Spec 02 criterion 6.12), not a property of the commit | 4.3, 4.4, 4.17 |
| P2 | Once `frozen_at` is set it is never cleared, and `definition_ref` never changes. No service function unfreezes | 4.12, 11.5 |
| P3 | For any frozen experiment and any definition-editing function or route (those that pass through the authoring gateway), the result is `ExperimentFrozen` and no definition row, `revision` or `updated_at` changes. Every definition-editing function passes through the gateway. The property does not cover the assignment commit, the check, the preview or reads, which stay available on a frozen experiment | 3.1, 4.6, 4.9, 4.11 |
| P4 | Reads under a reference return identical results before and after further commits, failed edits and failed commits | 4.5, 4.8, 11.3, 11.5 |
| P5 | For any non-frozen experiment, a successful `commit_assignment` implies that the supplied confirmation equals the confirmation at that moment. If any entity changed between the preview and the commit, the commit freezes nothing and is rejected. The rejection follows the contract order: `PathNotFound` or `PathNotInExperiment` first, then `PathNotAssignable`, and only when those checks pass `ConfirmationRequired` (none supplied) or `ConfirmationStale` (different). A change that also makes the path not assignable therefore yields `PathNotAssignable`, not `ConfirmationStale` | 4.2, 4.13, 4.14, 18.4, E23 |
| P6 | The freeze does not change `revision` and therefore does not change the confirmation. A confirmation read before a concurrent freeze of identical content is accepted afterwards. A preview that is retried because a freeze happened during its read reports `frozen` true and the same confirmation string as before | 4.15, 4.17, E24 |
| P7 | For any path snapshot, `assignable` is true if and only if the validation report is empty. The assignment preview reports the same issues as the researcher report, and both are computed from one accepted snapshot of the read algorithm, so concurrent authoring commits never add or hide an issue | 10.3, 18.5 |
| P8 | The returned reason code is the issue code that ranks first in the fixed precedence. Repeated evaluation of the same stored state returns the same code | 9.4, 9.10 |
| P9 | `check_path_assignable`, `get_assignment_preview` and all reads change no stored data | 9.14, 18.3 |
| P10 | After any successful path save, positions are exactly 1..n, `activity_id` values of kept activities are unchanged, and no `activity_id` occurs in two paths. After a failed save the path is as before | 8.5 to 8.7, 17.2 |
| P11 | Every activity's variant and condition belong to the path's experiment, enforced by the database. A crafted request that violates this persists nothing | 8.8, E10 |
| P12 | Names are unique within their scope after trimming and case folding, and the same variant name is allowed in two tasks | 5.5, 6.9, 6.10, 8.2 |
| P13 | Content valid under its model survives a write and a read unchanged, including Hebrew, markup characters, line breaks and text of exactly the maximum length. Text over the maximum is rejected | 6.6, 17.1, E14 |
| P14 | A draft with missing required content is accepted and reported incomplete. Content with the wrong shape is rejected. A `mobile_plan` variant always has exactly two offers | 1.2, 6.8, 6.11 |
| P15 | A variant's content and DTO contain no condition information. `ai_access_allowed` derives only from the activity's condition | 6.5, 7.2, 13.2 |
| P16 | `task_type` cannot change after creation, and variant content must match its task's type | 5.4 (proposed) |
| P17 | Concurrent edit and commit on one experiment produce one outcome, and content read under the issued reference equals the content evaluated at the commit | 4.10, E7 |
| P18 | A reference, path or variant that does not belong together raises a named not-found error and is never returned as an empty success | 11.4, 12.5, 13.3, E12 |
| P19 | `experiments` imports no other module and touches only its own tables | 15.1 to 15.3 |
| P20 | After `create_experiment`, the experiment has exactly two conditions, one with key `ai` and `ai_access_allowed` true and one with key `no_ai` and false. No authoring function inserts, edits or removes a condition. The database rejects a third key and a flag that contradicts its key. A loaded snapshot without both conditions raises `StoredDefinitionInvalid` | 7.1, 7.2 |
| P21 | A researcher route answers with success only after its transaction committed. If the commit fails, the answer is an error and the stored state is unchanged | 3.2, 17.2 |
| P22 | Every multi-query read of a mutable definition (assignment preview, researcher detail, `check_path_assignable`) returns data from one accepted snapshot: the pair (`revision`, `frozen_at`) read before the loads equals the pair read after them, and every field of the result, including the experiment name read by that first statement, derives from that snapshot. A commit of content between the queries, or a freeze with an unchanged `revision`, discards the attempt. After three discarded attempts the read raises `ExperimentBusy` and returns no data. Cached ORM state never affects the result. Statements per attempt are constant in the number of paths. A missing experiment or path still raises its not-found error | 4.14, 10.3, 18.1, 18.4, 18.5 |
| P23 | Reads under a `definition_ref` take no row lock and write nothing. A failure of `get_execution_path` or `get_task_variant_content` after an acknowledged assignment lock therefore cannot change or release that lock, and a retry returns the same result | 4.8, 12.5 |

## Error handling

Domain exceptions are defined in `errors.py` and mapped by the router. Cross-module callers receive the exception itself. The response shape follows `tech.md`: FastAPI `detail`, with 422 in the standard list shape.

| Error | Raised when | HTTP for researcher routes | Notes |
| --- | --- | --- | --- |
| Validation Error | Blank or duplicate name, text over limit, content shape, reference to another experiment, wrong `task_type` | 422, standard list shape, `type` carries a stable code such as `duplicate_name` | Names the field. Nothing persisted |
| `ExperimentFrozen` (Read-Only Rejection) | Any definition edit of a frozen experiment | 409, `detail.code = EXPERIMENT_FROZEN` | Checked before service-level validation. Not raised by the commit, which is idempotent on a frozen experiment |
| `EditConflict` | `version` differs from the stored row | 409, `EDIT_CONFLICT` | Optional guard. The form keeps its input |
| `ExperimentBusy` | Lock timeout, or a definition read that did not reach a consistent snapshot in three attempts (U-21) | 409, `EXPERIMENT_BUSY` | Retryable. Never carries partial data. Cross-module callers of the preview and the check receive the exception itself |
| `ExperimentNotFound`, `TaskNotFound`, `PathNotFound`, `TaskVariantNotFound` | Unknown id | 404, `detail.code` is `EXPERIMENT_NOT_FOUND`, `TASK_NOT_FOUND`, `PATH_NOT_FOUND` or `TASK_VARIANT_NOT_FOUND` | Never an empty success |
| `StoredDefinitionInvalid` | A loaded experiment lacks one of its two conditions | 500, generic | Logged with ids only. Indicates a bug or manual SQL |
| `DefinitionRefNotFound` | Reference does not match the entity | Not exposed over HTTP | Cross-module only |
| `PathNotInExperiment`, `PathNotAssignable(reason)`, `ConfirmationRequired`, `ConfirmationStale` | Commit failures | Not exposed over HTTP | `participants` maps them for its UI. Nothing is frozen |
| `StoredContentInvalid` | Stored content fails its model on read | 500, generic | Logged with ids only. Not a contract error name (`experiment-definition-access.md`, failure cases) |

Other rules:

- Logs contain ids, codes and counts. They never contain names, instructions, scenario or any variant content (criterion 17.4).
- Request validation uses the standard FastAPI 422 list shape. Every other domain error uses one shape, `detail` as an object with a stable upper-snake-case `code`. The codes are a closed set defined next to the exceptions in `errors.py`, and one table maps exception, HTTP status and code. A test checks that every exception class has exactly one mapping. The shared API layer decodes both shapes in one place (U-12).
- A failed researcher request rolls back its transaction. A request whose commit fails returns an error and never a success.

## Testing strategy

Tests follow `tech.md`: pytest, real PostgreSQL, injectable clock, no live LLM, no SQLite. No new test dependency is introduced. Randomized checks use parametrized tables or the standard library. Adding Hypothesis would need approval.

### Unit tests (`tests/unit/experiments/`)

- `path_rules`: every rule, every precedence pair, multiple issues, and the equivalence in P7 over a generated grid of snapshots. R2 on hand-built snapshots.
- `task_types`: completeness for both types, missing-field keys, Hebrew and whitespace-only values, length boundaries (max accepted, max plus one rejected), exactly two offers, blank country entries, unknown keys. For `mobile_plan`, one test per required field (instructions, scenario, and each offer's company, plan name, price, allowance and plan details, in both offers) shows that removing it makes the variant incomplete, and that an incomplete draft is still accepted for saving.
- Name normalization: case, surrounding whitespace, Unicode normalization.
- Confirmation: changes with `revision`, is stable across the freeze.
- Static check for P19: no import of another module.

### Integration tests (`tests/integration/experiments/`, real PostgreSQL)

- Create experiment: two conditions exist, list empty before and one after.
- Every definition-editing route and `authoring` function rejects on a frozen experiment with no change (P3). The test iterates the router's mutating routes so a new route cannot be forgotten. The same test asserts that check, preview, reads and a repeated commit still work on a frozen experiment.
- Commit transaction boundary (P1), run with a harness that stands for the `participants` transaction and checks every outcome from a new session: after `commit_assignment` and before the harness commits, the experiment is not frozen; after the harness commits, freeze and assignment row are both visible; a forced error in the assignment write, and a rollback reported by the database at `COMMIT` (a deferred constraint violation of the harness table), each give a confirmed rollback and leave the experiment not frozen with a null `definition_ref` and no assignment row; the same two failures on an already frozen experiment leave it frozen with the same reference; a lost connection at `COMMIT` is tested twice, once with the backend terminated before it processes `COMMIT` and once with a wrapper that lets `COMMIT` run on the server and then raises a connection error before the answer. Both report the unknown outcome and not "not saved", and the new session sees the freeze and the assignment row together in the second case and neither in the first, never only one. An assignment retry that carries the same `expected_path_id` then ends committed in both cases, with one assignment row and one `definition_ref`. Further cases, after the unknown outcome and before the retry: a competing reassignment by another session makes the retry fail with `ASSIGNMENT_CHANGED` and leaves the other path and its reference; a competing lock makes it fail with `ASSIGNMENT_LOCKED` and leaves the locked values; an unassignment makes it fail with `ASSIGNMENT_CHANGED` unless the precondition states unassigned; and a creation replay with the same request identifier returns the existing participant and calls no `commit_assignment` (counted with a wrapper); a wrapper around the `Session` records that `experiments` never called `commit`, `rollback` or `close`. A separately committed participant row from before the call survives each failure.
- Commit rollback (P1), idempotent repeat, wrong experiment, not assignable with each reason code, missing and stale confirmation, frozen-with-supplied-equal and frozen-with-supplied-different confirmation.
- Concurrency (P17, P5): two sessions in threads with a barrier. Edit versus commit, two commits, two edits of the same path with `version`. Asserts one consistent outcome.
- Consistent reads (P22, P6, P7, P23), deterministic, on real PostgreSQL with two or more separate `Session` objects on separate connections and no sleeps. The test pauses the reading session between two of its statements. A test-only SQLAlchemy `after_cursor_execute` listener recognizes the algorithm's statements by an execution option that names the step (for example `read_step`), sets an event, and waits for a second event with a timeout so a failure cannot hang. The writer runs on the test thread while the reader is paused, and each case asserts the attempt counter that the algorithm exposes for tests. The cases:
  - **Variant and activity committed together.** Pause the reader after the variants load. The writer commits, through the real authoring gateway, a new variant and a change of an activity to that variant. The reader resumes, discards attempt 1 and returns data where no path has `REFERENCE_INVALID`. The researcher detail contains the new variant and the changed activity. The preview has the same issues and `confirmation` equal to `<id>:<new revision>`. Run the same case with the pause after the paths load and after the activities load, and for the detail, the preview and `check_path_assignable`.
  - **Freeze with an unchanged `revision`.** Take a preview as a baseline. Pause a second preview after the conditions load, run the real `commit_assignment` from a harness transaction and commit it. The second preview retries once, returns `frozen` true, and its `confirmation` string equals the baseline. A third case freezes before the first pair read and expects no retry.
  - **Stale ORM state.** The reader session first loads the experiment, a variant and an activity as ORM entities, and the writer commits a rename and an activity change. A read in the same session returns the new values on attempt 1. Then repeat with a pause that forces attempt 2, and assert that attempt 2 contains none of the values of attempt 1 and none of the cached entities.
  - **Exhausted retries.** The writer commits an edit during each of the three attempts. The call raises `ExperimentBusy`, returns no DTO, and no issue or confirmation is observable. At most 21 statements ran. The route for the detail answers 409 `EXPERIMENT_BUSY` with no partial body, and the same call succeeds after the writer stops.
  - **Missing resources.** An unknown experiment raises `ExperimentNotFound` on attempt 1 with no retry, and an unknown path raises `PathNotFound`, also while a writer is active.
  - **Experiment name in the snapshot.** Pause the reader after the first experiment-row read. The writer renames the experiment through the gateway and commits. The reader discards attempt 1, and the detail returns the new name together with the new `revision`, so it never shows the old name with the new content or the reverse. A second case pauses after the loads and expects the same.
  - **Statement count.** One uncontended attempt runs exactly seven statements for a definition with 1 path and for one with 50 paths with many activities, and the detail with its `name` and `updated_at` runs no additional statement.
  - **Deterministic order.** Two paths with equal `created_at` appear in `id` order in every preview, and repeated previews of an unchanged definition are identical.
  - **Locked passes.** The commit and the path save take one pass under the row lock. A writer started during the pass waits for the lock and does not commit before the pass ends.
  - Spec 02 DD-2 relies on this group as its integration check against the real module.
- Path save: add, remove, reorder with the deferrable constraint, kept `activity_id`, failure part way, cross-experiment reference rejected by service and by direct SQL (composite foreign key).
- Uniqueness races on names through the constraint.
- Reads under a reference: execution path order, variant content for both types, labels with unknown ids, a reference of another experiment.
- Content round trip for both types, with Hebrew, markup characters and line breaks (P13).
- Contract tests: service functions return DTOs and no ORM objects. Preview, check and reads leave `revision` and `updated_at` unchanged.
- Migration: applies cleanly, one Alembic head.

### Frontend (Vitest and React Testing Library, only where logic warrants)

- Activity list helpers: move up and down, remove, dependent variant filtering, clearing the variant when the task changes.
- Country text parsing and counting.
- Comparison matrix derivation (if built).
- Error mapper: 422 locations and domain codes to Hebrew messages.
- Unsaved-changes guard on dirty and clean forms.
- Shell refresh: with loader data for an editable experiment rendered, a revalidation that returns a frozen experiment changes the header status and turns the editors read-only without clearing unsaved text.
- Mobile-plan form: required-field markers follow `missing_fields`, and the countries text area parses one entry per line.

### Manual checklist items (for the V1 demo checklist)

- Create an experiment, a mobile-plan task and two variants, two paths, and see the header count change.
- Fix every reason code from the report. Reorder by keyboard only.
- Assign through Spec 02, see the freeze, then confirm that a second open tab is rejected with the Hebrew read-only message and keeps its input.
- Screen reader and 200 percent zoom pass on the path editor and the mobile-plan form. Contrast check of the status chip and toggle buttons.
- Confirm that content text can be selected and copied, and that no copy or transfer control exists.
- After assigning in the Participants tab, confirm that the header changes to read-only without a manual reload and that the editors lose their editing controls.

### Regression tests

Each item pins one correction of this review and stays in the suite.

| Correction | Test |
| --- | --- |
| The freeze does not change `revision` | Read `revision` and the confirmation, run a successful commit, assert both are unchanged. Then assert a preview taken before the commit is accepted by a repeated commit |
| Authoring gateway differs from the commit | A commit on a frozen experiment succeeds idempotently, while every authoring function on the same experiment raises `ExperimentFrozen` |
| P3 covers edits only | The frozen-experiment test lists the operations expected to keep working (check, preview, reads, repeated commit) and fails if any of them raises `ExperimentFrozen` |
| P5 respects rejection precedence | Take a preview, then edit so the path loses its condition selection. The commit must raise `PathNotAssignable(ACTIVITY_CONDITION_NOT_SELECTED)`, not `ConfirmationStale`. Repeat with a wrong experiment (`PathNotInExperiment`) and with an unknown path (`PathNotFound`). With an assignable path and a stale confirmation, expect `ConfirmationStale`, and with none supplied expect `ConfirmationRequired`. On a frozen experiment, a different confirmation raises `ConfirmationStale` and writes nothing, a missing or equal one returns the existing reference, and a broken path still raises `PathNotAssignable` first |
| `evaluate_path` runs in memory | A unit test passes a snapshot built by hand, with no session available, and gets the issues. An integration test counts statements for a detail request with many paths and asserts the count does not grow with the number of paths |
| Success only after commit | Make the commit raise inside a route test (a session that fails on commit). Assert the response is an error and that a new session sees the old data (P21) |
| Exactly two conditions | After `create_experiment` assert both rows and their flags. Insert a third key, a duplicate key and a mismatched flag with raw SQL and assert the database rejects each. Delete one condition with raw SQL, then assert the loader raises `StoredDefinitionInvalid`. Assert no authoring function writes `conditions` |
| No country search | Static check that the stored content model has no search or filter field, and that `extra="forbid"` rejects one. The presentation itself is Spec 03's test |
| Shell refresh after assignment | The frontend test in the previous list, plus the manual checklist item |
| Mobile completeness (U-6) | The per-field tests in the unit list. A path using a variant with a missing offer plan-details field reports `VARIANT_CONTENT_INCOMPLETE` for that activity and is not assignable |
| Preview carries `path_name` | The preview lists every path with its current name. After a rename the confirmation changes and the old one is stale |
| Spurious `REFERENCE_INVALID` from a torn read (PR #11, Codex) | The "variant and activity committed together" case of the consistent-reads group. It fails on a loader that runs its queries once without the pair check |
| A freeze during the read is invisible to a `revision` check (PR #11, Yehli) | The "freeze with an unchanged `revision`" case. It fails on a loader that compares only `revision` |
| Stale identity map on a read or a retry | The "stale ORM state" case |
| Assignment failure after an accepted commit leaves a freeze (PR #11, U-2) | The commit-transaction-boundary test, with a new session verifying the confirmed rollbacks and both lost-connection cases (unknown outcome, freeze and assignment never split, a retry under `expected_path_id` converges, and never overwrites a competing reassignment or lock) on a not frozen and on a frozen experiment |

### Tests proposed for Specs 02 and 03

These tests are proposals. Specs 02 and 03 are not edited here, and their leads decide where each one belongs. Spec 02 already lists the first two items in its own wording (assignment failure after the commit, and a lock undone by a Runtime failure), so only the gaps are noted.

| Spec | Proposed test | Why |
| --- | --- | --- |
| 02 | The assignment write calls the real `commit_assignment` with its own `Session`, takes the participant row lock before the experiment row lock, and a failure in its write or a database-reported rollback at `COMMIT` leaves the previous assignment and the freeze state as before, checked from a new session. A lost connection at `COMMIT` returns `ASSIGNMENT_NOT_CONFIRMED`, never "not saved", leaves the freeze and the assignment both stored or both absent, and a retry that carries the same `expected_path_id` converges to one assignment, while an intervening reassignment, unassignment or lock makes the retry fail with `ASSIGNMENT_CHANGED` or `ASSIGNMENT_LOCKED` without overwriting it. A replayed creation request is not a retry of the assignment | Spec 01 P1 and the boundary table. Participants owns the boundary |
| 02 | `lock_assignment` opens its own `Session` and commits before it returns. A caller that rolls back its own session afterwards cannot undo the lock, checked from a new session. A repeat returns the same values and the same lock time | Criteria 11.2, 11.9, 11.11. The call takes no caller session |
| 02 | A separately committed participant creation survives a failed assignment | Boundary table, Spec 02 criterion 1.8 |
| 03 | Runtime has executed no write and holds no row lock when it calls `lock_assignment`, checked with a statement listener on its session | The lock must not wait on, or be blocked by, Runtime's own rows |
| 03 | `get_execution_path` fails after a successful lock: the call returns the error, no participation or activity row exists, a new session sees the assignment locked, and a retry returns the same locked values and then succeeds | Criterion 1.7, Spec 02 criterion 11.11 |
| 03 | Runtime uses only the values returned by the lock to fetch the path, and opens its local write transaction only after the fetch | Criteria 1.4, 1.5 |

## Requirement traceability

| Requirement | Design elements |
| --- | --- |
| 1 Creation and drafts | `authoring.create_experiment`, two conditions created in the same transaction, name validation, drafts valid and incomplete (P14) |
| 2 Listing and viewing | `GET /experiments`, `GET /experiments/{id}` with reports and summary |
| 3 Editing before freeze | Write gateway, P3. Edits that break assignability are accepted |
| 4 Commit and freeze | Freeze and concurrency, `frozen_at`, the joined assignment transaction and "Transaction boundaries per operation", P1 to P6, P17 |
| 5 Tasks | `tasks` table, `task_type` (proposed), name uniqueness |
| 6 Variants | `task_variants`, `content` JSONB, registry, completeness |
| 7 Conditions | `conditions` table, `ai_access_allowed`, no AI Interaction import |
| 8 Paths | `execution_paths`, `activities`, replace-style path save, deferrable position constraint, composite foreign keys |
| 9 Assignability | `path_rules`, `check_path_assignable` |
| 10 Validation report | Same rules, report on every path in the detail, built from one accepted snapshot (P7, P22) |
| 11 Definition reference | Nullable unique `definition_ref` set at the freeze |
| 12 Execution path access | `get_execution_path` |
| 13 Variant content access | `get_task_variant_content` with typed union |
| 14 Labels | `get_definition_labels` |
| 15 Module boundary | Layout, `service.py` as the only interface, P19 |
| 16 Researcher interface | Frontend structure and behavior, Hebrew messages, keyboard ordering, read-only mode, plain text rendering |
| 17 Data handling | Pydantic limits, atomic path save, injectable clock, logging rule, `seed.py` |
| 18 Assignment preview | `get_assignment_preview`, consistent read algorithm over (`revision`, `frozen_at`), confirmation from the `revision` of the accepted snapshot (P6, P22) |

Edge cases E1 to E25 map to tests as in the testing section. E6 (stale tab) is P3, E7 is P17, E10 is P11, E14 is P13, E23 is P5 and E24 is P6.

## Cross-spec dependencies and impacts

### Contracts

Requested changes are listed here for disclosure. No contract file is edited by this design.

| Contract | Needed change or confirmation | Approval |
| --- | --- | --- |
| `experiment-definition-access` | `get_task_variant_content` output: `instructions`, optional `scenario`, and a typed `content` union with `task_type` and `schema_version`. `VARIANT_CONTENT_INCOMPLETE` means the type's completeness rule (U-6). Mechanism for `definition_ref` (open decision 1, U-1). Preview as a separate function that also returns `path_name` per path in a deterministic order (open decision 5, U-4). The preview, its `frozen` flag, `confirmation`, names and issues are one consistent snapshot, and the preview and the check may raise a retryable `ExperimentBusy` (U-21). Add the `Session` argument convention for the functions of `experiments`. Close open decision 3 on shape | Joint (Maor and Yehli). Mandatory peer review |
| `shared-conventions` | Open decision 2, stated per operation (U-2): the assignment write is a short `participants` transaction that calls `commit_assignment` with its `Session`, and `commit_assignment` never commits, rolls back or closes it. `lock_assignment` commits its own short transaction in a separate `Session` before it returns, and its caller holds no local row lock. Functions of `experiments` take the caller's `Session`. No rule of the form "the caller owns the transaction" or "the data owner owns the transaction". Decision 4 names both cross-module writes. Open decision 1: identifier type (U-16) | Joint. Needed before the shared foundation |
| `participant-entry-and-assignment` | Confirm that the assignment write is one short `participants` transaction that calls the commit inside it, never swallows a rejection and acknowledges only after its commit. Confirm that `lock_assignment` takes no caller session, commits before it returns, stays locked after a later Runtime failure and is idempotent. Confirm that `participants` uses `path_name` and the order from the preview | Joint |
| `runtime-activity-context`, `runtime-results-access`, `ai-interaction-records-access` | No change from this design | None |

After approval of Design, the lead of each affected spec reviews against the changed contracts and a developer records state through the documented script. This design does not record anything, and under `contracts/README.md` rule 5 the contract PR does not edit other specs' state files.

### Other specs

| Spec | Dependency or effect |
| --- | --- |
| 02 Participants | Calls preview, check, commit and labels. Owns the short assignment transaction and passes its `Session` to the preview, the check and the commit. Takes the freeze warning from one preview only, and maps `ExperimentBusy` to a retryable message. Owns the separate short transaction of `lock_assignment`. Exports the `participants` tab route and revalidates the shell after a successful assignment (U-13). Needs the researcher route area and UUID identifier assumption. Takes path names from the preview, so its dependency on labels for the assignment dialog falls away (U-4) |
| 03 Runtime | Holds no local row lock when it calls `lock_assignment`, uses only the returned locked assignment to call `get_execution_path`, and starts its own local write transaction after that. A failed path retrieval starts nothing and leaves the assignment locked. Consumes the typed content union and must present each task type. Owns the mobile-plan presentation component and the task-type to component mapping (U-8). Criteria 5.1, 5.2, 10.3 and D2 are affected. Needs requirements for: fixed four-tab structure with fixed Hebrew labels, a scrollable countries list without search, no tab-navigation tracking, text selectable and copyable, accessible tabs in RTL, same layout in all conditions, stored offer order preserved. Behavior for an empty tab (U-9) |
| 04 AI Interaction | No dependency. Task content must not flow to AI Interaction by any automatic path. Recorded interaction follows Spec 04 as written: an Interaction Record is a persisted chat message, and assigned access is separate from recorded use |
| 05 Monitoring | Uses labels. Its need for `get_execution_path` is open (XD-3). Exports the `monitoring` tab route. Task type does not matter to it |

### Research notes

- Concrete task content belongs to approved research documents. This design contains only a type structure and fictional seed data. Real stimulus content needs research approval before use.
- Copying or pasting text is not recorded as AI use. Under Specs 04 and 05, recorded use means the persisted chat messages of Interaction Records, kept separate from assigned access. If a participant sends a message in an AI-allowed activity, that message is recorded like any other, and the system makes no distinction between typed and pasted text. This design adds no clipboard, paste or copy detection and no field for it. The protocol owners should know that the system cannot show whether offer text was copied.
- Not tracking tab navigation means the system cannot show which details a participant read. This is consistent with Spec 03 criterion 3.19, which treats `started_at` as presentation, not as evidence of viewing.

## Proposed requirement changes

These are proposals for the requirements document. None is applied here. Each needs the review the owning process requires, and the first group depends on the assumption AS-1.

| # | Change | Affects |
| --- | --- | --- |
| RC-1 | Add `task_type` to Task. V1 values `plain_text` and `mobile_plan`. Immutable after creation | Glossary, Requirement 5, D4 |
| RC-2 | Restate Variant Content as common fields plus type-specific content | Glossary, 6.1, 6.6, 6.7, D4 |
| RC-3 | Define completeness per task type. For `mobile_plan`: instructions, scenario, exactly two offers, each with company, plan name, price, data allowance and plan details. Same reason code. Incomplete drafts stay savable | Glossary "Draft", 6.8, 6.11, 9.9, 13.5, E3, E22 |
| RC-4 | Return a typed content union from `get_task_variant_content` | 13.1, 13.5 |
| RC-5 | Define the mobile-plan content structure and its limits | New criteria in Requirement 6 |
| RC-6 | Clarify that 5.6 allows a task type that fixes structure but not content | 5.6 |
| RC-7 | Researcher interface requirements: URL-addressable tabs, persistent header with counts, dedicated mobile-plan form, dependent selections, AI toggles, keyboard ordering, inline report, explicit saving, discard warning | 16 |
| RC-8 | Optimistic edit conflict (`EDIT_CONFLICT`) | New criterion in Requirement 3 |
| RC-9 | Path duplication within a non-frozen experiment | New criterion in Requirement 8 |
| RC-10 | Read-only path comparison matrix | New criterion in Requirement 16 |
| RC-11 | Mark `source_materials` as a `plain_text` field in the contract-facing criteria | 13.5 |
| RC-12 | Add `path_name` to each path of the Assignment Preview | 18.1 |
| RC-13 | Add a criterion that the Researcher Interface refreshes the experiment's editability status and counts after a successful assignment (a proposed additional requirement), and state that conditions are created together with the experiment and never edited | New criterion in Requirement 16 (existing 16.8 covers only the read-only display of a Frozen Experiment), 7.1 |

## Delivery tiers and cut order

The prototype date is 24 December 2026 and the demonstration is 7 January 2027 (`docs/release-scope.md`). The repository dates show little time left, so the tiers matter. `release-scope.md` says that the minimum working path comes before optional Full V1 items. Minimum V1 stays the official fallback. The interactive mobile-plan task (configurable offers, interactive details, polished presentation) is a mandatory Full V1 deliverable, decided by Maor as a working engineering decision and recorded in `docs/release-scope.md`. The mocked chat and its history are also committed, and they keep priority under time pressure.

| Tier | Content | If time runs out |
| --- | --- | --- |
| P0, Minimum V1 spine | Tables and constraints (including the two-condition guarantee), authoring gateway, assignment commit, path rules, check, preview with `path_name`, reads under a reference, labels, researcher CRUD for experiments, tasks, variants with `plain_text`, paths and activities, keyboard-operable ordering and the Hebrew validation report (criteria 16.3, 16.4), server errors, basic Hebrew screens, shell loader with header status and revalidation, URL tabs, seed | Not cut. This is the official Minimum V1 fallback and does not depend on `mobile_plan` |
| P1, mandatory Full V1 | `mobile_plan` content model, registry entry, `missing_fields`, the interactive mobile-plan authoring form, dependent task and variant selects, AI toggles, header counts, dirty-form guard, mobile seed content | The task itself is not cut. Under time pressure the chat and history of Specs 03 to 05 keep priority, and refinements of the form (header counts, dirty-form guard, visual polish) are trimmed first. An unfinished task is reported as a gap in the demo checklist, and the P0 path with `plain_text` variants stays the working fallback. The `task_type` column and the content seam stay, so nothing is redone later. Unfinished P1 code must not break the `plain_text` path, so the registry isolates the types |
| P2, optional enhancements | Path duplication, comparison matrix, optimistic `version` guard | Start only after P1 is complete. Cut in the order: matrix, version guard, duplication |

## Shared decisions

Each decision below is a Maor-approved recommendation. Its status line says whether the Agreed contracts of 2026-12-22 carry it. A decision that no contract carries stays pending joint approval with Yehli. U-2 was revised and U-21 was added after the PR #11 review. Owners follow the spec table of `docs/release-scope.md`. "Peer review" is the mandatory review of `development-workflow.md`.

### U-1. Definition reference mechanism

- **Problem:** Consumers need an opaque reference under which reads never change. `research-guardrails.md` leaves the mechanism to design (Spec 01 D13, contract open decision 1).
- **Alternatives:** (a) nullable unique `definition_ref` on `experiments`, generated at the freeze, no history; (b) the same column generated at creation; (c) immutable definition versions in a new table, one per freeze or edit; (d) content hash as the reference.
- **Recommendation:** (a).
- **Rationale:** Freeze is whole-experiment and never reversed, so one reference per experiment identifies exactly the definition participants experienced. Option (b) gives a reference that resolves before the definition is final. Option (c) adds a history no V1 requirement needs. Option (d) changes with any edit, which the freeze makes unnecessary, and ties the reference to a serialization format. A V2 version table can sit behind the same opaque field.
- **Affects:** Contract `experiment-definition-access` (open decision 1, `definition_ref` invariants). Specs 02, 03 and 05 only store and pass the value.
- **Owners:** Maor (Spec 01). Yehli reviews as consumer.
- **Approval status:** Carried by the Agreed `experiment-definition-access.md` (open decision 1, resolved 2026-12-22). The schema that implements it needs peer review in Spec 01, Batch 1.

### U-2. Explicit transaction boundary for each cross-module operation

- **Problem:** The freeze and the stored assignment must succeed or fail together (criteria 4.3, 4.4), and `experiments` may not call `participants`. The assignment lock that Runtime requests has the opposite need: it must stay effective when a later Runtime step fails (Spec 03 criterion 1.7, Spec 02 criteria 11.9 and 11.11). One rule for both would break one of them. A rule that the caller owns the transaction, or that the owner of the written data owns it, is also wrong for `commit_assignment`, which writes Experiments-owned data inside a Participants transaction.
- **Alternatives:** (a) fix the boundary per operation: the assignment write is a short `participants` transaction that calls `commit_assignment` with its `Session`, and `lock_assignment` commits its own short transaction in a separate `Session` before it returns; (b) one convention for all cross-module writes in which the caller's `Session` is shared, with the caller committing after the lock; (c) `experiments` opens its own transaction and `participants` compensates on failure; (d) `experiments` owns the transaction and calls back into `participants`; (e) an explicit unit-of-work object passed between modules.
- **Recommendation:** (a), as in the table "Transaction boundaries per operation".
- **Rationale:** (b) makes a research-integrity invariant depend on the discipline of every caller, and a Runtime rollback after a failed path read would undo the lock. (c) cannot unfreeze, which breaks criteria 4.4 and 4.12. (d) reverses the allowed dependency direction. (e) adds an abstraction over the one thing SQLAlchemy already provides. With (a) the row lock held by the commit also serializes concurrent edits (criterion 4.10), and the lock is durable before Runtime reads the path.
- **Affects:** `shared-conventions` (open decision 2, decision 4), `participant-entry-and-assignment`, `experiment-definition-access`. Spec 02 (assignment write, and the lock that takes no caller session, DD-1) and Spec 03 (the call site of `lock_assignment`, criterion 1.7). Spec 01.
- **Constraints to record:** For the assignment write: `participants` locks the participant row, then calls `commit_assignment` with its `Session`. `experiments` never commits, rolls back or closes that `Session`. `participants` never swallows a rejection, acknowledges only after its commit returned, reports "not saved" only after a confirmed rollback, reports an unknown `COMMIT` outcome (lost connection, no answer) as `ASSIGNMENT_NOT_CONFIRMED` without assuming rollback, and keeps any separately committed participant creation. For the lock: `participants` uses a separate short `Session` and commits before it returns. Runtime holds no local row lock when it calls it, uses only the returned locked assignment to fetch the path, and then starts its own local write transaction. A path retrieval failure starts nothing, leaves the assignment locked and permits an idempotent retry with the same values. The lock is not evidence that an activity started.
- **Owners:** Maor and Yehli.
- **Approval status:** Carried by the Agreed `shared-conventions.md`, decision 9 (2026-12-22). The implementation needs mandatory peer review.

### U-21. Consistent read of a mutable definition and its exhaustion error

- **Problem:** The preview, the researcher detail and the check run several queries under READ COMMITTED, so concurrent authoring can commit between them (PR #11, Codex and Yehli). A `revision` check alone does not see a freeze, which leaves `revision` unchanged (Spec 02 DD-2).
- **Alternatives:** (a) verify the pair (`revision`, `frozen_at`) before and after the loads, discard the attempt on a mismatch and retry up to three times; (b) read the experiment row with a shared lock first, so that edits and commits wait for every preview; (c) a separate snapshot counter that edits and the freeze both increase; (d) run reads under REPEATABLE READ.
- **Recommendation:** (a), and on exhaustion the retryable `ExperimentBusy`.
- **Rationale:** (a) needs no lock, no new column and no change of isolation, and it is sound because content only moves forward with `revision` and the freeze is one-way. (b) makes every read block researcher saves and the commit. (c) adds a column that must be bumped by two writers. (d) cannot be set inside the caller's started transaction. Reusing `ExperimentBusy` keeps the closed set of error codes (U-12) and the "try again" behavior of the lock timeout, at the cost that a read operation now raises it.
- **Affects:** Contract `experiment-definition-access` (failure cases of the preview and the check gain `ExperimentBusy`). Spec 02 (maps it to a retryable message, and takes the warning from the preview only). Researcher detail route (409 `EXPERIMENT_BUSY`). The exception name is settled by the Agreed contract. The HTTP status of the researcher detail route is a local choice.
- **Owners:** Maor (Specs 01 and 02), Yehli reviews.
- **Approval status:** The Agreed `experiment-definition-access.md` carries `ExperimentBusy` for the preview and the check (2026-12-22). The retry algorithm (a) is an implementation decision of this spec (`shared-conventions.md`, decision 11) and needs mandatory peer review in Batch 4.

### U-4. Path name in the assignment preview

- **Problem:** Spec 02's assignment dialog needs path names next to the issues and the confirmation. Names that come from a separate labels call are read at a different moment than the confirmation.
- **Alternatives:** (a) include `path_name` for each path in `get_assignment_preview`; (b) keep the preview to ids and call `get_definition_labels`; (c) return the full researcher detail.
- **Recommendation:** (a).
- **Rationale:** One read gives names, issues and confirmation from one snapshot. A rename between two calls would show a name the researcher did not confirm, and a rename changes `revision` anyway. (c) exposes more than the consumer needs. The cost is one added field on the preview operation.
- **Affects:** Contract `experiment-definition-access` (preview output). Requirement 18.1 (RC-12). Spec 02 criteria that call labels for the dialog.
- **Owners:** Maor (Specs 01 and 02).
- **Approval status:** Carried by the Agreed `experiment-definition-access.md` (preview output, 2026-12-22).

### U-5. Typed JSONB content and `task_type`

- **Problem:** The agreed mobile-plan task needs structured content that the current plain-text shape cannot express.
- **Alternatives:** (a) `task_type` on Task, common columns for instructions and scenario, type-specific content as Pydantic-validated JSONB on the variant; (b) normalized tables for offers and tabs; (c) one long plain-text field with conventions; (d) task type on the variant.
- **Recommendation:** (a).
- **Rationale:** Nothing queries inside the content, so JSONB avoids a migration for each new type. A type on the task keeps variants of one task structurally comparable. (c) cannot validate or present a structured task. (b) multiplies tables and snapshot logic.
- **Affects:** Requirements glossary, 5.x, 6.x, 9.9, 13.x, 16.x, D4 (RC-1 to RC-6). Contract `get_task_variant_content`. Spec 03 criteria 5.1, 5.2, 10.3, D2.
- **Owners:** Maor, with Yehli.
- **Approval status:** The Agreed `experiment-definition-access.md` carries typed content keyed by `task_type` with a `schema_version` (2026-12-22). The field-level schema is an implementation decision of this spec, reviewed in Batch 9. The requirement edits follow the normal review. **Decided 2026-12-30 (DG-08): (a).**

### U-6. Completeness of a `mobile_plan` variant

- **Problem:** A variant with missing offer data would show a participant a half-empty stimulus. The reason code is the only server guard.
- **Alternatives:** (a) require instructions, scenario, exactly two offers, and in each offer company, plan name, price, allowance and plan details; keep the same reason code and save incomplete drafts; (b) require only instructions, as for `plain_text`; (c) require every field including all tabs; (d) add a new reason code.
- **Recommendation:** (a).
- **Rationale:** The required set is what a participant needs to compare two plans. Optional fields (marketing text, domestic browsing, clarifications, countries) can legitimately be empty. (b) allows a broken stimulus. (c) blocks legitimate designs. (d) changes the code set that Participants consumes. The cost is a wider meaning of `VARIANT_CONTENT_INCOMPLETE` and a required scenario, which conflicts with the optional scenario of the current text.
- **Affects:** Glossary "Draft", criteria 6.8, 6.11, 9.9, 13.5, E3, E22 (RC-3). Contract reason code semantics. Spec 02 eligibility, which sees more paths as not assignable.
- **Owners:** Maor and Yehli.
- **Approval status:** Carried at the interface level by the Agreed contract, which keeps `VARIANT_CONTENT_INCOMPLETE` and assigns the completeness rule of a `mobile_plan` variant to this spec, reviewed in Batch 9 (contract open decision 3). Adding a reason code would be a contract change. **Decided 2026-12-30 (DG-08): (a).** Marketing text, domestic browsing, clarifications and countries stay optional, and an incomplete variant can still be saved as a draft.

### U-7. Retain `plain_text`

- **Problem:** Whether the only V1 task type should be `mobile_plan`.
- **Alternatives:** (a) keep `plain_text` beside `mobile_plan`; (b) `mobile_plan` only.
- **Recommendation:** (a).
- **Rationale:** `plain_text` is the baseline of the current requirements and of Minimum V1, so it is the fallback if P1 slips. It keeps criterion 5.6 and the configurable principle meaningful and costs one small model.
- **Affects:** Same documents as U-5. Spec 03 must render both types.
- **Owners:** Maor.
- **Approval status:** Carried by the Agreed contract, which lists `plain_text` and `mobile_plan` (open decision 3).

### U-8. Runtime owns the presentation

- **Problem:** Where the participant presentation of a task type lives, and who owns it.
- **Alternatives:** (a) Spec 03 owns the component under `features/runtime`, and Spec 01 builds no participant preview; (b) a shared component under `shared/components` used by Runtime and a researcher preview; (c) Spec 01 owns the component.
- **Recommendation:** (a).
- **Rationale:** It matches the verbal agreement (Spec 03 owns presentation and execution) and keeps `shared/` for genuinely reused code. (b) is the right move only if a preview is built later. (c) puts participant behavior and its measurement rules in the wrong spec.
- **Affects:** Spec 03 (new presentation requirements). Spec 01 (no preview in V1).
- **Owners:** Yehli (Spec 03), Maor informed.
- **Approval status:** Maor-approved recommendation. Joint approval needed.

### U-12. Error shape

- **Problem:** The frontend error layer must decode every researcher error in one place.
- **Alternatives:** (a) standard FastAPI 422 for validation, and one object shape `detail.code` with a closed set of upper-snake-case codes for other domain errors; (b) a custom envelope for every error; (c) plain strings in `detail`.
- **Recommendation:** (a).
- **Rationale:** It follows `tech.md`, keeps field locations for forms, and gives the Hebrew message map stable keys. (b) breaks the standard shape. (c) cannot be mapped reliably.
- **Affects:** The shared API layer. Specs 02 and 05 should use the same codes style for their routes.
- **Owners:** Maor, with Yehli.
- **Approval status:** Maor-approved recommendation. Joint approval proposed in `docs/decisions.md`, DEC-001 (DG-04). It takes effect on merge under the verbal approval exception documented in PR #20.

### U-13. Shared shell, feature-owned routes and refresh

- **Problem:** Participants and Monitoring tabs sit inside the experiment shell, but features may not import each other, and a first assignment changes what the header and editors must show.
- **Alternatives:** (a) the shell route owns a router loader, features register child routes with tab metadata, and any feature calls `useRevalidator` after a state change; (b) each feature fetches its own copy of experiment state; (c) a global store or event bus; (d) a manual reload.
- **Recommendation:** (a).
- **Rationale:** One fetch, no cross-feature imports, no new library, and the refresh after assignment needs one line in Spec 02's UI. (b) shows stale status in the header. (c) adds infrastructure. (d) leaves the editors enabled on a frozen experiment until reload.
- **Affects:** Spec 02 UI (revalidate after assignment, `participants` route), Spec 05 UI (`monitoring` route), `app/` composition, researcher route area (XD-13).
- **Owners:** Maor, with Yehli informed.
- **Approval status:** Maor-approved recommendation. Joint approval proposed in `docs/decisions.md`, DEC-001 (DG-04). It takes effect on merge under the verbal approval exception documented in PR #20.

### U-16. Shared UUID alias

- **Problem:** Identifier type is open (`shared-conventions` open decision 1) and blocks models and migrations.
- **Alternatives:** (a) UUIDs behind one shared type alias; (b) integers; (c) UUIDs without an alias.
- **Recommendation:** (a).
- **Rationale:** UUIDs avoid enumerable ids and let the experiments module create ids before insert. The alias is the single place to change if the decision reverses. The location of the alias (a small module near `core`) is for the shared foundation to place.
- **Affects:** All specs and contracts that store or pass ids. The generated TypeScript types.
- **Owners:** Maor and Yehli.
- **Approval status:** Carried by the Agreed `shared-conventions.md`, open decision 1 (resolved 2026-12-22). The alias is built in the shared foundation (FND-1).

### U-20. Coordinated idempotent seed with a separate reset

- **Problem:** Requirement 17.6 needs synthetic examples, and `tech.md` asks for shared seed fixtures with separate seed and reset commands.
- **Alternatives:** (a) each module provides an idempotent seed function and one shared command runs them in a fixed order, with a separate reset that only touches dev and test databases; (b) one central seed script; (c) per-module scripts without coordination.
- **Recommendation:** (a).
- **Rationale:** Modules keep ownership of their data, and seeds of different modules can reference each other in a known order. Idempotence makes reruns safe. Only the `experiments` seed content (two conditions, one `mobile_plan` task with fictional variants, one small `plain_text` task, two counterbalanced paths) is designed here.
- **Affects:** All specs that seed data. The shared command does not exist yet.
- **Owners:** Maor and Yehli.
- **Approval status:** Maor-approved recommendation. Joint approval as shared infrastructure.

## Other open decisions

| ID | Decision | Recommendation | Owner | Approval needed |
| --- | --- | --- | --- | --- |
| U-3 | Confirmation mechanism | Experiment `revision` under a row lock. Content hash as fallback | Maor | Peer review. Contract wording stays opaque |
| U-9 | Empty tab and the countries list | Show the tab with one fixed neutral Hebrew line. Scrollable list, no search, no letter-range filter | Yehli, with research input | Research confirmation, since it is participant-visible |
| U-10 | Path duplication and comparison matrix (RC-9, RC-10) | P2 only, after P1. No publishing, balancing or lifecycle states | Maor | Requirements review by Maor. Yehli informed |
| U-11 | Optimistic `version` on tasks, variants and paths (RC-8) | P2, cut after the matrix | Maor | Peer review |
| U-14 | Hebrew display names of the two conditions | "עם גישה ל-AI" and "ללא גישה ל-AI". Researcher-facing only | Maor | Research wording confirmation |
| U-15 | Text length limits | Values in the content section. Adjust after the first realistic authoring | Maor | Peer review of the schema |
| U-17 | Path deletion before the freeze | Not in V1, in line with deferred deletions. Revisit if duplication creates clutter | Maor | Requirements review |
| U-18 | Lock timeout and handling of `EXPERIMENT_BUSY` | 5 seconds, retryable error | Maor | Peer review |
| U-19 | Whether the preview and the researcher detail share one DTO | Keep separate DTOs over the same snapshot, so the contract stays minimal | Maor | Peer review |

Decisions not reopened by this design: the first-assignment freeze, no unfreeze in V1, the chat ownership split and Minimum V1 as the fallback. The shared decisions above keep their U-numbers from the first version of this document.

## Remaining conflicts for cross-spec alignment

These stay unresolved until the owners approve the changes. Work that depends on them should not start before the approval.

| # | Conflict | Documents involved | Needed to resolve |
| --- | --- | --- | --- |
| C-1 | Structured, type-dependent content versus the plain-text Variant Content definition | Spec 01 glossary, 6.1, 6.6, 13.1, 13.5, 16.2, D4. Contract `get_task_variant_content`. Spec 03 D2 | Carried by the Agreed contract (2026-12-22) |
| C-2 | Scenario and plan details required for `mobile_plan` assignability versus "optional scenario never an issue" | Spec 01 6.8, 6.11, 9.9, E22, glossary "Draft". Contract reason code | Interface carried by the Agreed contract. The completeness rule is decided (U-6, DG-08, 2026-12-30). Batch 9 implements it |
| C-3 | A scenario-shaped task type versus criterion 5.6 and the configurable principle | Spec 01 5.6. `product.md` | Wording that allows a type fixing structure only (RC-6). PR disclosure |
| C-4 | Preview carries `path_name` in a deterministic order, and its content, issues, names, confirmation and frozen flag are one snapshot. Requirement 18.1 now says so (final alignment), and the preview and check raise `ExperimentBusy` in the Agreed contract | Requirement 18.1. Contract preview output and failure cases. Spec 02 criteria that use labels and DD-2 | Carried by the Agreed contract (2026-12-22) |
| C-5 | The transaction boundary differs by operation: the assignment write is a short `participants` transaction joined by `commit_assignment` and holding the experiment lock until its commit, and `lock_assignment` commits its own transaction before it returns. `shared-conventions.md` decision 9 (Agreed 2026-12-22) now states the boundary per operation, and `participant-entry-and-assignment.md` states that the lock commits its own transaction | `shared-conventions` open decision 2. `participant-entry-and-assignment` open decision 2. Spec 02 criteria 6.1, 11.9, 11.11 and DD-1. Spec 03 criterion 1.7 | Carried by the Agreed contracts. Matching wording in Specs 02 and 03 follows their own synchronization |
| C-6 | Spec 02 must revalidate the shell after assignment. Existing criterion 16.8 covers only the read-only display of a Frozen Experiment, so the refresh is a proposed additional requirement | Spec 02 UI requirements. Spec 01 Requirement 16 (new criterion proposed in RC-13) | Add the criterion to Spec 01 and the matching requirement to Spec 02 |
| C-7 | Spec 03 has no presentation requirements for task types, no tab-navigation tracking rule and no empty-tab rule | Spec 03 Requirement 5 and 10 | New criteria in Spec 03 (U-8, U-9) |
| C-8 | `monitoring` use of `get_execution_path` is agreed in the contract (2026-12-22) | Contract header and interface table. Spec 05 CG-1. XD-3 | Resolved by the Agreed contract |
| C-9 | Tab URLs and the researcher route area for `participants` and `monitoring` | Specs 02 and 05, XD-13 | Joint approval of U-13 |
| C-10 | Error code style for researcher routes | Specs 02 and 05 routes. Shared API layer | Joint approval of U-12 |
| C-11 | The shared seed command does not exist | `tech.md`. Requirement 17.6 | Coordinated shared foundation (U-20) |

## Items for pull request disclosure

- The design is provisional and implements none of its content. No contract, steering file, requirements file, `contract-state.json` or other spec was changed, and no `record` command was run.
- The mobile-plan content, `task_type` and the typed JSONB shape rest on a verbal agreement in principle with Yehli (U-5), and the Agreed contract now carries the typed content interface. They conflict with the plain-text glossary, criteria 5.6, 6.1, 6.6, 6.8, 6.11, 9.9, 13.1, 13.5, 16.2 and 16.7, E22, D4 and the earlier `get_task_variant_content` row of the contract, which the Agreed contract replaces.
- U-6 makes the scenario and plan details required for assignability of a mobile-plan variant. This widens an existing reason code and changes which paths Participants may assign.
- A scenario-shaped task type touches the "configurable, not hardcoded" principle. The type fixes structure only.
- Spec 03 criteria 5.1, 5.2, 10.3 and D2 are affected, and Spec 03 needs new presentation requirements, including a countries list without search and no tab tracking.
- Spec 02 is affected by the `Session` it passes to the assignment commit, the `path_name` and order of the preview, the consistent snapshot of the preview, the new retryable `ExperimentBusy` of the preview and the check (U-21), and the shell revalidation after assignment.
- Transaction boundaries are stated per operation (U-2). The assignment write joins one short `participants` transaction. The lock requested by Runtime commits its own short transaction before it returns, and Runtime holds no local row lock when it calls it. It is stated in the Agreed `shared-conventions.md`, decision 9. Specs 02 and 03 are not edited by this design.
- Multi-query reads of a mutable definition verify (`revision`, `frozen_at`) before and after their loads and retry up to three times (U-21). This design proposes tests for it but runs none.
- The transaction boundary, the consistent read, the preview, the `definition_ref` mechanism, the UUID alias and the initial schema need peer review before the shared foundation. The contracts that carry their interface guarantees are `Agreed` (2026-12-22).
- Copying and pasting are not recorded as AI use. Recorded use is defined by Specs 04 and 05 as persisted chat messages.
- Path duplication, the comparison matrix and edit-conflict handling are proposed additions without requirement text and are the last items in the delivery order.
- Task content must come from approved research documents before any real use. The seed is fictional.
- Minimum V1 remains the official fallback and does not depend on any item above the P0 tier.
