---
name: impact-analysis
description: Analyzes how changed contracts or steering documents affect one spec (requirements, design, tasks, code, tests) and prepares a repair plan. Use when a hook line starts with IMPACT-ANALYSIS-NEEDED, when contract_sync check reports a stale spec, or when the developer asks for an impact analysis of a spec.
---

# Impact analysis for one spec

Work on exactly one spec: the one named in the hook line or by the developer. Keep reading to the minimum the script output points to. Do each step once.

## Hard rules

- Never edit contracts, steering, `AGENTS.md`, `docs/release-scope.md`, any `contract-state.json`, another developer's spec, or line 1 of `impact-review.md`.
- Never run `record`, and never write hashes by hand. Synchronization is the developer's command (step 9).
- If a script command refuses because the spec is not owned or has no pending changes, stop and tell the developer.
- Do not edit anything before the developer has approved the plan (step 8).

## Steps

1. Run `python scripts/contract_sync.py review SPEC --status draft`.
   If it says the review is already complete, do not analyze again (resume path): read `.kiro/specs/SPEC/impact-review.md`. If `## Corrective tasks added` is empty, go to step 8 and present the existing plan for approval. If the developer already approved and the section lists partial work, continue step 9 with the remaining edits only, then give the record template. If it lists `added` or `removed` lines, only those changes need reassessment; keep the earlier findings for unchanged ones.
2. Run `python scripts/contract_sync.py context SPEC` (one line of JSON). Stop if `action` is `no_changes` or `already_complete`. Remember `trigger`.
3. For each change, read only what the JSON says:
   - `basis: verified`: the `diff` and `sections` show what changed. Read the current text of a changed section only by its `lines` range, and only if the diff is not enough. If `diff_truncated` is true, ask the developer which changes to take first instead of reading everything.
   - any other `basis` (`no_locator`, `unavailable`, `mismatch`, `none`, `unknown_files`): there is no trusted previous version, so do a full review of that item. Use `outline` to read the relevant parts, not whole steering files that clearly do not apply.
4. Look for impact progressively: requirements, then design, then tasks, then code, then tests. Use `references` (search terms with `file:line` hits and code paths) and `spec_files[].outline` to read line ranges only. Stop descending where nothing refers to the change and nothing depends on it, and record that area as absent.
5. Read `references/review-format.md` now, then classify every finding as direct, indirect or absent, and as blocking or non-blocking.
6. Fill the `## Findings` and `## Plan` sections of `.kiro/specs/SPEC/impact-review.md` (replace `_pending_`; never touch line 1). Keep the plan to about 15 lines: blocking items first, then document edits, then corrective tasks.
7. Run `python scripts/contract_sync.py review SPEC --status complete --trigger TRIGGER`. If it says the changes moved, go back to step 1 and reassess only the delta.
8. Tell the developer the number of blocking and non-blocking findings and show the plan. Ask for approval and stop. If the developer changes the plan, update the `## Plan` section and ask again.
9. Only after explicit approval:
   - Edit `requirements.md`, `design.md` and `tasks.md` of this spec as the plan says. Append corrective tasks in the format of the reference file. Never edit, reorder or uncheck completed tasks.
   - Do not change code. Code impacts become corrective tasks that run through the normal batch process.
   - Note what was done under `## Corrective tasks added`.
   - Give the developer this template and let them run it (do not run it yourself):
     `python scripts/contract_sync.py record SPEC --approved-by <name> --contract NAME=<hash> ... --steering <hash> --tests "<relevant test command>"` with the hashes from `python scripts/contract_sync.py hash`. Use `--no-tests "<reason>"` only when no test applies. The command must cover every changed contract, every obsolete entry (`--remove-obsolete`) and steering if it changed.

## Style

Be brief in chat. Findings go in the review file, not in a long reply.
