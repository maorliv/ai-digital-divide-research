"""Execute-mode flow in a throwaway Git sandbox (local bare origin, no GitHub).

Covers branch creation from origin/main, preservation of unrelated local
changes, the authorization record in the first commit, path policy at commit
time, the gate sequence of the review loop, the two-round correction limit and
the read-only reviewer check. `gh` is never called.

Run: python -m unittest discover -s scripts/tests
"""
import contextlib
import datetime as dt
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from implementation_workflow import actions  # noqa: E402
from implementation_workflow import plan as planlib  # noqa: E402

REAL_ROOT = Path(__file__).resolve().parents[2]
NODE = "S01-B01"
DEV = "Maor"


def git(cwd, *args):
    p = subprocess.run(["git"] + list(args), cwd=str(cwd), capture_output=True, text=True)
    if p.returncode != 0:
        raise AssertionError("git %s: %s" % (" ".join(args), p.stderr))
    return p.stdout


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(*a, **k)
    return buf.getvalue()


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        origin, self.root = base / "origin.git", base / "work"
        git(base, "init", "-q", "--bare", "-b", "main", str(origin))
        git(base, "clone", "-q", str(origin), str(self.root))
        git(self.root, "config", "user.email", "t@t")
        git(self.root, "config", "user.name", "t")
        (self.root / "docs").mkdir()
        shutil.copy(REAL_ROOT / "docs" / "integration-plan.md", self.root / "docs")
        spec = self.root / ".kiro" / "specs" / "01-experiments"
        spec.mkdir(parents=True)
        shutil.copy(REAL_ROOT / ".kiro/specs/01-experiments/tasks.md", spec)
        (self.root / "contracts").mkdir()
        (self.root / "contracts" / "shared-conventions.md").write_text("x\n", encoding="utf-8")
        (self.root / "notes.txt").write_text("local\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "base")
        git(self.root, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        self.plan = planlib.parse_plan((self.root / "docs/integration-plan.md").read_text(encoding="utf-8"))
        d = actions.sdir(self.root, DEV)
        actions.jwrite(d / "decision.json", {
            "decision": "START", "developer": DEV, "mode": "execute", "scope": "full",
            "node": NODE, "order": "6", "awaiting": "-", "authorization_input": "authorize S01-B01",
            "blockers": [], "warnings": [], "execute_blocked": None, "node_pr": None, "handoff": None,
            "decided_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")})
        actions.jwrite(d / "state.json", {"node": NODE, "baseline_dirty": None})

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text="x\n"):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit_file(self, rel, kind="work", subject="Add file"):
        self.write(rel, rel + "\n")
        git(self.root, "add", rel)
        return quiet(actions.cmd_commit, self.root, DEV, subject, kind)

    def start(self):
        out = quiet(actions.cmd_begin, self.root, DEV)
        return out

    def gate(self, stage):
        return quiet(actions.cmd_gate, self.root, DEV, stage, "execute").strip()

    def state(self):
        return actions.jread(actions.sdir(self.root, DEV) / "state.json")

    def verdict_path(self):
        return actions.sdir(self.root, DEV) / "review-verdict.json"


class BranchAndCommit(Sandbox):
    def test_branch_from_origin_main_and_local_changes_preserved(self):
        (self.root / "notes.txt").write_text("my unrelated local edit\n", encoding="utf-8")
        out = self.start()
        branch = actions.current_branch(self.root)
        self.assertTrue(branch.startswith("feature/s01-b01-"), branch)
        self.assertIn("BASELINE_DIRTY=1", out)
        self.assertEqual(git(self.root, "rev-parse", "HEAD").strip(),
                         git(self.root, "rev-parse", "origin/main").strip())
        self.assertEqual((self.root / "notes.txt").read_text(encoding="utf-8"), "my unrelated local edit\n")
        self.assertIn("notes.txt", self.state()["baseline_dirty"])

    def test_begin_twice_does_not_duplicate_or_reset(self):
        self.start()
        first = self.state()
        self.start()
        self.assertEqual(self.state()["baseline_dirty"], first["baseline_dirty"])
        self.assertEqual(self.state()["authorized_at"], first["authorized_at"])

    def test_first_commit_has_record_second_does_not(self):
        self.start()
        out = self.commit_file("backend/a.txt")
        self.assertIn("first commit, record included", out)
        msg = git(self.root, "log", "-1", "--format=%B")
        for line in ("Node: S01-B01", "Owner: Maor. Executor: Maor", "Authorization: Maor, Kiro conversation,",
                     '"authorize S01-B01"', "Handoff: none"):
            self.assertIn(line, msg)
        self.commit_file("backend/b.txt")
        self.assertNotIn("Authorization:", git(self.root, "log", "-1", "--format=%B"))

    def test_commit_refuses_forbidden_and_baseline_files(self):
        (self.root / "notes.txt").write_text("edited before start\n", encoding="utf-8")
        self.start()
        git(self.root, "add", "notes.txt")
        with self.assertRaises(SystemExit) as cm:
            quiet(actions.cmd_commit, self.root, DEV, "x", "work")
        self.assertIn("local changes before the node started", str(cm.exception))
        git(self.root, "reset", "-q")
        self.write("contracts/shared-conventions.md", "changed\n")
        git(self.root, "add", "contracts/shared-conventions.md")
        with self.assertRaises(SystemExit) as cm:
            quiet(actions.cmd_commit, self.root, DEV, "x", "work")
        self.assertIn("never edited", str(cm.exception))

    def test_publish_refuses_before_first_commit(self):
        self.start()
        with self.assertRaises(SystemExit) as cm:
            quiet(actions.cmd_publish, self.root, DEV)
        self.assertIn("first meaningful commit", str(cm.exception))


