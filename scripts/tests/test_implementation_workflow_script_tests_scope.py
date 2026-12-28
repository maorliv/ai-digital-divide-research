"""When `verify` repeats scripts/tests locally. CI runs them on every pull request."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from implementation_workflow import verify  # noqa: E402

NODE_FILES = ["frontend/src/a.tsx", ".kiro/specs/02-participants/tasks.md"]


class ScriptTestsScope(unittest.TestCase):
    def statuses(self, files):
        with mock.patch.object(verify, "sh", return_value=(0, "")) as sh:
            res = verify.check_scripts_and_contracts(".", files)
        ran = any("unittest" in c.args[0] for c in sh.call_args_list)
        return {r["id"]: r["status"] for r in res}, ran

    def test_a_regular_node_checks_contracts_and_skips_the_script_tests(self):
        statuses, ran = self.statuses(NODE_FILES)
        self.assertEqual(statuses, {"contract_sync": "pass", "scripts.unittest": "not_applicable"})
        self.assertFalse(ran)

    def test_a_change_the_script_tests_depend_on_still_runs_them(self):
        for path in ("scripts/contract_sync.py", "contracts/README.md",
                     ".kiro/workflows/full-v1-implementation.workflow.yaml",
                     ".github/workflows/ci.yml"):
            with self.subTest(path=path):
                statuses, ran = self.statuses(NODE_FILES + [path])
                self.assertEqual(statuses["scripts.unittest"], "pass")
                self.assertTrue(ran)


if __name__ == "__main__":
    unittest.main()
