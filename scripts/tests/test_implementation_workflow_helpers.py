"""Deterministic helpers of the implementation workflow: authorization parsing,
fact derivation from GitHub JSON, path policy, verdict validation, task ticking,
and consistency between the recipe and the CLI.

Run: python -m unittest discover -s scripts/tests
"""
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from implementation_workflow import actions, cli, facts, verify  # noqa: E402
from implementation_workflow import plan as planlib  # noqa: E402

REAL_ROOT = Path(__file__).resolve().parents[2]
PLAN = planlib.parse_plan((REAL_ROOT / "docs" / "integration-plan.md").read_text(encoding="utf-8"))
RECIPE = REAL_ROOT / ".kiro" / "workflows" / "full-v1-implementation.workflow.yaml"


class AuthorizationParsing(unittest.TestCase):
    def test_exact_phrase_is_accepted(self):
        self.assertEqual(facts.parse_authorization_input("authorize S01-B04", PLAN)[0], "S01-B04")
        self.assertEqual(facts.parse_authorization_input("  Authorize s05-b08.min ", PLAN)[0], "S05-B08.min")

    def test_replies_without_identifier_are_not_authorizations(self):
        for text in ("yes", "continue", "next", "go ahead", "authorize", "approved"):
            node, warn = facts.parse_authorization_input(text, PLAN)
            self.assertIsNone(node, text)
            self.assertIsNotNone(warn, text)

    def test_none_is_silent(self):
        self.assertEqual(facts.parse_authorization_input("none", PLAN), (None, None))
        self.assertEqual(facts.parse_authorization_input("", PLAN), (None, None))

    def test_phrase_with_extra_text_or_shell_characters_is_rejected(self):
        for text in ("authorize S01-B04; rm -rf /", "authorize S01-B04 and S01-B05",
                     "please authorize S01-B04", "authorize S01-B04 `x`"):
            self.assertIsNone(facts.parse_authorization_input(text, PLAN)[0], text)

    def test_unknown_node(self):
        self.assertIsNone(facts.parse_authorization_input("authorize S09-B01", PLAN)[0])


class FactDerivation(unittest.TestCase):
    def test_title_prefix(self):
        m = facts.TITLE_RE.match("[S01-B04] Consistent definition reads")
        self.assertEqual(m.group("node"), "S01-B04")
        m = facts.TITLE_RE.match("[S01-B04 part 2/3] x")
        self.assertEqual((m.group("k"), m.group("K")), ("2", "3"))
        self.assertEqual(facts.TITLE_RE.match("[S05-B08.min] x").group("node"), "S05-B08.min")
        self.assertIsNone(facts.TITLE_RE.match("S01-B04 no brackets"))

    def test_handoff_comment(self):
        m = facts.HANDOFF_RE.search("Authorize FND-1 for Yehli reason=availability")
        self.assertEqual((m.group("node"), m.group("exec")), ("FND-1", "Yehli"))
        self.assertIsNone(facts.HANDOFF_RE.search("Authorize FND-1 for Yehli"))
        self.assertIsNone(facts.HANDOFF_RE.search("Authorize FND-1 for Yehli reason=boredom"))

    def test_branch_prefixes(self):
        self.assertEqual(facts.node_branch_prefix("S01-B04"), "feature/s01-b04-")
        self.assertEqual(facts.node_branch_prefix("S05-B08.min"), "feature/s05-b08-min-")
        self.assertEqual(facts.node_branch_prefix("FND-3A"), "feature/fnd-3a-")

    def test_checks_state(self):
        self.assertEqual(facts.checks_state({"statusCheckRollup": []}), "none")
        self.assertEqual(facts.checks_state({"statusCheckRollup": [{"conclusion": "SUCCESS"}]}), "pass")
        self.assertEqual(facts.checks_state({"statusCheckRollup": [
            {"conclusion": "SUCCESS"}, {"conclusion": "FAILURE"}]}), "fail")

    def test_peer_approval_ignores_the_author(self):
        c = {"oid": "h2"}
        pr = {"author": {"login": "maorliv"}, "headRefOid": "h2", "reviews": [
            {"author": {"login": "maorliv"}, "state": "APPROVED", "commit": c}]}
        self.assertFalse(facts.has_peer_approval(pr))
        pr["reviews"].append({"author": {"login": "yali4343"}, "state": "APPROVED", "commit": c})
        self.assertTrue(facts.has_peer_approval(pr))
        pr["reviews"].append({"author": {"login": "yali4343"}, "state": "CHANGES_REQUESTED", "commit": c})
        self.assertFalse(facts.has_peer_approval(pr))  # latest review wins

    def test_developer_logins_are_public_and_credential_free(self):
        devs = facts.load_developers()
        self.assertEqual(set(devs), {"Maor", "Yehli"})
        for v in devs.values():
            self.assertEqual(set(v), {"github"})


