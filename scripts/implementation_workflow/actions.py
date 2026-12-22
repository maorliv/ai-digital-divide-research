"""Commands the workflow steps call. Each is deterministic and idempotent.

Local state lives in .agents/implementation-workflow/<developer>/ (ignored by
Git). It is only a cache of this run. The authoritative state is always read
again from Git and GitHub, so a run can be resumed on any machine.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path

from . import evidence
from . import facts as factslib
from . import plan as planlib
from . import selector
from . import verify as verifylib

STATE_DIR = ".agents/implementation-workflow"
EXECUTING = ("START", "CONTINUE")
MAX_CORRECTION_ROUNDS = 2
FIX_TAG = re.compile(r"\[review-fix (\d)/2\]")


# ---------------------------------------------------------------- state

def sdir(root, dev):
    d = Path(root) / STATE_DIR / dev
    d.mkdir(parents=True, exist_ok=True)
    return d


def jread_checked(path, default=None):
    """Read JSON and say why it failed. Returns (data, error); error is "" on success.

    utf-8-sig accepts files with or without a UTF-8 BOM (Windows tools often add one).
    Missing or malformed files still yield `default`, so callers stay fail-closed.
    """
    p = Path(path)
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")), ""
    except FileNotFoundError:
        return default, "%s not found" % p.name
    except OSError as e:
        return default, "%s unreadable: %s" % (p.name, e)
    except ValueError as e:  # includes JSONDecodeError and UnicodeDecodeError
        return default, "%s is not valid JSON: %s" % (p.name, e)


def jread(path, default=None):
    return jread_checked(path, default)[0]


def jwrite(path, data):
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def now_utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def git(root, *args, check=False):
    code, out = verifylib.git(root, *args)
    if check and code != 0:
        raise SystemExit("git %s failed: %s" % (" ".join(args[:2]), out.strip()[:300]))
    return out


def head(root):
    return git(root, "rev-parse", "HEAD").strip()


def load_plan(root, fetch=True):
    if fetch:
        factslib.fetch(root)
    return planlib.parse_plan(factslib.show(root, "docs/integration-plan.md"))


def load_decision(root, dev):
    d = jread(sdir(root, dev) / "decision.json")
    if not d:
        raise SystemExit("no decision.json: the select step has not run")
    return d


def executable(dec):
    """Only an authorized START or CONTINUE of a code node, in execute mode, may change anything."""
    return (dec.get("mode") == "execute" and dec.get("decision") in EXECUTING
            and not dec.get("execute_blocked") and not dec["node"].startswith("ACC-"))


def kebab(title, limit=40):
    out = ""
    for w in re.sub(r"[^a-z0-9 ]+", " ", title.lower()).split():
        nxt = (out + "-" + w) if out else w
        if len(nxt) > limit:
            break
        out = nxt
    return out


def branch_name(node):
    return node_prefix(node.id) + kebab(node.title)


def node_prefix(node_id):
    return factslib.node_branch_prefix(node_id)


def current_branch(root):
    return git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()


def correction_rounds(root):
    log = git(root, "log", "origin/main..HEAD", "--format=%s")
    return len({m.group(1) for m in FIX_TAG.finditer(log)})


# ---------------------------------------------------------------- select

def gh_login(root):
    code, out = verifylib.sh(["gh", "api", "user", "-q", ".login"], root)
    return out.strip().lower() if code == 0 else None


def cmd_select(root, dev, mode, scope, authorization):
    plan = load_plan(root, fetch=False)  # gather() fetches once
    try:
        facts, spec_dirs = factslib.gather(root, plan, dev, authorization)
    except factslib.FactsError as e:
        dec = selector.Decision("WAIT", dev, mode, warnings=[])
        dec.blockers = [("-", "FACTS_UNAVAILABLE", str(e))]
        if mode == "execute":
            _save_failed(root, dev, mode, scope, dec)
        print(dec.render())
        return 0
    plan = load_plan(root, fetch=False)
    d = selector.decide(plan, facts, dev, scope, mode, spec_dirs)
    renewable = _renewable(d, facts)
    if renewable and mode == "execute":
        # Section 13.2, item 4: the owner authorizes again once the gate holds again.
        renew_authorization(root, dev, plan, d.node, renewable)
        facts, spec_dirs = factslib.gather(root, plan, dev, authorization, fetch_first=False)
        d = selector.decide(plan, facts, dev, scope, mode, spec_dirs)
    elif renewable:
        d.warnings.append("authorization of %s lapsed; execute mode would renew it from your "
                          "'authorize %s' and continue" % (d.node, d.node))
    dd = {"decision": d.decision, "developer": dev, "mode": mode, "scope": scope,
          "node": d.node, "order": d.order, "awaiting": d.awaiting,
          "authorization_input": authorization,
          "blockers": d.blockers, "warnings": d.warnings, "decided_at": now_utc(),
          "execute_blocked": None, "node_pr": None, "handoff": None, "resolved": facts["resolved"]}
    pr = next((p for p in facts["prs"] if p["node"] == d.node), None)
    dd["node_pr"] = pr
    dd["handoff"] = facts.get("handoffs", {}).get(d.node)

    if mode == "execute" and d.decision in EXECUTING:
        login = gh_login(root)
        want = factslib.load_developers()[dev]["github"].lower()
        if login != want:
            dd["execute_blocked"] = ("the active gh account is %r but developer %s uses %r"
                                     % (login, dev, want))
            d.warnings.append("EXECUTE BLOCKED: " + dd["execute_blocked"])
        elif d.node.startswith("ACC-"):
            dd["execute_blocked"] = ("acceptance nodes are joint manual runs; the workflow only "
                                     "reports them")
            d.warnings.append("EXECUTE BLOCKED: " + dd["execute_blocked"])
    dd["warnings"] = d.warnings
    if mode == "preview":
        print(d.render())
        print(_preview_actions(dd, plan))
        return 0
    st = jread(sdir(root, dev) / "state.json", {})
    if executable(dd):
        if st.get("node") != d.node:
            st = {"node": d.node, "baseline_dirty": None}
        if pr and pr["status"] == "fixing":
            st["implemented"] = False
        jwrite(sdir(root, dev) / "state.json", st)
        _reset_verdict(root, dev, "PENDING", "new run")
    else:
        _reset_verdict(root, dev, "SKIP", "no executable decision")
    jwrite(sdir(root, dev) / "decision.json", dd)
    print(d.render())
    if d.decision == "REVIEW":
        print(_review_summary(root, dd))
    return 0


def _renewable(d, facts):
    """PR number when the only thing holding this node is a lapsed authorization that the
    owner has just re-issued in this conversation, else None."""
    if d.decision != "HOLD" or d.node not in facts.get("authorized", []):
        return None
    if not d.blockers or any(b[1] != "AUTH_LAPSED" for b in d.blockers):
        return None
    pr = next((p for p in facts["prs"] if p["node"] == d.node), None)
    return pr["number"] if pr and pr.get("number") else None


def renew_authorization(root, dev, plan, node_id, pr_number):
    """Persist a renewed authorization as an audit comment and refresh the PR record line."""
    node = plan.nodes[node_id]
    devs = factslib.load_developers()
    if node.owner != dev or gh_login(root) != devs[dev]["github"].lower():
        raise SystemExit("refused: only the owner %s, logged in to gh as themselves, can renew" % node.owner)
    code, out = verifylib.sh(["gh", "pr", "view", str(pr_number), "--json", "body,headRefOid"], root)
    if code != 0:
        raise SystemExit("gh pr view failed: " + out[-200:])
    pr = json.loads(out)
    old = next((l for l in (pr.get("body") or "").splitlines() if l.startswith("Authorization:")), None)
    ts = now_utc()
    f = sdir(root, dev) / "reauthorization.md"
    f.write_text(evidence.format_reauth(node_id, dev, ts, pr["headRefOid"], old) + "\n", encoding="utf-8")
    code, out = verifylib.sh(["gh", "pr", "comment", str(pr_number), "--body-file", str(f)], root)
    if code != 0:
        raise SystemExit("gh pr comment failed: " + out[-200:])
    new = 'Authorization: %s, Kiro conversation, %s UTC, "authorize %s" (renewed)' % (dev, ts, node_id)
    body = pr.get("body") or ""
    body = body.replace(old, new) if old else new + "\n" + body
    bf = sdir(root, dev) / "pr-body.md"
    bf.write_text(body, encoding="utf-8")
    verifylib.sh(["gh", "pr", "edit", str(pr_number), "--body-file", str(bf)], root)


def _save_failed(root, dev, mode, scope, dec):
    jwrite(sdir(root, dev) / "decision.json",
           {"decision": "WAIT", "developer": dev, "mode": mode, "scope": scope, "node": "-",
            "blockers": dec.blockers, "warnings": [], "execute_blocked": "facts unavailable",
            "decided_at": now_utc()})
    _reset_verdict(root, dev, "SKIP", "facts unavailable")


def _preview_actions(dd, plan):
    n, dec = dd["node"], dd["decision"]
    lines = ["PREVIEW (read-only): no branch, commit, pull request, comment or file was created."]
    if dec == "ASK_AUTHORIZATION":
        lines.append("To run it: the owner replies 'authorize %s' in the Kiro conversation, "
                     "then relaunch in execute mode." % n)
    elif dec == "START":
        lines.append("Execute mode would create the branch %s from origin/main, implement the first "
                     "increment, open the draft pull request, verify, review and finalize."
                     % branch_name(plan.nodes[n]))
    elif dec == "CONTINUE":
        lines.append("Execute mode would resume the existing branch of %s." % n)
    elif dec == "HOLD":
        lines.append("Execute mode would make no commit. Clear the blockers above first.")
    elif dec == "REVIEW":
        lines.append("Execute mode would print the merge-condition recheck and the pull request "
                     "summary. You submit the review on GitHub. The workflow never approves.")
    return "\n".join(lines)


def _review_summary(root, dd):
    pr = dd.get("node_pr") or {}
    if not pr.get("number"):
        return "REVIEW: pull request not found."
    code, out = verifylib.sh(["gh", "pr", "view", str(pr["number"]), "--json",
                              "url,title,additions,deletions,changedFiles,headRefOid"], root)
    try:
        j = json.loads(out)
        return ("REVIEW SUMMARY: %s\n%s\n%d files, +%d -%d. The workflow never approves; submit your "
                "review on GitHub. Merge only if the BLOCKER lines above are empty."
                % (j["title"], j["url"], j["changedFiles"], j["additions"], j["deletions"]))
    except (ValueError, KeyError):
        return "REVIEW: could not read the pull request (%s)" % out.strip()[:120]


def _reset_verdict(root, dev, verdict, reason):
    jwrite(sdir(root, dev) / "review-verdict.json",
           {"verdict": verdict, "reason": reason, "head": None, "findings": []})


# ---------------------------------------------------------------- context

def batch_block(root, node):
    """The node's batch block of its tasks.md, read from the working tree."""
    spec = next(Path(root, ".kiro/specs").glob("%s-*" % node.spec), None)
    if spec is None:
        return ""
    lines = (spec / "tasks.md").read_text(encoding="utf-8").splitlines()
    pat = re.compile(r"^- \[[ x]\] %d\. Batch %d:" % (node.batch, node.batch))
    start = next((i for i, l in enumerate(lines) if pat.match(l)), None)
    if start is None:
        return ""
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if re.match(r"^- \[[ x]\] \d+\. Batch|^## ", lines[i]):
            end = i
            break
    return "\n".join(lines[start:end]), str(spec.relative_to(root)).replace("\\", "/")


