# Design Document

**Status: Provisional — for peer review.** Spec 05 Monitoring, drafted 2026-12-21 against `main` at `9f0e59e`. Nothing in this document is an approved decision, except where it states what an Agreed contract (2026-12-22) says. It changes no requirement, contract, steering file, other spec or configuration, and it does not authorize implementation.

## Overview

Monitoring is a read-only view. A researcher opens one experiment and sees who is enrolled, what each participant did, what Runtime actually saved and where the evidence is incomplete. This design describes how the module reads the four provider modules, which evidence it trusts for each displayed field, how it classifies a participant without inventing facts, how it keeps separately timed loads honest, and how the Hebrew researcher screens present the result.

The design rests on six choices.

- **No new state.** Monitoring has no tables and no authoritative copy of anything. Every classification, count and summary is computed on demand from provider DTOs (requirements 4.13, 14.5).
- **Bound matching.** Every record is first bound to the requested experiment and participant. One function then decides planned credit for Runtime records (6.1, 8.8). Messages are joined separately by the pair of participant and activity, and only under the XD-10 guarantees.
- **Evidence tiers.** Each negative or completion claim has a stated source. Where the source is a proposal, the design names the capability it needs and the fallback that applies while that capability is absent.
- **One snapshot per load.** A load reads all its sources through one short PostgreSQL read-only `REPEATABLE READ` transaction. If providers cannot share the session, the design falls back to per-source reads and says so on screen.
- **Three logical loads.** The roster and summary, the participant detail and the Full V1 history are separate requests with separate freshness. No derived value combines inputs from two loads.
- **Client-held staleness.** The server is stateless. The browser keeps the last successful response of a context in memory, and the server supplies every timestamp.

### A walk through one snapshot (research illustration)

The illustration below is invented. Its task order, conditions and durations are not the study protocol, and it does not claim complete counterbalancing. It is separate from the smaller two-mobile-variant demo data described under "Synthetic data for tests and demonstrations".

The path of P104 has four planned occurrences, identified by `activity_id`:

| Position | Occurrence | Planned AI permission |
| --- | --- | --- |
| 1 | mobile plan A | not allowed |
| 2 | CV A | not allowed |
| 3 | mobile plan B | allowed |
| 4 | CV B | allowed |

The snapshot was read at `2027-01-05T10:36:05Z` (12:36:05 Israel time, UTC+2). Runtime returned three rows for P104, all `completed`, and no `session_finished_at`.

| Position | `started_at` (UTC) | `ended_at` (UTC) | `duration_ms` |
| --- | --- | --- | --- |
| 1 | 10:05:12.400 | 10:12:48.900 | 456500 |
| 2 | 10:15:02.100 | 10:21:44.600 | 402500 |
| 3 | 10:24:30.000 | 10:33:10.250 | 520250 |
| 4 | no row | no row | no row |

With a complete verified read of P104 (capability `progress_completeness`), CV B is shown as not started. Every started occurrence is completed, one planned occurrence has no confirmed submission, and no completion evidence exists. The list therefore shows **3 מתוך 4** and the state **בביצוע**, and the detail explains that the participant is between activities. Permission on mobile plan B is shown as assigned access only. In Minimum V1 the chat is stated as unavailable, and in Full V1 the recorded messages are shown separately from that permission.

The roster of the successful fixture at this snapshot has seven synthetic participants. The right column names the capability each state or count needs before it can appear. A failure illustration with the same experiment is under "Freshness".

| Code | Path | State | Count | Needs |
| --- | --- | --- | --- | --- |
| 101101 | none | טרם הוקצה | dash | nothing |
| 102102 | מסלול א׳ | הוקצה אך טרם התחיל | 0 מתוך 4 | `progress_completeness`, `plan_access` |
| 103103 | מסלול ב׳ | בביצוע | 0 מתוך 4 | `plan_access` for the count |
| 104104 | מסלול א׳ | בביצוע | 3 מתוך 4 | `progress_completeness`, `plan_access` |
| 107107 | מסלול א׳ | מצב לא ידוע | 4 מתוך 4 | `plan_access` for the count |
| 108108 | מסלול ב׳ | הושלם | 4 מתוך 4 | `session_finished`, `plan_access` for the count |
| 109109 | מסלול ב׳ | בביצוע | 2 מתוך 4 | `plan_access` for the count |

The summary counts of this fixture are: טרם הוקצה 1, הוקצה אך טרם התחיל 1, בביצוע 3, הושלם 1, הסתיים ללא השלמה 0, מצב לא ידוע 1. They sum to seven rows.

A different participant, P107, has four confirmed submissions and no `session_finished_at` at the same snapshot. The state is **מצב לא ידוע** with the statement that all planned occurrences have confirmed submissions and Runtime has not reported completion (MC-19).

## Sources, revisions and evidence gaps

