"""Collect the facts of Section 13.1 from Git, GitHub and the repository.

Everything is read from `origin/main` and from `gh`, never from the working
tree, so the result is the same on both developers' machines. Nothing here
writes to the repository, GitHub or the working tree (preview is read-only).
"""
from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from . import evidence
from . import plan as planlib

HERE = Path(__file__).resolve().parent
TITLE_RE = re.compile(r"^\[(?P<node>[A-Za-z0-9.\-]+?)(?: part (?P<k>\d+)/(?P<K>\d+))?\]")
AUTH_RE = re.compile(r"^\s*authorize\s+(?P<node>[A-Za-z0-9.\-]+)\s*$", re.I)
HANDOFF_RE = re.compile(
    r"Authorize\s+(?P<node>[A-Za-z0-9.\-]+)\s+for\s+(?P<exec>Maor|Yehli)\s+"
    r"reason=(?P<reason>availability|credit-limit)", re.I)
AUTHORIZE_COMMENT_RE = re.compile(r"^\s*Authorize\s+(?P<node>[A-Za-z0-9.\-]+)\s*$", re.I | re.M)
AUTH_TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC")
STEERING_HASH_FILES = [".kiro/steering/*.md", "AGENTS.md", "docs/release-scope.md",
                       "contracts/README.md"]


class FactsError(Exception):
    pass


def sh(args, cwd, check=True, input_bytes=None):
    try:
        p = subprocess.run(args, cwd=str(cwd), capture_output=True, input=input_bytes)
    except FileNotFoundError as e:
        raise FactsError("command not found: %s" % args[0]) from e
    out = p.stdout.decode("utf-8", "replace")
    if check and p.returncode != 0:
        raise FactsError("%s failed: %s" % (" ".join(args[:3]),
                                            p.stderr.decode("utf-8", "replace").strip()[:300]))
    return p.returncode, out


def repo_root(cwd="."):
    _, out = sh(["git", "rev-parse", "--show-toplevel"], cwd)
    return Path(out.strip())