def cmd_context(root, dev):
    dec = load_decision(root, dev)
    plan = load_plan(root, fetch=False)
    node = plan.nodes[dec["node"]]
    out = ["# Context for %s: %s" % (node.id, node.title), "",
           "Owner %s. Tier %d. API: %s. Peer review: %s. Checkpoint: %s." % (
               node.owner, node.tier, node.api, node.review, node.checkpoint),
           "Hard prerequisites (all merged): %s" % (", ".join(plan.closure(node.id)) or "none"),
           "Gates: %s" % (", ".join(plan.gates_of(node.id)) or "none"),
           "Completion gates inside the node (Section 5.3): %s"
           % ("YES, see integration plan Section 5.3" if node.id in plan.completion_gates else "none"),
           "Branch: %s" % branch_name(node), ""]
    if node.spec:
        got = batch_block(root, node)
        if got:
            block, spec_rel = got
            out += ["Spec directory: %s" % spec_rel,
                    "Read `%s/design.md` and `requirements.md` only for the sections the batch "
                    "cites. The batch block below is normative for content and tests." % spec_rel,
                    "", "## Batch block from tasks.md", "", block]
    else:
        out.append("Foundation node: deliverable and verification are in docs/integration-plan.md "
                   "Section 4.2 (row %s)." % node.id)
    path = sdir(root, dev) / "context.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(str(path.relative_to(root)).replace("\\", "/"))
    return 0


