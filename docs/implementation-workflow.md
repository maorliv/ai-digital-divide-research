# Full V1 Implementation Workflow

A shared Kiro workflow that implements one authorized node of the Full V1 integration plan for Maor or Yehli. It implements `docs/integration-plan.md` Section 13 and follows Sections 7, 11 and 12. It changes no governance document. When this file and the plan disagree, the plan wins.

## Files

| File | Role |
| --- | --- |
| `.kiro/workflows/full-v1-implementation.workflow.yaml` | The recipe: five steps and one review loop |
| `scripts/implementation_workflow/plan.py` | Parses the node table, gates and decisions from the plan on `origin/main` |
| `scripts/implementation_workflow/selector.py` | Pure function of Section 13.4 (no I/O) |
| `scripts/implementation_workflow/facts.py` | Reads Git, GitHub and `contract_sync.py` into the facts the selector needs |
| `scripts/implementation_workflow/actions.py` | Gates, branch, commit record, draft PR, verification plumbing, finalize |
| `scripts/implementation_workflow/verify.py` | Deterministic checks and path policy |
| `scripts/implementation_workflow/developers.json` | Public GitHub logins of the two developers. No credentials |
| `scripts/implementation_workflow/evidence.py` | Decision-gate resolution: `Resolves:` line, approval on the final head, evidence files of Section 5.2 |
| `scripts/tests/test_implementation_workflow_*.py` | 143 tests, including the 18 examples of Section 13.6 and mocked-`gh` tests |

The node graph is never copied. It is read from `docs/integration-plan.md` on `origin/main`, so a plan update changes the selection without a code change.

## Inputs

| Input | Values | Meaning |
| --- | --- | --- |
| `developer` | `Maor`, `Yehli` | Whose queue to evaluate |
| `mode` | `preview`, `execute` | `preview` is read-only |
| `scope` | `full`, `minimum_only` | `minimum_only` keeps tiers 0 and 1 |
| `authorization` | `none`, or exactly `authorize <node>` | The owner's words from the current Kiro conversation |

## How a run works

1. `select` runs `cli.py select`: fetch `origin`, derive every status (Section 13.1), apply the ten rules (Section 13.4), print `DECISION=...` and the blocker lines. Preview ends here in practice.
2. `implement-first` (only for `START` or `CONTINUE` in execute mode): create the branch from the latest `origin/main`, write the node context, implement the first increment, commit with the authorization record, push and open the draft PR.
3. `implement-rest`: remaining subtasks, then `mark-implemented` and `verify`.
4. `review-loop`, at most three iterations: `review` by `wf-code-reviewer` (read-only, skipped when the deterministic checks already fail or an approval for this commit exists), then `fix` (only on findings and only while fewer than two correction rounds are used).
5. `finalize`: marks the PR ready only when every check passes, otherwise keeps it draft and reports the unresolved findings.

Every step starts with `cli.py gate <stage>`. A `GATE=SKIP` reply costs one short agent call and nothing else. The recipe cannot skip a step without an agent call, so the gates are the cheapest conditional execution the recipe format offers.

## Usage

The cheapest preview needs no workflow and no agent. It is read-only and writes nothing to the repository, to GitHub or to disk:

```text
python scripts/implementation_workflow/cli.py preview --developer Maor [--scope minimum_only]
```

The workflow preview gives the same answer through the recipe (about six short agent calls):

```text
developer=Maor mode=preview scope=full authorization=none
```

Execute needs the owner's explicit authorization of one node. Write it in the Kiro conversation, then launch the recipe with that exact phrase as the `authorization` input:

```text
authorize S01-B04
developer=Maor mode=execute scope=full authorization="authorize S01-B04"
```

- `yes`, `continue` and `next` are not authorizations. The script ignores anything that is not exactly `authorize <node>` and then answers `ASK_AUTHORIZATION`.
- A handoff needs no `authorization` input. The owner posts `Authorize <node> for <executor> reason=<availability or credit-limit>` in a repository comment, and the executor runs the recipe with `authorization=none`.
- A `Joint` node needs `authorize <node>` in the conversation and the same comment by the other developer.
- Execute mode refuses to run when the active `gh` account is not the developer's login in `developers.json`.
- Resume by launching the same inputs again. The decision becomes `CONTINUE`, finished steps are skipped, and nothing is duplicated.

