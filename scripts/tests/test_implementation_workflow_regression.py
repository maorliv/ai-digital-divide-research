"""Regression tests for the correction pass.

1. Decision gates: decision PRs are not `[node]` PRs, they need an approval on the
   final head commit, and they must change the evidence files of Section 5.2.
2. publish and finalize against a fake `gh` (no network, no GitHub side effects),
   including failures.
3. Interrupted runs cannot duplicate branches, commits or pull requests.

Run: python -m unittest discover -s scripts/tests
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from implementation_workflow import actions, evidence, facts  # noqa: E402
from implementation_workflow import verify as verifylib  # noqa: E402
from test_implementation_workflow_flow import DEV, NODE, Sandbox, git, quiet  # noqa: E402

REAL_SH = verifylib.sh


# ------------------------------------------------------------ decision gates

def dpr(number, body, files, reviews=(), head="h2", author="maorliv", state="MERGED"):
    return {"number": number, "state": state, "body": body, "headRefOid": head,
            "author": {"login": author}, "files": [{"path": f} for f in files],
            "reviews": [{"author": {"login": a}, "state": s, "commit": {"oid": c}}
                        for a, s, c in reviews]}


ALL_GC = {"GC-SC", "GC-EDA", "GC-PEA", "GC-RAC", "GC-RRA", "GC-AIR"}


class DecisionGates(unittest.TestCase):
    def resolve(self, prs, agreed=ALL_GC, ids=("DG-00", "DG-01", "DG-02", "DG-04")):
        return evidence.resolve_decisions(list(ids), prs, agreed)

    def test_pr18_shape_resolves_dg00(self):
        """Approved by the other developer at the final head, changes the plan."""
        pr = dpr(18, "text\nResolves: DG-00\n", ["docs/integration-plan.md"],
                 [("chatgpt-codex-connector", "COMMENTED", "b1"), ("yali4343", "CHANGES_REQUESTED", "h1"),
                  ("yali4343", "APPROVED", "h2")])
        resolved, notes = self.resolve([pr])
        self.assertIn("DG-00", resolved)
        self.assertNotIn("DG-00", notes)

    def test_pr_with_only_changes_requested_stays_open(self):
        pr = dpr(119, "Resolves: DG-01\nResolves: DG-02\n",
                 ["contracts/shared-conventions.md", "contracts/experiment-definition-access.md"],
                 [("yali4343", "CHANGES_REQUESTED", "h0")])
        resolved, notes = self.resolve([pr])
        self.assertEqual(resolved, set())
        self.assertIn("no approving review", notes["DG-01"])
        self.assertIn("#119", notes["DG-02"])

    def test_pr_without_any_review_stays_open(self):
        pr = dpr(120, "Resolves: DG-04", [".kiro/specs/01-experiments/design.md", "docs/known-gaps.md"])
        self.assertIn("DG-04", self.resolve([pr])[1])

    def test_approval_on_an_older_head_does_not_count(self):
        pr = dpr(1, "Resolves: DG-00", ["docs/integration-plan.md"], [("yali4343", "APPROVED", "h1")])
        self.assertIn("DG-00", self.resolve([pr])[1])

    def test_self_approval_does_not_count(self):
        pr = dpr(1, "Resolves: DG-00", ["docs/integration-plan.md"], [("maorliv", "APPROVED", "h2")])
        self.assertIn("DG-00", self.resolve([pr])[1])

    def test_later_changes_requested_cancels_an_earlier_approval(self):
        pr = dpr(1, "Resolves: DG-00", ["docs/integration-plan.md"],
                 [("yali4343", "APPROVED", "h2"), ("yali4343", "CHANGES_REQUESTED", "h2")])
        self.assertIn("DG-00", self.resolve([pr])[1])

    def test_approved_pr_that_does_not_change_the_evidence_does_not_resolve(self):
        pr = dpr(1, "Resolves: DG-01", ["README.md"], [("yali4343", "APPROVED", "h2")])
        resolved, notes = self.resolve([pr])
        self.assertNotIn("DG-01", resolved)
        self.assertIn("evidence", notes["DG-01"])

    def test_contract_must_still_be_agreed(self):
        pr = dpr(1, "Resolves: DG-01", ["contracts/shared-conventions.md"], [("yali4343", "APPROVED", "h2")])
        self.assertIn("DG-01", self.resolve([pr], agreed=set())[1])
        self.assertIn("DG-01", self.resolve([pr], agreed=ALL_GC)[0])

    def test_unmerged_and_unrelated_prs_are_ignored(self):
        open_pr = dpr(1, "Resolves: DG-00", ["docs/integration-plan.md"], [("yali4343", "APPROVED", "h2")],
                      state="OPEN")
        self.assertIn("DG-00", self.resolve([open_pr])[1])
        self.assertIn("No merged PR", self.resolve([dpr(2, "nothing", [])])[1]["DG-00"])

    def test_resolves_line_must_be_a_line_of_its_own(self):
        pr = dpr(1, "see Resolves: DG-00 in the plan", ["docs/integration-plan.md"],
                 [("yali4343", "APPROVED", "h2")])
        self.assertIn("DG-00", self.resolve([pr])[1])

    def test_every_decision_of_the_plan_has_an_evidence_rule(self):
        from implementation_workflow import plan as planlib
        text = (Path(__file__).resolve().parents[2] / "docs/integration-plan.md").read_text(encoding="utf-8")
        self.assertEqual(set(evidence.EVIDENCE), set(planlib.parse_plan(text).decisions))


# ------------------------------------------------------------ fake gh

class FakeGh:
    def __init__(self, fail=(), open_prs=None):
        self.calls, self.fail, self.open_prs = [], set(fail), list(open_prs or [])
        self.login, self.view = "maorliv", None

    def __call__(self, args, cwd, env=None, timeout=1200):
        if args[0] == "git" and args[1] == "push" and "push" in self.fail:
            self.calls.append(("git",) + tuple(args[1:]))
            return 1, "remote: denied"
        if args[0] != "gh":
            return REAL_SH(args, cwd, env, timeout)
        key = " ".join(args[1:3])
        self.calls.append(tuple(args[1:]))
        if key in self.fail:
            return 1, "gh: simulated failure of %s" % key
        if key == "api user":
            return 0, self.login + "\n"
        if key == "pr view" and self.view is not None:
            return 0, json.dumps(self.view)
        if key == "pr comment":
            body = Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8")
            self.view["comments"].append({"author": {"login": self.login}, "body": body})
            return 0, ""
        if key == "pr list":
            return 0, json.dumps(self.open_prs)
        if key == "pr create":
            self.open_prs = [{"number": 7, "url": "https://example.test/pull/7"}]
            return 0, "https://example.test/pull/7\n"
        return 0, ""

    def verbs(self):
        return [" ".join(c[:2]) for c in self.calls if c[0] == "pr"]


class GhSandbox(Sandbox):
    def setUp(self):
        super().setUp()
        self.gh = FakeGh()
        verifylib.sh = self.gh
        self._md, self._cs = verifylib.check_markdown, verifylib.check_scripts_and_contracts
        na = lambda *a, **k: [verifylib.result("mocked", "not_applicable")]  # noqa: E731
        verifylib.check_markdown, verifylib.check_scripts_and_contracts = na, na
        self._gather = actions.factslib.gather
        self.facts = {"merged": ["FND-1", "FND-3A"], "resolved": sorted(ALL_GC | {"GS-01", "DG-01", "DG-02"}),
                      "prs": [], "executors": {}, "authorized": [], "warnings": []}
        actions.factslib.gather = lambda *a, **k: (self.facts, {"01": "01-experiments"})

    def tearDown(self):
        verifylib.sh = REAL_SH
        verifylib.check_markdown, verifylib.check_scripts_and_contracts = self._md, self._cs
        actions.factslib.gather = self._gather
        super().tearDown()

    def remote_branches(self):
        return [l for l in git(self.root, "ls-remote", "--heads", "origin").splitlines() if "feature/" in l]

    def implemented(self, verdict="APPROVED", findings=()):
        self.start()
        self.commit_file("notes2.txt")
        st = self.state()
        st["implemented"], st["pr"] = True, 7
        actions.jwrite(actions.sdir(self.root, DEV) / "state.json", st)
        actions.jwrite(self.verdict_path(), {"verdict": verdict, "head": actions.head(self.root),
                                             "findings": list(findings), "completion_gates_passed": True})

    def finalize(self):
        return quiet(actions.cmd_finalize, self.root, DEV, "execute")

    def commits(self):
        return int(git(self.root, "rev-list", "--count", "origin/main..HEAD").strip())


class PublishWithMockedGh(GhSandbox):
    def test_publish_opens_exactly_one_draft_pr_and_is_repeatable(self):
        self.start()
        self.commit_file("notes2.txt")
        quiet(actions.cmd_publish, self.root, DEV)
        quiet(actions.cmd_publish, self.root, DEV)       # rerun after an interruption
        self.assertEqual(self.gh.verbs().count("pr create"), 1)
        create = next(c for c in self.gh.calls if c[:2] == ("pr", "create"))
        self.assertIn("--draft", create)
        self.assertEqual(len(self.remote_branches()), 1)
        self.assertEqual(self.state()["pr"], 7)

    def test_pr_create_failure_leaves_no_pr_and_a_retry_creates_one(self):
        self.start()
        self.commit_file("notes2.txt")
        self.gh.fail.add("pr create")
        with self.assertRaises(SystemExit) as cm:
            quiet(actions.cmd_publish, self.root, DEV)
        self.assertIn("gh pr create failed", str(cm.exception))
        self.assertNotIn("pr", self.state())
        self.gh.fail.clear()
        quiet(actions.cmd_publish, self.root, DEV)
        self.assertEqual(self.gh.open_prs[0]["number"], 7)
        self.assertEqual(len(self.remote_branches()), 1)

    def test_push_failure_stops_before_any_pr_is_created(self):
        self.start()
        self.commit_file("notes2.txt")
        self.gh.fail.add("push")
        with self.assertRaises(SystemExit):
            quiet(actions.cmd_publish, self.root, DEV)
        self.assertNotIn("pr create", self.gh.verbs())

    def test_no_pr_before_the_first_commit(self):
        self.start()
        with self.assertRaises(SystemExit):
            quiet(actions.cmd_publish, self.root, DEV)
        self.assertEqual(self.gh.verbs(), [])

    def test_existing_pr_is_reused_not_recreated(self):
        self.gh.open_prs = [{"number": 42, "url": "https://example.test/pull/42"}]
        self.start()
        self.commit_file("notes2.txt")
        quiet(actions.cmd_publish, self.root, DEV)
        self.assertNotIn("pr create", self.gh.verbs())
        self.assertEqual(self.state()["pr"], 42)


class FinalizeWithMockedGh(GhSandbox):
    def test_all_checks_pass_marks_ready_once_and_never_approves_or_merges(self):
        self.implemented()
        out = self.finalize()
        self.assertIn("is ready for review", out)
        self.assertEqual(self.gh.verbs().count("pr ready"), 1)
        for forbidden in ("pr merge", "pr review", "pr approve", "pr close"):
            self.assertNotIn(forbidden, self.gh.verbs())
        self.assertIn("- [x] 1.1", (self.root / ".kiro/specs/01-experiments/tasks.md").read_text(encoding="utf-8"))

    def test_finalize_rerun_does_not_duplicate_the_tick_commit(self):
        self.implemented()
        self.finalize()
        n = self.commits()
        out = self.finalize()
        self.assertEqual(self.commits(), n)
        self.assertIn("is ready for review", out)       # approval stays valid across the tick commit

    def test_gh_pr_ready_failure_keeps_the_pr_draft(self):
        self.implemented()
        self.gh.fail.add("pr ready")
        out = self.finalize()
        self.assertIn("stays DRAFT", out)
        self.assertIn("gh pr ready failed", out)

    def test_push_failure_keeps_the_pr_draft_and_never_calls_ready(self):
        self.implemented()
        self.gh.fail.add("push")
        out = self.finalize()
        self.assertIn("stays DRAFT", out)
        self.assertNotIn("pr ready", self.gh.verbs())

    def test_rejected_review_keeps_draft_and_ticks_nothing(self):
        self.implemented("CHANGES_REQUESTED", ["a.py:1 broken"])
        n = self.commits()
        out = self.finalize()
        self.assertIn("stays DRAFT", out)
        self.assertIn("a.py:1 broken", out)
        self.assertEqual(self.commits(), n)
        self.assertNotIn("pr ready", self.gh.verbs())

    def test_failed_verification_keeps_draft(self):
        self.implemented()
        self.commit_file("backend/x.py")      # backend changed, no backend/pyproject.toml: check missing
        actions.jwrite(self.verdict_path(), {"verdict": "APPROVED", "head": actions.head(self.root),
                                             "findings": []})
        out = self.finalize()
        self.assertIn("stays DRAFT", out)
        self.assertIn("backend", out)
        self.assertNotIn("pr ready", self.gh.verbs())

    def test_open_gate_at_finalize_keeps_draft(self):
        self.implemented()
        self.facts["resolved"] = []
        out = self.finalize()
        self.assertIn("stays DRAFT", out)
        self.assertIn("recheck", out)
        self.assertNotIn("pr ready", self.gh.verbs())

    def test_missing_approval_for_current_commit_keeps_draft(self):
        self.implemented()
        self.commit_file("notes3.txt")        # new commit after the approved head
        out = self.finalize()
        self.assertIn("stays DRAFT", out)
        self.assertNotIn("pr ready", self.gh.verbs())


class InterruptedRuns(GhSandbox):
    def test_begin_after_interruption_reuses_the_branch_and_reports_existing_commits(self):
        self.start()
        self.commit_file("notes2.txt")
        out = self.start()                     # workflow killed and restarted
        self.assertIn("RESUME_COMMITS=1", out)
        local = [b for b in git(self.root, "branch", "--list", "feature/*").split() if b != "*"]
        self.assertEqual(len(local), 1)

    def test_first_commit_record_is_never_written_twice(self):
        self.start()
        self.commit_file("a.txt")
        self.start()
        self.commit_file("b.txt")
        log = git(self.root, "log", "origin/main..HEAD", "--format=%B")
        self.assertEqual(log.count("Authorization:"), 1)

    def test_commit_with_nothing_staged_creates_no_empty_commit(self):
        self.start()
        self.commit_file("a.txt")
        with self.assertRaises(SystemExit):
            quiet(actions.cmd_commit, self.root, DEV, "again", "work")
        self.assertEqual(self.commits(), 1)

    def test_implement_first_gate_runs_until_a_pr_exists_then_skips(self):
        self.assertIn("GATE=RUN", self.gate("implement-first"))
        self.start()
        self.commit_file("a.txt")
        quiet(actions.cmd_publish, self.root, DEV)
        dec = actions.jread(actions.sdir(self.root, DEV) / "decision.json")
        dec["node_pr"] = {"number": 7, "status": "work", "head_ref": actions.current_branch(self.root)}
        actions.jwrite(actions.sdir(self.root, DEV) / "decision.json", dec)
        self.assertIn("GATE=SKIP", self.gate("implement-first"))

    def test_stale_decision_file_is_not_executed(self):
        dec = actions.jread(actions.sdir(self.root, DEV) / "decision.json")
        dec["decided_at"] = "2020-01-01 00:00"
        actions.jwrite(actions.sdir(self.root, DEV) / "decision.json", dec)
        self.assertIn("older than 12 hours", self.gate("implement-first"))


HEAD = "0f700b5" + "a" * 33


def vpr(number=25, head=HEAD, comments=(), author="maorliv", state="OPEN"):
    return {"number": number, "state": state, "headRefOid": head, "author": {"login": author},
            "comments": list(comments)}


def vcomment(number=25, head=HEAD, approver="Yehli", reporter="Maor", login="maorliv",
             statement=None):
    body = evidence.format_verbal(approver, reporter, "2026-12-23 10:00", number, head)
    if statement:
        body = body.replace(evidence.statement_for(approver, number), statement)
    return {"author": {"login": login}, "body": body}


class VerbalApproval(unittest.TestCase):
    def test_valid_reported_approval_counts(self):
        self.assertTrue(evidence.verbal_approved(vpr(comments=[vcomment()])))

    def test_head_change_invalidates_it(self):
        pr = vpr(comments=[vcomment()])
        self.assertTrue(evidence.verbal_approved(pr))
        pr["headRefOid"] = "1234567" + "b" * 33
        self.assertFalse(evidence.verbal_approved(pr))

    def test_ambiguous_or_hedged_statements_are_never_approvals(self):
        for text in ("Yehli probably approved PR #25 verbally", "Yehli approved PR #25",
                     "yehli approved PR #25 verbally", "Yehli looks fine with PR #25 verbally"):
            self.assertFalse(evidence.verbal_approved(vpr(comments=[vcomment(statement=text)])), text)

    def test_comment_must_come_from_the_reporting_developer(self):
        self.assertFalse(evidence.verbal_approved(vpr(comments=[vcomment(login="yali4343")])))
        self.assertFalse(evidence.verbal_approved(vpr(comments=[vcomment(login="someone")])))

    def test_approver_must_be_the_other_developer_and_not_the_author(self):
        self.assertFalse(evidence.verbal_approved(vpr(comments=[vcomment(approver="Maor")])))
        self.assertFalse(evidence.verbal_approved(vpr(author="yali4343", comments=[vcomment()])))

    def test_comment_for_another_pr_or_free_text_does_not_count(self):
        self.assertFalse(evidence.verbal_approved(vpr(comments=[vcomment(number=26)])))
        self.assertFalse(evidence.verbal_approved(vpr(comments=[
            {"author": {"login": "maorliv"}, "body": "Yehli approved PR #25 verbally"}])))
        tampered = vcomment()
        tampered["body"] = tampered["body"].replace("Head: ", "Head: x\nHead: ")
        self.assertFalse(evidence.verbal_approved(vpr(comments=[tampered])))

    def test_documented_verbal_approvals_of_merged_19_20_21_are_recognized(self):
        for n in (19, 20, 21):
            self.assertTrue(evidence.verbal_approved(vpr(number=n, state="MERGED")))
        self.assertFalse(evidence.verbal_approved(vpr(number=22, state="MERGED")))
        self.assertFalse(evidence.verbal_approved(vpr(number=19, state="OPEN")))

    def test_retrospective_exception_of_pr_64_needs_every_pinned_fact(self):
        rec = evidence.RETROSPECTIVE_APPROVALS[64]

        def pr64(**kw):
            pr = {"number": 64, "state": "MERGED", "headRefOid": rec["head"],
                  "author": {"login": "yali4343"}, "body": "", "files": [],
                  "reviews": [{"author": {"login": "maorliv"}, "state": "APPROVED",
                               "commit": {"oid": rec["approved"]}}]}
            pr.update(kw)
            return pr

        def review(login, state, oid):
            return {"author": {"login": login}, "state": state, "commit": {"oid": oid}}

        self.assertTrue(evidence.retrospective_approved(pr64()))
        self.assertFalse(evidence.approved_at_head(pr64()))       # the normal rule is unchanged
        self.assertFalse(evidence.retrospective_approved(pr64(number=65)))
        self.assertFalse(evidence.retrospective_approved(pr64(state="OPEN")))
        self.assertFalse(evidence.retrospective_approved(pr64(headRefOid="b" * 40)))
        self.assertFalse(evidence.retrospective_approved(pr64(author={"login": "maorliv"})))
        self.assertFalse(evidence.retrospective_approved(pr64(reviews=[])))
        self.assertFalse(evidence.retrospective_approved(pr64(
            reviews=[review("maorliv", "APPROVED", "c" * 40)])))
        self.assertFalse(evidence.retrospective_approved(pr64(
            reviews=[review("yali4343", "APPROVED", rec["approved"])])))
        self.assertFalse(evidence.retrospective_approved(pr64(
            reviews=[review("maorliv", "APPROVED", rec["approved"]),
                     review("maorliv", "CHANGES_REQUESTED", rec["approved"])])))
        # A decision gate never resolves through this exception.
        gate = pr64(body="Resolves: DG-00", files=[{"path": "docs/integration-plan.md"}])
        self.assertIn("DG-00", evidence.resolve_decisions(["DG-00"], [gate], ALL_GC)[1])

    def test_legacy_prs_resolve_dg01_dg02_dg04_when_evidence_matches(self):
        p19 = dpr(19, "Resolves: DG-01\nResolves: DG-02\n",
                  ["contracts/shared-conventions.md", "contracts/experiment-definition-access.md"])
        p20 = dpr(20, "Resolves: DG-04", [".kiro/specs/01-experiments/design.md", "docs/known-gaps.md"])
        resolved, notes = evidence.resolve_decisions(["DG-01", "DG-02", "DG-04"], [p19, p20], ALL_GC)
        self.assertEqual(resolved, {"DG-01", "DG-02", "DG-04"})
        bad = dpr(19, "Resolves: DG-01", ["README.md"])
        self.assertIn("DG-01", evidence.resolve_decisions(["DG-01"], [bad], ALL_GC)[1])

    def test_verbal_approval_resolves_a_gate_only_with_the_evidence_files(self):
        pr = dpr(30, "Resolves: DG-01", ["contracts/shared-conventions.md"])
        pr.update(number=30, comments=[vcomment(number=30, head="h2")])
        pr["author"] = {"login": "maorliv"}
        self.assertIn("DG-01", evidence.resolve_decisions(["DG-01"], [pr], ALL_GC)[0])


class ReportApprovalCommand(GhSandbox):
    def report(self, **kw):
        a = dict(dev="Maor", pr=25, head="0f700b5", statement="Yehli approved PR #25 verbally")
        a.update(kw)
        return quiet(actions.cmd_report_approval, self.root, a["dev"], a["pr"], a["head"], a["statement"])

    def setUp(self):
        super().setUp()
        self.gh.view = vpr()

    def test_records_one_comment_and_is_idempotent(self):
        self.assertIn("RECORDED", self.report())
        self.assertIn("ALREADY RECORDED", self.report())
        self.assertEqual(self.gh.verbs().count("pr comment"), 1)
        body = self.gh.view["comments"][0]["body"]
        for part in ("Approver: Yehli", "Reported by: Maor", "UTC", "PR: #25", "Head: " + HEAD):
            self.assertIn(part, body)

    def test_never_creates_a_review_or_merges(self):
        self.report()
        for bad in ("pr review", "pr merge", "pr ready", "pr approve"):
            self.assertNotIn(bad, self.gh.verbs())

    def test_refusals_post_nothing(self):
        cases = [dict(statement="Yehli probably approved PR #25 verbally"),
                 dict(statement="Yehli approved PR #26 verbally"),
                 dict(statement="Maor approved PR #25 verbally"),
                 dict(head="1234567"), dict(head="0f7")]
        for kw in cases:
            with self.assertRaises(SystemExit, msg=str(kw)):
                self.report(**kw)
        self.gh.login = "yali4343"
        with self.assertRaises(SystemExit):
            self.report()                       # wrong gh account for the reporter
        self.gh.login = "maorliv"
        self.gh.view = vpr(state="MERGED")
        with self.assertRaises(SystemExit):
            self.report()
        self.gh.view = vpr(author="yali4343")
        with self.assertRaises(SystemExit):
            self.report()                       # Yehli opened it and cannot approve it
        self.assertNotIn("pr comment", self.gh.verbs())

    def test_new_head_needs_a_new_comment(self):
        self.report()
        self.gh.view["headRefOid"] = "9999999" + "c" * 33
        self.assertIn("RECORDED", self.report(head="9999999"))
        self.assertEqual(self.gh.verbs().count("pr comment"), 2)


class MergedNodeApprovalAndChecks(unittest.TestCase):
    def pr(self, review_head, head="h2"):
        return {"author": {"login": "maorliv"}, "headRefOid": head, "number": 50, "state": "MERGED",
                "reviews": [{"author": {"login": "yali4343"}, "state": "APPROVED",
                             "commit": {"oid": review_head}}]}

    def test_node_approval_must_be_on_the_exact_final_head(self):
        self.assertTrue(facts.has_peer_approval(self.pr("h2")))
        self.assertFalse(facts.has_peer_approval(self.pr("h1")))

    def test_checks_state_pending_never_counts_as_passed(self):
        def st(*rollup):
            return facts.checks_state({"statusCheckRollup": list(rollup)})
        self.assertEqual(st(), "none")                               # no checks configured
        self.assertEqual(st({"status": "COMPLETED", "conclusion": "SUCCESS"}), "pass")
        self.assertEqual(st({"status": "COMPLETED", "conclusion": "SKIPPED"},
                            {"status": "COMPLETED", "conclusion": "NEUTRAL"}), "pass")
        for status in ("QUEUED", "IN_PROGRESS", "PENDING", "WAITING"):
            self.assertEqual(st({"status": status, "conclusion": ""}), "pending", status)
        self.assertEqual(st({"state": "PENDING"}), "pending")        # commit status context
        self.assertEqual(st({"state": "EXPECTED"}), "pending")
        self.assertEqual(st({"status": "COMPLETED", "conclusion": "SUCCESS"},
                            {"status": "IN_PROGRESS"}), "pending")
        self.assertEqual(st({"status": "IN_PROGRESS"}, {"status": "COMPLETED", "conclusion": "FAILURE"}),
                         "fail")


class FinalizeRefreshesBeforeRecheck(GhSandbox):
    def test_origin_is_fetched_and_plan_reloaded_before_the_gate_recheck(self):
        order = []
        real_fetch, real_plan, real_gather = actions.factslib.fetch, actions.load_plan, actions.factslib.gather
        actions.factslib.fetch = lambda root: (order.append("fetch"), real_fetch(root))[1]
        actions.load_plan = lambda root, fetch=True: (order.append("plan"), real_plan(root, fetch))[1]
        actions.factslib.gather = lambda *a, **k: (order.append("gather"), self.facts,
                                                   {"01": "01-experiments"})[1:]
        try:
            self.implemented()
            order.clear()
            self.finalize()
        finally:
            actions.factslib.fetch, actions.load_plan = real_fetch, real_plan
        i = order.index("gather")
        self.assertIn("fetch", order[:i])
        self.assertIn("plan", order[order.index("fetch"):i])

    def test_failed_refresh_keeps_the_pr_draft(self):
        self.implemented()
        real = actions.factslib.fetch

        def boom(root):
            raise actions.factslib.FactsError("network down")
        actions.factslib.fetch = boom
        try:
            out = self.finalize()
        finally:
            actions.factslib.fetch = real
        self.assertIn("stays DRAFT", out)
        self.assertIn("recheck could not run", out)
        self.assertNotIn("pr ready", self.gh.verbs())


class ApproverMustBeAConfiguredDeveloper(unittest.TestCase):
    def pr(self, approver, author="maorliv"):
        return {"author": {"login": author}, "headRefOid": "h2", "number": 60, "state": "MERGED",
                "reviews": [{"author": {"login": approver}, "state": "APPROVED", "commit": {"oid": "h2"}}]}

    def test_only_the_other_configured_developer_can_approve(self):
        self.assertTrue(facts.has_peer_approval(self.pr("yali4343")))
        self.assertFalse(facts.has_peer_approval(self.pr("chatgpt-codex-connector")))
        self.assertFalse(facts.has_peer_approval(self.pr("some-outsider")))
        self.assertFalse(facts.has_peer_approval(self.pr("maorliv")))                  # author
        self.assertFalse(facts.has_peer_approval(self.pr("yali4343", author="yali4343")))
        self.assertTrue(facts.has_peer_approval(self.pr("maorliv", author="yali4343")))
        self.assertIn("DG-00", evidence.resolve_decisions(
            ["DG-00"], [dict(self.pr("some-outsider"), body="Resolves: DG-00",
                             files=[{"path": "docs/integration-plan.md"}])], ALL_GC)[1])


class ContinueChecksOutTheExistingBranch(GhSandbox):
    def published_branch(self):
        self.start()
        self.commit_file("notes2.txt")
        quiet(actions.cmd_publish, self.root, DEV)
        branch = actions.current_branch(self.root)
        dec = actions.jread(actions.sdir(self.root, DEV) / "decision.json")
        dec.update(decision="CONTINUE", node_pr={"number": 7, "status": "work", "head_ref": branch})
        actions.jwrite(actions.sdir(self.root, DEV) / "decision.json", dec)
        return branch

    def test_resume_from_main_checks_out_the_branch_without_new_pr_or_commit(self):
        branch = self.published_branch()
        git(self.root, "switch", "-q", "main")
        count = lambda: git(self.root, "rev-list", "--count", "origin/main.." + branch).strip()  # noqa: E731
        before = (count(), len(self.remote_branches()), self.gh.verbs().count("pr create"))
        out = self.gate("implement-first")
        self.assertIn("GATE=SKIP", out)
        self.assertEqual(actions.current_branch(self.root), branch)
        self.assertEqual(before, (count(), len(self.remote_branches()),
                                  self.gh.verbs().count("pr create")))
        self.assertIn("GATE=RUN", self.gate("implement-rest"))

    def test_fresh_workspace_without_a_local_branch_gets_a_tracking_branch(self):
        branch = self.published_branch()
        git(self.root, "switch", "-q", "main")
        git(self.root, "branch", "-q", "-D", branch)
        self.assertIn("GATE=RUN", self.gate("implement-rest"))
        self.assertEqual(actions.current_branch(self.root), branch)
        self.assertEqual(len(self.remote_branches()), 1)

    def test_checkout_failure_skips_instead_of_working_on_the_wrong_branch(self):
        branch = self.published_branch()
        git(self.root, "switch", "-q", "main")
        dec = actions.jread(actions.sdir(self.root, DEV) / "decision.json")
        dec["node_pr"]["head_ref"] = "feature/s01-b01-does-not-exist"
        actions.jwrite(actions.sdir(self.root, DEV) / "decision.json", dec)
        out = self.gate("implement-first")
        self.assertIn("GATE=SKIP", out)
        self.assertNotEqual(actions.current_branch(self.root), branch)


class Reauthorization(GhSandbox):
    def renewal_comment(self, node="S01-B02", login="maorliv", text=None, at="2026-12-23T12:30:00Z"):
        body = evidence.format_reauth(node, "Maor", "2026-12-23 12:30", HEAD, "Authorization: old")
        if text:
            body = body.replace('"authorize %s"' % node, text)
        return {"author": {"login": login}, "body": body, "createdAt": at}

    def test_only_a_valid_owner_comment_counts(self):
        t = lambda c: evidence.reauth_time({"comments": [c]}, "S01-B02", "maorliv")  # noqa: E731
        self.assertEqual(t(self.renewal_comment()), "2026-12-23 12:30:00")
        self.assertIsNone(t(self.renewal_comment(login="yali4343")))
        self.assertIsNone(t(self.renewal_comment(node="S01-B03")))
        self.assertIsNone(t(self.renewal_comment(text='"yes continue"')))
        self.assertIsNone(t({"author": {"login": "maorliv"}, "body": "authorize S01-B02",
                             "createdAt": "2026-12-23T12:30:00Z"}))

    def gather_with(self, comments):
        F = actions.factslib
        saved = {n: getattr(F, n) for n in ("contract_agreed", "spec_dir_names", "spec_gates", "fetch_prs",
                                            "fetch_comments", "repo_slug", "authorization_record",
                                            "gate_files_changed_since", "branch_has_commits")}
        pr = {"number": 7, "title": "[S01-B02] x", "state": "OPEN", "isDraft": True, "labels": [],
              "author": {"login": "maorliv"}, "headRefName": "feature/s01-b02-x", "headRefOid": HEAD,
              "reviews": [], "statusCheckRollup": [], "body": "", "files": [], "comments": comments}
        F.contract_agreed = lambda *a: True
        F.spec_dir_names = lambda *a: {"01": "01-experiments"}
        F.spec_gates = lambda *a: (set(), [])
        F.fetch_prs = lambda *a: [pr]
        F.fetch_comments = lambda *a: []
        F.repo_slug = lambda *a: "o/r"
        F.authorization_record = lambda *a: "2026-12-22 09:00"
        F.branch_has_commits = lambda *a: None
        F.gate_files_changed_since = lambda root, plan, node, ts: ts < "2026-12-23 00:00:00"  # change at 12-23 00:00
        try:
            plan = actions.load_plan(self.root, fetch=False)
            return self._gather(self.root, plan, "Maor", "authorize S01-B02", fetch_first=False)[0]
        finally:
            for n, v in saved.items():
                setattr(F, n, v)

    def test_lapse_clears_only_after_a_valid_renewal_newer_than_the_gate_change(self):
        lapsed = self.gather_with([])
        self.assertTrue(lapsed["prs"][0]["auth_lapsed"])
        renewed = self.gather_with([self.renewal_comment()])
        self.assertFalse(renewed["prs"][0]["auth_lapsed"])
        older = self.gather_with([self.renewal_comment(at="2026-12-22T10:00:00Z")])
        self.assertTrue(older["prs"][0]["auth_lapsed"])
        forged = self.gather_with([self.renewal_comment(login="yali4343")])
        self.assertTrue(forged["prs"][0]["auth_lapsed"])

    def test_renewable_only_for_a_lapse_the_owner_just_reauthorized(self):
        from implementation_workflow import selector
        d = selector.Decision("HOLD", "Maor", "execute", "S01-B02", "7", blockers=[
            ("S01-B02", "AUTH_LAPSED", "m")])
        f = {"authorized": ["S01-B02"], "prs": [{"node": "S01-B02", "number": 7}]}
        self.assertEqual(actions._renewable(d, f), 7)
        self.assertIsNone(actions._renewable(d, dict(f, authorized=[])))
        d.blockers.append(("S01-B02", "GS-01", "m"))
        self.assertIsNone(actions._renewable(d, f))            # a gate still fails: no renewal
        d.blockers, d.decision = [("S01-B02", "BLOCKED", "m")], "HOLD"
        self.assertIsNone(actions._renewable(d, f))

    def test_renewal_writes_audit_comment_and_updates_the_pr_record(self):
        self.gh.view = {"body": 'Node: S01-B02\nAuthorization: Maor, Kiro conversation, 2026-12-22 09:00 UTC, '
                                '"authorize S01-B02"\nHandoff: none', "headRefOid": HEAD, "comments": []}
        plan = actions.load_plan(self.root, fetch=False)
        actions.renew_authorization(self.root, DEV, plan, "S01-B02", 7)
        body = self.gh.view["comments"][0]["body"]
        for part in ("Node: S01-B02", "Authorized by: Maor", "UTC", "Head: " + HEAD, "Replaces: Authorization: Maor"):
            self.assertIn(part, body)
        self.assertEqual(self.gh.verbs(), ["pr view", "pr comment", "pr edit"])

    def test_renewal_is_refused_for_a_non_owner_or_wrong_account(self):
        plan = actions.load_plan(self.root, fetch=False)
        with self.assertRaises(SystemExit):
            actions.renew_authorization(self.root, "Yehli", plan, "S01-B02", 7)
        self.gh.login = "yali4343"
        with self.assertRaises(SystemExit):
            actions.renew_authorization(self.root, DEV, plan, "S01-B02", 7)
        self.assertNotIn("pr comment", self.gh.verbs())


class DirectPreviewCommand(unittest.TestCase):
    def test_preview_subcommand_exists_and_needs_no_mode(self):
        from implementation_workflow import cli
        with self.assertRaises(SystemExit):
            cli.main(["preview", "--developer", "Nobody"])


if __name__ == "__main__":
    unittest.main()