# ---------------------------------------------------------------- begin / commit / publish

def record_block(dec, plan, state):
    node = plan.nodes[dec["node"]]
    dev = dec["developer"]
    h = dec.get("handoff")
    if h:
        auth = '%s, handoff comment, %s UTC, "%s"' % (node.owner, (h["created_at"] or "")[:16].replace("T", " "), h["text"])
        hand = "Handoff: " + (h["url"] or "see owner comment")
    else:
        auth = '%s, Kiro conversation, %s UTC, "%s"' % (dev, state.get("authorized_at", now_utc()),
                                                       dec["authorization_input"].strip())
        hand = "Handoff: none"
    return "\n".join(["Node: %s" % node.id,
                      "Owner: %s. Executor: %s" % (node.owner, dev),
                      "Authorization: " + auth, hand])


def cmd_begin(root, dev):
    dec = load_decision(root, dev)
    if not executable(dec):
        print("GATE=SKIP begin: decision is not executable")
        return 0
    plan = load_plan(root, fetch=False)
    node = plan.nodes[dec["node"]]
    st = jread(sdir(root, dev) / "state.json", {})
    if st.get("baseline_dirty") is None:
        status = git(root, "status", "--porcelain")
        st["baseline_dirty"] = [l[3:].strip().strip('"') for l in status.splitlines()
                                if not l[3:].startswith(".agents/")]
        st["authorized_at"] = now_utc()
    existing = (dec.get("node_pr") or {}).get("head_ref")
    target = existing or branch_name(node)
    if current_branch(root) != target:
        local = git(root, "branch", "--list", target).strip()
        if local:
            git(root, "switch", target, check=True)
        elif existing:
            git(root, "switch", "-c", target, "--track", "origin/" + target, check=True)
        else:
            git(root, "switch", "-c", target, "origin/main", check=True)
    st["branch"] = target
    jwrite(sdir(root, dev) / "state.json", st)
    ahead = git(root, "rev-list", "--count", "origin/main..HEAD").strip()
    print("BRANCH=%s BASELINE_DIRTY=%d RESUME_COMMITS=%s" % (target, len(st["baseline_dirty"]), ahead))
    return 0


