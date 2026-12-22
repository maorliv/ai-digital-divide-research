# Contracts: Ownership, Approval and Spec Synchronization

**Status:** Approved by Maor and Yehli on 2026-12-22 in the governance approval pull request (UD-17, UD-18), effective on merge of PR #21. Maor reports that Yehli approved verbally and authorized him to merge. The exception to GitHub review applies only to PRs #19–21. Changes follow the same joint approval.

Minimum content of a contract is defined in `structure.md`. This file defines who owns and approves contracts, how their state is tracked, and how specs stay synchronized with them. It does not repeat contract content.

## Roles

- **Owner:** the provider module named in the contract header. The lead of the spec for that module maintains the contract and keeps it aligned with code and OpenAPI. Leads come from the spec table in `docs/release-scope.md` and are never written into contracts.
- **Consumers:** the modules named in the header. A consumer may use only the operations in the contract's interface table. Adding a consumer or an operation is a contract change.
- **Approval:** the owner lead proposes a contract or a change in a PR. Every consumer-module lead must approve. If owner and consumers share one lead, the other developer still reviews. With two developers, the other developer approves every contract PR.
- **Dependency rule:** every Owner-Consumer pair in a header must appear in the allowed directions in `shared-conventions.md`, and the graph must stay acyclic.

## Header format

```text
**Status:** Provisional | Agreed (YYYY-MM-DD, approvers)
**Owner:** `module` (or Joint)
**Consumers:** `module` (optional purpose), `module` (optional purpose)   (or: all modules)
**V1 scope:** ... (optional)
```

Consumer modules are the backticked names on the `Consumers` line. Text in parentheses is for readers only. The header is the text before the first second-level heading (a line starting with `##` and a space). It must contain exactly one `Status`, one `Owner` and one `Consumers` line. `Owner: Joint` and `Consumers: all modules` are used together, and only by `shared-conventions`, which must use them. The script rejects both a different contract using them and `shared-conventions` using anything else.

## Contract status (approval)

- **Provisional:** drafted, not yet approved by all required reviewers.
- **Agreed:** approved as described under Approval. Record the date and approvers in the `Status` line.
- `Agreed` means the interface is settled. It does not authorize implementation. Implementation also needs the integration plan, the shared foundation, and spec synchronization (below).
- A contract may be `Agreed` when each open decision is resolved or assigned to a named spec. Decisions that block shared models and migrations must be resolved first.
- Changes to an `Agreed` contract follow the same approval. Git history is the change log.

## Content hash (version identity)

A contract's version is its content hash, calculated by `scripts/contract_sync.py` and never typed by hand.

- Normalization: UTF-8 (a leading BOM is dropped), line endings converted to LF, trailing spaces and tabs removed from every line, trailing blank lines removed.
- Contract hash: the full SHA-256 (64 lowercase hex characters) of the UTF-8 bytes of the normalized file with the `Status` line removed. The text always ends with exactly one `\n`, so a missing final newline does not change the hash.
- Removing the `Status` line means approval never changes the hash. Any other edit does, including wording changes. A wording-only change is a false alert that the spec author clears by confirming a review.

## Spec synchronization

Approval and synchronization are separate facts. An `Agreed` contract does not mean its dependent specs are up to date.

Each spec has `.kiro/specs/<feature>/contract-state.json`:

```json
{
  "modules": ["runtime"],
  "contracts": {
    "experiment-definition-access": "<64-hex contract hash or null>",
    "shared-conventions": "<64-hex contract hash or null>"
  },
  "steering_hash": "<64-hex steering hash or null>",
  "reviewed": {
    "steering_files": { ".kiro/steering/tech.md": "<64-hex hash of that file>" },
    "blobs": { "contracts/<name>.md": "<Git blob id>", ".kiro/steering/tech.md": "<Git blob id>" },
    "via": "initial | review | manual",
    "note": "<one line: tests that passed, why none apply, or the manual reason>"
  }
}
```

- `modules`: the modules the spec covers. A spec is a planning unit and may cover more than one.
- `contracts`: for each tracked contract (file name without `.md`), the hash the spec author last reviewed the spec against. `null` means not yet reviewed.
- `steering_hash`: the steering hash the spec author last reviewed against.
- `reviewed` (optional, written by `record`; a file without it stays valid):
  - `steering_files` holds one hash per steering file, so a stale steering hash can name the files that changed. Without it the report says the changed files are unknown and the Skill reviews all steering.
  - `blobs` are Git blob ids of exactly what was reviewed. They are locators only: content read back is used only if it hashes to the recorded SHA-256, otherwise the next review is a full review. They are best effort and absent without Git.
  - `via` and `note` say how the last record happened, so a peer can see in the PR diff that a record was `manual`.
- The file stores no role, status, lead, or contract content.

### Which contracts a spec tracks