| Source | Revision | How it was read | Limit |
| --- | --- | --- | --- |
| Repository `main` | `9f0e59e` (PR #9 and #10 merged) | `git` after `fetch` | None |
| `AGENTS.md`, six steering files, `docs/release-scope.md`, `docs/open-decisions.md`, six contracts, Spec 05 requirements | `main` | Read in full | None |
| `contracts/README.md`, Spec 01 to 04 requirements | `main` | Targeted scans for rules and Monitoring-relevant criteria | Not read line by line |
| Spec 01 Design (PR #11) | `ac4620b` | `git show` on the fetched branch | Review threads not read |
| Spec 02 Design (PR #13) | `c43ab59` | same | same |
| Spec 03 Design (PR #12) | `cfbd204` | same | same |
| Spec 04 Design (PR #14) | `5b0ba1aa2215d75d4fcfa9e3e502aac3e5b9faf8`, branch `docs/spec-04-ai-interaction-design` | `git fetch` and `git show`: "Interface provided to `monitoring`", "Monitoring Integration", domain exceptions, LD-3, JD-1, JD-2, JD-4, JD-7, CS-6 | Provisional. Review threads not read |
| Review evidence: Yehli's PR #10 review and its XD-4 and XD-10 discussions, the PR #11 review, the PR #13 review | Supplied to this revision by the developer | Not read directly. GitHub MCP is not available and unauthenticated fetch returns 404 | Positions are support in principle. They approve no contract and are not verified against the review text |
| Research documents | Not consulted | None | No unresolved context required them |

The three older Design branches add only `design.md`, so no contract text changes on them. Spec 05 contract synchronization is unreviewed: every recorded hash was `null` at the time of writing. That state is neither drift nor a tool failure.

## Approval classes used in this document

Every claim carries one of these classes. Support for a proposal is not contract approval.

| Class | Meaning |
| --- | --- |
| **Baseline** | Stated by the Agreed contracts (2026-12-22) and the requirements |
| **Local** | A choice inside the Monitoring module. It still goes through peer review |
| **Joint proposal** | Needs a contract or another spec to change. Not settled until Maor and Yehli both approve. A fallback is stated |
| **Research** | Needs the research supervisors |
| **Future** | Outside V1. Only a seam is kept |

## Design principles

- **Evidence over inference.** Silence, a lock, elapsed time and a count never prove a start, an end or an abandonment (4.9, 9.12).
- **Say what is known.** A message states what was read, when, and what is missing (Requirement 21).
- **Fail toward unknown.** When a capability is absent or a read fails, the result moves toward unknown or unavailable.
- **Bind to the request.** Data is attached only to the participant and experiment that were requested.
- **One owner per fact.** Participants owns the roster, Experiments the plan and labels, Runtime progress and submissions, AI Interaction messages (`structure.md`).
- **Synthetic only.** V1 shows entry codes without a researcher login, and the view says so (13.8).
- **Full V1 is the target, Minimum V1 the first checkpoint.** Fully functioning mock history is a Full V1 acceptance gate, and its contracts are Agreed (2026-12-22). Withheld history is the honest fallback and is not a successful Full V1 demonstration.

## Contract capabilities and supported profiles

The design depends on contract text that is now `Agreed` (2026-12-22), except where a row says otherwise. Each dependency is a named **capability** of one frozen `ContractProfile` value in `backend/app/modules/monitoring/assumptions.py` (proposed). A profile is a code constant, not an environment setting. Logic reads capabilities and never contract status, so approving a contract changes the profile definition in the same change as the provider code, and no consumer branch is edited. Tests run against the named profiles below, not against arbitrary combinations. The release scope is a separate shared setting (JD-4, MA-10).

| Capability | Mirrors | When absent | Requires |
| --- | --- | --- | --- |
| `plan_access` | CG-1, XD-3: `monitoring` may call `get_execution_path` | Plan unavailable, cause `not_supported` (3.5, 3.15, 6.8, 7.2) | none |
| `roster_extension` | CG-2, XD-3: `definition_ref` per assigned row, unknown-experiment signal, deterministic order | Reference taken from Runtime rows and labeled (3.11). Experiment verified through its label | none |
| `progress_completeness` | CG-3, CG-4, XD-4: membership check, then existing started rows and `session_finished_at` if present. Empty `activities` only when no progress exists. A successful read returns every started occurrence | No start, not-started or between-activities inference (3.14, 4.11, 4.15) | none |
| `session_finished` | CG-5, XD-4: `session_finished_at` | The state completed never appears (4.10) | none |
| `measurement_indicator` | CG-6, XD-4 | Missing times unavailable without a cause (9.6) | none |
| `linkage_guarantees` | XD-10: all three of unique never-reused participant ids, one occurrence per `activity_id`, at most one confirmed submission per participant and `activity_id` | All interaction records withheld from every view (16.16) | none |
| `pairing_guarantee` | XD-9, JD-1: a response directly follows the message it answers | No statement about a missing response (16.11) | `linkage_guarantees` |
| `shared_snapshot` | MA-4: provider reads accept the caller's `Session` | `per_source` consistency, labeled on screen | none |
| `task_content_access` | MA-9 | The section is not offered | a verified binding |
| `cancellation` | CG-2, OD-5 | No cancelled state (19.3). Spec 02 defers cancellation | none |

| Profile | Capabilities | Used for |
| --- | --- | --- |
| `current` | none | A provider that offers none of the capabilities. Everything falls back |
| `drafted` | all except `linkage_guarantees`, `pairing_guarantee`, `task_content_access`, `cancellation` | PR #10 contract text and the PR #12 Design. First integration checkpoint |
| `full_history` | `drafted` plus `linkage_guarantees`, and `pairing_guarantee` (JD-1, in the Agreed contract) | Full V1 with mock history. XD-10 is in the Agreed contract |

The Agreed contracts carry every capability except `task_content_access` and `cancellation`. For `task_content_access`, `experiment-definition-access.md` lists only `runtime` as a caller of `get_task_variant_content`. `cancellation` is a seam that V1 does not build. The `full_history` profile therefore describes what the contracts guarantee, and `current` and `drafted` remain test profiles for a provider whose capability is absent or whose read fails. No consumer branch changes (rule above).

## Evaluation of the brief and material deviations

| ID | Issue | What the design does | Recommendation |
| --- | --- | --- | --- |
| DV-1 | Requirement 12.7 kept a previously consistent state as Stale Data after a progress failure, so row, detail and summary could disagree (5.3, 15.2) | Resolved 2026-12-28 (MA-1, DG-14). Requirement 12.7 now classifies the participant as unknown and shows the earlier state beside it (see "Freshness") | Decided by Maor |
| DV-2 | Requirement 10.1 requires a distinct label for `not_started`. The glossary and CG-4 leave the provider representation open. The contract and PR #12 return rows for started occurrences only | `not started` is derived under 3.9, and the design does not claim 10.1 requires a provider row. A provider `not_started` row is unexpected and treated as conflicting until the contract says otherwise | MA-15 |
| DV-3 | A confirmed submission of a Roster participant that fails the full match has two homes in the requirements: 6.16 with a resolved plan and 12.4 or 12.12 without one | With the assignment plan resolved, every verified in-scope submission of that participant that fails any part of the full match, including a different path or reference, goes to 6.16 in the detail. Only an unresolved plan with an inconsistent path or reference is a distinct proposal (Unmatched Record) | MA-14 |
| DV-4 | The brief wants one snapshot across providers. Spec 03 lists `list_submissions` and `get_progress` without a session, and its flows use their own transactions | The snapshot covers Monitoring's read requests only and never a write or the durable assignment lock that Runtime and Participants commit independently (PR #13, DD-1). It needs provider agreement | MA-4 |
| DV-5 | Requirement 16.1 reads history when a detail opens. 16.2 needs plan and progress to verify | L3 is a separate load that verifies itself. It starts with L2 when the release scope is known to be Full, otherwise right after L2 returns the scope | MA-7 |
| DV-6 | A state filter could read as advanced filtering (20.8, FR-44) | Single-select, client-side, six states only. No search, no sort | MA-5 |
| DV-7 | Requirement 5.2 forbids a separate total | No total card and no "x of y" line | A total is a change proposal (MA-5) |
| DV-8 | `get_progress` rows carry `condition_id` and no permission, and no operation maps a condition to a permission | Permission comes from the plan entry. If the experienced condition differs from the planned one, permission under the experienced condition is stated as not established | MA-18 |
| DV-9 | Requirements 12.4 and 16.8 place unmatched records in an experiment section, but history is never loaded for every participant | An unmatched message of the requested participant appears in a separate panel of that participant's page, outside the conversation, as metadata only. L1 shows unmatched Runtime records only. This placement is provisional: listing messages in the experiment-level section would need a history load for every participant, which no requirement or contract asks for. The choice stays open with the reading of 12.4 and 16.8 | MA-3 |
| DV-10 | Requirement 11.2 forbids automatic reads | On direct entry to a detail page the roster is not loaded in the background. Previous and next are omitted until the researcher returns to the list | Local |

## Architecture

### Ownership and read flow

```mermaid
flowchart LR
    subgraph FE["frontend features/monitoring"]
        Layout["MonitoringLayout"]
        ListP["RosterPage"]
        DetailP["ParticipantDetailPage"]
    end
    subgraph MON["backend module monitoring (no tables)"]
        Router["router.py"]
        Assembly["assembly.py"]
        Snap["snapshot.py"]
        Gw["gateways.py"]
        Core["evidence.py and classification.py (pure)"]
    end
    subgraph PROV["provider service.py functions returning DTOs"]
        Part["participants: list_participants"]
        Exp["experiments: get_execution_path, get_definition_labels"]
        Run["runtime: get_progress, list_submissions"]
        Ai["ai_interaction: list_interactions (Full V1)"]
    end
    DB[("PostgreSQL")]
    Layout --> ListP
    Layout --> DetailP
    ListP -->|"overview"| Router
    DetailP -->|"detail and history"| Router
    Router --> Assembly
    Assembly --> Snap
    Assembly --> Gw
    Assembly --> Core
    Gw --> Part
    Gw --> Exp
    Gw --> Run
    Gw --> Ai
    Snap -.->|"one read-only REPEATABLE READ session"| DB
    Part --> DB
    Exp --> DB
    Run --> DB
    Ai --> DB
```

Monitoring touches PostgreSQL only through the session it hands to provider functions. It imports no provider model and issues no query of its own.

### Module placement

All paths are proposed. No backend or frontend code exists yet.

```text
backend/app/modules/monitoring/
  router.py          researcher HTTP, sync def, error mapping, Cache-Control no-store
  assembly.py        use cases: build_overview, build_participant_detail, build_participant_history
  snapshot.py        read_snapshot(): session, isolation, read-only, read marker, broken marker
  gateways.py        one typed function per provider operation, returns ReadOutcome
  evidence.py        pure: scope check, record matching, occurrence resolution, counts
  classification.py  pure: participation state, occurrence status, timing view
  schemas.py         response DTOs (Pydantic, snake_case)
  assumptions.py     ContractProfile: the capability matrix (a code constant)
  errors.py          domain errors raised by this module
frontend/src/features/monitoring/   (see "Researcher interface")
```

`main.py` composes the router. `monitoring` has no `models.py`, adds nothing to `db_models.py` and exposes no function to other modules (14.8). `core/` is not changed. The snapshot helper lives in the module first. Promoting it to `core/database.py` is shared infrastructure and needs approval (MA-4).

### Dependencies

| Direction | Operation | Use | Status |
| --- | --- | --- | --- |
| `monitoring` to `participants` | `list_participants` | Roster, assigned path, stored `definition_ref` | Agreed operation. Extension fields are `roster_extension` |
| `monitoring` to `experiments` | `get_definition_labels` | Display names by identifier | Agreed |
| `monitoring` to `experiments` | `get_execution_path` | Plan, order, planned count, planned configuration, AI permission | Agreed (`plan_access`) |
| `monitoring` to `experiments` | `get_task_variant_content` | Optional task content section | Joint proposal (`task_content_access`), Full V1 extension. The Agreed contract lists only `runtime` as a caller of `get_task_variant_content`, so this use would be a contract change |
| `monitoring` to `runtime` | `list_submissions`, `get_progress` | Confirmed submissions, progress, timing, partial output, and an id-only integrity check in L3 | Agreed operations. Fields: `progress_completeness`, `session_finished`, `measurement_indicator` |
| `monitoring` to `ai_interaction` | `list_interactions` | Recorded messages | Agreed, Full V1 only |

All four directions are already allowed by `shared-conventions.md`, so no new direction is proposed. Monitoring never calls `resolve_entry`, `identify_participant`, `get_assignment`, `lock_assignment` or `get_activity_context` (14.4). A static test checks the import list of `monitoring` (UT-10).

### Frozen definition, assignment lock, planned and experienced configuration

Four different facts are easy to confuse. The design keeps them apart in code and on screen.

| Fact | Owner and time | What Monitoring can see | What it proves |
| --- | --- | --- | --- |
| Frozen definition | Experiments, at the first assignment of the experiment | Nothing directly. The stored `definition_ref` in the roster identifies the frozen state | Later edits cannot change the meaning of the plan under that reference |
| Assignment lock | Participants, per participant, when the participant asks to start the first activity | Nothing. `list_participants` has no lock field | Only that the path can no longer change. It never proves that an activity started |
| Planned configuration | Experiments, from `get_execution_path(path_id, definition_ref)` | Task variant, condition and `ai_access_allowed` per `activity_id` | What was assigned. Known before the start |
| Experienced configuration | Runtime, recorded when an activity starts | The five identifiers on each `get_progress` row and on each submission | What Runtime recorded at the start. Exists only for a started occurrence |

A planned occurrence is identified by its `activity_id`, never by its task variant. If one variant occurs at positions 1 and 4, the plan has two occurrences, each with its own submission, its own timing and its own count (3.3, 6.3). Monitoring never substitutes the latest definition, another path or a name for a missing reference (3.2, 3.6).

## Synthetic data for tests and demonstrations

Monitoring owns no seed data. It needs two datasets from the shared seed mechanism, and neither proves counterbalancing.

- **Demo dataset.** One experiment, two conditions, one mobile-plan task with two variants, two paths of two occurrences each, and a handful of participants in different states. This is the Minimum V1 demonstration set.
- **Research illustration.** The four-occurrence path of P104 above, used for the explanation in this document and for one integration fixture. It is not a seed proposal.

## Read model

### Field-to-provider map

Python names are proposed. Contract operation names are logical. Every provider function takes the caller's `Session` first, as the Spec 01 Design and the PR #14 interface do (`shared_snapshot`, MA-4). All reads are limited to the Selected Experiment (1.3).

| Displayed field | Provider and operation | Identifiers | Provenance shown | Completeness | Failure or absence | Fallback when the capability is absent |
| --- | --- | --- | --- | --- | --- | --- |
| Roster rows, participant code | `participants.list_participants(db, experiment_id)` | `participant_id`, `participant_code` | "ניהול משתתפים" | All pages (1.7). No pagination agreed | `ExperimentNotFound`: 404. Technical failure: roster unavailable | None. The roster is never derived from other sources (1.2) |
| Assigned path, `definition_ref` | same call | `assigned_path_id`, `definition_ref`, both present or both absent | same | none | Path absent: unassigned | `roster_extension`: reference from Runtime rows, labeled (3.11) |
| Experiment known or empty | same call, then `get_definition_labels` | `experiment_id` | none | Known empty needs the unknown-experiment signal | Empty list with neither signal nor label: unverified (1.5) | `roster_extension`: label lookup |
| Path display name | `experiments.get_definition_labels(db, request, definition_ref)` | `path_id` | "Experiments" | Unknown ids omitted | Name unavailable, never another name (2.5, 3.8) | None |
| Order, `activity_id`, variant, condition, `ai_access_allowed` | `experiments.get_execution_path(db, path_id, definition_ref)` | `(path_id, definition_ref)` | "תוכנית (Experiments)" | Whole path with an explicit `position` per activity (PR #11 review). The result's `experiment_id` must equal the Selected Experiment | `PathNotFound`, `DefinitionRefNotFound`: cause `not_recognized` (3.6). Technical failure: `provider_error`. Another experiment: excluded | `plan_access`: cause `not_supported` |
| Task, variant, condition names | `get_definition_labels` | ids of accepted records only, under each record's reference | "Experiments" | Unknown ids omitted | "שם לא זמין" | None |
| Occurrence state, experienced configuration, times, indicator, partial output | `runtime.get_progress(db, participant_id)` | `participant_id` | "Runtime: get_progress" | Negative claims need `progress_completeness` and a clean read | `ParticipantNotFound`: conflicting evidence. Technical failure: progress unavailable | No negative inference |
| `session_finished_at` | same call | same | same | Present only after the finish | Absent: no completion evidence | `session_finished`: never read as completion |
| Confirmed submissions, `submitted_at`, `duration_ms`, raw output | `runtime.list_submissions(db, experiment_id, participant_id=None)` | `experiment_id`, `participant_id`, `submission_id` | "Runtime: list_submissions" | No pagination agreed (CG-7) | Technical failure: count unknown, never zero (6.9) | None |
| Recorded messages | `ai_interaction.list_interactions(db, participant_id, activity_id=None)` | `participant_id`, `activity_id` | "AI Interaction" | One call per participant. Flat list ordered by `activity_id`, then `sequence`. No V1 pagination (PR #14) | `InteractionStoreError`: history unavailable, with retry | `linkage_guarantees`: all messages withheld |
| Task content (optional) | `experiments.get_task_variant_content(db, task_variant_id, definition_ref)` | variant and reference of a verified binding | "Experiments" | One binding per request | Named errors: content unavailable | `task_content_access`: not offered |
| Release scope | shared setting, default `minimum` (JD-4) | none | none | none | none | `minimum` |

Monitoring orders occurrences by the plan's `position` field and never by array order or by the order of provider groups (PR #14, OD-12). It orders messages by `sequence` within a group.

### Gateways and read outcomes

`gateways.py` has one function per row above. Each returns a `ReadOutcome`: `Ok(value)`, `NotFound(kind)` or `Failed(cause)`. The union has no empty variant, so an empty `Ok` list and a failed read cannot be confused (12.2).

```python
@dataclass(frozen=True)
class Ok(Generic[T]):
    value: T

@dataclass(frozen=True)
class NotFound:
    kind: str                      # named provider error, for example "PathNotFound"

@dataclass(frozen=True)
class Failed:
    cause: Literal["provider_error", "not_supported", "snapshot_aborted", "partial"]

def guarded(snap: ReadSnapshot, call: Callable[[], T],
            not_found: tuple[type[Exception], ...],
            technical: tuple[type[Exception], ...]) -> ReadOutcome[T]:
    if snap.broken:
        return Failed("snapshot_aborted")
    try:
        with snap.db.begin_nested():            # SAVEPOINT: a statement error does not poison the snapshot
            return Ok(call())
    except not_found as err:
        return NotFound(type(err).__name__)
    except technical as err:                     # SQLAlchemyError and the provider's named read error
        if is_connection_lost(err):
            snap.broken = True
        return Failed("provider_error")
```

`technical` is `(SQLAlchemyError,)` plus, for the interaction gateway, `InteractionStoreError` (PR #14). Any other exception is a defect and propagates to the shared error handler (12.9). Logs record the source name, the outcome and the exception class, never the message, because a database message can echo research text (13.3).

| Provider error or outcome | Monitoring result | Message class |
| --- | --- | --- |
| `ExperimentNotFound` from `list_participants` | HTTP 404 `experiment_not_found` | page text "הניסוי לא נמצא או שלא ניתן לאמת אותו" |
| `ExperimentBusy` from `list_participants` (its existence check uses the Spec 01 preview, which can be busy, Spec 01 U-21) | Roster `Failed("provider_error")`: the roster is unavailable with retry. Not NotFound, not an empty roster, not unhandled. Provider exception classes are imported from the provider's public interface (MA-4) | MC-7 |
| `ParticipantNotFound` from `get_progress` for an assigned Roster participant | Conflicting evidence. Without `progress_completeness` it equals "no progress established" | MC-8 |
| `PathNotFound`, `DefinitionRefNotFound` | Plan unavailable, cause `not_recognized` | MC-9 |
| `TaskVariantNotFound` | Task content unavailable, cause `not_recognized` | MC-7 |
| `InteractionStoreError` | History read `Failed("provider_error")`: history unavailable with retry. Not NotFound, not empty, not unhandled. The detail load is unaffected | MC-2 |
| Technical failure of any other read | That source `unavailable`, others unchanged (12.1, 12.5) | MC-7, MC-13 |
| Broken connection | This and later reads of the load `Failed("snapshot_aborted")` | MC-7 |

Provider exception classes must be importable from the provider's public interface, because consumers import nothing else (`shared-conventions.md`, decision 1). That is part of MA-4.

## Evidence model and classification

Four questions are answered by four separate steps. Mixing them is what produces wrong attachments, so the code keeps them apart:

1. **Scope.** Does the record belong to the Selected Experiment and to the requested participant?
2. **Occurrence verification.** Is its `activity_id` an occurrence of that participant (a planned occurrence of the resolved plan, or a Runtime row)?
3. **Plan credit.** Does a Runtime record pass the full match against the planned occurrence?
4. **Linkage.** For a message, do the XD-10 guarantees hold?

Scope is checked before anything is derived from a record. Labels, references, metadata and state are computed only from accepted records.

### Scope and the requested binding

Every load has a binding: the Selected Experiment and, for L2, L3, L4 and each per-participant call of L1, the requested participant. The binding is established server-side from the roster of the same snapshot (13).

```python
@dataclass(frozen=True)
class Binding:
    experiment_id: UUID
    participant_id: UUID | None      # None only for the bulk submissions read of L1

def runtime_scope(rec: RunRecord, b: Binding) -> Scope:
    # A Runtime record must carry its experiment id. A missing id is never rescued by Roster membership.
    if rec.experiment_id != b.experiment_id:
        return Scope.EXCLUDED
    if b.participant_id is not None and rec.participant_id != b.participant_id:
        return Scope.EXCLUDED        # may belong to another Roster member. Never attached to this participant
    return Scope.IN_SCOPE

def full_match(rec: RunRecord, row: RosterRow, planned: PlannedOccurrence | None) -> bool:
    return (planned is not None
            and rec.participant_id == row.participant_id and rec.experiment_id == row.experiment_id
            and rec.path_id == row.path_id and rec.definition_ref == row.definition_ref
            and rec.activity_id == planned.activity_id
            and rec.task_variant_id == planned.task_variant_id
            and rec.condition_id == planned.condition_id)
```

- The `get_progress` envelope is checked first: `result.participant_id` must equal the requested participant, otherwise the whole result is excluded.
- In L1 the bulk submissions read has no requested participant. Each record attaches to the Roster Row of its own `participant_id`, and a record of an in-scope experiment whose participant is not on the Roster is an Unmatched Record.
- In L2, L3 and L4 a record with another participant's id is excluded for that view, even when that participant is on the Roster. Two participants on the same path share `activity_id` values, so `activity_id` alone never binds anything.
- `full_match` is the only code that decides planned credit. It is used for Runtime records only: submissions, progress rows and partial output. A message never passes through it.
- **Assignment plan and experienced reference.** The plan is resolved under the stored roster reference, which Participants supplies independently of Runtime. A different reference recorded by Runtime does not make the plan unavailable and does not bypass 6.16. Those records fail the match and are routed by the tables below, with both references shown as labeled historical facts and neither replacing the other (3.12, 3.13). Without `roster_extension` there is no independent reference. The plan is then resolved under the Runtime-derived reference only if every row of that participant carries one reference, labeled by source (3.11). If the rows carry different references, the binding is genuinely unresolved: the plan is unavailable with cause `ambiguous_reference`, the references are shown with their sources, and the participant is unknown.

An excluded record yields only the fixed Integrity Warning (MC-22). The response carries a boolean `integrity_warning` and `coverage.complete = false`, never a count, an identifier or text. An excluded record also makes the read of that source not clean (see classification), so it blocks negative inferences and every statement that a result is empty.

### Decision table for Runtime records (submissions)

| Step | Condition | Result | Counted | Shown |
| --- | --- | --- | --- | --- |
| 1 | `experiment_id` missing or different, or the participant differs from the requested one in a per-participant load | Excluded | No | Generic Integrity Warning only |
| 2 | In scope, but the participant is not on the Roster (L1) | Unmatched Record | No | Experiment section, metadata only (12.4, MC-24). Coverage incomplete |
| 3 | Roster participant, plan resolved under the assignment, `full_match` true | Matched | Once per planned `activity_id` | The occurrence |
| 4 | Roster participant, plan resolved, any part of the match fails, including a different path, reference, `activity_id`, variant or condition | Mismatched submission | No | Participant detail section "הגשות שאינן תואמות לתוכנית" with original output, recorded configuration and the assignment beside it (6.16, 3.12, 3.13, MC-23) |
| 5 | Roster participant, plan unresolved, path and reference consistent with the Roster Row | Verified Submitted Occurrence | Once per `activity_id`, as a submitted number, never a fraction (6.8, 6.14) | Detail section "הוגשו ללא תוכנית" (3.15, MC-9) |
| 6 | Roster participant, plan unresolved, path or reference differs from the Roster Row, or the row has no path | Unmatched Record (distinct proposal, MA-14) | No | Experiment section, metadata only. Coverage incomplete |
| 7 | Plan resolved. A verified in-scope progress row or partial output of the Roster participant fails the match on any of path, reference, `activity_id`, variant or condition | Unmatched Record (8.8, 12.4) | No | Experiment-level section "רשומות שלא הותאמו" of L1 (12.4), as metadata with its recorded configuration, per MA-17. It is not attached to the participant, the detail or any planned occurrence, and the participant detail does not list it. The participant is unknown with reason `conflicting`, which is a classification and not an attachment (3.12, 3.13). Coverage incomplete |
| 8 | Plan unresolved. A verified progress row or partial output of the Roster participant | Occurrence evidence of the occurrence it records (8.10) | No | The recorded occurrence with its distinct label, not in the "הוגשו ללא תוכנית" section. If its path or reference differs from the Roster Row, it is an Unmatched Record as in step 6 |

Example for step 4: the participant is assigned to path A, and a confirmed submission in the same experiment records path B. The detail shows both facts, the submission is not counted, and nothing is attached to an occurrence.

Example for step 7: the same experiment and participant, but Runtime recorded a different `definition_ref` on a progress row, or a partial output records a different condition. The assignment plan stays resolved. The row or partial output appears in the experiment-level unmatched section as metadata with its recorded configuration, receives no credit, and is neither attached to the participant nor drawn on the planned occurrence. The participant is classified unknown with reason `conflicting`.

**Duplicates, counting and integrity.** Counting and integrity are separate questions. The count follows 6.1 and 6.4. Integrity follows the provider invariant of at most one confirmed submission per participant and `activity_id`.

| Situation | Result |
| --- | --- |
| The same `submission_id` returned more than once (repeated delivery) | Count once. No integrity violation. Every returned record is listed and marked "הוחזרה יותר מפעם אחת" (6.4, 6.13) |
| Distinct `submission_id` for one participant and `activity_id`, at least one fully matching | Count once. Records that fail the match go to 6.16 and the others are listed. The provider invariant is violated: the occurrence is marked conflicting, the participant is unknown with reason `conflicting_confirmations`, and messages of that occurrence are withheld as ambiguous |
| Distinct `submission_id` for one participant and `activity_id`, none fully matching | Count zero for that occurrence. All records go to 6.16. The same integrity consequences apply |

### Decision table for interaction records (messages)

Messages carry only `participant_id` and `activity_id`. They are joined by the pair, only to the requested participant, and only when all three XD-10 guarantees hold. They are shown only in L3, which runs its own defensive link check (see "Full V1 conversation history").

| Step | Condition | Result | Shown |
| --- | --- | --- | --- |
| 1 | The record's `participant_id` is not the requested participant | Excluded. The read is tainted | Generic Integrity Warning only. No content, identifier or count. No group of this response is declared empty |
| 2 | `linkage_guarantees` absent, or the Roster membership of the requested participant could not be verified in this snapshot | Withheld | MC-4 per occurrence and the generic warning |
| 3 | The id-only submissions read of this L3 load failed, or returned a record of another participant or experiment (tainted) | Withheld without an empty claim | MC-4 with reason `link_check_unavailable` and Retry. The generic warning is added if the read was tainted |
| 4 | Pair on a verified occurrence of the requested participant (a planned occurrence or a Runtime row), and the successful link check found zero or exactly one distinct submission id for the pair | Attached | The occurrence's conversation, including a started occurrence with no submission |
| 5 | Pair on a verified occurrence for which the link check found two or more distinct submission ids | Withheld as ambiguous | MC-4 with reason `ambiguous_confirmations` |
| 6 | Pair matches no verified occurrence of the requested participant, all guarantees hold, and the plan or the progress read succeeded so that the question is decidable | Unmatched message | Separate panel of the participant page, outside the conversation, as metadata only (sender, sequence, time) and MC-24 |
| 7 | Pair matches no verified occurrence and the question is not decidable | Withheld | Generic warning |

A tainted read (step 1) never produces MC-3 "no messages recorded" for any group of that response, because an empty group cannot be distinguished from content that was misdirected. Groups with accepted messages are still shown. Example: the query for participant A returns a message of participant B on the same `activity_id`. B's message is withheld without trace, the group of that activity shows MC-4 instead of MC-3, and the generic warning appears.

### The 16.8, 16.16 and 12.15 reading (proposal MA-3)

- A message is attached, listed as unmatched or withheld, never guessed. Scope for a message comes from the requested participant's Roster membership, which is reliable only under guarantee 1 (participant ids unique across experiments and never reused).
- Listing a message as unmatched (16.8) requires all three guarantees, an independently verified scope and an occurrence question that the successful reads can decide (step 6). Guarantee 2 (each `activity_id` identifies one occurrence of one path) makes "matches no occurrence of this participant" meaningful. Guarantee 3 (at most one confirmed submission per participant and `activity_id`) makes the link to a submission unambiguous.
- If any guarantee is absent or the link is ambiguous, the message is withheld everywhere, even with a Roster match, and only the generic warning appears (16.16).
- Chat on a verified started occurrence is preserved without a submission (XD-10).
- Experiment-level unmatched entries from L3 are not mixed into L1's snapshot. The participant's own L3 response carries them for that participant only, and the experiment section of L1 lists Runtime records only. No fleet-wide history load exists. This reading of "separate section of the experiment view" is MA-3 and DV-9.

### Counts

For participant P with a resolved plan `Q` and the submissions read `S`:

- `planned_count` is the number of planned task occurrences in `Q`. Non-task steps are excluded only where Experiments identifies them, and no field does so today (6.6).
- `confirmed_count` is the number of distinct planned `activity_id` with at least one confirmed record that passes `full_match`. Several records, even with distinct `submission_id`, count the occurrence once, and no matching record counts it zero (6.1, 6.4, 6.13). Provider integrity is judged separately, below.
- A planned count of 0, or a plan that is unresolved, gives no fraction (6.10, 6.8).
- A failed submissions read gives an unknown count, never zero (6.9). Unassigned participants show a dash (6.7).
- The count never assigns a state (6.12). `N of N` without completion evidence is MC-19.

### Participation state precedence

`classification.py` evaluates the rules top to bottom. The first match wins, each participant receives exactly one state with its evidence, and the function is pure. Row, detail header and summary of one snapshot therefore agree (5.3).

A **clean read** of participant P: the progress call succeeded and verified P as known, the envelope matches P, every row is in scope, has a recognized state, a unique `activity_id` and a configuration consistent with the Roster Row, no record was excluded from P's progress or per-participant submissions read, and no contradiction exists. `plan_resolved` means the plan read succeeded, belongs to the Selected Experiment and has at least one planned occurrence. Having `plan_access` is not enough.

A **contradiction** is any of: an `in_progress` row together with `session_finished_at`; a `completed` row without a matching confirmed submission, or a verified confirmed submission for an occurrence that has no row (under a complete read) or a row that is not `completed`; an unrecognized state, including `not_started`; two rows for one `activity_id`; a Runtime path or reference that differs from the assignment; conflicting confirmations; `ParticipantNotFound` for an assigned participant; or `session_finished_at` with a resolved plan where some planned occurrence lacks a completed row and a matched submission. The submission-versus-row checks compare Runtime evidence with Runtime evidence and run without a plan. Under `per_source` consistency such a contradiction is stated as possible read skew.

| Rule | State (Hebrew) | Requires | V1 reachability (PR #12, PR #13) |
| --- | --- | --- | --- |
| 1 | בוטל | `cancellation` and the roster indicator | No. Spec 02 defers cancellation |
| 2 | טרם הוקצה | Roster Row has no path. No Runtime read | Yes, Minimum V1 |
| 3 | מצב לא ידוע, reason `progress_read_failed` | The progress call failed. An earlier state is shown beside it, never instead of it: see "Freshness" | Yes |
| 4 | מצב לא ידוע, reason `conflicting` | Any contradiction | Yes |
| 5 | הושלם | `session_finished`, `session_finished_at` present, clean read, no `in_progress` row, every returned row `completed`. With a resolved plan and a successful submissions read, every planned occurrence has a completed row and a matched submission. If the plan is unresolved or submissions are unavailable, the state is still completed and the evidence says "ההתאמה לתוכנית או להגשות לא נבדקה" | Needs the Spec 03 `session_finished_at` proposal |
| 6 | הסתיים ללא השלמה | Participation-level evidence of an end such as withdrawal. Never from `failed`, `incomplete` or `timed_out` (4.9) | No. No contract field. Spec 03 Requirement 14.10 is a Full V1 proposal |
| 7 | בביצוע | At least one verified `in_progress` row and no contradiction | Yes, Minimum V1 |
| 8 | בביצוע, between activities | `plan_resolved`, `progress_completeness`, clean read, submissions read successfully, at least one started row, every started row `completed`, at least one planned occurrence with neither row nor matched submission, no `session_finished_at`, no contradiction | Needs the drafted proposals. P104 above |
| 9 | הוקצה אך טרם התחיל | `progress_completeness`, clean read, `activities` empty for a known participant, no `session_finished_at`, the Roster Row has a path, and a successful submissions read with nothing for P | Needs the Spec 03 known-participant rule |
| 10 | מצב לא ידוע | Anything else, with missing-evidence codes | Always |

- Participant rules and occurrence status are separate. Rules 8 and 9 are the only participant rules that use the absence of rows. The not-started status of a single occurrence follows "Occurrence status". If a submission exists but a complete progress read omits that occurrence, the occurrence is conflicting, the submission stays visible and it is never labeled "טרם התחילה".
- Unavailable evidence is never converted to an empty result. A failed submissions read blocks rules 8 and 9.
- The assignment lock, silence and elapsed time never support a start (4.9). A participant can hold a lock and a participation record while the first activity failed to start for lack of content. Such a participant is "not started" under rule 9, and the lock is not shown.
- If the latest started occurrence is terminal and not completed and nothing is `in_progress`, the state is unknown (4.16). `N of N` without completion evidence is unknown with MC-19 (4.10).
- Under PR #12 only `in_progress` and `completed` rows are reachable. `failed`, `incomplete`, `timed_out`, `pre_start_failures`, `partial_output`, cancellation and rule 6 are dormant and are tested through contract-conforming fakes (UT-3).
- Participants without a path skip the progress call (MA-2). If the submissions read returns a record for such a participant, step 6 of the table applies.

State labels and one-line explanations (final wording belongs to review and is tested against Requirement 21):

| State | Hebrew label | Explanation |
| --- | --- | --- |
| unassigned | טרם הוקצה | "למשתתף אין מסלול מוקצה." |
| assigned, not started | הוקצה אך טרם התחיל | "קריאה מלאה של Runtime לא החזירה פעילות שהתחילה." |
| in progress | בביצוע | "מצב מתועד ב‑{זמן}. אין בכך הוכחה שהמשתתף פעיל כעת." |
| completed | הושלם | "Runtime דיווח על סיום ההשתתפות ב‑{זמן}." |
| ended without completion | הסתיים ללא השלמה | "Runtime דיווח על סיום ההשתתפות ללא השלמה." |
| unknown | מצב לא ידוע | "הראיות אינן מספיקות, סותרות או שלא נקראו. חסר: {…}." |
| cancelled (conditional) | בוטל | "חוקר ביטל את המשתתף במסך ניהול המשתתפים." |

### Occurrence status

Each planned occurrence, or each returned row when the plan is unavailable, receives one display status. The plan decides which occurrences exist. Runtime decides what happened.

| Condition | Occurrence status | Hebrew |
| --- | --- | --- |
| No row, a complete verified progress read (`progress_completeness`, clean), a successful submissions read with no record for the occurrence, and no other contrary evidence | not started (3.9) | טרם התחילה |
| No row, and the progress read is incomplete or not clean, or the submissions read is unavailable | start not established | לא נקבע אם התחילה |
| No row, but a verified confirmed submission exists for the occurrence | conflicting | נתונים סותרים |
| Row `in_progress` | in progress | בביצוע |
| Row `completed` | completed | הושלמה |
| Row `timed_out` | timed out | חריגת זמן, כפי שתועדה |
| Row `incomplete` | incomplete | לא הושלמה, כפי שתועדה |
| Row `failed` | technical failure | תקלה טכנית, כפי שתועדה |
| Unrecognized state, duplicate rows or mismatch | conflicting | נתונים סותרים |

Occurrence status is derived independently of the participant state. A participant working on activity 1 (rule 7) has activities 2 to 4 not started when the conditions above hold, and the participant state does not depend on them. Unavailable submissions are never read as an empty set: the status is "לא נקבע אם התחילה" and no contradiction is invented.

A technical failure of an occurrence is a separate fact. It adds a row indicator (10.8) and does not change the participant state (10.3, 10.4, 10.6). A failure recorded before any activity started appears only through `pre_start_failures` as a participant-level note ("תועדה תקלה טכנית לפני תחילת פעילות"), never on an occurrence. A failure to load the view is an MC-13 read problem with a different wording and icon (10.5).

### Outputs and timing

For each occurrence the detail shows three kinds of output with distinct labels, and each is absent, empty or unavailable in a distinct way.

| Kind | Label | Absent | Unavailable |
| --- | --- | --- | --- |
| Confirmed submission | "הגשה מאושרת" with submission id and `submitted_at` | "לא תועד פלט" (8.5) | "לא ניתן לטעון את ההגשות" (MC-7) |
| Partial output | "טקסט חלקי שנשמר, אינו הגשה" (MC-10) | nothing is shown | as above |
| Not visible content | One permanent note "תוכן שהוקלד אצל המשתתף ולא הגיע לשרת אינו מוצג" (MC-11) | none | none |

A confirmed submission and partial output for one occurrence are both shown (8.9). Every returned submission is shown, with duplicates marked as such (6.13). Text is displayed exactly as stored (8.4).

The timing block shows the stored values and their source. Nothing is computed from a client clock, nothing is rounded and no elapsed time is shown for an occurrence in progress (9.2, 9.8).

| Situation | Display |
| --- | --- |
| The occurrence status is not started (see "Occurrence status") | "המדידה טרם החלה" |
| Row `in_progress`, no end | "מדידה מתנהלת. אין שעון חי" |
| Value present | The value, its unit and the operation name |
| `duration_ms` is 0 | "0 מילישניות, נמדד" (9.3) |
| Indicator `unavailable` with a documented cause | The cause. Without one: "לא זמין, ללא סיבה מתועדת" |
| Row absent and start not established | "המדידה אינה זמינה: לא נקבע אם הפעילות התחילה" |
| Read failed | "הערך לא נטען בגלל בעיית קריאה" (9.7) |
| `duration_ms` negative or `ended_at` before `started_at` | The original values unchanged with the marker "ערך לא תקין" (9.10, MC-18) |
| `duration_ms` differs between `get_progress` and `list_submissions` | Both values, each with its operation (9.9) |

`submitted_at` and `ended_at` are shown as two separately labeled fields and are not declared conflicting if they differ, because no contract says they are the same instant. Only `duration_ms` is compared (CG-6, XD-5). Research semantics of start and end stay open.

Precision. The API sends timestamps as ISO 8601 UTC strings with every fractional digit the provider returned. The browser formats the clock part with `Intl.DateTimeFormat` for `Asia/Jerusalem` and appends the fractional digits taken from the original string, because a JavaScript `Date` truncates to milliseconds. The zone is always stated: "12:36:05.000 (שעון ישראל, UTC+2)". The exact UTC string is in the element title and in the detail text. Durations show the integer first, then a lossless equivalent: "456500 מילישניות (07:36.500)". The equivalent is formatting, not rounding (UT-9).

### AI permission and recorded use

AI permission is the `ai_access_allowed` of the plan entry for the occurrence, labeled "הרשאת AI שהוקצתה" (7.1). It is shown as unavailable when the plan is unavailable and it is never inferred from a condition name, from messages or from chat eligibility (7.2). If the experienced `condition_id` differs from the planned one, the planned permission is shown as planned and the permission under the experienced condition is stated as not established (DV-8).

- **Minimum V1.** Every occurrence states "הצ'אט אינו זמין בגרסה זו. ההרשאה המוצגת היא גישה שהוקצתה בלבד" (MC-5). No interaction call is made and the absence of records is not presented as a finding (7.4).
- **Full V1.** Permission and recorded use are separate lines. Permission false with recorded messages shows both unchanged (7.5). Permission true with no messages shows MC-3 and says nothing about intent.

## Consistency and snapshot

### Recommendation

Each coherent server read runs in one short PostgreSQL transaction, read-only, at `REPEATABLE READ`, on a caller-owned SQLAlchemy `Session` that every participating provider read function receives. This is a **Joint proposal** (MA-4) and a convention for Monitoring's read endpoints only. It does not apply to writes or to the durable assignment lock, which Participants and Runtime commit in their own transactions (PR #13, DD-1). No transaction spans two requests.

Why. The overview reads the roster, the plan, the submissions and one progress result per participant. Under `READ COMMITTED` a participant can confirm a submission between the progress read and the submissions read, which shows an `in_progress` row next to a confirmed submission. Spec 03 treats that as read skew between two reads and not as a defect, but inside one load it would produce false contradictions. Alternatives: keep `READ COMMITTED` and re-read on contradiction (the deferred Recheck of Requirement 18, more reads); `SERIALIZABLE` (no benefit for reads, possible failures); a stored read model (contradicts 14.5).

### Mechanism

```python
@contextmanager
def read_snapshot(session_factory: sessionmaker[Session], clock: Clock) -> Iterator[ReadSnapshot]:
    db = session_factory()
    try:
        # Isolation and access mode must be set before the first statement. PostgreSQL fixes the
        # snapshot at the first snapshot-taking statement, not at BEGIN, and does not allow
        # changing the isolation level afterwards.
        db.connection(execution_options={"isolation_level": "REPEATABLE READ", "postgresql_readonly": True})
        read_marker = clock.now()        # application clock, taken just before the first provider read
        yield ReadSnapshot(db=db, read_marker=read_marker, consistency="shared_snapshot", broken=False)
    finally:
        db.rollback()                    # read-only. Ends the snapshot. Also the only exit of a broken one
        db.close()
```

The exact SQLAlchemy option names and their behavior with the chosen driver are verified at implementation. If the read-only option is not honored, the helper issues `SET TRANSACTION READ ONLY` as its first statement instead. Sync `def` endpoints run the helper in the thread pool.

### Ownership, failure and rollback

- **Transaction owner.** The snapshot helper. Providers never commit, roll back or close the session in a read function. A contract test per provider checks this (IT-3).
- **Read marker.** `read_marker` is the application clock reading just before the first provider read. It is a marker for display, not the database snapshot time. Responses call it "נקרא ב".
- **Concurrent final submission.** A confirmation committed after the first snapshot-taking statement is invisible to every later read of the load. The progress row and the submission stay mutually consistent, and the next refresh sees both. The test commits from a second connection after the first provider read and before the later ones (IT-5).
- **Recoverable failures.** Each provider call runs in a `SAVEPOINT`. A statement error rolls back to the savepoint, the snapshot stays valid and only that source is unavailable. A domain error raised in Python needs no rollback.
- **Broken connection.** The transaction is lost. The helper marks the snapshot `broken`, later gateway calls return `Failed("snapshot_aborted")` without touching the session, and the helper closes the session on exit. Nothing is retried inside the request. The researcher retries through Refresh.
- **Serialization failures** are not expected in a read-only transaction. If one occurs it is a technical failure of that source.
- **Bounds.** Each snapshot sets a `statement_timeout` with `SET LOCAL` from configuration so a stuck provider cannot hold the snapshot open.

### What the researcher is told

Every response carries `snapshot.read_marker` and `snapshot.consistency`. Different loads may legitimately differ, and the interface says so: "הרשימה והפרטים נקראים בנפרד ועשויים להשתקף בזמנים שונים". No consistency across endpoints is promised.

### Fallback if providers do not accept a session

Without `shared_snapshot`, gateways call the provider functions as they are, each in its own transaction. The response says `per_source`, each source carries its own read marker, and a visible note states "המקורות נקראו בזמנים שונים. אם יש סתירה, אפשר לרענן". Read skew is possible inside a load. The classification treats it explicitly: a confirmed submission for an occurrence whose row is missing or not `completed` is a contradiction and the state is unknown with that note. No hidden re-read is made (11.2). The researcher resolves it by pressing Refresh. Under `shared_snapshot` the same contradiction is a defect and is shown as conflicting evidence.

## Loads, endpoints and payloads

### Three logical loads

| Load | Endpoint (proposed, `GET`, base `/api/v1/researcher/experiments/{experiment_id}/monitoring`) | Provider calls under one snapshot | Contains | Never contains |
| --- | --- | --- | --- | --- |
| L1 roster and summary | `/overview` | `list_participants` once, `get_definition_labels` once, `get_execution_path` once per distinct (path, reference), `list_submissions` once for the experiment, `get_progress` once per assigned participant | Four primary fields per row, per-input status, state counts, coverage, integrity warning, metadata of unmatched Runtime records | Raw or partial output, messages, task content |
| L2 participant detail | `/participants/{participant_id}` | `list_participants` once (membership), `get_execution_path` once, `get_definition_labels` once or twice, `get_progress` once, `list_submissions` once with the participant filter | Occurrences with planned and experienced configuration, permissions, outputs, timing, outcomes, the mismatched and submitted-without-plan sections, `release_scope` | Messages |
| L3 Full V1 history | `/participants/{participant_id}/history` (registered only when the scope is `full`) | `list_participants` once, `get_execution_path` once, `get_progress` once, `list_submissions` once (experiment and participant filter, identifiers kept and output dropped at the gateway), `list_interactions` once | Messages grouped by occurrence, verification per group, unmatched message metadata, integrity warning | Submission output, timing |
| L4 task content (optional) | `/participants/{participant_id}/occurrences/{activity_id}/task-content` (registered only with `task_content_access`) | membership, plan and progress verification only, with no submissions and no history read, then `get_task_variant_content` once or twice | Typed content of the verified binding, echoing experiment, participant, activity and binding kind | Everything else |

**Call counts.** For 60 assigned participants on 2 paths, L1 makes 1 + 1 + 2 + 1 + 60 = 65 provider calls, each in a savepoint. L2 makes 5 or 6, L3 makes 5 and L4 makes 4 or 5. Response sizes, latency and memory are not estimated here. A smoke test with 60 synthetic participants and a long synthetic conversation measures them (IT-9), and any budget is set from that measurement.

L1 holds all raw outputs in memory for one request because `list_submissions` returns them. The gateway converts each record to an output-free fact immediately, so raw answers and messages never appear in a list response even though provider DTOs contain them. A lighter provider projection or a bulk progress read would remove both costs and needs explicit agreement (MA-8, CG-7). No fleet-wide chat load exists. Participants without a path skip the progress call (MA-2).

### Sequence of one detail open

```mermaid
sequenceDiagram
    participant B as Browser
    participant M as Monitoring API
    participant P as Provider services
    participant D as PostgreSQL
    B->>M: GET participants/id (L2)
    B->>M: GET participants/id/history (L3, only when the scope is full)
    Note over M,D: L2 and L3 each run their own read-only REPEATABLE READ transaction
    M->>D: BEGIN, snapshot fixed
    M->>P: list_participants, get_execution_path, get_progress, list_submissions (same Session)
    P->>D: reads
    M->>D: ROLLBACK
    Note over M,P: L3 also reads list_submissions (ids only) and list_interactions in its own snapshot
    M-->>B: L2 response with its read marker
    M-->>B: L3 response with its own read marker
    Note over B: Each response renders when it arrives. No value is derived across the two
```

### Wire shapes (illustrative, snake_case)

OpenAPI is authoritative once it exists. The frontend uses types generated into `shared/api/generated/` and never hand-written duplicates.

```python
class SourceStatus(BaseModel):
    source: Literal["roster", "labels", "plan", "progress", "submissions", "interactions"]
    status: Literal["current", "unavailable", "not_applicable"]   # "stale" is set by the browser only
    read_marker: datetime | None
    cause: Literal["provider_error", "not_supported", "not_recognized", "snapshot_aborted",
                   "partial", "ambiguous_reference"] | None

class StateDto(BaseModel):
    value: Literal["unassigned", "assigned_not_started", "in_progress", "completed",
                   "ended_without_completion", "unknown", "cancelled"]
    reason: str | None                    # code, for example "progress_read_failed", "conflicting"
    missing_evidence: list[str]           # codes. Hebrew comes from the frontend by code
    message_class: str | None             # for example "MC-19"

class CountDto(BaseModel):
    kind: Literal["fraction", "submitted_without_plan", "unknown", "dash"]
    confirmed: int | None
    planned: int | None
    submitted: int | None

class InputStatus(BaseModel):
    status: Literal["current", "unavailable", "not_applicable"]
    read_marker: datetime | None

class RosterRowDto(BaseModel):
    participant_id: UUID                  # route key only. Never shown as a label (13.1)
    participant_code: str
    path_id: UUID | None
    path_name: LabelDto                   # {status, text}
    state: StateDto
    count: CountDto
    indicators: list[Literal["read_problem", "technical_failure"]]
    inputs: dict[Literal["roster", "plan", "progress", "submissions", "labels"], InputStatus]
```

Row of P104 in L1:

```json
{
  "participant_code": "104104",
  "path_name": {"status": "available", "text": "מסלול א׳"},
  "state": {"value": "in_progress", "reason": "between_activities", "missing_evidence": [], "message_class": null},
  "count": {"kind": "fraction", "confirmed": 3, "planned": 4, "submitted": null},
  "indicators": [],
  "inputs": {"roster": {"status": "current", "read_marker": "2027-01-05T10:36:05.000Z"}}
}
```

The code `104104` is synthetic. `participant_id` is also sent, as the opaque route key. The overview response also carries `release_scope`, `snapshot`, `sources`, `summary.counts` for all states, `coverage` (`complete`, `affected_sources`, `integrity_warning`), and `unmatched`.

An `OccurrenceDto` of the detail carries `activity_id`, `position`, `planned` (variant, condition and `ai_access_allowed` with labels), `experienced` (the five identifiers with labels, or null), `status`, `timing`, `submissions`, `partial_output`, `technical_failure`, `permission` and `inputs`.

### HTTP behavior

All responses use `Cache-Control: no-store`, so the browser does not retain research content in its cache. Errors use the FastAPI `detail` shape with a stable `code` (`tech.md`).

| Case | Status and code | Page behavior |
| --- | --- | --- |
| Experiment unknown | 404 `experiment_not_found` | "הניסוי לא נמצא או שלא ניתן לאמת אותו" |
| Participant not on this experiment's Roster, or unknown | 404 `participant_not_in_experiment`, identical for both | "המשתתף לא נמצא בניסוי זה" with a link to the list |
| Malformed identifier | 422 | Shared handler |
| History requested in `minimum` | 404, route not registered | The frontend never calls it |
| Roster unreadable | 200, `sources[roster].status = unavailable`, `rows = null` | Whole-load rule below |
| Some inputs unreadable | 200 with per-input status and `unavailable` derived groups | Partial rules in "Freshness" |
| Unexpected exception | 500 through the shared handler | Whole-load failure |

Membership is validated server-side by finding `participant_id` in the `list_participants` result of the same snapshot, before any detail, history or content is built (13). Roster knowledge is never taken from the URL or from the browser.

## Freshness, refresh and honest separate loads

Refresh is manual. There is no timer, polling or background read (11.2). The server is stateless and keeps no earlier result. The server supplies every timestamp. The browser keeps the last successful response of each context in memory only, never in `localStorage`, `sessionStorage`, IndexedDB or the HTTP cache, and decides what is shown as stale (MA-6).

### Status and retention keys

A single load-level stale marker cannot describe a participant whose progress failed while the plan and submissions are fresh. The design therefore tracks three small things.

- **Per-input status.** Each row and each detail block carries `inputs`: for every input it used (`roster`, `plan`, `progress`, `submissions`, `labels`) a `status` (`current`, `unavailable`, `not_applicable`) and a read marker. The server never sends `stale`.
- **Derived-value groups.** A participant's derived values form named groups: `state`, `count`, `indicators`. The summary is its own group. A group is computed by the server only from inputs that are current in its snapshot, otherwise it is `unavailable` with the missing inputs.
- **Retention key.** The browser retains a group under `(context_key, participant_id, group)` as `{value, inputs}`, where `inputs` holds the read markers of the response in which the value was computed. A retained value is replaced as a whole or kept as a whole. Carrying it forward does not update `inputs`, so original provenance survives repeated partial failures.

Context keys: L1 is `experiment_id`. L2 and L3 are `experiment_id` plus `participant_id`, with separate generation counters and separate retained entries. L4 is `experiment_id`, `participant_id`, `activity_id` and the binding kind echoed by the server.

### Load states

```mermaid
stateDiagram-v2
    [*] --> Loading: open context
    Loading --> Current: all inputs current
    Loading --> Partial: some inputs unavailable
    Loading --> Failed: whole-load failure and nothing retained
    Current --> Refreshing: Refresh
    Partial --> Refreshing: Refresh or Retry
    Failed --> Refreshing: Retry
    Refreshing --> Current: all inputs current
    Refreshing --> Partial: some unavailable
    Refreshing --> StaleWhole: whole-load failure and a result is retained
    StaleWhole --> Refreshing: Retry
```

### Rules

1. **Context.** State is stored per key. A render selects data only when the stored key equals the current key, so a changed route never shows another participant's data, even for one frame.
2. **Latest only.** Every request increments its load's generation counter and carries an `AbortController`. A response applies only if its generation is the latest and the identifiers echoed in its body equal the current key (11.10). For L4 the echoed activity and binding kind must also equal the current selection, so a late response for task A never renders after switching to B.
3. **One refresh at a time.** While a refresh is running, Refresh and Retry are disabled and an in-flight guard blocks a second call (11.11). One Refresh on the detail page starts L2 and L3 together and counts as one.
4. **Whole-load failure** (network error, 5xx, unreadable roster). A retained response stays visible, entirely stale: "הנתונים מוצגים כפי שנקראו ב‑{read marker}. הרענון האחרון נכשל" with Retry (MC-6, 11.4). Rows and summary come from the same retained response and stay consistent. With nothing retained, an error with Retry is shown and no empty data (11.5).
5. **Partial result, progress failed for a participant** (R12.7, MA-1). The state is unknown with reason `progress_read_failed` in the row, the detail header and the summary, whether or not an earlier state exists. If a retained `state` group exists for that participant, the browser shows it beside the unknown state as "קודם: {state}, נקרא ב‑{read marker}", with the read markers of its original inputs. It is never shown as the current state, never counted and never combined with current inputs. A later failure keeps the last successfully read state as the earlier state, not the unknown one. The count group, whose inputs (roster, plan, submissions) are current, stays current, shown as "לא ניתן לעדכן את מצב ההשתתפות. אפשר לנסות שוב." The interface does not claim that the status changed or did not change.
6. **Summary.** The summary is computed by the server from one consistent classification. It counts the states of the rows of the same snapshot, so it always matches them (5.3). A participant whose progress read failed is counted as unknown (5.4), and the cards carry the incomplete coverage mark that names the progress source (5.5). This holds on a first load and after an earlier success. An earlier state shown beside an unknown one is never counted. A previous summary is shown only in a whole-load failure, together with the rows of the same retained response (rule 4). With no roster and nothing retained, the summary is unavailable (5.6).
7. **Success** clears the stale mark of every group whose inputs are all current (11.8).
8. **Separate loads.** L2 and L3 show their own read markers. The tab count comes only from L3 and only for a verified group. The header state comes only from L2. If a current L2 state differs from the L1 row, a note says "המצב השתנה מאז טעינת הרשימה" and the L1 row is not edited. L3 data that does not fit the L2 occurrence list (an `activity_id` L2 does not list) is shown with the note "ההיסטוריה כוללת פעילות שאינה ברשימה שנטענה. רעננו את הדף".
9. **Selection.** After a refresh the selected occurrence is revalidated. If its `activity_id` is no longer listed, the initial-selection rule applies.
10. **Membership rejection.** A 404 `participant_not_in_experiment` clears the retained L2, L3 and L4 entries of that key and shows the not-found page. Nothing stale is shown after a definitive rejection.
11. **Failure of one load.** A failed L3 (including `InteractionStoreError`) shows MC-2 in the conversation area only. A failed L2 with a retained L2 shows stale data. The other load is untouched (12.1).
12. **Statement.** Every page states "התצוגה מציגה את המצב ב‑{read marker} ואינה מתעדכנת מעצמה" (11.12).

L3's unmatched and excluded results stay in L3's own response fields and its own panel. They are never merged into L2 occurrence data or L1 counts.

**Failure illustration (first load, nothing retained).** The experiment of the seven-row fixture is loaded for the first time and the progress call for P109 fails. The row reads "109109 · מסלול ב׳ · מצב לא ידוע · 2 מתוך 4 · בעיית קריאה" with the explanation "לא ניתן לעדכן את מצב ההשתתפות. אפשר לנסות שוב." The count stays current because its inputs were read. The other six rows are unchanged. The coverage bar names the progress source, and the state cards count P109 under "מצב לא ידוע" and carry the coverage mark. After an earlier successful load, the same failure gives the same row and the same cards, and the row also shows "קודם: בביצוע, נקרא ב‑12:31:40" beside the unknown state.

### Decision MA-1: classify unknown now

Decided by Maor on 2026-12-28 (DG-14). A participant with a failed progress read is unknown in the row, the detail header and the summary, and the earlier state is shown beside it as a labeled earlier fact. The participant may have moved on since the earlier read, so an old state must not read as the current one. The summary always matches the rows of one snapshot (5.3, 15.2), and the browser manages no summary of its own for this case. The cost is that more participants read as unknown while a source fails.

The rejected alternative kept the earlier state as the displayed state, marked stale. It needed rows of mixed times and a stale summary beside current rows. Requirement 12.7 was changed in the same pull request.

## Researcher interface

### Routes

All routes sit under the Spec 01 shell and its loader (U-13). The Monitoring feature exports its route object with the tab `handle` and imports nothing from other features.

| URL | Content |
| --- | --- |
| `/researcher/experiments/:experimentId/monitoring` | List page (roster, summary). Accepts `?status=<state>` and `?participant=<participant_id>` |
| `/researcher/experiments/:experimentId/monitoring/participants/:participantId` | Detail page. Accepts `?status=<state>` to remember the list filter |

`?participant=<participant_id>` is the deep link proposed by Spec 02 (DD-7). The list page replaces it at once with the detail route (`navigate(..., { replace: true })`). The identifier is an opaque UUID, not a participant code, so 13.4 is respected. The route area is distinct from participant-facing screens (13.7). The route separation is not production access control, and the page states this (MC-20).

URLs carry only enumerated values and opaque identifiers. Participant codes, answers, messages and credentials never appear in a URL, a log line, `localStorage`, `sessionStorage` or the HTTP cache (13.3, 13.4). A hook-level test spies on the Storage API (FT-6).

### Frontend structure

```text
frontend/src/features/monitoring/
  routes.tsx                       route objects with tab metadata
  api/monitoringApi.ts             wrappers over shared/api and generated types
  MonitoringLayout.tsx             synthetic-use notice, retained roster context, refresh bar
  list/RosterPage.tsx
  list/StatusSummaryCards.tsx
  list/RosterTable.tsx             rows and the code link
  list/UnmatchedSection.tsx
  detail/ParticipantDetailPage.tsx route wrapper: params, breadcrumbs, previous and next
  detail/ParticipantDetail.tsx     reusable: header, master-detail
  detail/ActivityList.tsx
  detail/ActivityDetail.tsx        independent of layout
  detail/TimingBlock.tsx
  detail/SubmissionView.tsx
  detail/PartialOutputView.tsx
  detail/ConversationHistory.tsx   local, Full V1
  detail/TaskView.tsx              capability-gated, collapsed
  hooks/useRosterOverview.ts
  hooks/useParticipantDetail.ts    coordinates L2 and L3
  hooks/useRetainedLoad.ts         generation, abort, retained value, stale rules
  model/rosterModel.ts             pure: filter by state, neighbors
  model/formatTime.ts              pure: zone, precision
  messages.he.ts                   Hebrew by state code, reason code and message class
```

`ActivityDetail` receives one occurrence, its history group and display options as props. It uses no router, no layout and no hook, so a later comparison or print view can reuse it. No comparison mode is built in V1.

`useRetainedLoad` signature and rule:

```typescript
type Load<T> =
  | { kind: 'loading' }
  | { kind: 'error'; retry: () => void }                              // nothing retained
  | { kind: 'ready'; data: T; stale: boolean; staleSince?: string; retry?: () => void };

function useRetainedLoad<T>(key: string, fetcher: (signal: AbortSignal) => Promise<T>): {
  load: Load<T>;
  refresh: () => void;           // no-op while a request is in flight
};
```

`useParticipantDetail(experimentId, participantId)` calls `useRetainedLoad` twice (L2 and L3) and returns both loads. Selection of the occurrence is component state keyed by `participantId`.

### List page

- **Four primary fields only** (2.1): participant code, path name, state, count. Everything else is a supplementary indicator: a chip "בעיית קריאה" when any input of the row is unavailable or retained as stale (2.9) and a chip "תקלה טכנית מתועדת" (10.8). Indicators carry an icon and text, never color alone (15.3).
- **Count.** "3 מתוך 4" is rendered inside `<bdi>`, with `aria-label="3 מתוך 4 פעילויות עם הגשה מאושרת"`. When the plan is unavailable the cell reads "2 הוגשו ללא תוכנית". Unassigned shows "—" with `aria-label="אין ספירה: לא הוקצה מסלול"` (6.7, 6.11).
- **Rows.** A native table. The participant code is a link to the detail route, so keyboard and screen readers have a real target. The whole row is also clickable for pointer users and delegates to that link. The link has a visible focus ring from the theme.
- **Order.** The server order, stable while the roster is unchanged (1.6). Spec 02 orders by creation time then id.
- **Notice.** A permanent non-dismissible banner states MC-20: "תצוגה זו מיועדת להדגמות סינתטיות בלבד. היא מציגה קודי כניסה ללא התחברות חוקר ואסור להשתמש בה עם משתתפים אמיתיים".
- **Empty and error states** are distinct (15.7): loading skeleton, "אין משתתפים בניסוי זה" for a known empty roster, "לא ניתן לאמת שהניסוי קיים" when unverified, an error with Retry when nothing loaded, and the stale bar.
- **Integrity and coverage.** When `coverage.complete` is false, a bar above the cards says the coverage is partial and names the affected sources (progress, submissions, plan). When `integrity_warning` is true it adds only MC-22: "חלק מהנתונים שהוחזרו לא אומתו כשייכים לניסוי זה ולא נכללו. הכיסוי חלקי". It adds no number.
- **Unmatched section** "רשומות שלא הותאמו" appears only when the list is not empty, shows metadata (kind, task variant label, times, `duration_ms`) and the text of MC-24. It shows no output.
- **Navigation.** A link to the Participants tab of the same experiment. Monitoring offers no control that creates, changes, cancels or edits (14.7).

### Status cards

Six cards show the six state counts, in this order: טרם הוקצה, הוקצה אך טרם התחיל, בביצוע, הושלם, הסתיים ללא השלמה, מצב לא ידוע. The seventh, בוטל, exists only when `cancellation` is true. Every count is always shown, including zeros and unknown (5.4). The counts sum to the number of rows (5.2), and no total card exists.

As a secondary enhancement (MA-5), the cards are toggle buttons that filter the loaded roster in the browser. One card at a time can be selected. The selected card has `aria-pressed="true"`, a thick outline, a check icon and the text "מסונן". A clear action "הצג את כל המשתתפים" removes the filter. A state with no participants shows "אין משתתפים במצב זה". The selection is stored as `?status=in_progress` in the URL and survives reload and the detail page. The counts on the cards always come from the whole roster and do not change with the filter. A filtered view shows "מוצגים בסינון: 3" and no total.

If coverage is incomplete, the cards carry the coverage mark. If the summary is unavailable (roster failed, nothing retained), the cards show "לא זמין" and never zero (5.6).

### Detail page

- **Breadcrumbs.** "ניסויים / {experiment} / מעקב / {participant code}". The code is shown through `<bdi>`.
- **Return.** "חזרה לרשימה" goes to the list URL with its `status` and restores the scroll position. The retained roster lives in `MonitoringLayout`, so returning does not refetch the roster for display and the scroll offset is kept in memory there.
- **Previous and next.** Optional. The neighbors come from the roster order, using the participant's index in the unfiltered order and picking the nearest participant that matches the current `status` filter. Membership changes after a refresh therefore never break navigation. If the current participant no longer matches the filter, the position reads "מחוץ לסינון הנוכחי". The arrow icons are directional and follow RTL: "הקודם" uses the right-pointing arrow in RTL.
- **Direct entry.** The page loads L2 by itself, and L3 only after L2 returns `release_scope` equal to `full`, unless the retained layout context already knows the scope. The roster is not loaded in the background (11.2). Previous and next are omitted on direct entry, and "חזרה לרשימה" loads the list. A participant outside the experiment shows the 404 page above.
- **Header.** Code, path name, state with its explanation, count, plan source ("התוכנית נקראה לפי הגרסה שהוקצתה"), both references with their sources if they differ (3.13), source status chips, last update time and Refresh.
- **Master-detail.** One ordered activity list at the inline start (the right in RTL), the selected occurrence at the inline end (the left). Below the `md` breakpoint they stack, with the list first, and selecting an item moves focus to the detail heading.
- **Initial selection.** The occurrence that is `in progress`. Otherwise the highest-position started occurrence. Otherwise the first planned occurrence. Without a plan, the first submitted occurrence. In the P104 illustration it is mobile plan B.
- **Future occurrences** are selectable. They show the planned configuration and "טרם התחילה" (or "לא נקבע אם התחילה"), "המדידה טרם החלה" and no outputs.
- **ActivityDetail order.** Top: occurrence name from labels, position, status, planned permission with its note. Then the timing block with units. Then, only in Full V1, the collapsed TaskView "תוכן המשימה שהוקצתה" when `task_content_access` is present. Then tabs "תשובה" and, in Full V1, "שיחה (מדומה)". The tab label shows "· 4 הודעות" only after L3 returned a verified group.
- **Sections outside occurrences** in the detail: "הוגשו ללא תוכנית" (3.15), "הגשות שאינן תואמות לתוכנית" (6.16) and the participant-level technical failure note.
- **Text rendering.** Answers and messages are React text nodes inside an element with `white-space: pre-wrap`, `overflow-wrap: anywhere`, `unicode-bidi: plaintext` and `dir="auto"`. Long text scrolls inside a focusable region with an accessible name. Markup is never interpreted. No `dangerouslySetInnerHTML`.

### Hebrew message examples

Final wording belongs to review. Each example is tested against its Must convey and Must not convey items (FT-5). The message class is exposed as a `data-message-class` attribute so tests can read it (21.5).

| Class | Example | Situation |
| --- | --- | --- |
| MC-1 | לא תועדה תשובת מערכת להודעה זו. | Only with `pairing_guarantee` |
| MC-2 | לא ניתן היה לקרוא את היסטוריית השיחה. אפשר לנסות שוב. | L3 failed |
| MC-3 | קריאה תקינה לא החזירה הודעות מתועדות לפעילות זו. | Verified occurrence, empty list |
| MC-4 | לא ניתן לאמת את המשתתף או את הפעילות, ולכן ההיסטוריה אינה מוצגת. | Linkage not verifiable |
| MC-5 | הצ'אט אינו זמין בגרסה זו. ההרשאה המוצגת היא גישה שהוקצתה בלבד. | Minimum V1 |
| MC-6 | הנתונים מוצגים כפי שנקראו ב‑12:31:40 (שעון ישראל, UTC+2). הרענון האחרון נכשל, ואפשר לנסות שוב. | Stale |
| MC-7 | לא ניתן לטעון את ההגשות של משתתף זה. אפשר לנסות שוב. | One source failed |
| MC-8 | מצב לא ידוע. הראיות אינן מספיקות, סותרות או שלא נקראו. חסר: קריאת ההתקדמות לא הושלמה. | Missing evidence |
| MC-9 | תוכנית המסלול אינה זמינה. הפעילויות שהוגשו מוצגות ללא אימות מול תוכנית, והמספר אינו מדד להתקדמות. | No plan |
| MC-10 | טקסט חלקי שנשמר. זו אינה הגשה והיא לא נספרה. | Partial output |
| MC-11 | תוכן שהוקלד אצל המשתתף ולא הגיע לשרת אינו מוצג כאן. | Every output area |
| MC-12 | נרשמה תקלה טכנית בפעילות זו. | Occurrence failure |
| MC-13 | העמוד לא הצליח לטעון נתונים. זו בעיית קריאה ואינה תקלה שנרשמה בפעילות המשתתף. | Read problem |
| MC-18 | הערך המתועד אינו תקין. הערך המקורי מוצג ללא שינוי. | Negative duration |
| MC-19 | לכל הפעילויות המתוכננות יש הגשה מאושרת, ו‑Runtime לא דיווח על השלמת ההשתתפות. | Four of four, no finish |
| MC-20 | תצוגה זו מיועדת להדגמות סינתטיות בלבד. היא מציגה קודי כניסה ללא התחברות חוקר ואסור להשתמש בה עם משתתפים אמיתיים. | Layout banner |
| MC-21 | הודעות העוזר בגרסה זו מגיעות מצ'אט מדומה. | History tab |
| MC-22 | חלק מהנתונים שהוחזרו לא אומתו כשייכים לניסוי זה ולא נכללו. הכיסוי חלקי. | Excluded record |
| MC-23 | קיימת הגשה שמורה שאינה תואמת לתוכנית: מסלול, הגדרה, פעילות, גרסת משימה או תנאי. היא מוצגת בנפרד ואינה נספרת כהתקדמות מתוכננת. | Mismatched submission |
| MC-24 | רשומה ששייכת לניסוי זה לא הותאמה למשתתף או לפעילות מתוכננת ומוצגת בנפרד. | Unmatched record |

Deferred classes MC-14 to MC-17 are worded when Requirements 17 to 19 are built.

Concrete screen snippets at the illustration snapshot:

- List row of P107: "107107 · מסלול א׳ · מצב לא ידוע · 4 מתוך 4". Under the row's explanation: MC-19.
- List row of P109, whose progress read failed while the plan and submissions read: "109109 · מסלול ב׳ · מצב לא ידוע · 2 מתוך 4 · בעיית קריאה". Detail header: MC-8 with "חסר: קריאת ההתקדמות לא הושלמה" and "לא ניתן לעדכן את מצב ההשתתפות. אפשר לנסות שוב." The summary cards count P109 as unknown and carry the coverage mark. After an earlier success the row also shows "קודם: בביצוע, נקרא ב‑12:31:40" (MA-1, MT-4).
- Whole-page stale: "הנתונים מוצגים כפי שנקראו ב‑12:31:40 (שעון ישראל, UTC+2). הרענון האחרון נכשל, ואפשר לנסות שוב" with a Retry button.
- Missing evidence in P102 without `progress_completeness`: "מצב לא ידוע. חסר: לא נקבע אם התחילה פעילות, כי הקריאה אינה מבטיחה שכל פעילות שהתחילה מוחזרת".

### Accessibility and layout

MUI with the shared theme and Heebo, RTL direction set once by the app. Contrast, 200 percent enlargement and focus are implementation targets, and compliance is not claimed (15.5). Directional icons mirror in RTL and non-directional icons do not (15.6). Every state has an icon and text. The Refresh bar announces completion and failure through a polite live region. Status cards, tabs and the activity list have visible focus indicators and keyboard operation. MUI icons only.

## Full V1 conversation history

Full V1 with a fully functioning mock history is the target, and it is a Full V1 acceptance gate after XD-10 is approved. Withheld history under the `drafted` profile is an honest fallback and is not a successful Full V1 demonstration. Minimum V1 makes no interaction call and registers no history route (7.4).

With the participant detail open and the scope known to be Full, the browser requests L3 together with L2, whatever tab is visible (16.1, MA-7). Fetching only when the tab opens is an alternative and needs a requirements change. On direct entry the scope is not yet known. The client does not load L1 to learn it. L2 returns `release_scope`, and L3 starts after L2 returns `full`, so a direct link costs one extra round trip and a Minimum V1 link never starts L3. The history route is also absent on the server in `minimum`, so a stray request makes no interaction call.

### L3 algorithm

1. Open a snapshot. Validate Roster membership of the requested participant (404 otherwise).
2. Read the plan if `plan_access` and the participant has a path, then `get_progress`, then `list_submissions` for the experiment and the participant (link check, below), then `list_interactions(db, participant_id)` once without `activity_id`. L3 does not rely on L2, which may be a different snapshot.
3. A **verified occurrence** is a planned occurrence of the resolved plan or an occurrence with a Runtime row of the requested participant (16.2).
4. Apply the message decision table: binding first, then guarantees, the link check, verification, linkage.
5. Group accepted messages by `activity_id`. Order groups by plan `position`, then by Runtime position for occurrences outside the plan. Provider group order carries no meaning (PR #14, OD-12). Order messages by `sequence` and never reorder, merge or complete them (16.6, 16.7).
6. Return per group: `verification`, `read_status`, `message_count` (only for a verified group read successfully and not tainted), and messages with `interaction_id`, `sequence`, `sender`, exact `content` and `created_at`. Return separately the unmatched-message metadata and `integrity_warning`.

**Link check (defensive, proposed).** The check enforces the XD-10 rule of at most one confirmed submission per participant and `activity_id` in L3 itself. The id-only read is scope-checked like any Runtime read, and only `(activity_id, submission_id)` pairs are kept, so the history response contains no answers. A successful read with no submission for a started occurrence shows the chat. Exactly one distinct id shows the chat. Two or more distinct ids withhold it as ambiguous. A failed or tainted read leaves the link unverifiable: the conversation is withheld without an empty claim, with MC-4 and Retry, and the rest of L3 is unaffected. The check costs one provider call and does not replace the contract guarantee.

### Result matrix per occurrence

| Verification | Read | Shown | Class |
| --- | --- | --- | --- |
| Verified | Succeeded, messages present | Messages and a count | MC-21 on the tab |
| Verified | Succeeded, empty, read not tainted | "קריאה תקינה לא החזירה הודעות מתועדות" | MC-3 |
| Verified | Failed (`InteractionStoreError` or technical) | "לא ניתן היה לקרוא את היסטוריית השיחה" with Retry | MC-2 |
| Not verifiable, withheld, tainted, ambiguous or link check unavailable | Any | "לא ניתן לאמת את המשתתף או הפעילות" and no empty claim | MC-4 |

Permission and recorded use are separate lines. A no-AI occurrence with verified messages shows both facts unchanged and the messages stay readable. Contradictory verified evidence is never suppressed. A not-started occurrence with a planned entry and no messages shows MC-3 without any claim about intent.

Each message shows sender ("משתתף" or "עוזר (מדומה)"), sequence, `created_at` with its zone and exact text as plain text. The page says the assistant text comes from a mocked chat (16.14). Per PR #14, a participant message's `created_at` is the proposed receipt time and an assistant message's is the proposed production time. These are shown as recorded. Monitoring never infers authorization, delivery, reading, reliance, pairing or participant behavior from them, and it does not classify messages timed after the occurrence's `ended_at`, because the overlap treatment belongs to Spec 03 and 04 (XD-8).

### Pairing and failed attempts (XD-9)

PR #14 (JD-1) proposes one transaction per turn, so a failed turn leaves no record and every committed participant message has its answer directly after it. Both developers support this for synthetic Full V1 (Yehli in PR #10, and Maor, who owns this spec, in his PR #14 review), so it is the working decision, and it is written into the Agreed contract `ai-interaction-records-access` (2026-12-22). The earlier Spec 05 OD-9 recommendation of a durable prompt with a pairing link is superseded for synthetic data. Its research consequence, lost failed prompts, is for the supervisors to revisit before any pilot (MA-21). Monitoring still supports both shapes.

- Under `pairing_guarantee` a participant message with no answer directly after it may be stated as "לא תועדה תשובת מערכת להודעה זו" (MC-1), qualified by the read marker for the last message (16.15). Under atomic pairs this does not occur.
- Without the guarantee the ordered records are shown with no statement about a missing response (16.11), and a stored unanswered prompt is preserved regardless (16.9).
- Monitoring never says a response was generated, lost or failed (16.12).

### Rendering long conversations

All messages of the participant are in L3. The conversation tab renders lazily: the active occurrence is mounted, turns beyond the first 20 render on "הצג עוד" in blocks, and no text is cut or summarized. No truncation is applied server-side, because no pagination is agreed. IT-9 includes a long synthetic conversation.

## Optional task content section (Full V1 extension)

Maor requested a collapsed section labeled "תוכן המשימה שהוקצתה" above the tabs. It needs `experiments.get_task_variant_content`, which the contract allows only for Runtime (14.2). Until both leads approve the contract change and it is merged, `task_content_access` is absent from the profile, the route is not registered, the section is not rendered and no read is made (MA-9).

When approved:

- **Binding.** The endpoint accepts a participant and an `activity_id`, verifies membership, plan and progress (no submissions and no history read), and calls the provider with `(task_variant_id, definition_ref)` taken from the verified plan entry or the experienced row. The browser never supplies a variant or reference. The response echoes the experiment, participant, activity and binding kind, and the browser applies it only if all four equal its current selection (CP-9). A late response for another occurrence is discarded, and a membership rejection clears the retained entry.
- **Planned and experienced.** If both exist and differ, two sections are offered, each labeled with its source: "לפי התוכנית" and "לפי מה שתועד בהתחלת הפעילות". They are not merged.
- **Rendering.** By `task_type` and `schema_version`. `plain_text` shows instructions, scenario and source materials as plain text. `mobile_plan` shows the two offers and their fields as read-only text sections, aligned with the typed content of Spec 01 and the Runtime ownership of presentation (Spec 03 U-8). An unsupported type or version shows "סוג התוכן אינו נתמך בתצוגה זו" and nothing else.
- **Caveat.** The section says "זהו תוכן הגרסה כפי שהוגדרה. אין בכך הוכחה לאופן שבו הוצג למשתתף". It never claims the participant saw it.
- **No bypass.** Monitoring does not copy or cache content, does not read the latest definition and does not let the browser call Experiments.

## Deferred proposals and seams

| Item | V1 treatment | Seam kept |
| --- | --- | --- |
| Review Checks 1 to 5 (Requirement 17), Recheck (18) | Not built. They are Full V1 proposals outside `docs/release-scope.md` and are cut first (XD-12, OD-6) | The classification and evidence functions are pure and accept the same inputs the checks need. A later `checks.py` consumes them. No DTO field or empty UI is reserved |
| Cancelled state (Requirement 19) | Not built. Spec 02 defers cancellation | The state enum has `cancelled`. Rule 1 and the seventh card appear only when the profile has `cancellation` |
| Participation-level end evidence | Unreachable | Rule 6 is present and tested with fakes |
| Export, advanced filtering, polling, scoring, statistics, quotas | Out of scope (14.9, 20.x) | None |

The **mandatory integrity safeguards** are not part of the deferred checks. Scope isolation, the Full Configuration Match, the Integrity Warning, coverage marking and the fallbacks are in the core delivery.

When Review Check 5 is built it needs the permission under the experienced condition. No operation maps a condition to its permission, so it is `unverifiable` where the experienced and planned conditions differ (MA-18).

## Cross-spec alignment register

Status words follow `docs/open-decisions.md`. Deadlines use its vocabulary: provisional Design, final Design, shared foundation, dependent implementation, real study. The prototype target is 24 December 2026 and the demonstration is 7 January 2027. Nothing here is approved beyond what an Agreed contract states. Statements of Yehli's positions are review evidence supplied to this revision (see sources) and are support in principle, not contract approval.

### Maor's choices (Local)

| ID | Source | Problem and proposal | Rationale | Alternative and downside | Affects | Fallback | Status, approver, deadline |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MA-1 | 12.7, 5.3, 11.7 | A failed progress read classifies the participant as unknown now and shows the earlier state beside it | Rows and summary use one set of inputs, and an old state is never read as current | Keeping the earlier state as the displayed state, marked stale. It needs a stale summary and mixed-time rows | Spec 05 requirements | Baseline | Decided 2026-12-28 (DG-14). Maor. Requirement 12.7 changed |
| MA-2 | 4.2 | Skip the progress call for participants without a path | An unassigned participant cannot be locked | Call for everyone. More calls, no gain | Spec 05 | Call for everyone | Local. Maor. Provisional Design |
| MA-5 | 5.2, 20.8, FR-44 | Single-select state filter on the cards, URL `status`, no total card | A minimal scanning aid that respects 5.2 | No filter. A total card breaks 5.2 | Spec 05 UI | Plain counts | Local, secondary. Maor. Final Design |
| MA-6 | 11.4, 11.7, 14.6 | The server is stateless. The browser keeps retained groups in memory only | No second authoritative state | A server cache with per-user keys and invalidation | Spec 05 | Error only | Local. Maor. Provisional Design |
| MA-7 | 16.1 | History is a separate load started with the detail | Meets 16.1 and isolates failures | Fetch on tab open. Needs a requirements change | Spec 05 | Tab-only | Local. Maor. Final Design |
| MA-14 | 6.16, 12.4, 12.12 | With a resolved plan, a mismatched submission goes to 6.16. Only an unresolved plan with an inconsistent path or reference needs a home: Unmatched Record | No credit, nothing hidden | Hide it. Loses evidence | Spec 05 requirements | None | Open. Maor. Next requirements revision |
| MA-15 | 10.1, 3.9 | `not started` is derived, not a provider row | Contract and PR #12 return started rows only | Accept a provider row. Claims configuration for an unstarted activity | Spec 05 requirements, Spec 03 | None | Open. Maor with Yehli informed |
| MA-16 | 9.11 | Display in Asia/Jerusalem with the zone stated, exact UTC in the title, fractional digits kept | Readable and lossless | Display UTC | Spec 05 UI | UTC | Local. Maor. Provisional Design |
| MA-17 | 12.4, 13.1 | The unmatched section shows metadata only | Keeps content out of L1 | Fetch content on demand. A fifth load | Spec 05 | None | Local. Maor. Provisional Design |

### Joint recommendations for Yehli

| ID | Source | Problem and proposal | Rationale | Alternative and downside | Affects | Fallback | Status, approvers, deadline |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MA-3 | XD-10, 16.8, 16.16, 12.15 | All three guarantees in the contracts, and the reading in "Evidence model". Chat on a verified started occurrence is preserved without a submission, ambiguous joins are withheld | Prevents joining records of the wrong participant | An experiment-scoped record key in `ai_interaction`. A contract change and migration | Specs 02, 03, 04, 05. `ai-interaction-records-access`, `runtime-results-access` | `linkage_guarantees` absent: history withheld. This is a fallback, and Full V1 is met only when the guarantees hold in the real modules | Carried by the Agreed `ai-interaction-records-access.md`, Linkage (2026-12-22), which states the three guarantees and the withholding rule |
| MA-4 | `shared-conventions` open decision 2, XD-4, PR #14 | Provider read functions take the caller's `Session` first, never commit and export their error classes. Monitoring owns the read-only `REPEATABLE READ` snapshot. Reads only. The durable assignment lock (PR #13) is untouched | One snapshot per load removes false contradictions | Keep `READ COMMITTED` and re-read (deferred Recheck) | All providers. `shared-conventions` | `per_source` consistency with a visible note | Carried by the Agreed `shared-conventions.md`, decision 9, and `ai-interaction-records-access.md` (2026-12-22). The snapshot is a convention of the `monitoring` read endpoints |
| MA-8 | CG-7 | A submission projection without output, and a bulk progress read | Removes 60 progress calls and raw outputs in L1 | Keep per-participant calls | `runtime-results-access` | Per-participant calls, outputs dropped at the gateway | Optional. After the demo |
| MA-9 | Maor's request | Allow `monitoring` to call `get_task_variant_content` under a verified binding, aligned with Spec 01 and 03 typed content | Shows the assigned task | Runtime-only access | `experiment-definition-access`, Specs 01, 03 | Section omitted | Open. Dependent implementation of the extension |
| MA-10 | JD-4, Spec 03 PA-13 | One shared release-scope setting, default `minimum`, history route registered only for `full` | One scope for all modules | A setting per module | `core/config`, Specs 03, 04 | `minimum` | Proposal. Shared foundation |
| MA-11 | XD-3, CG-1, CG-2, PR #11 review | Read-only `get_execution_path` for `monitoring`. `list_participants` carries `definition_ref`, signals an unknown experiment and has a deterministic order. An explicit `position` per activity, and the labels operation's allowed callers aligned | Plan, denominator, permission and stable order | Labels and Runtime facts only | `experiment-definition-access`, `participant-entry-and-assignment`, Specs 01, 02 | `plan_access`, `roster_extension` absent: sections 3.15 and 6.8 | Carried by the Agreed `experiment-definition-access.md` and `participant-entry-and-assignment.md` (2026-12-22) |
| MA-12 | XD-4, CG-3 to CG-6 | Verification establishes membership only. `get_progress` returns existing started rows and the finish time if present. Empty `activities` and no finish apply only when no progress exists. Fix the misleading sentence in `runtime-results-access.md` that ties "known" to empty results. Also `session_finished_at`, the measurement indicator, no `not_started` rows | A safe negative inference and completion | Unknown for all of them | `runtime-results-access`, Spec 03 | Capabilities absent: more unknown | Carried by the Agreed `runtime-results-access.md` (2026-12-22) |
| MA-13 | XD-8, XD-9, PR #14 JD-1, JD-2, JD-7 | Atomic mock pairs for the synthetic demo. The pairing guarantee, `created_at` meaning, `InteractionStoreError` and the session parameter in the contract. XD-8 stays conditional | Simplest safe history | Durable prompt with a pairing link (Spec 05 OD-9). More fields | `ai-interaction-records-access`, Spec 04 | Ordered history with no pairing statement | Carried by the Agreed `ai-interaction-records-access.md` (2026-12-22). Whether lost failed prompts are acceptable stays a research decision (MA-21) |
| MA-18 | XD-12, OD-6, DV-8 | Requirements 17 to 19 stay deferred and the release scope is not changed here | Time | Build the checks | `docs/release-scope.md`, Specs 03, 05 | Not built | Partly established. Integration plan |

### Supervisors and research

| ID | Source | Decision | Deadline |
| --- | --- | --- | --- |
| MA-19 | OD-1, OD-3 | Whether the six display states match the research participation states and what בביצוע between activities means | Before the real study |
| MA-20 | XD-5 | Start and end semantics behind `duration_ms`. Monitoring shows stored values and sources and decides nothing | Before final Design of 03 and 05, and before the real study |
| MA-21 | XD-9, XD-11 | Retention of failed prompts and unrelated questions | Before the pilot |
| MA-22 | OD-14, OD-15, XD-13 | Researcher authorization and a blinded evaluator view. Monitoring is not for evaluators | Before any real participant |

## Correctness properties

| ID | Property |
| --- | --- |
| CP-1 | The Roster equals the provider list. No participant is added from another source. Order is deterministic (1.2, 1.6) |
| CP-2 | `classify` is a pure function of its inputs and profile and returns exactly one state |
| CP-3 | The state counts of the summary sum to the number of rows, and a row's state equals the detail's state for the same inputs (5.2, 5.3) |
| CP-4 | Rules 8 and 9 are produced only with a resolved plan where required, `progress_completeness`, a clean read, successful submissions evidence and no contradiction (4.3, 4.5) |
| CP-5 | `confirmed_count` is the number of distinct planned `activity_id` with at least one confirmed record that passes `full_match`, whatever the number of records or submission ids. It is at most `planned_count`. Integrity violations change the state and the chat, not the count (6.1, 6.4) |
| CP-6 | For injected excluded records carrying unique sentinel identifiers and text, no serialized response contains a sentinel, even when an excluded record shares an identifier with a legitimate one, and `integrity_warning` is true (12.14) |
| CP-7 | A request writes nothing. The transaction is read-only. No write function of another module is imported (14.1, 14.4) |
| CP-8 | Under `shared_snapshot` all sources of a load report one read marker and the snapshot is `repeatable read`. Under the fallback each reports its own and the response says `per_source` |
| CP-9 | A late response never replaces a newer one, and a response for another context, participant, activity or binding is never rendered (11.9, 11.10) |
| CP-10 | The state completed appears only with `session_finished_at`, a clean read and no contradicting evidence. `N of N` alone never yields it (4.10) |
| CP-11 | A recorded duration is shown unchanged. Zero stays zero. An absent value never becomes zero (9.3, 9.4, 9.8) |
| CP-12 | In Full scope, with a successful read, verified linkage and a successful link check, a message on a verified started occurrence is shown even when the check found no submission, with its text exactly as returned (16.6, 16.7) |
| CP-13 | No code, answer, message or credential appears in a URL, a log line or browser storage (13.3, 13.4) |
| CP-14 | Capability gating: every state or inference that requires a capability is produced only when the profile has it. A profile without a capability never changes the classification of a participant whose derivation does not use it |
| CP-15 | Assigned AI permission and recorded use are separate fields and neither is derived from the other (7.5, 7.7) |
| CP-16 | Output, a progress row or partial output is attached to a planned occurrence only if `full_match` holds on all seven fields. A record that differs in path, reference, `activity_id`, variant or condition is never attached and is routed to 6.16 or to the unmatched section (8.8). Messages never pass through `full_match` |
| CP-17 | In L2, L3 and L4 nothing is attached to the selected participant unless its `participant_id` equals the requested one, whatever the `activity_id` |
| CP-18 | A read in which any record was excluded for scope or binding never yields an empty-history statement |

## Error handling

Provider errors, snapshot failures and HTTP mapping are in "Gateways and read outcomes" and "HTTP behavior". The frontend maps `detail.code` to Hebrew through the shared error layer (15.8). A message contains no internal identifier, stack trace or research content (12.8, 21.4). A read problem (MC-13) and a recorded technical failure (MC-12) differ in wording and icon (10.5).

## Testing strategy

All tests use synthetic data and no live model. Backend tests are pytest. Frontend tests are Vitest with React Testing Library and cover only the logic listed. Integration tests use real PostgreSQL with contract-conforming provider fakes until the real modules exist, and run again against the real modules at the integration checkpoint. This design does not claim that any test has run.

### Backend unit tests (`tests/unit/monitoring/`)

| ID | Covers |
| --- | --- |
| UT-1 | Table-driven classification of every rule under the `current`, `drafted` and `full_history` profiles (CP-2, CP-4, CP-10) |
| UT-2 | Capability gating (CP-14) |
| UT-3 | Dormant states with fakes: `failed`, `incomplete`, `timed_out`, `pre_start_failures`, partial output, cancellation, rule 6 |
| UT-4 | The Runtime record decision table. Includes participants A and B on the same path sharing an `activity_id`, a resolved-plan path mismatch (assigned path A, recorded path B), the same experiment and participant with a different reference, a partial output with a different condition, an unresolved plan with a progress row, and a record without `experiment_id` (CP-16, CP-17) |
| UT-5 | Counts: repeated delivery of one `submission_id`, distinct ids with one matching and one mismatching submission (count once), distinct ids with none matching (count zero), repeated variants, empty plan, unassigned (CP-5) |
| UT-6 | Timing view: zero, absent, in progress, negative, conflicting durations, unavailable with and without cause |
| UT-7 | The message decision table: pair binding, a message of participant B returned for A, tainted read, missing guarantees, link check with zero, one and distinct ids, link check failed or tainted, unmatched (CP-17, CP-18) |
| UT-8 | Gateways: named errors, `InteractionStoreError` mapped to a failed read and not to NotFound or empty, broken connection, no generic catch |
| UT-9 | Sentinel leak property over whole serialized responses (CP-6) |
| UT-10 | Import boundary of `monitoring` (CP-7) |
| UT-11 | No-plan consistency: rows versus submissions by `activity_id` without planned credit, and a submission with no progress row (conflict, never "not started") |
| UT-12 | Message class codes are present in responses (21.5) |

### Backend integration tests (`tests/integration/monitoring/`, real PostgreSQL)

| ID | Covers |
| --- | --- |
| IT-1 | The snapshot is `repeatable read` and read-only (`SHOW`) |
| IT-2 | An `INSERT` inside the snapshot fails |
| IT-3 | A provider read function leaves the transaction untouched |
| IT-4 | A failing statement is isolated by its savepoint. A dropped connection marks the rest unavailable |
| IT-5 | A submission committed from a second connection after the first provider read is invisible to the later reads of that load and visible to the next |
| IT-6 | The `per_source` fallback: an injected skew yields the stated contradiction note and not a wrong state |
| IT-7 | Membership: unknown participant, participant of another experiment, direct deep link |
| IT-8 | Roster: known empty, unknown experiment, failed read, label fallback |
| IT-9 | Measurement with 60 synthetic participants and a long synthetic conversation: provider call counts equal the table. Sizes and latency are recorded, and no figure is asserted before measurement |
| IT-10 | Injected foreign records: another experiment, unknown participant, another roster participant on the same path, mismatched variant, condition, path or reference, and a different reference or a different partial-output condition for the same experiment and participant |
| IT-11 | History linkage under each profile. L3 is requested alone and never after L2 |
| IT-12 | Repeated deliveries versus distinct confirmations (one matching and one mismatching, and none matching): count once or zero, all records listed, participant unknown, messages withheld. The detection runs in an independent L3 request |
| IT-13 | No-plan fallback end to end, then a plan that appears later (E52) |
| IT-14 | Minimum V1 makes no `list_interactions` call and has no history route, including by direct request |
| IT-15 | A chat on a started occurrence whose successful link check found no submission is shown. A failed or tainted link check withholds the conversation without an empty claim |
| IT-16 | `InteractionStoreError` makes L3 report a failed read with retry while a healthy L2 for the same participant succeeds |
| IT-17 | A submission exists but a complete progress read omits its occurrence: conflicting, submission visible, never "טרם התחילה" |

### Frontend tests (Vitest)

| ID | Covers |
| --- | --- |
| FT-1 | The retained-load reducer: generation, abort, key change, one refresh at a time, partial failure with and without a retained state, original provenance kept over repeated partial failures, stale or unavailable summary (CP-9) |
| FT-2 | L4 late response after switching occurrence, selection revalidation after refresh, retained entries cleared by a membership rejection |
| FT-3 | Roster model: state filter, neighbors after membership changes, previous and next omitted on direct entry |
| FT-4 | Time formatting: zone, preserved fractional digits, lossless duration |
| FT-5 | Hebrew wording of every message class against Must convey and Must not convey, and the exposed class attribute (21.1, 21.2, 21.5) |
| FT-6 | No use of the Storage API and no content in URLs (CP-13) |
| FT-7 | Direct entry: L3 starts only after L2 returns `full`, never in `minimum` |
| FT-8 | A failed history shows MC-2 in the conversation area only, with the detail intact |

### Manual UI scenarios (added to the demo checklist)

| ID | Scenario |
| --- | --- |
| MT-1 | Open the successful seven-row fixture: the state cards show 1, 1, 3, 1, 0 and 1, which sum to seven, and the synthetic notice is visible. These counts belong to this fixture only |
| MT-2 | Open P104: 3 מתוך 4, בביצוע, four occurrences with CV B selectable, mobile plan B selected |
| MT-3 | P107: unknown with MC-19. P108: completed |
| MT-4 | Progress fails for P109. (a) First load, nothing retained: P109 is unknown with "לא ניתן לעדכן את מצב ההשתתפות. אפשר לנסות שוב.", the cards count P109 as unknown and carry the coverage mark, the other rows are unchanged. (b) After an earlier success: the same, and the row shows the earlier state beside the unknown one with its original read time. (c) A second failed refresh keeps the same earlier state and time |
| MT-5 | Disconnect the network and refresh: the whole page is stale with time and Retry. Reconnect and retry |
| MT-6 | Press Refresh twice fast: one request. Switch participant during a refresh: no old data |
| MT-7 | Filter by a card, open a participant, go back: filter and scroll preserved. Use previous and next. Enter a detail link directly: previous and next are absent |
| MT-8 | Deep link `monitoring?participant=` with an unknown id: the not-found page |
| MT-9 | Keyboard only: cards, rows, tabs and refresh. 200 percent text size. Screen-reader reading of "3 מתוך 4" |
| MT-10 | Full V1 acceptance gate: history for mobile plan B, a no-AI occurrence with messages, a started occurrence without a submission, all rendering end to end after XD-10 approval |
| MT-11 | An answer with markup, line breaks and mixed Hebrew and English renders as text |

## Requirement traceability

| Requirement | Design sections | Tests |
| --- | --- | --- |
| 1 Roster | Read model, Loads, List page | CP-1, IT-8 |
| 2 List and detail | Loads, List page, Detail page | MT-1, MT-2, MT-7, MT-8, IT-7, FT-3 |
| 3 Plan and order | Frozen definition table, Evidence model, Field map | UT-4, IT-13 |
| 4 States | State precedence, Occurrence status | UT-1, UT-2, UT-11, IT-6, IT-17, CP-4 |
| 5 Summary | Status cards, Freshness rule 6 | CP-3, MT-1 |
| 6 Count | Counts, decision tables | UT-5, CP-5 |
| 7 AI permission | AI permission and recorded use | CP-15, IT-14 |
| 8 Outputs | Outputs and timing | UT-4, MT-11 |
| 9 Timing | Outputs and timing | UT-6, FT-4 |
| 10 Outcomes | Occurrence status | UT-3 |
| 11 Refresh | Freshness | FT-1, FT-2, MT-5, MT-6 |
| 12 Failure and integrity | Gateways, decision tables | UT-8, UT-9, IT-4, IT-10 |
| 13 Identifier and privacy | Routes, HTTP behavior | FT-6, CP-13 |
| 14 Boundaries | Dependencies, Mechanism | UT-10, IT-2 |
| 15 Interface | Researcher interface | MT-9 |
| 16 History | Full V1 conversation history | UT-7, IT-11, IT-15, IT-16, FT-7, FT-8, MT-10 |
| 17 to 19 | Deferred proposals and seams | UT-3 (seams only) |
| 20 Scope limits | Evaluation of the brief, Deferred | Review |
| 21 Messages | Hebrew message examples | FT-5, UT-12 |

Edge cases: E1 to E4 are covered by rules 2 to 9 and UT-1. E5 by MC-19 and CP-10. E6 and E7 by counts and IT-12. E8 to E13 by Occurrence status and the timing table. E14 to E20 by Freshness and FT-1. E21, E22 and E50 to E53 by the decision tables, UT-4, UT-7 and IT-10. E23, E48 and E52 by IT-13. E26 to E32 by the history section. E33 and E34 by the snapshot, since the Recheck is deferred. E37 and E45 are conditional on `cancellation`. E38 and E39 by text rendering and the count format. E40 by the timing table. E41 to E44 by the frozen-definition table and the rules.

Contract gaps: CG-1 and CG-2 by MA-11, CG-3 to CG-6 by MA-12, CG-7 by MA-8, CG-8 by MA-3 and MA-13, CG-9 by the follow-up in "Remaining conflicts". Open decisions: OD-1 and OD-3 by MA-19, OD-4 and OD-5 by MA-11, OD-6 by MA-18, OD-7 and OD-8 by MA-12, OD-9 by MA-13, OD-10 and OD-14 by the synthetic notice and MA-22, OD-11 by the error table, OD-12 by the timing table, OD-13 by row indicators, OD-15 by Requirement 20.7. Deferred scope: export, polling, filtering, quotas, scoring, statistics and abandonment are not built.

## Delivery tiers and cut order

Minimum V1 is the fallback and the first integration checkpoint, with the prototype target on 24 December 2026. Full V1 with working mock history is the target, and the demonstration is on 7 January 2027. The order keeps the end of the period for integration, verification and rehearsal.

| Tier | Content | If time runs out |
| --- | --- | --- |
| P0, Minimum V1 | Snapshot helper, gateways, evidence and classification, overview and detail endpoints, list and detail pages, fallbacks for every capability, retained load, synthetic notice, message classes, mandatory tests | Not cut |
| P1, Full V1 | L3 history, `ConversationHistory`, permission and use lines, linkage checks. Acceptance gate MT-10 | Cut after P2. If cut, Full V1 is not met and the history is reported as a gap |
| P2, secondary | State-card filter, previous and next, task content section (needs MA-9) | Cut first, in this order: task content, previous and next, card filter |
| Deferred | Requirements 17 to 19 and cancellation | Not built |

After the Minimum V1 checkpoint, no P2 item should start before the P1 history works, and no new Monitoring feature should start in the last stretch before 7 January 2027. The dates belong to the integration plan.

## Remaining conflicts and open items

- The contracts are `Agreed` (2026-12-22), which carries MA-11 and MA-12. Under the `current` profile, used only when a provider capability is absent, many participants show as unknown. This is honest.
- The wording of `runtime-results-access.md` that could be read as "known implies empty" was corrected in the final alignment. Verification establishes membership only, and `get_progress` returns existing rows and the recorded finish time (MA-12). The contract is now `Agreed` (2026-12-22).
- The PR #14 items (session parameter, `InteractionStoreError`, `created_at` meaning, no pagination, JD-1 pairing) are carried by the Agreed `ai-interaction-records-access.md` and `shared-conventions.md` (2026-12-22). Spec 04 CS-6 expects Spec 05 to group by `activity_id`, handle the error and keep its fallback. This design does.
- Atomic pairs are the working decision for synthetic Full V1 (Spec 04 JD-1, now in the Agreed contract). Whether failed prompts must be retained before real participants is an open research decision (MA-21).
- Review comments of PR #9 to #14 were not read directly (see sources).
- Spec 05 contract synchronization was unreviewed when this was written. A developer records the reviewed hashes after this review (`contracts/README.md`, rule 2). When contract PRs change contract text, Spec 05 becomes stale and its lead synchronizes it in a follow-up PR (rule 5, CG-9).
- Requirements issues for the next revision: 10.1 `not_started` (MA-15), the unnamed unresolved-plan inconsistency case of 12.4 (MA-14), the reading of "experiment section" for messages (MA-3), and 8.9 numbered after 8.10.

## Items for pull request disclosure

- Mandatory peer review applies: the design touches time display, AI condition information, research data presentation and shared contract usage.
- No code exists. Every path, function and component name is proposed.
- Review evidence for PR #10 to #13 was supplied by the developer and not read directly. PR #14 was read from the fetched branch.
- No test or performance figure in this document comes from an executed run.
