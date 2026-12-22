# Release Scope

This document defines the active release target, what is in scope, what is deferred, and the conditions for completion. It is not a task plan, design spec, or research protocol.

**Status:** Approved by Maor and Yehli on 2026-12-22 in the governance approval pull request (UD-17, UD-18), effective on merge of PR #21. Maor reports that Yehli approved verbally and authorized him to merge. The exception to GitHub review applies only to PRs #19–21. This covers the active V1 scope, the mandatory interactive mobile-plan task, the chat-first trade-off, the deferral list including AD-1 and the entry-attempt limit, and the spec ownership. No historical delegation is recorded or relied on: decisions recorded earlier as working decisions by Maor take effect through this joint approval.

**Planned status and implemented status are distinct.** Do not treat items listed here as implemented until they have been merged, verified, and confirmed.

---

## Active: V1 — Initial End-to-End Prototype

**Prototype target:** 24 December 2026
**Hackathon demonstration:** 7 January 2027

These are project milestones, not proof of completion. V1 uses **synthetic/demo data only**. No real participant involvement is authorized in V1; for the conditions required before real participants, see `research-guardrails.md`.

### Minimum V1 scope

- Researcher defines an experiment with tasks, task variants, conditions, and linear execution paths
- Researcher creates a participant code and assigns a path
- Participant enters using a code, follows assigned activities, and submits output
- System respects the assigned experimental condition and must not expose unauthorized AI functionality; the absence of an AI chat interface in Minimum V1 is acceptable
- System persists output, time/progress, and maintains consistent measurement
- Researcher views collected results
- End-to-end flow with synthetic data, reliable confirmed submissions, and consistent measurement

### Full V1 target

All minimum scope plus:

- Mocked chat interface for the AI condition, with condition-dependent availability enforced
- Persist and display relevant chat interaction records
- Enforce no-AI access restrictions in no-AI conditions
- Interactive mobile-plan task as a mandatory deliverable: configurable offers, interactive offer details, and a polished visual presentation (approved by both developers with this document)

The mocked chat with its history and the mobile-plan task are both committed Full V1 targets. If time pressure forces a trade-off, the mocked chat and its history keep priority, and the polish of the mobile-plan task is trimmed before the task itself.

No real LLM calls and no real participant involvement in V1. If deadline pressure requires a trade-off, deliver the minimum working path before optional full-target features. Any inability to satisfy the guardrails in `research-guardrails.md` must be clearly reported; a synthetic demo is not pilot-ready.

### V1 Verification

- pytest unit and integration tests for the critical behaviors specified in `tech.md`, using real PostgreSQL and synthetic fixtures
- Lint, type checks, API generation drift check, and migration verification
- Written manual end-to-end demo checklist covering: condition enforcement, submission persistence, and result visibility
- Frontend unit tests if important logic warrants; no mandatory Playwright in V1
- Required peer review per `development-workflow.md`
- Document known gaps and actual test results; do not claim unrun checks pass

### Deferred from V1

- Real LLM integration
- Standardized rental-contract task with a deliberately flawed AI response
- Main study questionnaires
- Full evaluation interfaces and LLM-judge workflow
- Data export
- Production auth, security, privacy, and resilience features beyond synthetic-demo needs
- Limiting of participant entry attempts by code (owned by the Runtime entry route). Not needed for synthetic V1 and mandatory before any real participant
- Active enforcement of task time limits and scheduled time-limit evaluation (V2). V1 measures activity execution time with authoritative server-side timestamps. Activity states, including `timed_out`, and the data-integrity obligations that apply when a state is reached are unchanged. Automatic abandonment detection is not decided by this clause
- Full deployment, backup, and university hosting
- Systematic frontend unit testing and Playwright E2E suite

Do not defer baseline safe data handling or submission durability.

---

## Planned: V2 — Pilot Readiness

Exact scope to be defined before V2 development begins. Indicative targets:

- Real LLM integration with protocol-specific AI interaction
- Surveys as approved by research protocol
- Evaluator workflow: human and LLM judging as appropriate
- Data export
- Robust recovery and autosave
- Access control and secure, approved deployment and data handling
- Relevant automated testing and pilot-readiness review

Real participants only after required ethics and institutional approvals are in place.

Research context: a short initial profile questionnaire at experiment start is planned for a future release. The main AI-divide questionnaire is developed after study results, not a premature V2 deliverable. Confirm which questionnaire features the pilot actually requires before scoping V2.

---

## Planned: V3 — Post-Pilot Adaptation

Apply pilot findings, validate the study workflow, and prepare the main experiment, subject to approvals. Detailed features are not speculated here.

---

## V1 Planning Reference (non-binding)

The following work split was proposed and approved in planning. It belongs in future specs, contracts, and the integration plan — not as permanent steering. Included here as a planning reference only.

**Spec ownership (confirmed by both developers; Yehli's PR #18 review):**

| Spec | Topic | Module | Lead |
| --- | --- | --- | --- |
| 01 | Experiment definition | `experiments` | Maor |
| 02 | Participant management and assignment | `participants` | Maor |
| 03 | Experiment runtime | `runtime` | Yehli |
| 04 | AI interaction | `ai_interaction` | Yehli |
| 05 | Monitoring | `monitoring` | Maor |

Each spec covers a vertical slice: UI, backend, data, and tests as relevant.

**Key interfaces (to be defined in contracts):**

- 01 → 03: execution path
- 01 → 02: assignment validity
- 02 → 03: participant entry and assignment
- 03 → 04: chat and condition handoff
- 03 → 05: submissions, timing, and state
- 04 → 05: AI interaction records

The ownership assignment is binding. A single node may be executed by the other developer only through the handoff procedure of `docs/integration-plan.md`, Section 7.2, and ownership never moves through a handoff. Parallel implementation requires confirmed ownership, reviewed specifications, agreed contracts, an integration plan, and the necessary shared foundations, following the sequence in `development-workflow.md`.