def cmd_commit(root, dev, subject, kind):
    dec = load_decision(root, dev)
    st = jread(sdir(root, dev) / "state.json", {})
    plan = load_plan(root, fetch=False)
    node = plan.nodes[dec["node"]]
    staged = [l.strip() for l in git(root, "diff", "--cached", "--name-only").splitlines() if l.strip()]
    if not staged:
        raise SystemExit("nothing staged; stage the node's files explicitly with git add <path>")
    own = None
    if node.spec:
        own = next((f for f in staged if re.match(r".kiro/specs/%s-[^/]+/tasks\.md$" % node.spec, f)), None)
    bad = verifylib.policy_violations(node.id, staged, own)
    bad += ["%s had local changes before the node started" % f
            for f in staged if f in set(st.get("baseline_dirty", []))]
    if bad:
        raise SystemExit("refusing to commit:\n" + "\n".join(bad))
    first = git(root, "log", "origin/main..HEAD", "--format=%h").strip() == ""
    if kind == "fix":
        n = correction_rounds(root) + 1
        if n > MAX_CORRECTION_ROUNDS:
            raise SystemExit("correction round limit reached (%d)" % MAX_CORRECTION_ROUNDS)
        subject = "%s [review-fix %d/2]" % (subject, n)
    message = subject.strip() + "\n\n" + record_block(dec, plan, st) + "\n"
    if not first and kind == "work":
        message = subject.strip() + "\n\nNode: %s\n" % node.id
    p = subprocess.run(["git", "commit", "-F", "-"], cwd=str(root), input=message.encode("utf-8"),
                       capture_output=True)
    if p.returncode != 0:
        raise SystemExit("git commit failed: " + (p.stdout + p.stderr).decode("utf-8", "replace")[:400])
    print("COMMITTED %s%s" % (head(root)[:10], " (first commit, record included)" if first else ""))
    return 0


def pr_body(dec, plan, state, extra=""):
    node = plan.nodes[dec["node"]]
    gates = ", ".join(plan.gates_of(node.id)) or "none"
    body = [record_block(dec, plan, state), "",
            "Subtasks: see the batch block of %s in `tasks.md` (ticked only when verified)." % node.id,
            "Gates satisfied at start (read from origin/main): %s" % gates, ""]
    if extra:
        body.append(extra)
    body += ["", "Never approved, merged or synchronized by the workflow. Peer review: %s."
             % ("mandatory" if node.review == "M" else "by default"),
             "A green CI result does not replace the required review."]
    return "\n".join(body)


def cmd_publish(root, dev):
    dec = load_decision(root, dev)
    st = jread(sdir(root, dev) / "state.json", {})
    plan = load_plan(root, fetch=False)
    node = plan.nodes[dec["node"]]
    branch = current_branch(root)
    if not branch.startswith(node_prefix(node.id)):
        raise SystemExit("current branch %s is not a branch of %s" % (branch, node.id))
    if git(root, "log", "origin/main..HEAD", "--format=%h").strip() == "":
        raise SystemExit("no commit yet: a draft pull request is opened only after the first "
                         "meaningful commit")
    code, out = verifylib.sh(["git", "push", "-u", "origin", branch], root)
    if code != 0:
        raise SystemExit("git push failed: " + out[-300:])
    code, out = verifylib.sh(["gh", "pr", "list", "--head", branch, "--state", "open",
                              "--json", "number,url"], root)
    existing = json.loads(out) if code == 0 and out.strip() else []
    if existing:
        print("PR=%s (already open)" % existing[0]["url"])
        st["pr"] = existing[0]["number"]
    else:
        devs = factslib.load_developers()
        reviewer = next(v["github"] for k, v in devs.items() if k != dev)
        body_file = sdir(root, dev) / "pr-body.md"
        body_file.write_text(pr_body(dec, plan, st), encoding="utf-8")
        code, out = verifylib.sh(["gh", "pr", "create", "--draft", "--base", "main", "--head", branch,
                                  "--title", "[%s] %s" % (node.id, node.title),
                                  "--body-file", str(body_file), "--reviewer", reviewer], root)
        if code != 0:
            raise SystemExit("gh pr create failed: " + out[-300:])
        print("PR=%s (draft)" % out.strip().splitlines()[-1])
        m = re.search(r"/pull/(\d+)", out)
        st["pr"] = int(m.group(1)) if m else None
    jwrite(sdir(root, dev) / "state.json", st)
    return 0


