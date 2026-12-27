"""Deterministic verification of a node branch. No LLM involved.

Every check returns {id, status, command, exit_code, tail}. Status values:
  pass            the check ran and passed
  fail            the check ran and failed
  missing         the check applies, but its command does not exist yet (counts as a failure)
  not_applicable  the changed files do not call for this check
A node is verified only when no check is `fail` or `missing`.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAIL_LINES = 25
TIMEOUT_S = 1200

# Paths a node never edits (integration plan Section 12.4 and 13.2).
NEVER_EDIT = [
    "contracts/*", ".kiro/steering/*", "AGENTS.md", "docs/release-scope.md",
    "docs/integration-plan.md", "docs/open-decisions.md", "docs/decisions.md",
    ".kiro/specs/*/contract-state.json", ".kiro/specs/*/requirements.md",
    ".kiro/specs/*/design.md", ".kiro/workflows/*", "scripts/implementation_workflow/*",
    ".markdownlint-cli2.jsonc", ".kiro/hooks/*",
]
WORKFLOW_FILES_NODES = {"FND-3A", "FND-3B"}
# Changes that can affect scripts/tests.
SCRIPT_TEST_PATHS = ("scripts/", "contracts/", ".github/", ".kiro/workflows/", ".kiro/hooks/",
                     ".kiro/skills/", ".kiro/steering/")
RECORD_LINES = ("Node:", "Owner:", "Authorization:", "Handoff:")


def sh(args, cwd, env=None, timeout=TIMEOUT_S):
    exe = shutil.which(args[0])
    if exe is None:
        return None, "command not found: %s" % args[0]
    e = dict(os.environ)
    e.update(env or {})
    try:
        p = subprocess.run([exe] + list(args[1:]), cwd=str(cwd), capture_output=True,
                           timeout=timeout, env=e)
    except subprocess.TimeoutExpired:
        return 124, "timed out after %ds" % timeout
    out = (p.stdout + p.stderr).decode("utf-8", "replace")
    return p.returncode, out


def tail(text, n=TAIL_LINES):
    lines = [l for l in text.splitlines() if l.strip()]
    return "\n".join(lines[-n:])


def result(cid, status, command="", code=None, out=""):
    return {"id": cid, "status": status, "command": command, "exit_code": code,
            "tail": tail(out) if status in ("fail", "missing") else ""}


def run_check(cid, args, cwd, env=None):
    code, out = sh(args, cwd, env)
    if code is None:
        return result(cid, "missing", " ".join(args), None, out)
    return result(cid, "pass" if code == 0 else "fail", " ".join(args), code, out)


def git(root, *args):
    code, out = sh(["git"] + list(args), root)
    return code, out


def changed_files(root, base="origin/main"):
    _, out = git(root, "diff", "--name-only", "%s...HEAD" % base)
    return [l.strip() for l in out.splitlines() if l.strip()]


def policy_violations(node, files, own_tasks):
    bad = []
    for f in files:
        if f == own_tasks:
            continue
        for pat in NEVER_EDIT:
            if fnmatch.fnmatch(f, pat):
                bad.append("%s is never edited by a node (%s)" % (f, pat))
        if re.match(r"\.kiro/specs/[^/]+/tasks\.md$", f) and f != own_tasks:
            bad.append("%s belongs to another spec" % f)
        if f.startswith(".github/workflows/") and node not in WORKFLOW_FILES_NODES:
            bad.append("%s may only change in FND-3A or FND-3B" % f)
        base = os.path.basename(f)
        if base == ".env" or (base.startswith(".env.") and base != ".env.example"):
            bad.append("%s must not be committed" % f)
    return bad


def tasks_diff_only_ticks(root, path, base="origin/main"):
    code, out = git(root, "diff", "--unified=0", "%s...HEAD" % base, "--", path)
    if code != 0:
        return False, "git diff failed"
    minus = [l[1:] for l in out.splitlines() if l.startswith("-") and not l.startswith("---")]
    plus = [l[1:] for l in out.splitlines() if l.startswith("+") and not l.startswith("+++")]
    if len(minus) != len(plus):
        return False, "tasks.md changes more than checkboxes"
    for m, p in zip(minus, plus):
        if m.replace("- [ ]", "- [x]", 1) != p:
            return False, "tasks.md line changed beyond ticking a checkbox: %r" % m[:60]
    return True, ""


def check_policy(root, plan, node_id, state, base="origin/main"):
    out = []
    node = plan.nodes[node_id]
    files = changed_files(root, base)
    own_tasks = ".kiro/specs/%s-*/tasks.md" % node.spec if node.spec else None
    own = None
    if own_tasks:
        for f in files:
            if fnmatch.fnmatch(f, own_tasks):
                own = f
    bad = policy_violations(node_id, files, own)
    if own:
        ok, why = tasks_diff_only_ticks(root, own, base)
        if not ok:
            bad.append(why)
    baseline = set(state.get("baseline_dirty", []))
    for f in files:
        if f in baseline:
            bad.append("%s had local changes before the node started and was committed; "
                       "unrelated local changes must be preserved, not committed" % f)
    out.append(result("policy.paths", "fail" if bad else "pass", "", None, "\n".join(bad)))

    _, status = git(root, "status", "--porcelain")
    dirty = []
    for line in status.splitlines():
        path = line[3:].strip().strip('"')
        if path.startswith(".agents/") or path in baseline:
            continue
        dirty.append(line)
    out.append(result("policy.clean_tree", "fail" if dirty else "pass", "git status --porcelain",
                      None, "uncommitted changes outside the baseline:\n" + "\n".join(dirty)))

    _, log = git(root, "log", "%s..HEAD" % base, "--format=%B")
    has_record = all(any(l.startswith(k) for l in log.splitlines()) for k in RECORD_LINES)
    out.append(result("policy.record", "pass" if has_record else "fail", "", None,
                      "the node's first commit lacks the Node/Owner/Authorization/Handoff record"))

    _, stat = git(root, "diff", "--shortstat", "%s...HEAD" % base)
    nums = [int(x) for x in re.findall(r"(\d+) (?:insertion|deletion)", stat)]
    changed = sum(nums)
    r = result("policy.size", "pass", "git diff --shortstat", None, "")
    r["note"] = "%d changed lines. Guideline: 200 preferred, 400 reasonable, split above 1000." % changed
    if changed > 1000:
        r["note"] += " Over 1000: the pull request text must justify it or the node is split."
    out.append(r)
    return out, files


def package_scripts(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("scripts", {})
    except (OSError, ValueError):
        return {}


def check_backend(root, files):
    be = Path(root) / "backend"
    if not (be / "pyproject.toml").exists():
        return [result("backend", "missing", "backend/pyproject.toml", None,
                       "backend files changed but backend/pyproject.toml does not exist")]
    res = [run_check("backend.ruff_check", ["uv", "run", "ruff", "check", "."], be),
           run_check("backend.ruff_format", ["uv", "run", "ruff", "format", "--check", "."], be),
           run_check("backend.pytest", ["uv", "run", "pytest"], be)]
    if any(f.startswith("backend/migrations/") or f == "backend/app/db_models.py" for f in files):
        code, out = sh(["uv", "run", "alembic", "heads"], be)
        if code is None:
            res.append(result("backend.single_head", "missing", "uv run alembic heads", None, out))
        else:
            heads = [l for l in out.splitlines() if "(head" in l]
            res.append(result("backend.single_head", "pass" if code == 0 and len(heads) == 1 else "fail",
                              "uv run alembic heads", code, "heads found: %d\n%s" % (len(heads), out)))
        res.append(run_check("backend.migration_applies", ["uv", "run", "alembic", "upgrade", "head"], be))
    return res


def check_frontend(root, node, files):
    fe = Path(root) / "frontend"
    if not (fe / "package.json").exists():
        return [result("frontend", "missing", "frontend/package.json", None,
                       "frontend files changed but frontend/package.json does not exist")]
    scripts = package_scripts(fe / "package.json")
    res = []
    if not (fe / "node_modules").exists():
        res.append(run_check("frontend.install", ["npm", "ci"], fe))
    env = {"CI": "1"}
    for cid, names in (("frontend.lint", ["lint"]),
                       ("frontend.format", ["format:check", "format-check", "prettier:check"]),
                       ("frontend.typecheck", ["typecheck", "type-check", "tsc"]),
                       ("frontend.test", ["test"])):
        name = next((n for n in names if n in scripts), None)
        if name is None:
            res.append(result(cid, "missing", "npm run " + names[0], None,
                              "package.json has no script %s" % "/".join(names)))
        else:
            res.append(run_check(cid, ["npm", "run", name] + (["--", "--run"] if cid.endswith("test") else []),
                                 fe, env))
    if node.api in ("changes", "verifies"):
        if "gen:api" not in scripts:
            res.append(result("frontend.api_drift", "missing", "npm run gen:api", None,
                              "package.json has no script gen:api"))
        else:
            r = run_check("frontend.gen_api", ["npm", "run", "gen:api"], fe)
            res.append(r)
            if r["status"] == "pass":
                code, out = git(root, "status", "--porcelain", "--", "frontend/src/shared/api/generated")
                res.append(result("frontend.api_drift", "pass" if not out.strip() else "fail",
                                  "git status --porcelain frontend/src/shared/api/generated", code,
                                  "generated types differ from the committed files:\n" + out))
    return res


def check_markdown(root, files):
    md = [f for f in files if f.endswith(".md")]
    if not md:
        return [result("markdown", "not_applicable")]
    return [run_check("markdown.changed_files", ["npx", "markdownlint-cli2", "--no-globs"] + md, root)]


def check_scripts_and_contracts(root, files):
    touched = any(f.startswith(("scripts/", "contracts/", ".kiro/")) for f in files)
    if not touched:
        return [result("contract_sync", "not_applicable")]
    code, out = sh([sys.executable, "scripts/contract_sync.py", "check"], root)
    status = "pass" if code in (0, 1) else "fail"   # 1 = valid but unsynchronized (Section 4.5)
    res = [result("contract_sync", status, "python scripts/contract_sync.py check", code, out)]
    # These tests cover the scripts, not the product. CI runs them on every pull request, so a
    # node that changes none of these paths does not repeat them locally.
    if any(f.startswith(SCRIPT_TEST_PATHS) for f in files):
        res.append(run_check("scripts.unittest", [sys.executable, "-m", "unittest", "discover",
                                                  "-s", "scripts/tests"], root))
    else:
        r = result("scripts.unittest", "not_applicable")
        r["note"] = "no script, workflow or contract file changed; CI runs these tests"
        res.append(r)
    return res


def run_all(root, plan, node_id, state, base="origin/main"):
    node = plan.nodes[node_id]
    results, files = check_policy(root, plan, node_id, state, base)
    if any(f.startswith("backend/") for f in files):
        results += check_backend(root, files)
    else:
        results.append(result("backend", "not_applicable"))
    if any(f.startswith("frontend/") for f in files):
        results += check_frontend(root, node, files)
    else:
        results.append(result("frontend", "not_applicable"))
    results += check_markdown(root, files)
    results += check_scripts_and_contracts(root, files)
    ok = all(r["status"] in ("pass", "not_applicable") for r in results)
    _, head = git(root, "rev-parse", "HEAD")
    return {"head": head.strip(), "ok": ok, "files": files, "results": results}


def summarize(v):
    lines = []
    for r in v["results"]:
        line = "- %s: %s" % (r["id"], r["status"])
        if r.get("command"):
            line += " (`%s`)" % r["command"]
        if r.get("note"):
            line += " " + r["note"]
        lines.append(line)
    return "\n".join(lines)
