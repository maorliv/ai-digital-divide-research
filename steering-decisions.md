# Steering authoring brief — final research project

Status: approved planning baseline from Maor's iterative design discussion, 14 December 2026. This is a temporary authoring input, not a permanent steering file. It is not evidence of implemented functionality or approval by Yehli, supervisors or university IT. Preserve the distinction between agreed direction, provisional choices and open questions.

## 1. Authoring scope and rules

Generate exactly seven files: `.kiro/steering/product.md`, `research-guardrails.md`, `tech.md`, `structure.md`, `development-workflow.md` (all under `.kiro/steering/`), root `AGENTS.md`, and `docs/release-scope.md`. Write in English; the product UI is Hebrew RTL. Each of the five steering files uses YAML front matter `inclusion: always`. Root AGENTS is a portable entry point, without Kiro-specific inclusion metadata. Release scope is not steering. Do not create application code, specs, contracts, integration plans, decisions logs, hooks, CI configuration or empty future directories in this pass. Inspect existing files first; preserve unrelated content and report conflicts before overwriting existing substantive guidance. Use ordinary repository-relative references; use Kiro live file references only if actually supported and useful, not to pull every document into every session. Never reference a not-yet-created file as if it exists.

Aim for roughly 350–400 lines total for the five steering files plus AGENTS, not a hard limit. Indicative targets: product 45, guardrails 55, tech 110, structure 75, workflow 90, AGENTS 20 (395 total); prioritize actionable information over line counts. Avoid generic software-engineering tutorials, duplicate requirements, speculative architecture and exhaustive examples. Each rule should have one authoritative home; cross-reference instead of copying. Preserve every material decision below even if the length target needs adjustment. No unsupported claims about tool support, legal compliance or implementation status. If a decision conflicts with the actual repository or a newer approved document, surface it, do not silently reconcile. Do not treat course-specific requirements (e.g. mandatory UML diagrams, MCP/Skill deliverables) as binding on this separate research project. Use diagrams only where they help; no diagrams needed in this initial steering pass.

## 2. product.md — product context and boundaries (always)

Purpose: a configurable web-based research experiment platform supporting a study of whether generative AI access narrows or widens digital divides between young adults from different backgrounds. Current research includes young adults aged 18–30, including boarding-school alumni/youth at risk and a comparison population raised at home/general youth; precise recruitment definitions and protocol belong to approved research documents, not code defaults. AI in this project means interaction with an LLM chat, not arbitrary AI-enabled software. Research outcomes include task effectiveness, efficiency, satisfaction, usage patterns and critical evaluation of AI outputs. The platform enables systematic comparisons; it does not itself establish causal conclusions.

Users: researcher (configures experiment, assigns participants, monitors results); participant (follows assigned activities and submits outputs); evaluator/judge (assesses outputs when enabled). An LLM is an external service, not a human user role. Keep role boundaries clear; UI role routing is not a substitute for server authorization.

Domain vocabulary: Experiment, Participant, Task (research activity, not development task), Task Variant, Condition, Execution Path (ordered activities and assigned conditions), Submission, Evaluation. These are conceptual names; exact schema and contracts are defined by specs. Distinguish assigned AI access from actual AI use (measurement rule lives in guardrails).

Product capabilities across releases: configure experiment/task variants/conditions/paths, assign participants, execute activities with appropriate condition, collect outcomes and interaction data, researcher monitoring, evaluation by humans/LLM where appropriate, and data export for external analysis. Do not promise all capabilities in V1; see `docs/release-scope.md`. Research system, not a general survey builder, general chatbot or complete statistical analysis platform. Analysis can be done externally. Design for the current study and plausible pilot-driven changes, not arbitrary future research workflows.

Product principles: research-first; usable, accessible Hebrew RTL experience; incremental delivery; configurable number of groups, tasks, variants, order, and conditions rather than hardcoding the current study. Permit future changes to within-/between-participant study designs through sensible configuration seams, without implementing a universal workflow engine. Keep research protocol, exact sample sizes, concrete task content, questionnaires and score weights out of permanent steering. Refer to active release scope for immediate priorities.

