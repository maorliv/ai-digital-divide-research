"""Integration checks: the shipped hook and Skill files agree with the script, and the whole loop works in real processes.

Run: python -m unittest discover -s scripts/tests
"""

import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import test_contract_sync as base
import test_impact_context as ctx

cs = base.cs
ROOT = base.REAL_ROOT
SCRIPT = str(ROOT / "scripts" / "contract_sync.py")
SKILL_DIR = ROOT / ".kiro" / "skills" / "impact-analysis"
HOOK_FILE = ROOT / ".kiro" / "hooks" / "contract-sync-check.json"


class ShippedFilesTests(unittest.TestCase):
    def test_hook_file_uses_the_ide_verified_shape_and_runs_the_hook_command(self):
        data = json.loads(HOOK_FILE.read_text(encoding="utf-8"))
        self.assertEqual(data["version"], "v1")
        (hook,) = data["hooks"]
        self.assertEqual(hook["trigger"], "UserPromptSubmit")  # the spelling the IDE itself wrote in the spike
        self.assertEqual(hook["action"], {"type": "command", "command": "python scripts/contract_sync.py hook"})
        self.assertTrue(hook["enabled"])
        self.assertEqual(set(hook), {"name", "trigger", "action", "enabled"})

    def test_hook_command_is_silent_and_exits_zero_on_the_real_repository(self):
        local = ROOT / ".kiro" / "settings" / "contract-sync.local.json"
        before = local.read_bytes() if local.exists() else None
        done = subprocess.run(
            [sys.executable, "-B", SCRIPT, "hook"],
            input=json.dumps({"session_id": "test-real", "hook_event_name": "UserPromptSubmit"}).encode(),
            capture_output=True, timeout=60, cwd=str(ROOT),
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, b"")  # nothing is pending in the real repository, so nothing may be printed
        self.assertEqual(local.read_bytes() if local.exists() else None, before)  # and nothing is written
    def test_skill_frontmatter_follows_the_documented_format(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"^---\nname: ([a-z0-9-]+)\ndescription: (.+)\n---\n", text)
        self.assertIsNotNone(match)
        name, description = match.groups()
        self.assertEqual(name, SKILL_DIR.name)
        self.assertLessEqual(len(name), 64)
        self.assertLessEqual(len(description), 1024)
        self.assertIn("IMPACT-ANALYSIS-NEEDED", description)  # the hook line must match the Skill description

    def test_every_script_command_in_the_skill_exists(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8") + (SKILL_DIR / "references" / "review-format.md").read_text(encoding="utf-8")
        used = set(re.findall(r"scripts/contract_sync\.py (\w+)", text))
        self.assertTrue({"review", "context", "record", "hash"} <= used)
        self.assertTrue(used <= set(cs.COMMANDS), used - set(cs.COMMANDS))
        parser = cs.build_parser()
        for flag in ("--status", "--trigger", "--approved-by", "--contract", "--steering", "--tests", "--no-tests", "--remove-obsolete"):
            self.assertIn(flag, parser._subparsers._group_actions[0].choices["review" if flag in ("--status", "--trigger") else "record"].format_help())

    def test_skill_files_referenced_exist(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        for ref in re.findall(r"`(references/[a-z-]+\.md)`", text):
            self.assertTrue((SKILL_DIR / ref).is_file(), ref)

    def test_skill_keeps_the_hard_rules(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        for phrase in ("Never run `record`", "another developer's spec", "approved the plan", "Never edit, reorder or uncheck completed tasks"):
            self.assertIn(phrase, text)

    def test_readme_documents_every_command_and_the_hook(self):
        readme = (ROOT / "contracts" / "README.md").read_text(encoding="utf-8")
        for command in cs.COMMANDS:
            self.assertRegex(readme, rf"`{command}\b", command)
        for term in ("IMPACT-ANALYSIS-NEEDED", "owned_specs", "trigger_set", "--manual", "CONTRACT_SYNC_NO_GIT"):
            self.assertIn(term, readme)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class EndToEndProcessTests(ctx.GitCase):
    """The full loop with real processes and a real Git repository: nothing is mocked."""

    def run_cli(self, *args, stdin=None):
        env = {k: v for k, v in os.environ.items() if k != "CONTRACT_SYNC_NO_GIT"}
        return subprocess.run(
            [sys.executable, "-B", SCRIPT, *args, "--root", str(self.root)],
            input=stdin, capture_output=True, timeout=120, env=env,
        )

    def hook(self, session):
        payload = json.dumps({"session_id": session, "hook_event_name": "UserPromptSubmit", "prompt": "x"}).encode()
        done = self.run_cli("hook", stdin=payload)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.decode()

    def test_change_to_synchronization(self):
        self.write("backend/app/modules/runtime/service.py", "def get_results():\n    return []\n")
        self.write(".kiro/specs/03-runtime/requirements.md", "# Requirements\n\n## R1\n\nUses `get_results`.\n")
        self.init_specs()
        self.owned("03-runtime")
        self.assertEqual(self.hook("s1"), "")
        self.assertTrue(self.blobs())

        self.edit(f"contracts/{ctx.CHANGED}.md", "Body.", "Body.\n\nOperation `get_results` now returns `items`.")
        line = self.hook("s1")
        trigger = re.search(r"trigger=([0-9a-f]{12})", line).group(1)
        self.assertEqual(self.hook("s1"), "")  # repeated prompt in the same session: no second analysis

        context = json.loads(self.run_cli("context", "03-runtime").stdout)
        change = context["changes"][0]
        self.assertEqual((context["trigger"], change["basis"], context["action"]), (trigger, "verified", "analyze"))
        self.assertEqual(change["references"]["spec"]["get_results"], [".kiro/specs/03-runtime/requirements.md:5"])

        self.assertEqual(self.run_cli("review", "03-runtime", "--status", "draft").returncode, 0)
        review = self.review_path("03-runtime")
        review.write_bytes(review.read_bytes().replace(b"_pending_", b"done"))
        self.assertEqual(self.run_cli("review", "03-runtime", "--status", "complete", "--trigger", trigger).returncode, 0)
        for session in ("s1", "s2"):
            self.assertEqual(self.hook(session), "")  # analyzed but unresolved: AI is not started again

        hashes = {f"{n}": self.contract_hash(n) for n in base.EXPECTED_TRACKED["03-runtime"]}
        args = ["record", "03-runtime", "--approved-by", "tester", "--steering", self.steering_hash(), "--no-tests", "no code yet"]
        for name, value in hashes.items():
            args += ["--contract", f"{name}={value}"]
        done = self.run_cli(*args)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.state("03-runtime")["reviewed"]["via"], "review")
        self.assertFalse(review.exists())
        self.assertEqual(self.run_cli("check", "--spec", "03-runtime").returncode, 0)
        self.assertEqual(self.hook("s3"), "")
        # the new baseline is the content just reviewed, so the next edit diffs against it
        self.edit(f"contracts/{ctx.CHANGED}.md", "now returns `items`.", "now returns `rows`.")
        diff = json.loads(self.run_cli("context", "03-runtime").stdout)["changes"][0]["diff"]
        self.assertIn("-Operation `get_results` now returns `items`.", diff)
        self.assertIn("+Operation `get_results` now returns `rows`.", diff)


if __name__ == "__main__":
    unittest.main()
