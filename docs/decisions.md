# Decisions

A short log of significant decisions and their rationale, with date and status (`development-workflow.md`). It is not a second source of current rules. The owning specs, contracts and steering files hold the rules, and an entry points to them. An entry with status `Proposed` becomes `Approved` only when the pull request that adds it merges with the approvals its content requires.

## DEC-001. Researcher access, routing, error shape and shell for synthetic V1

- **Date:** 2026-12-22
- **Status:** Proposed by Maor. Effective on merge of PR #20. Maor reports that Yehli approved verbally and authorized him to merge. This is a one-time exception to GitHub review for PRs #19–21. Resolves DG-04 of `docs/integration-plan.md` and the routing part of XD-13 in `docs/open-decisions.md`.
- **Sources:** Spec 01 D6, U-12 and U-13. Spec 02 OD-15 and AS-5. Spec 05 OD-14 and criteria 13.7 and 13.8. `docs/release-scope.md` (production authentication deferred). `tech.md` (server-side authorization at the appropriate release stage, never only frontend route guards).

### Decision

1. **No researcher login in synthetic V1.** V1 has no researcher authentication and no researcher authorization. It is used only for restricted synthetic demonstrations with synthetic data (`research-guardrails.md`).
2. **Researcher HTTP route area.** Every researcher endpoint is under `/api/v1/researcher/...`. Each module owns its own router inside that area, as its design states: Spec 01 under `/api/v1/researcher/experiments/...`, Spec 02 for participants and assignments, and Spec 05 under `/api/v1/researcher/experiments/{experiment_id}/monitoring`. Participant-facing endpoints stay outside it, under `/api/v1/runtime/...` and `/api/v1/ai-interaction/...`. The shared foundation (FND-4) provides the area as one shared prefix and one place where a server-side access dependency can be attached later without reshaping any endpoint. In V1 that place performs no check.
3. **Shared error shape (U-12).** Request validation uses the standard FastAPI 422 list shape. Every other domain error of a researcher route uses `detail` as an object with a stable upper-snake-case `code`. Each module defines its codes as a closed set next to its exceptions, with one mapping of exception, HTTP status and code. The shared API layer in `frontend/src/shared/api/` decodes both shapes in one place and maps codes to understandable Hebrew messages. Specs 02 and 05 use the same style. Where exception handlers are registered (Spec 04 JD-8, DG-15) is a separate decision and is not settled here.
4. **Researcher shell and feature-owned routes (U-13).** The researcher UI is under `/researcher/...` in the frontend `app/` composition, apart from the participant UI. The experiment shell `/researcher/experiments/:experimentId` belongs to Spec 01. It owns a React Router data-router `loader` for the experiment detail and builds its tabs from the `handle` metadata of its child routes. Spec 02 registers `.../participants` and Spec 05 registers `.../monitoring`. A feature imports no other feature and refreshes the shell with `useRevalidator` after a state change, for example after an assignment. Separating frontend routes is composition, not access control.
5. **Notice.** The Monitoring view states that this release shows participant entry codes without a researcher login and must not be used with real participants (Spec 05, criteria 13.7 and 13.8). This entry adds no other screen or requirement.

### Known gap and mandatory condition

The missing researcher authentication and authorization is a known gap of V1 (`docs/known-gaps.md`, KG-01). Server-side researcher authentication and authorization on the researcher route area is mandatory before any real participant, together with the ethics procedure and the other conditions in KG-01. A frontend route guard is never a substitute.

### Rationale

`docs/release-scope.md` defers production authentication, and V1 uses synthetic data only. One researcher route area lets authorization be added later at one point without changing any endpoint, its path or its contract. One error shape gives the shared API layer stable keys for Hebrew messages. The shell loader with feature-owned child routes needs no cross-feature import, no global store and no new library.

### Alternatives considered

- A simple shared password or login in V1. Rejected for V1: it is not production access control, it would still need an ethics-approved procedure before real use, and it adds work that the synthetic demonstration does not need.
- Researcher endpoints spread across module prefixes without a common area. Rejected: authorization would later have to be added to every route separately.

## DEC-002. Retrospective approval exception for PR #64 (S03-B08)

- **Date:** 2026-12-28
- **Status:** Proposed by Yehli. Effective only when the pull request that adds this entry merges with Maor's GitHub approving review on its final head. Applies to PR #64 only.
- **Sources:** `docs/integration-plan.md` Section 7.1 (approval forms), Section 11 item 4 (peer review before merge) and Section 13.1 (merged status). `development-workflow.md` (mandatory peer review).

### What happened

PR #64, `[S03-B08] Minimum V1 integration checkpoint`, was opened by Yehli. Maor submitted a GitHub approving review on commit `28972c14cda64b24c64debc80126eafe3959196e`. PR #61 and PR #63 then merged into `main`, and `docs/demo-checklist.md` conflicted. Yehli merged `main` into the branch as commit `ac64899dddbae06e8714e02dab7dbb30be02f53c`, keeping both developers' sections. All six required checks passed on `ac64899`, and Yehli merged PR #64 into `main` as `b6f21e0352c455e8f4d5508696e6bbecc7d11d06`. No approval was recorded on `ac64899`, so the workflow does not count `S03-B08` as merged.

### Verification of the unreviewed commit

Commands run on 2026-12-28, with their results:

- `git show --remerge-diff ac64899`: the only conflict resolution is in `docs/demo-checklist.md`. It keeps the Spec 02 Batch 6 section from `main` and the Spec 03 Batch 8 section from the branch, both verbatim.
- `git diff 28972c1 ac64899 -- docs/demo-checklist.md`: additions only, no removed line.
- `git diff 44d1e76 28972c1` (the approved diff) and `git diff 5a4b511 ac64899` (the final diff of PR #64) touch the same four files with 444 insertions and 19 deletions. Outside the checklist both have `git patch-id --stable` `f63d7e92710bc12826259a8b84cffa2ef627a769`, and the changed checklist lines are identical.
- `git diff ac64899 b6f21e0`: empty, so `main` received exactly the final head.

The code and tests that Maor reviewed reached `main` unchanged. Only the position of the new checklist section relative to the Spec 02 section differs.

### Decision

1. PR #64 counts as approved for the merged status of `S03-B08`, as if Maor's approval of `28972c1` had been given on `ac64899`.
2. `scripts/implementation_workflow/evidence.py` pins the pull request number, the approver, the approved commit and the final head. The workflow applies the exception only while GitHub still shows those facts, and only for node merge status, never for a decision gate. Each run prints a `WARN` line saying that the exception was used.
3. Nothing else changes. Approval on the final head remains required for every other pull request. `S03-B08` is not reimplemented, no GitHub review is created for PR #64, and its tasks stay ticked as merged in PR #64.

### Rationale

A pinned record checked against GitHub keeps the deviation visible in the repository and in every workflow run, and it covers no other pull request. Maor's agreement is recorded by his approving review of the pull request that adds this entry.

### Alternatives considered

- A GitHub approving review by Maor on `ac64899` after the merge. Rejected: the workflow could not tell it from an approval before the merge, so the deviation from Section 11 item 4 would disappear from the record.
- A verbal approval comment in the format of `report-approval` on PR #64. Rejected: the tool refuses merged pull requests on purpose, and posting the format by hand would bypass that check.
- Reverting PR #64 and merging it again with an approval on the final head. Rejected: it produces two extra pull requests on `main` with no change to the code and no gain in review.
- A general rule that accepts approvals of an earlier head when the later commits only merge `main`. Rejected: it weakens the approval rule for every future pull request and needs a separate joint decision.
