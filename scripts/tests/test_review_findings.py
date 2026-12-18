"""Regression tests for the PR review findings: removed-contract baselines, timeout cleanup,
revalidation after tests, ownership configuration, review resume, and Steering alignment.
Run: python -m unittest discover -s scripts/tests
"""
import json
import sys
import time
import unittest
from pathlib import Path

import test_contract_sync as base
import test_impact_context as ctx
import test_impact_workflow as flow

cs = base.cs
CHANGED = flow.CHANGED_CONTRACT
ROOT = base.REAL_ROOT


class RemovedContractBaselineTests(ctx.GitCase):
    def setUp(self):
        super().setUp()
        self.edit(f"contracts/{CHANGED}.md", "Body.", "Body.\n\nOperation `get_results` returns a list.")
        self.write(".kiro/specs/03-runtime/requirements.md", "# Requirements\n\n## R1\n\nCalls `get_results`.\n")
        self.write("backend/app/modules/runtime/service.py", "def get_results():\n    return []\n")
        self.init_specs()  # records the verified baseline blob that contains the operation

    def test_deleted_contract_keeps_its_verified_baseline_and_references(self):
        (self.root / f"contracts/{CHANGED}.md").unlink()
        change = self.change(self.context())
        self.assertEqual((change["type"], change["basis"]), ("removed", "verified"))
        self.assertTrue(any(line == "-Operation `get_results` returns a list." for line in change["diff"]))
        self.assertIn("get_results", change["terms"])
        self.assertEqual(change["references"]["spec"]["get_results"], [".kiro/specs/03-runtime/requirements.md:5"])
        self.assertEqual(change["references"]["code"]["get_results"], [{"path": "backend/app/modules/runtime/service.py", "count": 1}])

    def test_deleted_contract_without_a_verifiable_blob_falls_back_to_removed(self):
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["reviewed"]["blobs"][f"contracts/{CHANGED}.md"] = "0" * 40
        path.write_text(json.dumps(data), encoding="utf-8")
        (self.root / f"contracts/{CHANGED}.md").unlink()
        change = self.change(self.context())
        self.assertEqual((change["type"], change["basis"]), ("removed", "removed"))


class TestCommandTests(flow.WorkflowCase):
    def test_timeout_terminates_the_whole_process_tree(self):
        marker = self.root / "marker.txt"
        child = self.root / "child.py"
        child.write_text(f"import time\ntime.sleep(3)\nopen({str(marker)!r}, 'w').write('x')\n", encoding="utf-8")
        parent = self.root / "parent.py"
        parent.write_text(
            f"import subprocess, sys, time\nsubprocess.Popen([sys.executable, {str(child)!r}])\ntime.sleep(60)\n",
            encoding="utf-8",
        )
        started = time.monotonic()
        passed, detail = cs.run_tests(f'"{sys.executable}" "{parent}"', self.root, 1)
        self.assertFalse(passed)
        self.assertIn("timed out", detail)
        self.assertLess(time.monotonic() - started, 30)
        time.sleep(4)  # long enough for a surviving child to write its marker
        self.assertFalse(marker.exists())


class RevalidateAfterTestsTests(flow.WorkflowCase):
    def test_file_changed_during_successful_tests_is_not_recorded(self):
        self.init_specs()
        self.edit_contract()
        self.owned("03-runtime")
        self.complete_review("03-runtime")
        state_path = ".kiro/specs/03-runtime/contract-state.json"
        before = self.read(state_path)
        mutate = self.root / "mutate.py"
        target = self.root / f"contracts/{CHANGED}.md"
        mutate.write_text(
            f"p = open({str(target)!r}, 'a', encoding='utf-8')\np.write('\\nEdited during tests.\\n')\np.close()\n",
            encoding="utf-8",
        )
        code, out, err = self.record_cmd("03-runtime", "--tests", f'"{sys.executable}" "{mutate}"')
        self.assertEqual(code, 2, out + err)
        self.assertIn("changed while the tests ran", err)
        self.assertNotIn("recorded for spec", out)
        self.assertEqual(self.read(state_path), before)

    def test_unchanged_files_still_record(self):
        self.init_specs()
        self.edit_contract()
        self.owned("03-runtime")
        self.complete_review("03-runtime")
        self.assertEqual(self.record_cmd("03-runtime", "--tests", "exit 0")[0], 0)


class OwnershipConfigurationTests(flow.WorkflowCase):
    def setUp(self):
        super().setUp()
        self.init_specs()
        self.edit_contract()

    def assert_refused(self):
        code, _, err = self.cli("review", "03-runtime", "--status", "draft")
        self.assertEqual(code, 2)
        self.assertIn("owned_specs is missing or invalid", err)
        self.assertIn(cs.LOCAL_CONFIG, err)
        self.assertFalse(self.review_path("03-runtime").exists())

    def test_missing_config_is_refused(self):
        self.assert_refused()

    def test_invalid_json_is_refused(self):
        self.write(flow.CONFIG, "{not json")
        self.assert_refused()

    def test_wrong_type_is_refused(self):
        self.write(flow.CONFIG, json.dumps({"owned_specs": "03-runtime"}))
        self.assert_refused()
        self.write(flow.CONFIG, json.dumps({"owned_specs": [3]}))
        self.assert_refused()


class ResumeTests(flow.WorkflowCase):
    def test_complete_review_is_reused_without_reanalysis(self):
        self.init_specs()
        self.edit_contract()
        self.owned("03-runtime")
        self.complete_review("03-runtime")
        before = self.review_path("03-runtime").read_bytes()
        code, out, _ = self.cli("review", "03-runtime", "--status", "draft")
        self.assertEqual(code, 0)
        self.assertIn("already complete", out)
        self.assertIn("resume", out)
        self.assertEqual(self.review_path("03-runtime").read_bytes(), before)
        context = json.loads(self.cli("context", "03-runtime")[1])
        self.assertEqual(context["action"], "already_complete")

    def test_skill_documents_the_resume_path(self):
        text = (ROOT / ".kiro/skills/impact-analysis/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("resume path", text)
        self.assertIn("do not analyze again", text)
        self.assertNotIn("stop: tell the developer the analysis exists", text)


class SteeringAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / ".kiro/steering/development-workflow.md").read_text(encoding="utf-8")

    def test_hook_exception_is_documented(self):
        self.assertNotIn("Agent Hooks are deferred. Prefer", self.text)
        self.assertIn("contract-sync hook", self.text)
        self.assertIn("python scripts/contract_sync.py hook", self.text)

    def test_follow_up_synchronization_sequencing_is_documented(self):
        self.assertIn("follow-up PRs", self.text)
        self.assertIn("contracts/README.md", self.text)


if __name__ == "__main__":
    unittest.main()