Derived, never stored. A spec tracks a contract when one of its `modules` is the contract's Owner or appears in its Consumers. `shared-conventions` has Consumers `all modules`, so every spec tracks it. The keys in `contracts` should equal this derived set. A missing key means not synchronized. An extra key is an *obsolete entry*: the contract file was deleted, or this spec stopped being an Owner or Consumer of it. An obsolete entry also means not synchronized, not invalid metadata, so that a contract change never breaks another spec's file (rule 4). The spec lead removes it after review (rule 2).

### Steering hash

The hash of the working-tree contents of every `.kiro/steering/*.md` file, `AGENTS.md`, `docs/release-scope.md` and `contracts/README.md`. It uses the same normalization as contract hashes. Files are ordered by repository-relative path (with `/` separators). Each file contributes its path, a NUL byte, its normalized content as UTF-8, and a NUL byte, in that order, to one SHA-256. Only files whose names end in a lowercase `.md` count, and only directly inside `.kiro/steering/`. A name such as `X.MD` is an error, because operating systems disagree on whether it matches `*.md`; the same applies to `contracts/`. It is calculated from the working tree, so uncommitted local edits and changes brought in by a Git pull are detected the same way. It is deliberately coarse: any change flags every spec, and the reviewer decides whether it matters. Steering-change PRs name the affected specs in the PR text.

### State of a spec

Calculated, not stored. A spec is synchronized when every tracked contract hash and the steering hash equal the current values. A spec batch may be authorized for implementation only when every tracked contract is `Agreed` and the spec is synchronized (`check --require-agreed` reports exactly this).

### Impact review (temporary)

When a spec is stale, the impact-analysis Skill (`.kiro/skills/impact-analysis/`) analyzes the changes and writes `.kiro/specs/<spec>/impact-review.md`, a temporary file that is committed with the repair PR and deleted by `record`. Its first line is a script-written header with the spec, status (`draft` or `complete`), a `trigger_set` and the change list; the body below belongs to the Skill.

- `trigger_set` is one SHA-256 over the spec's pending changes (contract, steering file, old hash, new hash). Two equal trigger sets mean the same analysis applies.
- A `complete` review with an equal trigger set means the change was analyzed: no further AI analysis is started, however long the repair takes. A `draft`, an outdated review, or none means analysis is needed.
- When changes move during a review, the next analysis starts from the printed delta and keeps the earlier findings for unchanged items.
- Plan approval happens in the chat with the developer. `record` is the final approval.
- Corrective work is appended to `tasks.md` as new tasks; completed tasks are never edited. Code impacts become corrective tasks that run through the normal batch process, so the spec is synchronized at the document level and code conformance is tracked by those tasks.

### Hook (automatic activation)

`python scripts/contract_sync.py hook` runs on every prompt (`.kiro/hooks/contract-sync-check.json`, trigger Prompt Submit) and uses no AI. It prints one line, `IMPACT-ANALYSIS-NEEDED spec=<name> trigger=<12 hex>. Run the impact-analysis skill for this spec once.`, only when all of these hold:

1. the spec is listed in `owned_specs`, and it has pending changes and was reviewed before;
2. no `complete` review matches the current trigger set;
3. this exact change was not already announced for the current session (`session_id` in the hook payload).

It is silent otherwise, prints at most one spec per prompt, never prints text taken from files, and always exits 0. Each developer keeps an untracked `.kiro/settings/contract-sync.local.json`:

```json
{ "owned_specs": ["03-runtime", "04-ai-interaction"] }
```

The hook also stores what it announced in that file. Without `owned_specs` it prints one reminder per session, and only when something is pending. If the line is ignored, `/impact-analysis` starts the Skill by hand. Git hooks and CI are not used yet.

### Rules

1. When a spec directory is created, run `init` before writing requirements. It sets `modules`, lists every derived contract with `null`, and sets `steering_hash` to `null`.
2. When the spec design is approved, and whenever a stale spec is updated, the author reviews requirements, design and tasks against the current contracts and steering, then asks a developer to run `record`. Hashes are never recorded without that review. Obsolete entries are removed the same way, with `--remove-obsolete`, after the author confirms the spec no longer depends on that contract.
3. **`record` needs explicit developer approval and the exact hashes reviewed.** The command requires `--approved-by <developer>` and, for every contract, `--contract NAME=<full 64-hex hash>` (and `--steering <full hash>` for steering), copied from `hash` or `check` output at review time. It refuses to write when a given hash is not the file's current hash, because the file changed after the review. The approver name is printed but not stored; the PR is the record. An AI agent must not run `record` on a real spec on its own initiative. It runs only when a developer explicitly instructs it, and the approver's name and the reviewed hashes are passed in the command. The script cannot verify who the approver is. Do not put `record` on Kiro's trusted-command list, so every run asks for confirmation.
4. **Recording over a pending change needs a review or a visible reason.** A pending change is a recorded hash that no longer matches, a missing entry, an obsolete entry, or changed steering. Recording a `null` entry (the initial review) needs nothing extra and is stored as `via: initial`. Otherwise `record` requires one of:
   - a complete `impact-review.md` whose `trigger_set` equals the spec's current one, covering the whole change set, plus `--tests "<command>"` that exits 0 or `--no-tests "<reason>"`. It is stored as `via: review` and the review file is deleted after the state is written;
   - `--manual "<reason>"`, stored as `via: manual` with the reason, for cases such as a wording-only edit.
   The test command is typed by the developer and run in the repository root with a timeout; whether it is the right command is the developer's judgment. Hand-editing `contract-state.json` or hand-writing a review header is not prevented, only visible in the PR.