def cmd_mark_implemented(root, dev):
    st = jread(sdir(root, dev) / "state.json", {})
    st["implemented"] = True
    st["implemented_head"] = head(root)
    jwrite(sdir(root, dev) / "state.json", st)
    print("IMPLEMENTED head=%s" % st["implemented_head"][:10])
    return 0


# ---------------------------------------------------------------- verify / review plumbing

def cmd_verify(root, dev):
    dec = load_decision(root, dev)
    st = jread(sdir(root, dev) / "state.json", {})
    plan = load_plan(root, fetch=False)
    v = verifylib.run_all(root, plan, dec["node"], st)
    v["verified_at"] = now_utc()
    jwrite(sdir(root, dev) / "verification.json", v)
    print("VERIFICATION ok=%s head=%s" % (v["ok"], v["head"][:10]))
    print(verifylib.summarize(v))
    return 0


def fresh_verification(root, dev):
    v = jread(sdir(root, dev) / "verification.json")
    if v and v.get("head") == head(root):
        return v
    cmd_verify(root, dev)
    return jread(sdir(root, dev) / "verification.json")


def verdict_valid(root, dev, plan, node_id, verdict):
    """Strict check of the reviewer's verdict file. Anything else is not an approval."""
    if not isinstance(verdict, dict):
        return False, "verdict file missing or not JSON"
    if verdict.get("verdict") not in ("APPROVED", "CHANGES_REQUESTED"):
        return False, "verdict is %r" % verdict.get("verdict")
    heads = {head(root)}
    if root is not None:
        st = jread(sdir(root, dev) / "state.json", {})
        if st.get("tick_commit") == head(root):
            # the only commit after the review is the checkbox-only tick commit made by finalize
            heads.add(git(root, "rev-parse", "HEAD~1").strip())
    if verdict.get("head") not in heads:
        return False, "verdict is for another commit"
    if verdict["verdict"] == "APPROVED" and verdict.get("findings"):
        return False, "APPROVED with findings"
    if verdict["verdict"] == "CHANGES_REQUESTED" and not verdict.get("findings"):
        return False, "CHANGES_REQUESTED without findings"
    if verdict["verdict"] == "APPROVED" and node_id in plan.completion_gates \
            and verdict.get("completion_gates_passed") is not True:
        return False, "completion gates of Section 5.3 not confirmed"
    return True, ""


def tree_fingerprint(root):
    status = git(root, "status", "--porcelain")
    status = "\n".join(l for l in status.splitlines() if ".agents/" not in l)
    return hashlib.sha256((head(root) + "\n" + status).encode()).hexdigest()