class PathPolicy(unittest.TestCase):
    def test_governance_and_contract_files_are_never_edited(self):
        files = ["contracts/shared-conventions.md", ".kiro/steering/tech.md", "AGENTS.md",
                 "docs/release-scope.md", ".kiro/specs/01-experiments/contract-state.json",
                 ".kiro/specs/01-experiments/design.md", "docs/integration-plan.md"]
        self.assertEqual(len(verify.policy_violations("S01-B01", files, None)), len(files))

    def test_workflow_files_are_never_edited_by_a_node(self):
        bad = verify.policy_violations("S01-B01", [".kiro/workflows/x.yaml",
                                                   "scripts/implementation_workflow/cli.py"], None)
        self.assertEqual(len(bad), 2)

    def test_ci_files_only_for_fnd3(self):
        self.assertTrue(verify.policy_violations("S01-B01", [".github/workflows/ci.yml"], None))
        self.assertFalse(verify.policy_violations("FND-3A", [".github/workflows/ci.yml"], None))

    def test_env_files(self):
        self.assertTrue(verify.policy_violations("FND-1", [".env"], None))
        self.assertFalse(verify.policy_violations("FND-1", [".env.example"], None))

    def test_only_own_tasks_file_is_allowed(self):
        own = ".kiro/specs/01-experiments/tasks.md"
        self.assertFalse(verify.policy_violations("S01-B01", [own], own))
        self.assertTrue(verify.policy_violations("S01-B01", [".kiro/specs/02-participants/tasks.md"], own))

    def test_ordinary_code_is_allowed(self):
        self.assertFalse(verify.policy_violations("S01-B01", [
            "backend/app/modules/experiments/models.py", "backend/tests/unit/x.py"], None))


class VerdictValidation(unittest.TestCase):
    def setUp(self):
        self._head = actions.head
        actions.head = lambda root: "abc123"

    def tearDown(self):
        actions.head = self._head

    def v(self, node, verdict):
        return actions.verdict_valid(None, "Maor", PLAN, node, verdict)

    def test_approved_requires_matching_head_and_no_findings(self):
        self.assertTrue(self.v("S01-B01", {"verdict": "APPROVED", "head": "abc123", "findings": []})[0])
        self.assertFalse(self.v("S01-B01", {"verdict": "APPROVED", "head": "old", "findings": []})[0])
        self.assertFalse(self.v("S01-B01", {"verdict": "APPROVED", "head": "abc123", "findings": ["x"]})[0])

    def test_rejection_needs_a_finding(self):
        self.assertFalse(self.v("S01-B01", {"verdict": "CHANGES_REQUESTED", "head": "abc123", "findings": []})[0])
        self.assertTrue(self.v("S01-B01", {"verdict": "CHANGES_REQUESTED", "head": "abc123", "findings": ["a"]})[0])

    def test_garbage_is_never_an_approval(self):
        for bad in (None, "APPROVED", {}, {"verdict": "OK"}, {"verdict": "PENDING"}):
            self.assertFalse(self.v("S01-B01", bad)[0])

    def test_completion_gates_must_be_confirmed(self):
        ok = {"verdict": "APPROVED", "head": "abc123", "findings": []}
        self.assertFalse(self.v("S04-B03", ok)[0])
        self.assertTrue(self.v("S04-B03", dict(ok, completion_gates_passed=True))[0])


class JsonReadBom(unittest.TestCase):
    GOOD = {"verdict": "APPROVED", "head": "abc123", "findings": []}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "review-verdict.json"
        self._head = actions.head
        actions.head = lambda root: "abc123"
        self.addCleanup(setattr, actions, "head", self._head)

    def write(self, data):
        self.path.write_bytes(data)

    def test_bom_and_non_bom_read_the_same(self):
        raw = json.dumps(self.GOOD).encode("utf-8")
        self.write(raw)
        self.assertEqual(actions.jread(self.path), self.GOOD)
        self.write(b"\xef\xbb\xbf" + raw)
        self.assertEqual(actions.jread(self.path), self.GOOD)

    def test_bom_verdict_passes_validation(self):
        self.write(b"\xef\xbb\xbf" + json.dumps(self.GOOD).encode("utf-8"))
        ok, why = actions.verdict_valid(None, "Maor", PLAN, "S01-B01", actions.jread(self.path, {}))
        self.assertTrue(ok, why)

    def test_malformed_json_is_fail_closed_with_diagnostic(self):
        for raw in (b"{not json", b"\xef\xbb\xbf{not json", b"", b"\xff\xfe\x00"):
            self.write(raw)
            data, err = actions.jread_checked(self.path, {})
            self.assertEqual(data, {})
            self.assertIn("not valid JSON", err)
            self.assertIsNone(actions.jread(self.path))
            self.assertFalse(actions.verdict_valid(None, "Maor", PLAN, "S01-B01", data)[0])

    def test_missing_file_is_fail_closed_with_diagnostic(self):
        data, err = actions.jread_checked(self.path, {})
        self.assertEqual(data, {})
        self.assertIn("not found", err)


