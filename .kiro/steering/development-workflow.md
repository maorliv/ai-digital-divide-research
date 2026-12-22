---
inclusion: always
---

# Development Workflow and Collaboration

## Context Before Acting

Load only additional relevant context beyond what steering already provides. Before creating/updating a spec: read `docs/release-scope.md`, relevant contracts, and existing affected specs. Before implementation: read the relevant requirements, design, tasks, release scope, contracts, and any applicable integration plan. For bug fixes: inspect requirements, affected code, and tests.

If expected documents do not yet exist, surface the missing dependency rather than fabricate content. README provides actual commands. `docs/decisions.md` records rationale when available.

## Conflict Resolution

Do not silently resolve conflicts between approved sources. Surface the conflict, affected components, and proposed options in chat; stop affected work until a developer resolves it. Changes to shared contracts, architecture, significant dependencies, research rules, or another developer's scope require joint approval or appropriate research approval. Independent, unaffected work may continue with authorization.

Do not assume another Kiro instance has seen a conversation or approved anything. Persist agreed decisions in canonical repository documents and synchronize through Git. Significant architecture rationale may be recorded briefly in `docs/decisions.md` with date and status; that file is a rationale log, not a second source of current rules.

## Spec-Driven Development (SDD)

Use Kiro's built-in requirements/design/tasks workflow; do not replicate its mechanics here.

- Requirements: testable, EARS format where suitable, with acceptance criteria
- Design: consider future seams without implementing deferred scope; flag assumptions and open decisions
- Changes to approved requirements require impact review across design, tasks, and tests

### Planning and Integration Sequence

Follow this sequence to avoid circular prerequisites:

1. Confirm the shared working baseline, responsibilities, and relevant release scope.
2. Establish the initial cross-module contracts required for independent specification design.
3. Develop the feature specifications. Provisional and exploratory design may proceed before all decisions are confirmed, provided assumptions are explicitly identified.
4. Conduct a cross-spec design review: check consistency, data ownership, interfaces, dependencies, and missing acceptance cases. Use Kiro to assist; humans verify. Refine contracts as necessary.
5. Establish `docs/integration-plan.md` based on the reviewed specifications, covering task batches, dependency order, integration checkpoints, and responsible developers. The integration plan is an output of this step, not a prerequisite for step 3.
6. Prepare and merge the shared infrastructure, initial models, and migrations required for parallel implementation. This is an explicitly coordinated initial batch.
7. Begin independent implementation according to the agreed task groups and integration dependencies.

Unconfirmed ownership assignments must not be treated as authorized for independent implementation. Parallel implementation must not begin before relevant ownership assignments, contracts, integration dependencies, and shared foundations have been agreed and merged.

Do not generate shared implementation before design review merely to get ahead.

### Cross-module contracts

If a contract is missing or inadequate:

1. Propose the gap and affected interfaces.
2. Obtain both developers' approval before making the change.
3. Update code, contracts, specs, and tests together. The owning spec and the contract change in the same PR. Other specs' `contract-state.json` files are not edited there; their leads synchronize them in follow-up PRs (`contracts/README.md` rule 5).

Prefer actual available implementation plus synthetic seed data. Mock only unavailable dependencies or for test isolation, consistent with the contract. Never bypass module boundaries even in mocks. Contract minimum content requirements are defined in `structure.md`. Contract ownership, approval, status, and spec synchronization tracking are defined in `contracts/README.md`; the synchronization mechanism must be built and tested before parallel implementation begins.

## Task Groups and Approval

Group tasks by meaningful, independently verifiable and integrable outcomes, not arbitrary size. Each batch specifies: included tasks, expected output, dependencies, tests, completion criteria, and stop point. The integration plan orders batches across specs; not every small step requires synchronization.

**Implement only the authorized batch.** Routine internal choices within approved design are allowed. Stop and report after each batch. Require developer approval before moving to the next batch or changing approved requirements, architecture, or significant dependencies. Shared contract changes require both developers' approval; research-impacting protocol changes require appropriate research approval.

