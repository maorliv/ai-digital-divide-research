---
inclusion: always
---

# Product Context and Boundaries

## Purpose

A configurable web-based research experiment platform supporting a study of whether generative AI access narrows or widens digital divides between young adults from different backgrounds. The platform enables systematic comparisons; it does not itself establish causal conclusions.

"AI" in this project means interaction with an LLM chat interface, not arbitrary AI-enabled software. Research outcomes include task effectiveness, efficiency, satisfaction, usage patterns, and critical evaluation of AI outputs.

## User Roles

| Role | Responsibility |
|---|---|
| Researcher | Configures experiments, assigns participants, monitors results |
| Participant | Follows assigned activities, submits outputs |
| Evaluator/Judge | Assesses outputs when enabled by protocol |

An LLM is an external service, not a user role. UI role routing is not a substitute for server-side authorization.

## Domain Vocabulary

These are conceptual names. Exact schema and contracts are defined per spec.

- **Experiment** — a configured study
- **Task** — a research activity (not a development task)
- **Task Variant** — a specific version of a task
- **Condition** — the experimental condition applied (e.g. AI access or no AI access)
- **Execution Path** — ordered activities and assigned conditions for a participant
- **Participant** — an enrolled research subject
- **Submission** — a participant's recorded output for a task
- **Evaluation** — a scored assessment of a submission

Distinguish **assigned AI access** (condition) from **actual AI use** (measured behavior). Measurement and traceability rules for this distinction live in `research-guardrails.md`.

## Product Capabilities

Capabilities span releases; see `docs/release-scope.md` for what is in scope now.

- Configure experiments, task variants, conditions, and execution paths
- Assign participants to paths
- Execute activities under the appropriate condition
- Collect outcomes and interaction data
- Researcher monitoring of collected results
- Human and/or LLM evaluation of submissions (where protocol requires)
- Export data for external analysis

## Boundaries

This is a research platform, not a general survey builder, general chatbot, or statistical analysis tool. Analysis is performed externally. Design for the current study and plausible pilot-driven changes, not arbitrary future research workflows.

Keep the following out of permanent steering: exact research protocol, sample sizes, concrete task content, questionnaires, and score weights. Those belong to approved research documents and specs.

## Product Principles

- **Research-first** — every design decision serves scientific validity
- **Usable, accessible Hebrew RTL** — the participant and researcher UIs are in Hebrew
- **Incremental delivery** — prioritize a working end-to-end path before optional features
- **Configurable, not hardcoded** — study-specific parameters (task definitions, variants, conditions, execution paths, activity ordering, number of groups) are represented through experiment definitions, stored data, or configuration rather than hardcoded application logic. Avoid architectural decisions that unnecessarily prevent future changes to population grouping, condition assignment, or within-/between-participant designs. This does not require a universal research platform or workflow engine; actual implementation scope is governed by `docs/release-scope.md`.
