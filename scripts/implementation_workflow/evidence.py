"""Decision-gate resolution (integration plan Section 5.2 and 13.1).

A gate DG-nn is resolved only by merged pull requests that
  1. carry a line `Resolves: DG-nn` in their description,
  2. have an approving review by someone other than the author, given on the
     final head commit of the pull request, and
  3. together change the evidence files that Section 5.2 names for that gate.
Contracts named in the evidence must also be Agreed now. A chat statement, a
review comment or an exception recorded elsewhere never resolves a gate here.
"""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

PLAN = "docs/integration-plan.md"
DECISIONS = "docs/decisions.md"


def _c(name):
    return "contracts/%s.md" % name


SC = _c("shared-conventions")
EDA = _c("experiment-definition-access")
PEA = _c("participant-entry-and-assignment")
RAC = _c("runtime-activity-context")
RRA = _c("runtime-results-access")
AIR = _c("ai-interaction-records-access")


def _spec(n, f="design.md"):
    return ".kiro/specs/%s-*/%s" % (n, f)


# DG -> (contracts that must be Agreed now, groups of alternative evidence paths;
#        every group must be touched by some qualifying PR)
EVIDENCE = {
    "DG-00": ([], [[PLAN, DECISIONS]]),
    "DG-01": (["GC-SC"], [[SC]]),
    "DG-02": (["GC-EDA"], [[EDA]]),
    "DG-03": (["GC-EDA", "GC-PEA", "GC-SC"], [[EDA], [PEA], [SC]]),
    "DG-04": ([], [[SC, _spec("01")], ["docs/known-gaps.md"]]),
    "DG-05": (["GC-PEA"], [[PEA]]),
    "DG-06": ([], [[_spec("02")], [_spec("03")]]),
    "DG-07": (["GC-RRA"], [[RRA]]),
    "DG-08": (["GC-EDA"], [[EDA]]),
    "DG-09": (["GC-RAC", "GC-SC"], [[RAC], [SC]]),
    "DG-10": (["GC-RAC"], [[RAC]]),
    "DG-11": (["GC-AIR"], [[AIR]]),
    "DG-12": ([], [[_spec("04")]]),
    "DG-13": (["GC-PEA", "GC-EDA", "GC-RRA"], [[PEA], [EDA], [RRA]]),
    "DG-14": ([], [[_spec("05")]]),
    "DG-15": ([], [[_spec("04")], ["backend/app/*"]]),
}

RESOLVES_RE = re.compile(r"(?mi)^\s*Resolves:\s*(DG-\d\d)\b")


MARKER = "<!-- verbal-approval -->"
# One-time exception documented in contracts/README.md and docs/decisions.md:
# Maor reported Yehli's verbal approval of these merged PRs.
LEGACY_VERBAL = {19: ("Yehli", "Maor"), 20: ("Yehli", "Maor"), 21: ("Yehli", "Maor")}
_FIELDS = ("Approver", "Reported by", "Reported at", "PR", "Head", "Statement")

# Retrospective exception DEC-002 (docs/decisions.md, integration plan Section 7.1).
# The approver's GitHub review is on an earlier commit than the final head, and the
# only later commit merges main into the branch without changing the pull request's
# diff. Every value is pinned and checked against GitHub. It counts for node merge
# status only, never for a decision gate.
RETROSPECTIVE_APPROVALS = {
    64: {"approver": "Maor",
         "approved": "28972c14cda64b24c64debc80126eafe3959196e",
         "head": "ac64899dddbae06e8714e02dab7dbb30be02f53c"},
}


def logins():
    path = Path(__file__).resolve().parent / "developers.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v["github"].lower() for k, v in data.items() if not k.startswith("_")}


def statement_for(approver, number):
    return "%s approved PR #%d verbally" % (approver, number)


def format_verbal(approver, reporter, timestamp, number, head):
    return "\n".join([
        MARKER, "Verbal approval reported. This is not a GitHub review.", "",
        "Approver: %s" % approver, "Reported by: %s" % reporter,
        "Reported at: %s UTC" % timestamp, "PR: #%d" % number, "Head: %s" % head,
        'Statement: "%s"' % statement_for(approver, number)])


def parse_verbal(body):
    """Strict parse. Anything that is not the exact format returns None."""
    lines = (body or "").strip().splitlines()
    if not lines or lines[0].strip() != MARKER:
        return None
    out = {}
    for line in lines[1:]:
        m = re.match(r"^(%s): (.+)$" % "|".join(_FIELDS), line.strip())
        if m:
            if m.group(1) in out:
                return None          # a repeated field is ambiguous
            out[m.group(1)] = m.group(2).strip()
    if set(out) != set(_FIELDS):
        return None
    m = re.fullmatch(r'"(.+)"', out["Statement"])
    out["Statement"] = m.group(1) if m else None
    m = re.fullmatch(r"#(\d+)", out["PR"])
    out["PR"] = int(m.group(1)) if m else None
    return out