class ReviewLoop(Sandbox):
    def ready_for_review(self):
        self.start()
        self.commit_file("backend/a.txt")
        st = self.state()
        st["pr"] = 7
        actions.jwrite(actions.sdir(self.root, DEV) / "state.json", st)

    def test_gates_skip_until_implementation_is_marked_complete(self):
        self.ready_for_review()
        self.assertIn("GATE=SKIP", self.gate("review"))
        self.assertEqual(json.loads(self.verdict_path().read_text())["verdict"], "SKIP")

    def test_failed_deterministic_checks_skip_the_agent_review(self):
        self.ready_for_review()   # backend/ changed, no backend/pyproject.toml -> check missing
        quiet(actions.cmd_mark_implemented, self.root, DEV)
        out = self.gate("review")
        self.assertIn("deterministic checks failed", out)
        v = json.loads(self.verdict_path().read_text())
        self.assertEqual((v["verdict"], v["source"]), ("CHANGES_REQUESTED", "deterministic"))
        self.assertIn("backend", v["findings"][0])
        self.assertIn("GATE=RUN round 1 of 2", self.gate("fix"))

    def test_two_correction_rounds_then_stop_with_unresolved_findings(self):
        self.ready_for_review()
        quiet(actions.cmd_mark_implemented, self.root, DEV)
        for n in (1, 2):
            self.gate("review")
            self.assertIn("GATE=RUN round %d of 2" % n, self.gate("fix"))
            self.commit_file("backend/fix%d.txt" % n, kind="fix", subject="Fix findings")
            self.assertIn("[review-fix %d/2]" % n, git(self.root, "log", "-1", "--format=%s"))
        self.gate("review")   # third review of the new head: still failing deterministically
        out = self.gate("fix")
        self.assertIn("correction round limit (2) reached", out)
        self.assertIn("LOOP_STOP", out)
        with self.assertRaises(SystemExit):
            self.commit_file("backend/fix3.txt", kind="fix", subject="Too many")

    def test_valid_approval_is_reused_and_ends_the_loop(self):
        self.start()
        self.commit_file("notes2.txt")        # covered by no check: verification passes
        st = self.state()
        st["implemented"], st["pr"] = True, 7
        actions.jwrite(actions.sdir(self.root, DEV) / "state.json", st)
        self.assertIn("GATE=RUN verification passed", self.gate("review"))
        head = actions.head(self.root)
        self.verdict_path().write_text(json.dumps(
            {"verdict": "APPROVED", "head": head, "findings": []}), encoding="utf-8")
        out = self.gate("fix")
        self.assertIn("LOOP_STOP", out)
        self.assertIn("GATE=SKIP", self.gate("review"))   # resumption: no duplicate review

    def test_reviewer_that_edits_the_tree_halts_the_run(self):
        self.start()
        self.commit_file("notes2.txt")
        st = self.state()
        st["implemented"], st["pr"] = True, 7
        actions.jwrite(actions.sdir(self.root, DEV) / "state.json", st)
        self.assertIn("GATE=RUN", self.gate("review"))
        self.write("notes2.txt", "reviewer touched this\n")      # violates read-only
        self.verdict_path().write_text(json.dumps(
            {"verdict": "APPROVED", "head": actions.head(self.root), "findings": []}), encoding="utf-8")
        out = self.gate("fix")
        self.assertIn("read-only", out)
        self.assertIn("LOOP_STOP", out)
        self.assertEqual(json.loads(self.verdict_path().read_text())["verdict"], "ERROR")

    def test_stale_verdict_for_another_commit_is_not_an_approval(self):
        self.start()
        self.commit_file("notes2.txt")
        st = self.state()
        st["implemented"], st["pr"] = True, 7
        actions.jwrite(actions.sdir(self.root, DEV) / "state.json", st)
        self.verdict_path().write_text(json.dumps(
            {"verdict": "APPROVED", "head": "deadbeef", "findings": []}), encoding="utf-8")
        self.assertIn("GATE=RUN", self.gate("review"))


class FinalizeKeepsDraft(Sandbox):
    def test_without_pull_request_nothing_is_marked_ready(self):
        self.start()
        out = quiet(actions.cmd_finalize, self.root, DEV, "execute")
        self.assertIn("stays DRAFT", out)
        self.assertIn("does not exist yet", out)

    def test_non_executable_decision_changes_nothing(self):
        d = actions.sdir(self.root, DEV) / "decision.json"
        dec = actions.jread(d)
        dec["decision"] = "ASK_AUTHORIZATION"
        actions.jwrite(d, dec)
        before = git(self.root, "status", "--porcelain")
        out = quiet(actions.cmd_finalize, self.root, DEV, "execute")
        self.assertIn("No change was made", out)
        self.assertEqual(git(self.root, "status", "--porcelain"), before)
        self.assertIn("GATE=SKIP", self.gate("implement-first"))

    def test_acceptance_nodes_are_never_executed(self):
        d = actions.sdir(self.root, DEV) / "decision.json"
        dec = actions.jread(d)
        dec["node"] = "ACC-0"
        actions.jwrite(d, dec)
        self.assertIn("GATE=SKIP", self.gate("implement-first"))


if __name__ == "__main__":
    unittest.main()
