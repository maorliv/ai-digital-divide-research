"""Next-node selection: a pure implementation of integration plan Section 13.4.

`decide` takes the parsed plan and a plain-data `facts` dict and returns a
Decision. It performs no I/O, so the same inputs always give the same output.

facts = {
  "merged":     [node ids merged to main],
  "resolved":   [gate ids that hold: GC-*, GS-*, DG-*],
  "prs":        [{"node", "number", "author" (developer name),
                  "status": "review" | "fixing" | "work",
                  "blocked": bool, "reviewed_head_by": [developer names],
                  "auth_lapsed": bool}],
  "executors":  {node id: developer} for valid owner handoff comments,
  "authorized": [node ids the developer authorized in this conversation, or
                 Joint nodes whose second approval comment exists],
}
"""
from __future__ import annotations

from dataclasses import dataclass, field

DEVELOPERS = ("Maor", "Yehli")

# Section 13.4, rule 5: at this many nodes in review the developer awaits review.
MAX_IN_REVIEW = 4

NEXT_STEP = {
    "unmerged": "Its executor, then the approving reviewer.",
    "GS": "Both developers approve the contracts, the spec lead reviews, a developer runs `record`.",
    "GC": "Both developers, in a contract approval pull request.",
    "DG": "The decision owner, by merging the evidence with `Resolves: {id}`.",
}


@dataclass
class Decision:
    decision: str
    developer: str
    mode: str
    node: str = "-"
    order: str = "-"
    awaiting: str = "-"
    blockers: list = field(default_factory=list)  # (node, id, message)
    warnings: list = field(default_factory=list)

    def render(self):
        lines = ["DECISION=%s; DEVELOPER=%s; MODE=%s; NODE=%s; ORDER=%s; AWAITING=%s"
                 % (self.decision, self.developer, self.mode, self.node,
                    self.order, self.awaiting)]
        lines += ["BLOCKER %s: %s: %s" % b for b in self.blockers]
        lines += ["WARN " + w for w in self.warnings]
        return "\n".join(lines)


def _gate_message(plan, gate_id, spec_dirs):
    if gate_id.startswith("GC-"):
        return ("Contract `%s` is Provisional. Both developers approve it in a "
                "contract approval pull request (Section 5.1)." % plan.contracts[gate_id])
    if gate_id.startswith("DG-"):
        text, owner = plan.decisions[gate_id]
        return ("Decision %s is open: %s. %s merge the evidence named in Section 5.2 "
                "with `Resolves: %s` in the pull request description."
                % (gate_id, text, owner, gate_id))
    spec = spec_dirs.get(gate_id[3:], "<spec>")
    return ("The spec fails `check --require-agreed`. Run `python scripts/contract_sync.py "
            "check --require-agreed --spec %s`. %s" % (spec, NEXT_STEP["GS"]))


def blockers_for(plan, facts, node_id, spec_dirs=None, pr=None):
    """Section 13.4 rule 3 and rule 6: what stops node_id, in the stated order."""
    spec_dirs = spec_dirs or {}
    merged = set(facts.get("merged", []))
    resolved = set(facts.get("resolved", []))
    pr_status = {p["node"]: p["status"] for p in facts.get("prs", [])}
    out = []
    for p in plan.closure(node_id):
        if p not in merged:
            status = pr_status.get(p, "not started")
            out.append((node_id, p, "%s (%s) is not merged (status: %s). %s"
                        % (p, plan.nodes[p].title, status, NEXT_STEP["unmerged"])))
    for g in plan.gates_of(node_id):
        if g not in resolved:
            note = facts.get("dg_notes", {}).get(g)
            out.append((node_id, g, _gate_message(plan, g, spec_dirs)
                        + ((" Why still open: " + note) if note else "")))
    if pr is not None:
        if pr.get("auth_lapsed"):
            out.append((node_id, "AUTH_LAPSED",
                        "A gate file changed on `main` after the authorization. The owner "
                        "authorizes again once the gate holds."))
        if pr.get("blocked"):
            out.append((node_id, "BLOCKED",
                        "The pull request has the label `blocked`. Whoever added it clears it."))
    return out


def decide(plan, facts, developer, scope="full", mode="preview", spec_dirs=None):
    if developer not in DEVELOPERS:
        raise ValueError("developer must be one of %s" % (DEVELOPERS,))
    spec_dirs = spec_dirs or {}
    order = plan.nodes
    merged = set(facts.get("merged", []))
    prs = {p["node"]: p for p in facts.get("prs", [])}
    executors = facts.get("executors", {})
    authorized = set(facts.get("authorized", []))

    def result(decision, node="-", awaiting="-", blockers=None):
        return Decision(decision, developer, mode, node,
                        str(order[node].order) if node != "-" else "-",
                        awaiting, blockers or [], list(facts.get("warnings", [])))

    # Rule 1: review first. Ignores scope and applies even with no own node left.
    waiting = [p for p in prs.values()
               if p["status"] in ("review", "fixing")
               and p["author"] != developer
               and developer not in p.get("reviewed_head_by", [])]
    if waiting:
        waiting.sort(key=lambda p: order[p["node"]].order)
        p = waiting[0]
        return result("REVIEW", p["node"],
                      blockers=blockers_for(plan, facts, p["node"], spec_dirs, p))

    # Rule 2: candidates in Order.
    def executor(n):
        return executors.get(n.id, n.owner)

    def in_scope(n):
        return scope != "minimum_only" or n.tier <= 1

    cands = [i for i in plan.ordered
             if i not in merged
             and (executor(order[i]) == developer or order[i].owner == "Joint")
             and in_scope(order[i])]
    if not cands:
        return result("DONE")

    # Rule 3: recheck work in progress (any node with a branch or a pull request).
    for i in cands:
        if i in prs:
            b = blockers_for(plan, facts, i, spec_dirs, prs[i])
            if b:
                return result("HOLD", i, blockers=b)

    # Rule 4: own work that needs fixing or is in work.
    for i in cands:
        if i in prs and prs[i]["status"] in ("fixing", "work"):
            return result("CONTINUE", i)

    # Rule 5: limit.
    in_review = [i for i in cands if i in prs and prs[i]["status"] == "review"]
    if len(in_review) >= MAX_IN_REVIEW:
        return result("AWAIT_REVIEW", in_review[0])

    # Rule 6: eligibility.
    fresh = [i for i in cands if i not in prs]
    missing = {i: blockers_for(plan, facts, i, spec_dirs) for i in fresh}
    eligible = [i for i in fresh if not missing[i]]
    awaiting = in_review[0] if in_review else "-"

    # A node the developer authorized but that is not eligible prints its blockers.
    extra = []
    for i in fresh:
        if i in authorized and missing[i]:
            extra += missing[i]

    # Rule 7: start.
    for i in eligible:
        handed = executors.get(i) == developer and order[i].owner != developer
        if i in authorized or handed:
            return result("START", i, awaiting)
    # Rule 8: ask.
    if eligible:
        return result("ASK_AUTHORIZATION", eligible[0], awaiting, extra)
    # Rule 9: await.
    if in_review:
        return result("AWAIT_REVIEW", in_review[0], blockers=extra)
    # Rule 10: wait.
    first = fresh[0]
    return result("WAIT", first, blockers=missing[first] + [
        b for b in extra if b[0] != first])