5. A contract-change PR never edits other specs' `contract-state.json`. It makes dependent specs stale, and their leads synchronize them in follow-up PRs. The PR text lists the dependent specs.
6. A new contract adds a missing entry to each dependent spec, which is reported as not synchronized until recorded.

## Synchronization script

`scripts/contract_sync.py` (Python standard library only; no network or AI). The core never runs Git. `scripts/contract_git.py` is an optional helper that stores and reads Git blobs for baselines; set `CONTRACT_SYNC_NO_GIT=1` to switch it off. Run `python scripts/contract_sync.py <command> [--root PATH]`.

| Command | Effect |
| --- | --- |
| `check [--spec NAME] [--require-agreed]` | Read-only. Validates all metadata and reports stale or unsynchronized specs. |
| `init SPEC --modules a,b` | Creates `contract-state.json` with every derived entry `null`. Never overwrites, including when two runs race. |
| `record SPEC --approved-by NAME [--contract NAME=HASH ...] [--steering HASH] [--remove-obsolete NAME ...] [--manual REASON] [--tests CMD \| --no-tests REASON] [--tests-timeout S]` | Records the given hashes after review and removes the named obsolete entries, in one atomic write, and stores Git baselines when Git is available. Refuses, and writes nothing, when any metadata is invalid, a hash is malformed or no longer current, a contract is not tracked, a named entry is not obsolete, the gate in rule 4 is not met, or the tests fail. At least one target is required. |
| `hash` | Prints the full current contract and steering hashes. |
| `review SPEC --status draft\|complete [--trigger HEX]` | Creates or updates the script-owned header of `impact-review.md`. `complete` needs the trigger the analysis was done for and a body without pending sections. Refuses specs outside `owned_specs` and specs without pending changes. |
| `context SPEC [--max-diff-lines N]` | Read-only. Prints one line of compact JSON for the Skill: the pending changes with how the previous version was obtained (`basis`), normalized diffs capped by a shared line budget, changed sections with line ranges, header changes, search terms with where they occur in the spec and code, and an outline of the spec files. |
| `hook` | See Hook above. |

Exit codes: 0 valid and synchronized; 1 valid but not synchronized; 2 invalid metadata, I/O problem (unreadable or unwritable file, failed write; reported as `ERROR I/O problem`) or usage error (takes precedence over 1); 3 internal error (a bug in the script; prints a traceback).

Errors (exit 2): a missing mandatory file; an invalid contract header; an Owner-Consumer pair not in the allowed directions, an unparseable or cyclic allowed list; a missing, malformed or invalid `contract-state.json`; unknown modules; a file name ending in `.MD` or another non-lowercase `.md` spelling in `.kiro/steering/` or `contracts/`; `shared-conventions` not using `Joint`/`all modules`, or another contract using them. Mandatory files are every steering file, `AGENTS.md`, `docs/release-scope.md`, `contracts/README.md` and `contracts/shared-conventions.md`; the exact list is `MANDATORY_FILES` in the script. Unsynchronized (exit 1): missing entry, obsolete entry, `null` hash, changed contract hash, changed steering hash, and with `--require-agreed` a tracked contract that is still `Provisional`. An allowed dependency with no contract is reported as a note only.

Tests use synthetic specs built in temporary directories, and temporary Git repositories for the baseline tests (skipped without Git): `python -m unittest discover -s scripts/tests`.

### Status of the mechanism

Implemented, tested and approved together with the rules above, the Skill and the hook (UD-18). Known limits: the approver is not authenticated or stored; a write is not locked against a concurrent `record` on the same spec; `init` needs a file system that supports hard links; a spec can narrow its own `modules` by editing its file; blobs that were never committed can be pruned by `git gc` (the next review is then a full review); automatic activation is a prompt to the agent, not a guarantee, and `/impact-analysis` is the fallback. CI use is defined in `docs/integration-plan.md`, Section 4.5: `check` runs on every pull request, exit 0 and 1 pass, exit 2 and 3 fail, and `--require-agreed` stays the authorization gate. Not decided: Git hooks and a switch from `unittest` to `pytest`. `scripts/` is listed in `structure.md`.