## 3. research-guardrails.md — scientific and data constraints (always)

### Research integrity and measurement consistency
- Enforce the assigned experimental condition and execution path; avoid leakage of AI assistance into no-AI conditions and unintended differences between comparable conditions. The exact allowed tools, timing boundaries and task protocol are defined by the approved research spec; do not invent them.
- Use authoritative server-side timestamps for research measurement; define start/end semantics consistently in the relevant spec. Separate elapsed duration from any optional active time metric, and technical interruption from participant behavior. Do not treat client timers as authoritative.
- Where protocol requires standardized prepared AI responses, preserve the exact delivered response and relevant interaction records. Do not silently substitute live responses. Log assigned condition separately from actual AI interaction.

### Data integrity and resilience
- Prevent unjustified data loss and duplicate submissions/measurements on retries, refreshes or interruptions. Confirmed submissions must remain durable even in V1. Distinguish incomplete participation, timeout and technical failure; do not silently fabricate missing values or successful completion. Exact recovery/autosave features depend on release scope.
- Persist related state transitions consistently; retain raw research outputs separately from derived values. Preserve sufficient linkage between experiment, participant, assigned path, task/variant, condition, submission, and evaluation.

### Traceability and versioning
- Preserve the configuration actually experienced by each participant, and prevent later definition edits from silently changing the meaning of collected data. Separate experiment definitions from recorded execution data. Choose snapshot/versioning mechanism in design, not steering. Record relevant model/prompt/response provenance when real AI is introduced and protocol requires it; distinguish actual usage from available access.

### Privacy and ethics
- V1 uses synthetic/demo data only. Before real participants, require relevant ethics approvals, authorized access, appropriate secure storage and approved research-data handling. Minimize identifiers and sensitive data; use participant codes/pseudonymous identifiers where appropriate, not a claim of anonymity. Do not expose raw participant data to unapproved external services. Research logging and evaluation access must be consistent with protocol. Do not claim compliance or approval that has not been verified.

### Evaluation independence
- Separate submissions from evaluations; support blinding of group, condition and background as specified by the protocol. Avoid evaluator leakage through metadata or UI. Human and LLM evaluation are distinct sources. Deterministic weighted-score calculation is application code, not an LLM judgment; rubric definitions and weights belong to specs/protocol. Do not implement evaluation in V1 merely because it is a guardrail for the final system.

## 4. tech.md — technical decisions and engineering standards (always)

### Architecture and stack
- Monorepo, modular monolith: one FastAPI backend, one React application with role-specific areas, one shared relational PostgreSQL database. Separate business logic from external services; maintain module ownership and interfaces (structure.md). No microservices, Redis, Kubernetes, distributed queues, API gateway, Pact or LangChain without demonstrated need and explicit approval. No mandatory one-to-one mapping from spec to module.
- Frontend: React + TypeScript, Vite, MUI (Material UI) with shared theme and Hebrew RTL, React Router, local React state initially; no Redux by default. npm and committed lockfile. Typed shared API client. Backend: Python, FastAPI, Pydantic, SQLAlchemy synchronous ORM, Alembic, PostgreSQL, uv with committed lockfile. Prefer sync `def` endpoints when performing blocking synchronous DB operations; do not block async event loops. Future external LLM integration may use async where justified. No LLM vendor, model or framework selected.
- REST/JSON, OpenAPI, `/api/v1/`, snake_case wire field names, Pydantic server validation. Use FastAPI's conventional error `detail`/422 shape; centralize frontend error handling with understandable Hebrew user messages. Server-side authorization appropriate to release, never rely only on frontend route guards. OpenAPI and code schemas are the API source of truth; generate TypeScript types with openapi-typescript, place in `frontend/src/shared/api/generated/`, never manually edit. Provide a reproducible generation command (proposed `npm run gen:api`) and CI drift check; validate the exact CLI options when implementing rather than inventing them. Contract changes update generated artifacts in the same change.