def verbal_approved(pr):
    """A reported verbal approval that is valid for this PR's current head commit."""
    number = pr.get("number")
    if pr.get("state") == "MERGED" and number in LEGACY_VERBAL:
        return True
    devs = logins()
    author = (pr.get("author") or {}).get("login", "").lower()
    for c in pr.get("comments") or []:
        v = parse_verbal(c.get("body"))
        if not v or v["Approver"] not in devs or v["Reported by"] not in devs:
            continue
        if v["Approver"] == v["Reported by"] or devs[v["Approver"]] == author:
            continue
        if (c.get("author") or {}).get("login", "").lower() != devs[v["Reported by"]]:
            continue
        if v["PR"] != number or v["Head"] != pr.get("headRefOid"):
            continue
        if v["Statement"] != statement_for(v["Approver"], number):
            continue
        return True
    return False


def approved_at_head(pr):
    """GitHub approval on the final head by a non-author, or a valid reported verbal approval."""
    return formal_approved_at_head(pr) or verbal_approved(pr)


def formal_approved_at_head(pr):
    """Approving review by a non-author on the PR's final head commit."""
    author = (pr.get("author") or {}).get("login", "").lower()
    head = pr.get("headRefOid")
    latest = {}
    for r in pr.get("reviews") or []:
        if r.get("state") in ("PENDING", "DISMISSED"):
            continue
        latest[(r.get("author") or {}).get("login", "").lower()] = r
    configured = set(logins().values())     # the approver must be one of the two developers
    return any(r["state"] == "APPROVED" and login != author and login in configured
               and (r.get("commit") or {}).get("oid") == head
               for login, r in latest.items())


def retrospective_approved(pr):
    """The pinned exception of RETROSPECTIVE_APPROVALS, only if GitHub still shows exactly
    those facts: merged at the pinned head, and the approver's latest review is an approval
    of the pinned earlier commit."""
    rec = RETROSPECTIVE_APPROVALS.get(pr.get("number"))
    if not rec or pr.get("state") != "MERGED" or pr.get("headRefOid") != rec["head"]:
        return False
    approver = logins()[rec["approver"]]
    if (pr.get("author") or {}).get("login", "").lower() == approver:
        return False
    latest = None
    for r in pr.get("reviews") or []:
        if r.get("state") in ("PENDING", "DISMISSED"):
            continue
        if (r.get("author") or {}).get("login", "").lower() == approver:
            latest = r
    return bool(latest) and latest["state"] == "APPROVED" \
        and (latest.get("commit") or {}).get("oid") == rec["approved"]


REAUTH_MARKER = "<!-- reauthorization -->"
_REAUTH_FIELDS = ("Node", "Authorized by", "Authorized at", "Authorization", "Head", "Replaces")


def format_reauth(node, owner, ts, head, previous):
    return "\n".join([REAUTH_MARKER, "Authorization renewed by the node owner after a lapse "
                      "(integration plan Section 13.2, item 4).", "",
                      "Node: %s" % node, "Authorized by: %s" % owner, "Authorized at: %s UTC" % ts,
                      'Authorization: "authorize %s"' % node, "Head: %s" % head,
                      "Replaces: %s" % (previous or "no earlier record")])


def reauth_time(pr_raw, node, owner_login):
    """Server time (UTC, seconds) of the newest valid renewal comment by the node owner."""
    best = None
    for c in (pr_raw or {}).get("comments") or []:
        lines = (c.get("body") or "").strip().splitlines()
        if not lines or lines[0].strip() != REAUTH_MARKER:
            continue
        v = {}
        for line in lines[1:]:
            m = re.match(r"^(%s): (.+)$" % "|".join(_REAUTH_FIELDS), line.strip())
            if m and m.group(1) not in v:
                v[m.group(1)] = m.group(2).strip()
        if v.get("Node") != node or v.get("Authorization") != '"authorize %s"' % node:
            continue
        if (c.get("author") or {}).get("login", "").lower() != owner_login:
            continue
        t = (c.get("createdAt") or "")[:19].replace("T", " ")
        if t and (best is None or t > best):
            best = t
    return best


def _touches(paths, globs):
    return any(fnmatch.fnmatch(p, g) for p in paths for g in globs)


def resolve_decisions(decision_ids, merged_prs, agreed_contracts):
    """Return (resolved DG ids, {DG id: why it is still open})."""
    resolved, notes = set(), {}
    for dg in decision_ids:
        claims = [p for p in merged_prs
                  if p.get("state") == "MERGED"
                  and dg in RESOLVES_RE.findall(p.get("body") or "")]
        if not claims:
            notes[dg] = "No merged PR carries `Resolves: %s`." % dg
            continue
        agreed_needed, groups = EVIDENCE[dg]
        missing_gc = [g for g in agreed_needed if g not in agreed_contracts]
        if missing_gc:
            notes[dg] = "Contract(s) %s not Agreed on main." % ", ".join(missing_gc)
            continue
        unapproved = [p["number"] for p in claims if not approved_at_head(p)]
        qualifying = [p for p in claims if approved_at_head(p)]
        paths = [f["path"] if isinstance(f, dict) else f
                 for p in qualifying for f in (p.get("files") or [])]
        gaps = [g for g in groups if not _touches(paths, g)]
        if not qualifying:
            notes[dg] = ("PR #%s carries `Resolves: %s` but has no approving review by a developer "
                         "who did not open it on its final head commit."
                         % (", #".join(str(n) for n in unapproved), dg))
        elif gaps:
            notes[dg] = ("Approved PR(s) do not change the evidence of Section 5.2 (%s)."
                         % " or ".join(gaps[0]))
        else:
            resolved.add(dg)
    return resolved, notes