def write_review_input(root, dev, plan, dec, v):
    node = plan.nodes[dec["node"]]
    stat = git(root, "diff", "--stat", "origin/main...HEAD")
    prev = jread(sdir(root, dev) / "review-verdict.json", {})
    lines = ["# Review input for %s at %s" % (node.id, head(root)[:10]), "",
             "Context file: .agents/implementation-workflow/%s/context.md" % dev,
             "Changed files and size:", "```", stat.strip(), "```", "",
             "Deterministic verification (already run, do not rerun the suites):",
             verifylib.summarize(v), "",
             "Completion gates inside this node (Section 5.3): %s"
             % ("yes, set completion_gates_passed" if node.id in plan.completion_gates else "none")]
    if prev.get("verdict") == "CHANGES_REQUESTED":
        lines += ["", "Prior findings to verify as fixed:"] + [
            "- %s" % f for f in prev.get("findings", [])]
    path = sdir(root, dev) / "review-input.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _stale(dec):
    try:
        t = dt.datetime.strptime(dec["decided_at"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
    except (KeyError, ValueError):
        return True
    return dt.datetime.now(dt.timezone.utc) - t > dt.timedelta(hours=12)


def gate_decision(root, dev, stage):
    dec = load_decision(root, dev)
    st = jread(sdir(root, dev) / "state.json", {})
    vpath = sdir(root, dev) / "review-verdict.json"
    if _stale(dec):
        return "SKIP", "decision.json is older than 12 hours; rerun the workflow"
    if not executable(dec):
        return "SKIP", dec.get("execute_blocked") or "decision %s in %s mode" % (dec["decision"], dec["mode"])
    plan = load_plan(root, fetch=False)
    pr = dec.get("node_pr") or {}
    if st.get("halt"):
        return "SKIP", "halted: " + st["halt"]

    if stage in ("implement-first", "implement-rest") and (pr.get("number") or pr.get("head_ref")) \
            and not current_branch(root).startswith(node_prefix(dec["node"])):
        # CONTINUE of an existing branch or PR: check it out deterministically, so the
        # skipped first step cannot leave the workspace on main or another branch.
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                cmd_begin(root, dev)
        except SystemExit as e:
            return "SKIP", "could not check out the existing branch: %s" % e
    if stage == "implement-first":
        if pr.get("number"):
            return "SKIP", "draft pull request already exists (branch checked out)"
        return "RUN", "no pull request yet"
    on_branch = current_branch(root).startswith(node_prefix(dec["node"]))
    if stage == "implement-rest":
        if not on_branch:
            return "SKIP", "node branch is not checked out (first step did not finish)"
        if not (pr.get("number") or st.get("pr")):
            return "SKIP", "no draft pull request: first step did not finish"
        if st.get("implemented"):
            return "SKIP", "implementation already marked complete"
        return "RUN", "pull request exists and implementation is incomplete"

    if not on_branch or not st.get("implemented"):
        _reset_verdict(root, dev, "SKIP", "implementation not complete")
        return "SKIP", "implementation not complete"

    if stage == "review":
        # Read-only check of the previous review, if any.
        snap = jread(sdir(root, dev) / "snapshot.json")
        if snap and snap.get("fingerprint") and snap["fingerprint"] != tree_fingerprint(root) \
                and snap.get("head") == head(root):
            st["halt"] = "the review step changed the working tree (reviewers are read-only)"
            jwrite(sdir(root, dev) / "state.json", st)
            jwrite(vpath, {"verdict": "ERROR", "reason": st["halt"], "head": head(root), "findings": []})
            return "SKIP", st["halt"]
        v = fresh_verification(root, dev)
        cur = jread(vpath, {})
        ok, _ = verdict_valid(root, dev, plan, dec["node"], cur)
        if ok and cur["verdict"] == "APPROVED":
            return "SKIP", "approved verdict already exists for this commit"
        if not v["ok"]:
            bad = [r for r in v["results"] if r["status"] in ("fail", "missing")]
            jwrite(vpath, {"verdict": "CHANGES_REQUESTED", "source": "deterministic", "head": head(root),
                           "findings": ["%s: %s %s" % (r["id"], r["status"], r.get("tail", "")[:300])
                                        for r in bad]})
            return "SKIP", "deterministic checks failed; no agent review needed"
        _reset_verdict(root, dev, "PENDING", "review running")
        write_review_input(root, dev, plan, dec, v)
        jwrite(sdir(root, dev) / "snapshot.json", {"head": head(root), "fingerprint": tree_fingerprint(root)})
        return "RUN", "verification passed; independent review needed"

    if stage == "fix":
        cur, read_err = jread_checked(vpath, {})
        ok, why = verdict_valid(root, dev, plan, dec["node"], cur)
        if read_err and not ok:
            why = "%s (%s)" % (why, read_err)
        if cur.get("verdict") == "ERROR":
            return "SKIP", "halted"
        snap = jread(sdir(root, dev) / "snapshot.json")
        if cur.get("source") != "deterministic" and snap and snap.get("head") == head(root) \
                and snap.get("fingerprint") != tree_fingerprint(root):
            st["halt"] = "the review step changed the working tree (reviewers are read-only)"
            jwrite(sdir(root, dev) / "state.json", st)
            jwrite(vpath, {"verdict": "ERROR", "reason": st["halt"], "head": head(root), "findings": []})
            return "SKIP", st["halt"]
        if not ok:
            if cur.get("verdict") in ("PENDING", None, "APPROVED"):
                return "SKIP", "no valid CHANGES_REQUESTED verdict (%s)" % why
            return "SKIP", "invalid verdict: " + why
        if cur["verdict"] == "APPROVED":
            return "SKIP", "approved"
        if correction_rounds(root) >= MAX_CORRECTION_ROUNDS:
            return "SKIP", "correction round limit (%d) reached" % MAX_CORRECTION_ROUNDS
        (sdir(root, dev) / "fix-input.md").write_text(
            "# Findings to fix (round %d of %d)\n\n%s\n" % (
                correction_rounds(root) + 1, MAX_CORRECTION_ROUNDS,
                "\n".join("- %s" % f for f in cur["findings"])), encoding="utf-8")
        return "RUN", "round %d of %d" % (correction_rounds(root) + 1, MAX_CORRECTION_ROUNDS)
    raise SystemExit("unknown stage " + stage)


STOP_MARK = "LOOP_STOP"


def cmd_gate(root, dev, stage, mode):
    if mode == "preview":
        g, why = "SKIP", "preview mode changes nothing"
    else:
        g, why = gate_decision(root, dev, stage)
    stop = stage == "fix" and g == "SKIP"
    if stage == "fix" and g == "SKIP" and why.startswith("no valid CHANGES_REQUESTED verdict (verdict is 'PENDING')"):
        stop = False  # review did not finish; let the loop try again
    print("GATE=%s %s%s" % (g, why, (" " + STOP_MARK) if stop else ""))
    return 0


# ---------------------------------------------------------------- finalize

def tick_subtasks(root, node):
    """Tick the batch and subtask boxes of a non-stage spec node. Returns the tasks.md path."""
    spec = next(Path(root, ".kiro/specs").glob("%s-*" % node.spec))
    path = spec / "tasks.md"
    lines = path.read_text(encoding="utf-8").split("\n")
    start = next((i for i, l in enumerate(lines)
                  if re.match(r"^- \[[ x]\] %d\. Batch %d:" % (node.batch, node.batch), l)), None)
    if start is None:
        return None
    n = 0
    for i in range(start, len(lines)):
        if i > start and re.match(r"^- \[[ x]\] \d+\. Batch|^## ", lines[i]):
            break
        if i == start or re.match(r"^\s+- \[ \] %d\.\d+ " % node.batch, lines[i]):
            if "- [ ]" in lines[i]:
                lines[i] = lines[i].replace("- [ ]", "- [x]", 1)
                n += 1
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path.relative_to(root)).replace("\\", "/") if n else None


def cmd_finalize(root, dev, mode):
    if mode == "preview":
        print("Preview complete: nothing was created or changed. The decision is the DECISION line printed by the select step.")
        return 0
    dec = load_decision(root, dev)
    report = ["# Workflow report", "", "DECISION=%s NODE=%s MODE=%s" % (dec["decision"], dec["node"], dec["mode"])]
    for b in dec.get("blockers", []):
        report.append("BLOCKER %s: %s: %s" % tuple(b))
    for w in dec.get("warnings", []):
        report.append("WARN " + w)
    plan = load_plan(root, fetch=False)
    if not executable(dec):
        report.append("No change was made. Reason: %s" % (
            dec.get("execute_blocked") or "decision %s in %s mode" % (dec["decision"], dec["mode"])))
        _emit(root, dev, report)
        return 0
    st = jread(sdir(root, dev) / "state.json", {})
    node = plan.nodes[dec["node"]]
    on_branch = current_branch(root).startswith(node_prefix(node.id))
    pr_number = st.get("pr") or (dec.get("node_pr") or {}).get("number")
    ready, reasons = False, []
    if not on_branch or not pr_number:
        reasons.append("the node branch or its draft pull request does not exist yet")
    elif not st.get("implemented"):
        reasons.append("implementation was not marked complete")
    else:
        v = fresh_verification(root, dev)
        verdict = jread(sdir(root, dev) / "review-verdict.json", {})
        ok, why = verdict_valid(root, dev, plan, node.id, verdict)
        if st.get("halt"):
            reasons.append("halted: " + st["halt"])
        if not v["ok"]:
            reasons += ["check %s: %s" % (r["id"], r["status"]) for r in v["results"]
                        if r["status"] in ("fail", "missing")]
        if not ok or verdict.get("verdict") != "APPROVED":
            reasons.append("review: %s" % (why or verdict.get("verdict")))
            reasons += ["finding: %s" % f for f in verdict.get("findings", [])]
        try:
            factslib.fetch(root)                      # current origin/main before the last recheck
            plan = load_plan(root, fetch=False)       # and the current plan
            facts, spec_dirs = factslib.gather(root, plan, dev, dec.get("authorization_input", ""),
                                               fetch_first=False)
            prs = {p["node"]: p for p in facts["prs"]}
            rech = selector.blockers_for(plan, facts, node.id, spec_dirs, prs.get(node.id))
            reasons += ["recheck %s: %s" % (b[1], b[2]) for b in rech]
        except factslib.FactsError as e:
            reasons.append("recheck could not run: %s" % e)
        if not reasons:
            ready = True
            if node.spec and not node.is_stage:
                ticked = tick_subtasks(root, node)
                if ticked:
                    git(root, "add", ticked)
                    cmd_commit(root, dev, "Tick %s subtasks after verification and review" % node.id, "work")
                    st["tick_commit"] = head(root)
                    jwrite(sdir(root, dev) / "state.json", st)
                    v = fresh_verification(root, dev)
                    if not v["ok"]:
                        ready = False
                        reasons.append("verification failed after ticking tasks.md")
            elif node.is_stage:
                report.append("WARN %s is a stage node: tick its subtasks in tasks.md yourself, "
                              "only the parts this node covers." % node.id)
        if ready:
            code, out = verifylib.sh(["git", "push", "origin", "HEAD"], root)
            if code != 0:
                ready = False
                reasons.append("push failed: " + out[-200:])
        body_extra = "Verification at %s:\n%s" % (head(root)[:10], verifylib.summarize(v))
        if reasons:
            body_extra += "\n\nUnresolved (pull request stays draft):\n" + "\n".join("- " + r for r in reasons)
        bf = sdir(root, dev) / "pr-body.md"
        bf.write_text(pr_body(dec, plan, st, body_extra), encoding="utf-8")
        verifylib.sh(["gh", "pr", "edit", str(pr_number), "--body-file", str(bf)], root)
        if ready:
            code, out = verifylib.sh(["gh", "pr", "ready", str(pr_number)], root)
            if code != 0:
                ready = False
                reasons.append("gh pr ready failed: " + out[-200:])
    report.append("")
    if ready:
        report.append("RESULT: pull request #%s is ready for review." % pr_number)
        report.append("Stop point: %s must review and approve. The workflow does not approve, merge "
                      "or record synchronization hashes." % next(
                          k for k in factslib.load_developers() if k != dev))
    else:
        report.append("RESULT: pull request%s stays DRAFT. Unresolved:" % (" #%s" % pr_number if pr_number else ""))
        report += ["- " + r for r in reasons]
        report.append("Correction rounds used: %d of %d." % (
            correction_rounds(root) if on_branch else 0, MAX_CORRECTION_ROUNDS))
    _emit(root, dev, report)
    return 0


def _emit(root, dev, lines):
    text = "\n".join(lines)
    (sdir(root, dev) / "report.md").write_text(text + "\n", encoding="utf-8")
    print(text)


# ---------------------------------------------------------------- verbal approval

def cmd_report_approval(root, dev, pr_number, head_arg, statement):
    """Record a reported verbal approval as a PR comment. Never creates a GitHub review."""
    devs = factslib.load_developers()
    m = re.fullmatch(r"(Maor|Yehli) approved PR #(\d+) verbally", statement.strip())
    if not m or int(m.group(2)) != pr_number:
        raise SystemExit('refused: the statement must be exactly "<Approver> approved PR #%d verbally"'
                         % pr_number)
    approver = m.group(1)
    if approver == dev:
        raise SystemExit("refused: the approver must be the other developer, not the reporter")
    if gh_login(root) != devs[dev]["github"].lower():
        raise SystemExit("refused: the active gh account is not %s" % dev)
    if len(head_arg) < 7 or not re.fullmatch(r"[0-9a-f]+", head_arg.lower()):
        raise SystemExit("refused: --head must be at least 7 hex characters of the approved commit")
    code, out = verifylib.sh(["gh", "pr", "view", str(pr_number), "--json",
                              "number,state,author,headRefOid,comments"], root)
    if code != 0:
        raise SystemExit("gh pr view failed: " + out[-200:])
    pr = json.loads(out)
    if pr["state"] != "OPEN":
        raise SystemExit("refused: PR #%d is %s; verbal approval is recorded on open PRs only"
                         % (pr_number, pr["state"]))
    if devs[approver]["github"].lower() == pr["author"]["login"].lower():
        raise SystemExit("refused: %s opened this PR and cannot approve it" % approver)
    if not pr["headRefOid"].lower().startswith(head_arg.lower()):
        raise SystemExit("refused: --head %s is not the current head %s; the approval would be for "
                         "another commit" % (head_arg, pr["headRefOid"][:10]))
    if evidence.verbal_approved(dict(pr, comments=pr.get("comments"))):
        print("ALREADY RECORDED for head %s" % pr["headRefOid"])
        return 0
    body = evidence.format_verbal(approver, dev, now_utc(), pr_number, pr["headRefOid"])
    f = sdir(root, dev) / "verbal-approval.md"
    f.write_text(body + "\n", encoding="utf-8")
    code, out = verifylib.sh(["gh", "pr", "comment", str(pr_number), "--body-file", str(f)], root)
    if code != 0:
        raise SystemExit("gh pr comment failed: " + out[-200:])
    print("RECORDED verbal approval by %s on PR #%d at %s" % (approver, pr_number, pr["headRefOid"]))
    return 0