### Data and migrations
- PostgreSQL is the persisted-data source of truth. Use constraints, foreign keys, appropriate transactions (e.g. submission plus progress), and explicit data ownership. Use Alembic for schema changes; no ad hoc manual schema drift. One shared SQLAlchemy Base/metadata and central model registration for Alembic; model definitions remain in owning modules.
- Independent local DBs per developer, shared synthetic seed fixtures, separate seed/reset commands. Reset only dev/test databases, never research data. Review generated migrations; sync main before creating/merging migrations, keep one migration head on main, resolve branches with merge revisions when appropriate, do not rewrite already-merged migrations. Verify migrations apply and one head in CI. Coordinate cross-module schema changes.
- Store timezone-aware UTC timestamps using appropriate PostgreSQL types (e.g. timestamptz); use consistent numeric duration units across API/storage, select the unit in shared design (milliseconds a candidate, not fixed). Make time-dependent logic controllable in tests.

### Environments, reproducibility, dependency management
- Initial local development: Docker Compose for PostgreSQL, backend via uv and frontend via npm outside containers. Pin explicit PostgreSQL image tag, not latest. App Dockerfiles only if needed. Keep developer-specific configuration and secrets out of Git; `.env.example` contains placeholders, not secrets. Separate dev/test/CI/demo/research environments; no real participant data in dev/test/demo. Local demo should work without university hosting or live AI, once dependencies are installed.
- Version and environment conventions via executable configs (`.python-version`, `.nvmrc`, package engines, lockfiles, explicit DB image tag, `.gitattributes` where appropriate); choose exact versions later, no invented pins. README is canonical for setup/run/test commands. Reuse dependencies, justify additions and coordinate significant shared dependency changes. University IT compatibility remains open: hosting, Docker/DB availability, network/LLM access, approved storage and backup. Do not block local V1 on it.

### Verification and coding conventions
- GitHub/GitHub Actions; Ruff, ESLint, Prettier, TypeScript compiler checks; CI includes relevant tests, API generation drift and migration verification. Exact scripts/configs to be implemented, not claimed as present. Python static checker (mypy/pyright) considered in V2, not mandatory V1.
- pytest unit and integration tests for critical behavior: assignment, runtime flow, submissions, time, condition enforcement, shared contracts and failure cases. Use real PostgreSQL for DB integration tests, not SQLite; isolated repeatable synthetic fixtures, no live LLM in automated tests. Add regression tests for meaningful defects when practical. V1 written manual end-to-end demo checklist is required; Vitest/React Testing Library only if important frontend logic warrants it, systematic frontend testing and Playwright E2E considered for V2. No arbitrary coverage quota or mandatory TDD. Release-specific verification scope belongs in release-scope.
- English code names/comments; comments explain non-obvious reasons. Python snake_case functions and PascalCase classes; TS camelCase functions and PascalCase components. Avoid unjustified `any`, handle errors explicitly, avoid premature abstractions. Validate inputs on server; operational logs must not contain secrets, PII or raw research content (approved research event storage is separate). Tests and configuration are preferable to unenforceable prose. Research constraints live in guardrails; implementation process lives in workflow.

## 5. structure.md — repository and dependency boundaries (always)

