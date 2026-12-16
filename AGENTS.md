# AGENTS.md — AI Divide Research Platform

This is an agentic AI entry point for the AI Divide Research project.

## Steering

If your tool does not automatically load the `.kiro/steering/` files, read them before starting any work:

- `.kiro/steering/product.md` — product context, roles, domain vocabulary, and boundaries
- `.kiro/steering/research-guardrails.md` — scientific and data-integrity constraints
- `.kiro/steering/tech.md` — stack decisions, engineering standards, and conventions
- `.kiro/steering/structure.md` — repository layout, module ownership, and dependency rules
- `.kiro/steering/development-workflow.md` — SDD process, approval gates, and Git policy
- `.kiro/steering/ui-ux-guidelines.md` — visual identity, typography, accessibility, and component consistency

Do not re-read files already loaded in the current context.

## Other canonical references

- `docs/release-scope.md` — what is in scope for the active release
- `README.md` — actual setup, run, and test commands
- `.kiro/specs/<feature>/` — approved requirements, design, and tasks per feature
- `contracts/` — cross-module agreements (created when needed)

## Working instructions

Follow the workflow and approval rules in `development-workflow.md`. Keep all canonical documents current and synchronize through Git. Work only within the scope requested by the developer and follow the approval gates defined in `development-workflow.md`.