def load_developers():
    data = json.loads((HERE / "developers.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def login_to_dev(devs):
    return {v["github"].lower(): k for k, v in devs.items()}


def node_branch_prefix(node_id):
    n = node_id.lower().replace(".", "-")
    return "feature/" + n + "-"


def parse_authorization_input(text, plan):
    """Return (node or None, warning or None). Only `authorize <node>` counts."""
    if not text or text.strip().lower() in ("none", "-", ""):
        return None, None
    m = AUTH_RE.match(text)
    if not m:
        return None, ("authorization input ignored: it must be exactly "
                      "'authorize <node>' (Section 13.2, item 1)")
    node = m.group("node")
    match = [i for i in plan.nodes if i.lower() == node.lower()]
    if not match:
        return None, "authorization input ignored: unknown node '%s'" % node
    return match[0], None


def fetch(root):
    sh(["git", "fetch", "origin", "--prune"], root)


def show(root, path):
    _, out = sh(["git", "show", "origin/main:" + path], root)
    return out


def contract_agreed(root, name):
    text = show(root, "contracts/%s.md" % name)
    for line in text.splitlines():
        if line.startswith("**Status:**"):
            return line[len("**Status:**"):].strip().startswith("Agreed")
    return False


def spec_dir_names(root):
    _, out = sh(["git", "ls-tree", "--name-only", "origin/main", ".kiro/specs/"], root)
    names = {}
    for line in out.split():
        base = line.rstrip("/").split("/")[-1]
        m = re.match(r"(\d\d)-", base)
        if m:
            names[m.group(1)] = base
    return names


def spec_gates(root, spec_dirs):
    """Run `contract_sync.py check --require-agreed --spec` on an export of origin/main."""
    resolved, warnings = set(), []
    _, _ = sh(["git", "rev-parse", "--verify", "origin/main"], root)
    paths = ["contracts", ".kiro/specs", ".kiro/steering", "AGENTS.md",
             "docs/release-scope.md", "scripts"]
    p = subprocess.run(["git", "archive", "origin/main"] + paths, cwd=str(root),
                       capture_output=True)
    if p.returncode != 0:
        raise FactsError("git archive failed: " + p.stderr.decode("utf-8", "replace")[:200])
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tf:
            tf.extractall(tmp)
        script = Path(tmp) / "scripts" / "contract_sync.py"
        for num, name in sorted(spec_dirs.items()):
            r = subprocess.run([sys.executable, str(script), "check", "--require-agreed",
                                "--spec", name, "--root", tmp], capture_output=True)
            if r.returncode == 0:
                resolved.add("GS-" + num)
            elif r.returncode >= 2:
                warnings.append("contract_sync exit %d for %s: %s" % (
                    r.returncode, name, r.stdout.decode("utf-8", "replace").strip()[:160]))
    return resolved, warnings


def gh_json(root, args):
    _, out = sh(["gh"] + args, root)
    return json.loads(out) if out.strip() else []


def repo_slug(root):
    return gh_json(root, ["repo", "view", "--json", "nameWithOwner"])["nameWithOwner"]


def fetch_prs(root):
    fields = ("number,title,state,isDraft,author,headRefName,headRefOid,labels,reviews,"
              "statusCheckRollup,body,baseRefName,mergedAt,files,comments")
    return gh_json(root, ["pr", "list", "--state", "all", "--base", "main",
                          "--limit", "500", "--json", fields])


def fetch_comments(root, slug):
    _, out = sh(["gh", "api", "--paginate", "repos/%s/issues/comments?per_page=100" % slug], root)
    # --paginate concatenates JSON arrays: "[...][...]"
    decoder, idx, items = json.JSONDecoder(), 0, []
    out = out.strip()
    while idx < len(out):
        obj, end = decoder.raw_decode(out, idx)
        items.extend(obj if isinstance(obj, list) else [obj])
        idx = end
        while idx < len(out) and out[idx].isspace():
            idx += 1
    return items


def checks_state(pr):
    """pass | fail | pending | none, from the check rollup of the PR head.

    `none` means no checks are configured. Anything queued, running or otherwise
    unfinished is `pending` and never counts as passed. A failure wins over pending.
    """
    rollup = pr.get("statusCheckRollup") or []
    if not rollup:
        return "none"
    bad = {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"}
    good = {"SUCCESS", "NEUTRAL", "SKIPPED"}
    pending = False
    for c in rollup:
        run_status = (c.get("status") or "").upper()      # check runs
        v = (c.get("conclusion") or c.get("state") or "").upper()
        if v in bad:
            return "fail"
        if (run_status and run_status != "COMPLETED") or v not in good:
            pending = True
    return "pending" if pending else "pass"


def latest_reviews(pr):
    by = {}
    for r in pr.get("reviews") or []:
        if r.get("state") in ("PENDING", "DISMISSED"):
            continue
        by[(r.get("author") or {}).get("login", "").lower()] = r
    return by


def has_peer_approval(pr):
    """Same rule as the decision gates: approval on the exact final head SHA."""
    return evidence.approved_at_head(pr)


def branch_has_commits(root, node_id):
    """Branch named for the node (Section 12.1) with commits ahead of origin/main."""
    prefix = node_branch_prefix(node_id)
    _, out = sh(["git", "for-each-ref", "--format=%(refname:short)",
                 "refs/heads", "refs/remotes/origin"], root)
    for ref in out.split():
        name = ref[len("origin/"):] if ref.startswith("origin/") else ref
        if not name.startswith(prefix):
            continue
        # a non-stage batch id must not capture the branch of its stage nodes
        rest = name[len(prefix):]
        if not node_id.endswith((".min", ".full")) and re.match(r"(min|full)-", rest):
            continue
        rc, cnt = sh(["git", "rev-list", "--count", "origin/main..%s" % ref], root, check=False)
        if rc == 0 and cnt.strip().isdigit() and int(cnt) > 0:
            return ref
    return None


def authorization_record(root, ref):
    """Timestamp of the `Authorization:` line in the node's commits, if any."""
    if not ref:
        return None
    _, out = sh(["git", "log", "origin/main..%s" % ref, "--format=%B"], root, check=False)
    for line in out.splitlines():
        if line.startswith("Authorization:"):
            m = AUTH_TS_RE.search(line)
            return m.group(1) if m else ""
    return None


def gate_files_changed_since(root, plan, node_id, ts):
    paths = list(STEERING_HASH_FILES)
    paths += ["contracts/%s.md" % c for c in plan.tracked_contract_files(node_id)]
    n = plan.nodes[node_id]
    if n.spec:
        paths.append(".kiro/specs/%s-*/contract-state.json" % n.spec)
    _, out = sh(["git", "log", "origin/main", "--since=%s +0000" % ts, "--format=%h", "--"]
                + paths, root, check=False)
    return bool(out.strip())


def gather(root, plan, developer, authorization_text, fetch_first=True):
    devs = load_developers()
    dev_by_login = login_to_dev(devs)
    warnings = []
    if fetch_first:
        fetch(root)
    spec_dirs = spec_dir_names(root)
    resolved = set()
    for gc, name in plan.contracts.items():
        if contract_agreed(root, name):
            resolved.add(gc)
    gs, w = spec_gates(root, spec_dirs)
    resolved |= gs
    warnings += w

    prs_raw = fetch_prs(root)
    by_node = {}
    for pr in prs_raw:
        m = TITLE_RE.match(pr.get("title", ""))
        if m and m.group("node") in plan.nodes:
            by_node.setdefault(m.group("node"), []).append((pr, m))

    merged, prs = set(), []
    for node_id, items in by_node.items():
        node = plan.nodes[node_id]
        merged_parts, total, open_prs = set(), 1, []
        for pr, m in items:
            if m.group("K"):
                total = int(m.group("K"))
            if pr["state"] == "MERGED":
                merged_parts.add(int(m.group("k") or 1))
            elif pr["state"] == "OPEN":
                open_prs.append(pr)
        complete = len(merged_parts) == total and merged_parts
        if complete and not open_prs:
            ok = True
            for pr, m in items:
                if pr["state"] != "MERGED":
                    continue
                needs = node.review == "M" or node.owner == "Joint"
                if needs and not has_peer_approval(pr):
                    if evidence.retrospective_approved(pr):
                        rec = evidence.RETROSPECTIVE_APPROVALS[pr["number"]]
                        warnings.append("PR #%d for %s counts as approved only through the retrospective "
                                        "exception DEC-002 (approval at %s, final head %s)"
                                        % (pr["number"], node_id, rec["approved"][:7], rec["head"][:7]))
                    else:
                        ok = False
                        warnings.append("PR #%d for %s is merged without an approving review by a "
                                        "developer who did not open it; the node is not counted as merged"
                                        % (pr["number"], node_id))
                if checks_state(pr) in ("fail", "pending"):
                    ok = False
                    warnings.append("PR #%d for %s has failing or unfinished checks on its merged head; the "
                                    "node is not counted as merged" % (pr["number"], node_id))
            if ok:
                merged.add(node_id)
                continue
        if open_prs:
            pr = open_prs[0]
            head = pr.get("headRefOid")
            latest = latest_reviews(pr)
            changes = any(r["state"] == "CHANGES_REQUESTED"
                          and (r.get("commit") or {}).get("oid") == head
                          for r in latest.values())
            if any(p.get("isDraft") for p in open_prs):
                status = "work"
            elif changes or checks_state(pr) == "fail":
                status = "fixing"
            else:
                status = "review"
            reviewed = sorted({dev_by_login.get(login) for login, r in latest.items()
                               if (r.get("commit") or {}).get("oid") == head
                               and dev_by_login.get(login)})
            author = dev_by_login.get((pr.get("author") or {}).get("login", "").lower(), "?")
            if author == "?":
                warnings.append("PR #%d author is not a known developer login" % pr["number"])
            prs.append({"node": node_id, "number": pr["number"], "author": author,
                        "status": status, "blocked": any(l["name"] == "blocked"
                                                         for l in pr.get("labels") or []),
                        "reviewed_head_by": reviewed, "auth_lapsed": False,
                        "head_ref": pr.get("headRefName")})
        elif merged_parts:
            warnings.append("%s has merged parts but is not complete and has no open pull "
                            "request" % node_id)

    # Decision PRs are ordinary PRs, not `[node]` PRs, so scan every merged PR.
    dg_resolved, dg_notes = evidence.resolve_decisions(
        list(plan.decisions), [p for p in prs_raw if p["state"] == "MERGED"], resolved)
    resolved |= dg_resolved

    # Branches without a pull request are "in work".
    have_pr = {p["node"] for p in prs}
    for node_id in plan.ordered:
        if node_id in merged or node_id in have_pr:
            continue
        ref = branch_has_commits(root, node_id)
        if ref:
            prs.append({"node": node_id, "number": None, "author": plan.nodes[node_id].owner
                        if plan.nodes[node_id].owner in devs else developer,
                        "status": "work", "blocked": False, "reviewed_head_by": [],
                        "auth_lapsed": False, "head_ref": ref})

    # Handoffs and joint approvals come from repository comments, fetched once.
    executors, joint_ok, handoffs = {}, {}, {}
    need_comments = any(n.owner != developer for n in plan.nodes.values())
    comments = []
    if need_comments:
        try:
            comments = fetch_comments(root, repo_slug(root))
        except FactsError as e:
            warnings.append("repository comments unavailable, handoffs ignored: %s" % e)
    for c in sorted(comments, key=lambda c: c.get("created_at", "")):
        login = (c.get("user") or {}).get("login", "").lower()
        who = dev_by_login.get(login)
        body = c.get("body") or ""
        m = HANDOFF_RE.search(body)
        if m and who:
            nid = next((i for i in plan.nodes if i.lower() == m.group("node").lower()), None)
            if nid and plan.nodes[nid].owner == who:
                executors[nid] = m.group("exec").capitalize()
                handoffs[nid] = {"executor": executors[nid], "url": c.get("html_url"),
                                 "created_at": c.get("created_at"), "text": m.group(0)}
        for m in AUTHORIZE_COMMENT_RE.finditer(body):
            nid = next((i for i in plan.nodes if i.lower() == m.group("node").lower()), None)
            if nid and plan.nodes[nid].owner == "Joint" and who:
                joint_ok.setdefault(nid, set()).add(who)
    executors = {k: v for k, v in executors.items() if v != plan.nodes[k].owner}
    handoffs = {k: v for k, v in handoffs.items() if k in executors}

    # Authorization lapse for every started node. The newest of the commit record, the
    # owner's renewal comment and the owner's handoff comment is the current authorization.
    raw_by_number = {pr["number"]: pr for pr in prs_raw}
    for p in prs:
        ref = p.get("head_ref")
        ref = ("origin/" + ref) if ref and p["number"] is not None else ref
        ts = authorization_record(root, ref)
        p["auth_ts"] = ts
        owner = plan.nodes[p["node"]].owner
        cands = [ts + ":00"] if ts else []
        if p["number"] is not None and owner in devs:
            rt = evidence.reauth_time(raw_by_number.get(p["number"]), p["node"],
                                      devs[owner]["github"].lower())
            if rt:
                cands.append(rt)
        h = handoffs.get(p["node"])
        if h and h.get("created_at"):
            cands.append(h["created_at"][:19].replace("T", " "))
        if not cands:
            p["auth_lapsed"] = True
            warnings.append("%s has no valid `Authorization:` record in its commits" % p["node"])
        elif gate_files_changed_since(root, plan, p["node"], max(cands)):
            p["auth_lapsed"] = True

    authorized = []
    node, w = parse_authorization_input(authorization_text, plan)
    if w:
        warnings.append(w)
    if node:
        n = plan.nodes[node]
        if n.owner == developer:
            authorized.append(node)
        elif n.owner == "Joint":
            others = joint_ok.get(node, set()) - {developer}
            if others:
                authorized.append(node)
            else:
                warnings.append("%s is Joint: the other developer must also comment "
                                "'Authorize %s' in the repository (Section 13.2, item 2)"
                                % (node, node))
        else:
            warnings.append("authorization of %s ignored: only its owner %s can authorize it "
                            "(or post a handoff comment, Section 7.2)" % (node, n.owner))

    facts = {"merged": sorted(merged), "resolved": sorted(resolved), "prs": prs,
             "executors": executors, "handoffs": handoffs, "authorized": authorized,
             "dg_notes": {k: v for k, v in dg_notes.items() if k not in resolved},
             "warnings": warnings}
    return facts, spec_dirs