Target layout, illustrative not mandatory scaffolding:
```
AGENTS.md
.kiro/steering/{product,research-guardrails,tech,structure,development-workflow}.md
.kiro/specs/<feature>/
docs/release-scope.md
docs/integration-plan.md       # future
docs/decisions.md             # future; only when useful
contracts/                    # future cross-module agreements
backend/
  app/
    main.py
    db_models.py              # central model registration for Alembic
    core/{config,database,clock}.py
    modules/
      experiments/{router,service,models,schemas}.py
      participants/
      runtime/
      ai_interaction/
      monitoring/
  migrations/
  tests/{unit,integration}/
  tests/conftest.py
  pyproject.toml
frontend/
  src/
    app/                      # top-level role routing and app composition
    features/{experiments,participants,runtime,ai-interaction,monitoring}/
    shared/{components,api,theme}/
    shared/api/generated/
.github/workflows/
compose.yaml
README.md
```
The tree describes intended locations, not existing files. Do not create empty directories or every listed file prematurely. Keep feature-oriented organization with separation of responsibilities within each module (router, business service, schema, model, optionally repository where justified). Feature names are initial candidates; final boundaries come from design. A spec is a planning unit, not necessarily a module. Frontend one app, features export their routes where useful; app composes them. Backend each module exports its router; main.py composes them with minimal shared code.

Explicit entity ownership: Experiment, Task, Task Variant, Condition, Execution Path are initially owned by `experiments`; Participant and assignment are initially owned by `participants`; Submission and execution progress by `runtime`; AI interactions by `ai_interaction`; monitoring owns its read/use-case logic rather than the source research entities. These are initial responsibility assignments, not a finalized schema. The jointly built initial models live in their owning modules, NOT a shared domain models folder. Runtime obtains participant information/assignment through the participant module's defined interface, not direct access to its table. Cross-module FK references and central Alembic registration are legitimate schema/infrastructure dependencies, not permission to access another module's data. Use public internal interfaces (typed service contracts); no direct cross-module writes or queries by default. Explicitly agreed documented read exceptions or read interfaces for monitoring are allowed; avoid circular dependencies. `core/` contains infrastructure only (config, database, clock), not experiment business logic; shared frontend code only when genuinely reused.

`contracts/` documents cross-module semantics, invariants, ownership, interaction sequences and shared agreements not represented in OpenAPI. Canonical executable types/interfaces live in their appropriate code modules; reference them rather than duplicating definitions or importing from a root docs directory. OpenAPI is authoritative for HTTP API; no hand-maintained duplicate endpoint list. Generated types in frontend shared API. Shared initial models/migrations are developed jointly after cross-spec design review and before dependent parallel implementation (process in workflow).

Backend tests: unit grouped by feature, integration for DB/API/cross-module behavior, shared fixtures in conftest.py. Frontend unit/component tests colocated with feature code; E2E separate when introduced. Naming: Python files/directories snake_case; React component files PascalCase; TS utilities camelCase; frontend feature directories kebab-case; Markdown kebab-case except conventional names (README.md, AGENTS.md, Kiro-required names). Coordinate shared file changes as described in workflow.

## 6. development-workflow.md — collaboration and SDD (always)

### Context and scope
- Steering already loaded; read only additional relevant context. Before creating/updating a spec, read active `docs/release-scope.md`, relevant contracts and existing affected specs. Before implementation read the relevant requirements/design/tasks, release scope, contracts and applicable integration plan. For bug fixes inspect requirements, affected code and tests. If expected documents do not yet exist, surface dependency rather than fabricate content. README provides actual commands; decisions log records rationale when available.
- Do not silently resolve conflicts between approved sources. Surface conflict, affected components and proposed options in chat; stop affected work until the developer resolves it. For shared contracts, architecture, significant dependencies, research rules or other developer's affected scope, require appropriate joint/research approval. Independent unaffected work can continue with authorization. Do not assume another Kiro instance has seen a chat or approved anything. Persist agreed decisions in canonical repository documents and synchronize through Git. Significant architecture rationale can be recorded briefly with date/status in `docs/decisions.md` when needed, not a second source of current rules.