Each developer needs `git`, `gh` (logged in as themselves) and Python 3.9 or newer. The workflow uses no absolute path and no secret.

## Rules enforced

| Rule | Mechanism |
| --- | --- |
| Authorization names the node; chat replies do not count | `parse_authorization_input` accepts only `authorize <node>` |
| Prerequisites, gates, handoffs, work-in-progress limit (`AWAIT_REVIEW` at four nodes in review, `selector.MAX_IN_REVIEW`), `HOLD` | `selector.decide` and `blockers_for`, tested on E1 to E18 |
| Lapsed authorization | `git log origin/main --since` over the gate files named in Section 13.2 |
| Record in first commit and draft PR | `cli.py commit` writes it. `publish` opens the PR only after that commit |
| No unrelated change committed | Baseline of dirty files at start. `commit` and `verify` refuse them |
| Contracts, steering, specs, hashes untouched | `verify.NEVER_EDIT`. Only the node's own `tasks.md` checkboxes may change |
| Independent read-only review | Reviewer agent differs from the coder. A working-tree fingerprint taken before the review must be unchanged after it |
| Two correction rounds at most | Commit tag `[review-fix n/2]`. A third is refused |
| Ready only when everything passes | `finalize`: checks, valid `APPROVED` for this commit, completion gates of Section 5.3, recheck of gates and prerequisites |
| Never approve, merge, record hashes, resolve decisions | No such command exists in the scripts or the recipe. A test asserts it |

## Reporting a verbal approval (proposed, pending joint approval)

When the other developer approved a PR verbally, the reporting developer records it once, for the current head commit, while logged in to `gh` as themselves:

```text
python scripts/implementation_workflow/cli.py report-approval --developer Maor --pr 25 --head 0f700b5 --statement "Yehli approved PR #25 verbally"
```

The statement must be exactly `<Approver> approved PR #<n> verbally`. The command refuses hedged wording, the reporter as approver, the PR author as approver, a merged or closed PR, and a `--head` that is not the current head. It posts one comment with the approver, the reporter, a UTC timestamp, the PR number and the full head SHA, and it posts nothing twice. A new commit on the PR invalidates the comment, so the command is run again for the new head. It never submits a GitHub review and never merges.

## Limitations

- The recipe format has no conditional step and no script step. Gating therefore costs a short agent call per skipped step.
- A decision gate counts as resolved only when merged PRs carry `Resolves: DG-nn` on a line of its own, one of them has an approving review by a non-author on its final head commit, and the PRs together change the evidence files of Section 5.2 (`evidence.py`). The approval is either a GitHub review or a reported verbal approval (below). Merged PRs #19, #20 and #21 are recognized as verbal approvals by Yehli, reported by Maor, under the one-time exception documented in `contracts/README.md`. The file list is limited to the first 100 files of a PR.
- The authorization timestamp is the time the workflow recorded it, not the time of the chat message. The workflow cannot prove who typed the phrase. It trusts the `authorization` input and the active `gh` account.
- Nodes `ACC-0` and `ACC-1` are joint manual acceptance runs. The workflow selects and reports them and never executes them.
- Stage nodes (`.min`, `.full`) are not ticked automatically, because their subtasks are shared. `finalize` prints a reminder.
- Verification commands follow `tech.md` (`uv run ruff`, `uv run pytest`, `alembic heads`, `npm run lint`, `npm run gen:api`). FND-1 and FND-2 fix the real commands. Until then an applicable check whose command does not exist counts as `missing`, which blocks ready.
- A node implemented in one run can be large. The plan's size guidance is reported by `verify` but splitting a node into `[node part k/K]` PRs stays a human decision.
- The live GitHub path (`publish`, `finalize` with `gh`) is exercised only by the first real run. The tests cover everything else with a local Git sandbox.
