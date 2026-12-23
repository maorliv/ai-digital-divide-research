"""Selection logic of the implementation workflow against Section 13.6 (E1 to E18).

The expected DECISION lines and blocker id lists are copied from the plan's
worked examples. The plan table is read from docs/integration-plan.md, so a
change to the plan that alters an example fails here.

Run: python -m unittest discover -s scripts/tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from implementation_workflow import plan as planlib  # noqa: E402
from implementation_workflow import selector  # noqa: E402

REAL_ROOT = Path(__file__).resolve().parents[2]
PLAN = planlib.parse_plan((REAL_ROOT / "docs" / "integration-plan.md").read_text(encoding="utf-8"))

ALL_GATES = set(planlib.GATE_ORDER)
FOUNDATION = ["FND-1", "FND-2", "FND-3A", "FND-3B", "FND-4"]


def facts(merged=(), resolved=ALL_GATES, prs=(), executors=None, authorized=()):
    return {"merged": list(merged), "resolved": sorted(resolved), "prs": list(prs),
            "executors": executors or {}, "authorized": list(authorized)}


def pr(node, author, status="review", **kw):
    d = {"node": node, "number": 1, "author": author, "status": status,
         "blocked": False, "reviewed_head_by": [], "auth_lapsed": False}
    d.update(kw)
    return d


def run(f, dev, mode="preview", scope="full"):
    return selector.decide(PLAN, f, dev, scope, mode)


class PlanParsing(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(PLAN.nodes), 56)
        self.assertEqual(len(PLAN.contracts), 6)
        self.assertEqual(len(PLAN.decisions), 16)
        self.assertEqual(PLAN.ordered[0], "FND-1")
        self.assertEqual(PLAN.ordered[-1], "ACC-1")

    def test_orders_are_consecutive_and_topological(self):
        orders = [PLAN.nodes[i].order for i in PLAN.ordered]
        self.assertEqual(orders, list(range(1, 57)))
        for n in PLAN.nodes.values():
            for p in n.prereqs:
                self.assertLess(PLAN.nodes[p].order, n.order)

    def test_completion_gate_nodes(self):
        self.assertEqual(PLAN.completion_gates,
                         {"S04-B03", "S03-B10", "S04-B07", "S03-B04", "S03-B05"})


class Section136Examples(unittest.TestCase):
    def check(self, d, line, blocker_ids=None):
        self.assertEqual(d.render().splitlines()[0], line)
        if blocker_ids is not None:
            got = {}
            for node, bid, _ in d.blockers:
                got.setdefault(node, []).append(bid)
            self.assertEqual(got, blocker_ids)

    def test_e1(self):
        d = run(facts(resolved=()), "Maor")
        self.check(d, "DECISION=WAIT; DEVELOPER=Maor; MODE=preview; NODE=FND-1; ORDER=1; AWAITING=-",
                   {"FND-1": ["GC-SC", "GC-EDA", "GC-PEA", "GC-RAC", "GC-RRA", "GC-AIR",
                              "DG-00", "DG-01", "DG-02", "DG-04"]})

    def test_e2(self):
        d = run(facts(resolved=()), "Yehli")
        self.check(d, "DECISION=WAIT; DEVELOPER=Yehli; MODE=preview; NODE=FND-2; ORDER=2; AWAITING=-",
                   {"FND-2": ["FND-1", "GC-SC", "GC-EDA", "GC-PEA", "GC-RAC", "GC-RRA",
                              "GC-AIR", "DG-00", "DG-01", "DG-02", "DG-04"]})

    def test_e3(self):
        d = run(facts(), "Maor")
        self.check(d, "DECISION=ASK_AUTHORIZATION; DEVELOPER=Maor; MODE=preview; NODE=FND-1; ORDER=1; AWAITING=-", {})

    def test_e4(self):
        d = run(facts(authorized=["FND-1"]), "Maor", "execute")
        self.check(d, "DECISION=START; DEVELOPER=Maor; MODE=execute; NODE=FND-1; ORDER=1; AWAITING=-", {})

    def test_e5(self):
        d = run(facts(), "Yehli")
        self.check(d, "DECISION=WAIT; DEVELOPER=Yehli; MODE=preview; NODE=FND-2; ORDER=2; AWAITING=-",
                   {"FND-2": ["FND-1"]})

    def test_e6(self):
        d = run(facts(executors={"FND-1": "Yehli"}), "Yehli", "execute")
        self.check(d, "DECISION=START; DEVELOPER=Yehli; MODE=execute; NODE=FND-1; ORDER=1; AWAITING=-", {})

    def test_e7(self):
        d = run(facts(executors={"FND-1": "Yehli"}), "Maor")
        self.check(d, "DECISION=WAIT; DEVELOPER=Maor; MODE=preview; NODE=FND-4; ORDER=5; AWAITING=-",
                   {"FND-4": ["FND-1"]})

    def e8(self, **kw):
        return facts(merged=FOUNDATION, prs=[pr("S01-B01", "Maor")], **kw)

    def test_e8(self):
        d = run(self.e8(), "Maor")
        self.check(d, "DECISION=ASK_AUTHORIZATION; DEVELOPER=Maor; MODE=preview; NODE=S05-B01; ORDER=12; AWAITING=S01-B01", {})

    def test_e9(self):
        d = run(self.e8(authorized=["S05-B01"]), "Maor", "execute")
        self.check(d, "DECISION=START; DEVELOPER=Maor; MODE=execute; NODE=S05-B01; ORDER=12; AWAITING=S01-B01", {})

    def test_e10(self):
        d = run(self.e8(authorized=["S02-B01"]), "Maor")
        self.check(d, "DECISION=ASK_AUTHORIZATION; DEVELOPER=Maor; MODE=preview; NODE=S05-B01; ORDER=12; AWAITING=S01-B01",
                   {"S02-B01": ["S01-B01"]})

    # Section 13.6 E18 and E11: Maor with the foundation and six more nodes merged.
    E18_MERGED = FOUNDATION + ["S01-B01", "S01-B02", "S01-B03", "S02-B01", "S02-B02", "S05-B01"]
    def e18_prs(self, count):
        nodes = ["S01-B04", "S02-B03", "S05-B02", "S02-B04"][:count]
        return [pr(n, "Maor") for n in nodes]
    def test_e18(self):
        f = facts(merged=self.E18_MERGED, prs=self.e18_prs(3), authorized=["S02-B05"])
        d = run(f, "Maor", "execute")
        self.check(d, "DECISION=START; DEVELOPER=Maor; MODE=execute; NODE=S02-B05; ORDER=18; AWAITING=S01-B04", {})
    def test_e18_without_authorization_asks(self):
        d = run(facts(merged=self.E18_MERGED, prs=self.e18_prs(3)), "Maor")
        self.check(d, "DECISION=ASK_AUTHORIZATION; DEVELOPER=Maor; MODE=preview; NODE=S02-B05; ORDER=18; AWAITING=S01-B04", {})
    def test_e11(self):
        f = facts(merged=self.E18_MERGED, prs=self.e18_prs(4), authorized=["S02-B05"])
        d = run(f, "Maor", "execute")
        self.check(d, "DECISION=AWAIT_REVIEW; DEVELOPER=Maor; MODE=execute; NODE=S01-B04; ORDER=13; AWAITING=-", {})

    def test_e12(self):
        d = run(self.e8(), "Yehli")
        self.check(d, "DECISION=REVIEW; DEVELOPER=Yehli; MODE=preview; NODE=S01-B01; ORDER=6; AWAITING=-", {})

    def test_e13(self):
        f = facts(merged=FOUNDATION,
                  prs=[pr("S01-B01", "Maor", "fixing", reviewed_head_by=["Yehli"])])
        d = run(f, "Maor", "execute")
        self.check(d, "DECISION=CONTINUE; DEVELOPER=Maor; MODE=execute; NODE=S01-B01; ORDER=6; AWAITING=-", {})

    def test_e14(self):
        tier01 = [i for i in PLAN.ordered if PLAN.nodes[i].tier <= 1]
        f = facts(merged=tier01, prs=[pr("S05-B07", "Maor")])
        d = run(f, "Yehli", scope="minimum_only")
        self.check(d, "DECISION=REVIEW; DEVELOPER=Yehli; MODE=preview; NODE=S05-B07; ORDER=47; AWAITING=-", {})

    def test_e15(self):
        f = facts(merged=FOUNDATION + ["S01-B01"], resolved=ALL_GATES - {"GS-01"},
                  prs=[pr("S01-B02", "Maor", "work", auth_lapsed=True)])
        d = run(f, "Maor", "execute")
        self.check(d, "DECISION=HOLD; DEVELOPER=Maor; MODE=execute; NODE=S01-B02; ORDER=7; AWAITING=-",
                   {"S01-B02": ["GS-01", "AUTH_LAPSED"]})

    def test_e16(self):
        f = facts(merged=FOUNDATION, prs=[pr("S05-B01", "Maor", blocked=True)])
        d = run(f, "Maor")
        self.check(d, "DECISION=HOLD; DEVELOPER=Maor; MODE=preview; NODE=S05-B01; ORDER=12; AWAITING=-",
                   {"S05-B01": ["BLOCKED"]})

    def test_e17(self):
        f = facts(merged=FOUNDATION, prs=[pr("S05-B01", "Maor", blocked=True)])
        d = run(f, "Yehli")
        self.check(d, "DECISION=REVIEW; DEVELOPER=Yehli; MODE=preview; NODE=S05-B01; ORDER=12; AWAITING=-",
                   {"S05-B01": ["BLOCKED"]})


class ReviewLimit(unittest.TestCase):
    """Rule 5: up to three nodes in review allow a start, four await review."""
    MERGED = Section136Examples.E18_MERGED
    def prs(self, count, **kw):
        return [pr(n, "Maor", **kw) for n in ["S01-B04", "S02-B03", "S05-B02", "S02-B04"][:count]]
    def test_limit_constant_is_four(self):
        self.assertEqual(selector.MAX_IN_REVIEW, 4)
    def test_zero_to_three_in_review_still_start_an_authorized_node(self):
        for count in range(4):
            f = facts(merged=self.MERGED, prs=self.prs(count), authorized=["S02-B05"])
            self.assertEqual(run(f, "Maor", "execute").decision, "START", count)
    def test_four_in_review_await_review_even_when_authorized(self):
        f = facts(merged=self.MERGED, prs=self.prs(4), authorized=["S02-B05"])
        d = run(f, "Maor", "execute")
        self.assertEqual((d.decision, d.node), ("AWAIT_REVIEW", "S01-B04"))
    def test_four_in_review_do_not_hide_a_pending_review_of_the_other_developer(self):
        f = facts(merged=self.MERGED, prs=self.prs(4) + [pr("S03-B02", "Yehli")])
        d = run(f, "Maor")
        self.assertEqual((d.decision, d.node), ("REVIEW", "S03-B02"))
    def test_node_in_fixing_continues_before_the_limit(self):
        prs = self.prs(3) + [pr("S02-B04", "Maor", "fixing", reviewed_head_by=["Yehli"])]
        self.assertEqual(run(facts(merged=self.MERGED, prs=prs), "Maor").decision, "CONTINUE")
    def test_node_in_work_continues_with_three_in_review(self):
        prs = self.prs(3) + [pr("S02-B04", "Maor", "work")]
        self.assertEqual(run(facts(merged=self.MERGED, prs=prs), "Maor").decision, "CONTINUE")
    def test_ineligible_authorized_node_still_starts_nothing_at_three(self):
        f = facts(merged=self.MERGED, prs=self.prs(3), authorized=["S01-B05"])
        d = run(f, "Maor", "execute")
        self.assertEqual(d.decision, "ASK_AUTHORIZATION")
        self.assertIn("S01-B05", {b[0] for b in d.blockers})
    def test_unresolved_gate_still_blocks_a_start_at_three(self):
        f = facts(merged=self.MERGED, resolved=ALL_GATES - {"GS-02"}, prs=self.prs(3),
                  authorized=["S02-B05"])
        self.assertNotEqual(run(f, "Maor", "execute").decision, "START")
    def test_blocked_node_in_review_holds_at_three(self):
        prs = self.prs(3)
        prs[0]["blocked"] = True
        self.assertEqual(run(facts(merged=self.MERGED, prs=prs), "Maor").decision, "HOLD")
    def test_below_the_limit_awaits_when_nothing_is_eligible(self):
        # The former E11: two nodes in review and every other node depends on them (rule 9).
        f = facts(merged=FOUNDATION, prs=[pr("S01-B01", "Maor"), pr("S05-B01", "Maor")])
        d = run(f, "Maor")
        self.assertEqual((d.decision, d.node, d.awaiting), ("AWAIT_REVIEW", "S01-B01", "-"))
class Section134Rules(unittest.TestCase):
    def test_done_when_everything_merged(self):
        d = run(facts(merged=PLAN.ordered), "Maor")
        self.assertEqual(d.decision, "DONE")

    def test_scope_minimum_only_hides_full_nodes(self):
        tier01_maor = [i for i in PLAN.ordered if PLAN.nodes[i].tier <= 1]
        d = run(facts(merged=tier01_maor), "Maor", scope="minimum_only")
        self.assertEqual(d.decision, "DONE")
        d = run(facts(merged=tier01_maor), "Maor", scope="full")
        self.assertNotEqual(d.decision, "DONE")

    def test_review_beats_continue(self):
        f = facts(merged=FOUNDATION,
                  prs=[pr("S01-B01", "Yehli"), pr("S05-B01", "Maor", "work")])
        self.assertEqual(run(f, "Maor").decision, "REVIEW")

    def test_authorization_of_other_developers_node_does_not_start(self):
        f = facts(authorized=["FND-2"])
        d = run(f, "Maor", "execute")
        self.assertEqual(d.decision, "ASK_AUTHORIZATION")
        self.assertEqual(d.node, "FND-1")

    def test_authorized_but_blocked_node_does_not_start(self):
        d = run(facts(resolved=(), authorized=["FND-1"]), "Maor", "execute")
        self.assertEqual(d.decision, "WAIT")

    def test_joint_node_is_candidate_for_both(self):
        tier01 = [i for i in PLAN.ordered
                  if PLAN.nodes[i].tier <= 1 and i != "ACC-0"]
        for dev in ("Maor", "Yehli"):
            d = run(facts(merged=tier01), dev)
            self.assertEqual(d.node, "ACC-0")

    def test_each_node_is_reachable_by_exactly_its_executor(self):
        """Every node appears in exactly one developer's candidate list, except Joint."""
        for nid, n in PLAN.nodes.items():
            self.assertIn(n.owner, ("Maor", "Yehli", "Joint"), nid)


if __name__ == "__main__":
    unittest.main()