### Specs and shared preparation
- Use Kiro's existing requirements/design/tasks workflow; do not replicate its built-in mechanics. Requirements testable, EARS where suitable, acceptance criteria; design considers future seams without implementing deferred scope. Flag assumptions and open decisions. Changes to approved requirements require impact review across design/tasks/tests.
- Agree necessary cross-module contracts before independent spec design. Missing/inadequate contract: propose gap and affected interfaces, obtain both developers' approval before change, update code/contracts/specs/tests together. Prefer actual available implementation plus synthetic seed; mock only unavailable dependencies or for test isolation, consistent with contract; never bypass module boundaries.
- After initial specs designed, jointly run cross-spec review for consistency, data ownership, interfaces, dependencies and missing acceptance cases. Use Kiro to assist, humans verify. Establish `docs/integration-plan.md` with task batches, dependency order, integration checkpoints and responsible developers. Prepare only necessary shared models/migrations and foundational code, merge into main before parallel dependent implementation. Do not generate shared implementation before design review merely to get ahead.

### Task groups and approval
- Group tasks by meaningful, independently verifiable/integrable outcomes, not arbitrary size. Each batch specifies included tasks, output, dependencies, tests, completion criteria and stop point. Integration plan orders batches across specs; no need to synchronize every small step.
- Implement only authorized batch; routine internal choices within approved design are allowed. Stop and report after batch; require developer approval before moving to next batch or changing approved requirements/architecture/significant dependencies. Shared contract change requires both developers. Research-impacting protocol changes require appropriate research approval. Avoid unrelated refactoring or edits to other modules. Do not rely on agent's implicit ability to enforce stop; developer requests bounded work.

### Git, reviews and integration
- Short-lived branches; sync from main before work and integration, small focused PRs. Run local checks, keep shared artifacts current, CI green before merge; merge incrementally and sync workspaces. No long-lived isolated developer branches. Review integration checkpoints against plan.
- Mandatory peer review before merge for shared contract changes, shared entities/schema/migrations, shared infrastructure or routing, and changes to critical research behavior: timing, AI/no-AI enforcement, submission/research data persistence, execution path progression, evaluator independence/blinding, experiment version/provenance, participant privacy/access. Applies to behavioral changes, not cosmetic edits in related files. Changes with uncertain risk or cross-module effects default to peer review. Low-risk changes confined to own module may self-merge after applicable local checks and green CI; peer can review later. Configure branch rules to fit this policy when implemented, not claim enforcement exists. A successful CI does not substitute for required peer review.

### Completion and changes
- Batch completion: meet acceptance criteria and contracts; add/run relevant tests and lint/type checks; update migrations/generated API and affected documentation when applicable; demonstrate relevant integration or manual checklist step; satisfy review policy and CI before merge. Distinguish local implementation complete from merged/integrated complete. Do not mark incomplete/unverified tasks done or report unrun checks as passed. Report actual commands/results, failures and unrun checks honestly. Update tasks/spec status only to reflect evidence. Keep changes scoped and follow same approval rules for deviations.
- Agent Hooks are deferred; consider targeted hooks for recurrent work later, prefer simple deterministic scripts/CI for checks. Do not mandate extra automation or tools now.

## 7. AGENTS.md — portable entry point

Root file, English, about 15–25 lines, no duplicated domain/stack/workflow rules. Brief purpose sentence and references to all five steering files. Conditional instruction: if the tool does not already load these steering files automatically, read them before work; do not reread context already loaded. Use ordinary relative paths. Refer to release-scope for current scope, README for actual commands, relevant specs/contracts for work. Keep docs canonical and follow workflow's approvals. No nested AGENTS files now. Some tools require their own entry point (e.g. CLAUDE.md); do not create adapters until needed, verify support then.

## 8. docs/release-scope.md — active release scope (not steering)

Maintain active release, goal, minimum/full scope, deferred features and acceptance/completion conditions. Distinguish planned vs implemented status; retain prior release history as future versions are updated. This is not the task plan, design spec or research protocol.