Avoid unrelated refactoring or edits to other modules. Do not rely on the agent's implicit ability to enforce a stop — developers request bounded work explicitly.

## Git and Integration

- Short-lived branches; sync from main before starting work and before integrating
- Small, focused PRs; keep shared artifacts current; CI must be green before merge
- Merge incrementally and sync workspaces; no long-lived isolated developer branches
- Review integration checkpoints against the plan

### Pull Request Guidelines

- Each pull request should address one logical, clearly defined objective.
- Prefer small, focused, independently verifiable pull requests.
- Use the following approximate size guidelines:
  - Up to 200 changed lines: preferred.
  - 200–400 changed lines: reasonable.
  - 400–1,000 changed lines: consider splitting.
  - Over 1,000 changed lines: split whenever practical.
- These thresholds are guidelines, not strict limits. Logical cohesion and reviewability take priority over line count.
- Include relevant tests and documentation in each pull request.
- Prefer short-lived branches and frequent integration into `main`.
- Split large features into incremental pull requests with explicit dependencies when necessary.
- Explain the justification for unusually large pull requests.

## Peer Review Policy

**Mandatory peer review before merge** for any change that affects:

- Time measurement
- AI condition enforcement
- Submission and research data persistence
- Execution-path progression
- Evaluation independence and blinding
- Experiment configuration versioning and traceability
- Participant privacy and data protection
- Shared contracts or API contract changes
- Database schemas or migrations
- Shared infrastructure, configuration, or central integration files

This applies to behavioral changes, not cosmetic edits in related files.

**Approval forms (proposed, pending joint approval).** A required approval is either a GitHub approving review by the developer who did not open the pull request, or a verbal approval that the other developer explicitly reports. A verbal approval counts only when recorded as a pull request comment that names the approver, the reporting developer, a UTC timestamp, the pull request number and the exact approved head commit. It never derives from an ambiguous statement, it lapses when the head changes, and it never replaces a review the tooling must not fabricate. The mechanism is in `docs/integration-plan.md` Section 7.1. Merging stays a manual act.

**Independent merging** is permitted only when the change does not fall into any mandatory peer review category above, is confined to the developer's assigned module or feature, all applicable local and CI checks pass, and there is no unresolved uncertainty regarding its impact on other modules. Cosmetic changes, isolated internal refactoring, and genuinely low-risk changes confined to one module may qualify.

When risk or cross-module impact is uncertain, default to peer review.

**A green CI result never overrides a mandatory peer review requirement.**

Configure branch protection rules to match this policy when implemented.

## Batch Completion Criteria

A batch is complete when:

- Acceptance criteria and contracts are met
- Relevant tests added and passing
- Lint, type checks, and applicable static analysis pass
- Migrations and generated API artifacts are updated where applicable
- Affected documentation is updated
- Relevant integration or manual checklist step is demonstrated
- Review policy (including mandatory peer review where applicable) and CI requirements are satisfied before merge

Distinguish **locally implemented** from **merged and integrated**.

Do not mark tasks done unless they are verified. Do not report unrun checks as passed. Report actual commands, results, failures, and skipped checks honestly. Update task and spec status only to reflect evidence.

## Markdown Documentation Quality

- Follow the repository's shared Markdown lint configuration when creating or updating Markdown files.
- Preserve Kiro's required spec structure, acceptance-criteria numbering, steering front matter, and document semantics.
- Run the shared Markdown lint check after creating or modifying Markdown documentation and before reporting completion.
- Resolve lint violations in affected files without changing their intended meaning.
- Do not disable lint rules or modify the shared configuration merely to suppress warnings without developer approval.
- Report any remaining violations or checks that could not be executed.

## Hooks and Automation

Agent Hooks are deferred, with one exception: the enabled contract-sync hook (`.kiro/hooks/contract-sync-check.json`) runs `python scripts/contract_sync.py hook` and only prints an instruction when a spec owned by this developer needs impact analysis. Prefer simple deterministic scripts and CI checks; consider targeted hooks for recurrent work later.