class TaskTicking(unittest.TestCase):
    TASKS = (
        "# Plan\n\n## Tasks\n"
        "- [ ] 1. Batch 1: First\n  - Deliverable: x\n  - [ ] 1.1 One\n    - detail\n  - [ ] 1.2 Two\n"
        "- [ ] 2. Batch 2: Second\n  - [ ] 2.1 Other\n")

    def make_repo(self):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        spec = root / ".kiro" / "specs" / "01-experiments"
        spec.mkdir(parents=True)
        (spec / "tasks.md").write_text(self.TASKS, encoding="utf-8")
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"],
                     ["config", "user.name", "t"], ["add", "-A"], ["commit", "-qm", "base"],
                     ["update-ref", "refs/remotes/origin/main", "HEAD"]):
            subprocess.run(["git"] + args, cwd=root, check=True, capture_output=True)
        return tmp, root, spec / "tasks.md"

    def test_tick_only_touches_the_node_batch(self):
        tmp, root, path = self.make_repo()
        with tmp:
            node = PLAN.nodes["S01-B01"]
            self.assertEqual(actions.tick_subtasks(root, node), ".kiro/specs/01-experiments/tasks.md")
            text = path.read_text(encoding="utf-8")
            self.assertIn("- [x] 1. Batch 1", text)
            self.assertIn("- [x] 1.1 One", text)
            self.assertIn("- [x] 1.2 Two", text)
            self.assertIn("- [ ] 2. Batch 2", text)
            self.assertIn("- [ ] 2.1 Other", text)

    def test_tick_only_diff_is_accepted_and_other_edits_are_not(self):
        tmp, root, path = self.make_repo()
        with tmp:
            actions.tick_subtasks(root, PLAN.nodes["S01-B01"])
            subprocess.run(["git", "commit", "-qam", "tick"], cwd=root, check=True, capture_output=True)
            rel = ".kiro/specs/01-experiments/tasks.md"
            self.assertTrue(verify.tasks_diff_only_ticks(root, rel)[0])
            path.write_text(path.read_text(encoding="utf-8").replace("One", "Changed"), encoding="utf-8")
            subprocess.run(["git", "commit", "-qam", "edit"], cwd=root, check=True, capture_output=True)
            self.assertFalse(verify.tasks_diff_only_ticks(root, rel)[0])


class PreviewIsReadOnly(unittest.TestCase):
    def test_preview_commands_write_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for argv in (["gate", "fix"], ["gate", "review"], ["gate", "implement-first"],
                         ["gate", "implement-rest"], ["finalize"]):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    cli.main(["--root", tmp] + argv + ["--developer", "Maor", "--mode", "preview"])
                self.assertEqual(list(Path(tmp).iterdir()), [], argv)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cli.main(["--root", tmp, "gate", "fix", "--developer", "Maor", "--mode", "preview"])
            self.assertIn("LOOP_STOP", out.getvalue())

    def test_mutating_commands_refuse_preview(self):
        for cmd in ("begin", "publish", "commit", "mark-implemented", "verify", "context"):
            argv = ["--root", ".", cmd, "--developer", "Maor", "--mode", "preview"]
            if cmd == "commit":
                argv += ["--subject", "x"]
            with self.assertRaises(SystemExit, msg=cmd):
                cli.main(argv)


class RecipeConsistency(unittest.TestCase):
    text = RECIPE.read_text(encoding="utf-8")

    def test_inputs(self):
        for name in ("developer", "mode", "scope", "authorization"):
            self.assertRegex(self.text, r"(?m)^  %s: string$" % name)

    def test_every_cli_subcommand_in_the_recipe_exists(self):
        used = set(re.findall(r"cli\.py (select|gate|begin|context|commit|publish|mark-implemented|"
                              r"verify|finalize)\b", self.text))
        self.assertEqual(used, {"select", "gate", "begin", "context", "commit", "publish",
                                "mark-implemented", "verify", "finalize"})
        for stage in re.findall(r"cli\.py gate ([a-z\-]+)", self.text):
            self.assertIn(stage, ("implement-first", "implement-rest", "review", "fix"))

    def test_recipe_never_approves_merges_or_records(self):
        low = self.text.lower()
        self.assertNotIn("gh pr merge", low)
        self.assertNotIn("gh pr review", low)
        self.assertNotIn("contract_sync.py record", low)
        self.assertNotIn("--force", low)

    def test_no_machine_specific_paths(self):
        for pat in (r"[A-Za-z]:\\", r"/Users/", r"/home/", r"C:/"):
            self.assertIsNone(re.search(pat, self.text), pat)

    def test_two_correction_rounds_means_three_loop_iterations(self):
        self.assertIn("maxIterations: 3", self.text)
        self.assertEqual(actions.MAX_CORRECTION_ROUNDS, 2)


if __name__ == "__main__":
    unittest.main()