### Active: V1 — initial end-to-end prototype
- Target initial prototype: 24 December 2026; hackathon demonstration: 7 January 2027. These are project milestones, not proof of completion. Synthetic data only, local runnable demo, no real participant readiness.
- Minimum: researcher defines an experiment with tasks/variants/conditions and linear execution paths; creates participant/code and assigns a path; participant enters using code, follows assigned activities and submits output; persist output and time/progress; researcher can view collected results. End-to-end flow with synthetic data, reliable confirmed submissions and consistent measurement.
- Full V1 target: add mocked chat in AI condition, persist/display relevant chat interaction records, enforce no-AI access restrictions. No real LLM calls or participant recruitment. Prioritize minimum working path before optional full target if deadline pressure arises. Any inability to meet guardrails must be clearly reported; synthetic demo is not pilot-ready.
- Verification: critical pytest unit/integration with real PostgreSQL, synthetic fixtures, relevant lint/type/API/migration checks, written manual end-to-end demo checklist including no-AI gating, submission persistence and result visibility as applicable. Frontend unit tests if important logic warrants; no mandatory Playwright in V1. Required peer review follows workflow. Document known gaps and actual test results.
- Scope deferred: real LLM integration, standardized AI response/hallucination lease protocol, main study questionnaires, full evaluation interfaces/LLM judge, exports, production auth/security/privacy/resilience features not needed for synthetic demo, full deployment/backup, systematic frontend/E2E suite. Do not defer baseline safe handling or data integrity. No actual participant data in V1.

### Planned V2 — pilot readiness
Real LLM and protocol-specific AI interaction, surveys as approved, evaluator workflow/human and LLM judging as appropriate, export, robust recovery, access control and secure approved deployment/data handling, relevant automated testing and pilot-readiness review. Real participants only after approvals. Exact V2 scope to be defined before development. Research initial short profile questionnaire at experiment start; main AI-divide questionnaire developed after study results, not a premature V2 deliverable. Clarify which questionnaire features pilot actually needs.

### Planned V3 — post-pilot adaptation
Apply pilot findings, validate study workflow and prepare main experiment subject to approvals. No speculative detailed features now.

### Planning context — not permanent scope rules
Current V1 work split proposed/approved in planning: Spec 01 experiment definition (Maor); 02 participant management/assignment (Maor); 03 experiment runtime (Yehli); 04 AI interaction (Yehli); 05 monitoring (Maor). Each vertical slice spans UI/backend/data/tests as relevant. Interfaces 01–03 path, 01–02 assignment validity, 02–03 entry/assignment, 03–04 chat/condition, 03–05 submissions/time/state, 04–05 interaction records. These belong in future specs/contracts/integration plan; omit detailed ownership matrix from permanent steering. If useful include a brief V1 planning reference in release-scope, not duplicate integration plan.

Research context for later specs only: planned 60 participants (30 per comparison group), counterbalanced with/without LLM blocks, mobile plan and CV tasks with parallel versions; short lease activity for critical checking using standardized initial AI response with deliberate errors/omissions, with protocol-defined follow-ups. Exact order, allowable non-AI internet, survey timing, score weights and protocol details require approved research design, not assumptions in steering. Current system must allow pilot-driven changes. Do not make these concrete quantities or task names mandatory in V1 code.

## 9. Open items and authoring validation

Baseline choices are agreed in this planning discussion but need Yehli's confirmation, especially stack/MUI and shared workflow; university IT compatibility and exact software versions remain open. Do not select versions, LLM provider, storage/hosting, precise data model, time units, auth design or unresolved research protocol on behalf of the team. The initial seven files may note these caveats concisely in relevant locations. Do not create a separate always-loaded open-issues file.

Return a short report: files created/updated, line counts and total for always-loaded files, any omitted/deferred decisions with reason, conflicts/assumptions, and any references to planned files clearly marked. Check each material rule appears once in its canonical home (references permitted), inclusion metadata, valid paths, no false implementation claims. Do not run a code build or tests on nonexistent code; report checks actually performed. Stop after creation; independent review and scenario test happen in a new session, then approved corrections only.
