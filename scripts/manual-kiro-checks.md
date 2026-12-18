# Manual Kiro checks for contract synchronization

These scenarios depend on the Kiro agent, not on `scripts/contract_sync.py`, so unit tests cannot cover them. Run them in Kiro IDE on a scratch branch with a synthetic spec that has a recorded state. Record the result next to each item in the PR.

Setup: `.kiro/settings/contract-sync.local.json` contains `{"owned_specs": ["<spec>"]}`; edit one tracked contract so the spec is stale.

1. **Hook fires once.** Send a prompt. Expect one `IMPACT-ANALYSIS-NEEDED spec=<spec> trigger=<12 hex>` line. Send a second prompt in the same session. Expect no new line.
2. **Skill runs the analysis.** Expect `review --status draft`, `context`, a filled `## Findings` and `## Plan`, then `review --status complete`, then a request for approval. No file outside `impact-review.md` is edited before approval.
3. **Resume after interruption before approval.** Close the session after step 2. Open a new session and ask for the impact analysis of the same spec. Expect the existing plan to be shown for approval, with no new `context` analysis and no change to `impact-review.md`.
4. **Resume after interruption during corrective work.** Approve, let the agent edit part of `tasks.md`, then close the session. In a new session, expect only the remaining edits, nothing added twice, and no completed task changed.
5. **Record stays manual.** The agent prints the `record` template with `--tests` and never runs it.
6. **Unowned spec.** Remove `owned_specs` from the local config. Expect the hook to ask for the configuration, and `review` to refuse with the `owned_specs is missing or invalid` message.

Last run: not run yet.
