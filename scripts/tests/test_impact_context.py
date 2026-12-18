"""Tests for Git baselines (contract_git) and the context command that feeds the impact-analysis Skill.

Real temporary Git repositories are used. Tests are skipped when Git is not installed.

Run: python -m unittest discover -s scripts/tests
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_contract_sync as base
import test_impact_workflow as flow

import contract_git as cg

cs = base.cs
GIT = shutil.which("git")
CHANGED = flow.CHANGED_CONTRACT


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout


@unittest.skipUnless(GIT, "git is not installed")
class GitCase(flow.WorkflowCase):
    def setUp(self):
        super().setUp()
        previous = os.environ.pop("CONTRACT_SYNC_NO_GIT", None)
        self.addCleanup(lambda: os.environ.update(CONTRACT_SYNC_NO_GIT=previous) if previous else None)
        git(self.root, "init", "-q", ".")

    def context(self, spec="03-runtime", *extra):
        code, out, err = self.cli("context", spec, *extra)
        self.assertEqual(code, 0, out + err)
        return json.loads(out)

    def change(self, context, kind="contract", ident=CHANGED):
        return next(c for c in context["changes"] if c["kind"] == kind and c["id"] == ident)

    def blobs(self, spec="03-runtime"):
        return self.state(spec)["reviewed"].get("blobs", {})


class ContractGitTests(GitCase):
    def test_store_and_read_round_trip(self):
        blob = cg.store_blob(self.root, "contracts/runtime-results-access.md")
        self.assertRegex(blob, r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")
        self.assertEqual(cg.read_blob(self.root, blob), (self.root / "contracts/runtime-results-access.md").read_bytes())

    def test_stored_content_survives_later_edits(self):
        blob = cg.store_blob(self.root, "contracts/runtime-results-access.md")
        original = (self.root / "contracts/runtime-results-access.md").read_bytes()
        self.edit_contract()
        self.assertEqual(cg.read_blob(self.root, blob), original)

    def test_blob_id_equals_what_a_commit_would_contain(self):
        git(self.root, "config", "core.autocrlf", "true")
        self.write("contracts/crlf.md", "line\r\nline\r\n")
        blob = cg.store_blob(self.root, "contracts/crlf.md")
        git(self.root, "add", "contracts/crlf.md")
        self.assertEqual(git(self.root, "rev-parse", ":contracts/crlf.md").decode().strip(), blob)

    def test_invalid_ids_and_paths_never_reach_git(self):
        for bad in ("-x", "abc", "G" * 40, "A" * 40, "", "a" * 41, "--help"):
            self.assertIsNone(cg.read_blob(self.root, bad), bad)
        self.assertIsNone(cg.store_blob(self.root, "-evil"))
        self.assertIsNone(cg.store_blob(self.root, ""))

    def test_batch_store_and_read_match_the_single_calls(self):
        rels = ["contracts/runtime-results-access.md", "AGENTS.md"]
        stored = cg.store_blobs(self.root, rels)
        self.assertEqual(stored, {rel: cg.store_blob(self.root, rel) for rel in rels})
        contents = cg.read_blobs(self.root, list(stored.values()) + ["0" * 40, "bad", stored[rels[0]]])
        self.assertEqual(set(contents), set(stored.values()))
        for rel, blob in stored.items():
            self.assertEqual(contents[blob], (self.root / rel).read_bytes())

    def test_batch_store_fails_whole_when_a_file_is_missing(self):
        self.assertEqual(cg.store_blobs(self.root, ["AGENTS.md", "nope.md"]), {})
        self.assertEqual(cg.store_blobs(self.root, []), {})
        self.assertEqual(cg.store_blobs(self.root, ["-x"]), {})
        self.assertEqual(cg.read_blobs(self.root, []), {})

    def test_batch_read_handles_binary_and_empty_content(self):
        self.write("contracts/empty.md", "")
        (self.root / "contracts/bin.md").write_bytes(b"a\nb\x00\xff\n\n")
        stored = cg.store_blobs(self.root, ["contracts/empty.md", "contracts/bin.md"])
        contents = cg.read_blobs(self.root, list(stored.values()))
        self.assertEqual(contents[stored["contracts/empty.md"]], b"")
        self.assertEqual(contents[stored["contracts/bin.md"]], b"a\nb\x00\xff\n\n")

    def test_missing_blob_and_missing_file_return_none(self):
        self.assertIsNone(cg.read_blob(self.root, "0" * 40))
        self.assertIsNone(cg.store_blob(self.root, "contracts/does-not-exist.md"))

    def test_directory_that_is_not_a_repository_root_is_unavailable(self):
        sub = self.root / "sub"
        sub.mkdir()
        self.assertTrue(cg.available(self.root))
        self.assertFalse(cg.available(sub))  # must never write into an enclosing repository
        self.assertIsNone(cg.store_blob(sub, "x.md"))

    def test_switch_disables_git(self):
        os.environ["CONTRACT_SYNC_NO_GIT"] = "1"
        try:
            self.assertFalse(cg.available(self.root))
            self.assertIsNone(cg.store_blob(self.root, "AGENTS.md"))
        finally:
            os.environ.pop("CONTRACT_SYNC_NO_GIT", None)

    def test_no_repository_means_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.md").write_text("x")
            self.assertFalse(cg.available(Path(tmp)))
            self.assertIsNone(cg.store_blob(Path(tmp), "a.md"))


class BaselineRecordingTests(GitCase):
    def test_record_stores_verified_blobs_for_contracts_and_steering(self):
        self.init_specs()
        blobs = self.blobs()
        expected = {f"contracts/{n}.md" for n in base.EXPECTED_TRACKED["03-runtime"]} | set(self.analysis().steering_files)
        self.assertEqual(set(blobs), expected)
        path = "contracts/runtime-results-access.md"
        self.assertEqual(git(self.root, "cat-file", "blob", blobs[path]), (self.root / path).read_bytes())

    def test_blobs_are_stored_without_touching_index_or_working_tree(self):
        snapshot = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}
        self.init_specs()
        self.assertEqual(git(self.root, "ls-files"), b"")  # nothing was staged
        for path, content in snapshot.items():
            self.assertEqual(path.read_bytes(), content, path)  # tracked inputs are untouched

    def test_without_git_a_record_succeeds_with_a_warning_and_no_blobs(self):
        os.environ["CONTRACT_SYNC_NO_GIT"] = "1"
        try:
            self.cli("init", "03-runtime", "--modules", "runtime")
            code, _, err = self.record_reviewed("03-runtime")
        finally:
            os.environ.pop("CONTRACT_SYNC_NO_GIT", None)
        self.assertEqual(code, 0, err)
        self.assertIn("no baseline stored", err)
        self.assertNotIn("blobs", self.state("03-runtime")["reviewed"])

    def test_a_blob_whose_content_does_not_match_the_recorded_hash_is_not_kept(self):
        original = cg.store_blobs
        cg.store_blobs = lambda root, rels: {rel: original(root, ["AGENTS.md"])["AGENTS.md"] for rel in rels}  # wrong content
        try:
            self.cli("init", "03-runtime", "--modules", "runtime")
            code, _, err = self.record_reviewed("03-runtime")
        finally:
            cg.store_blobs = original
        self.assertEqual(code, 0, err)
        self.assertIn("no baseline stored", err)
        blobs = self.state("03-runtime")["reviewed"].get("blobs", {})
        self.assertNotIn("contracts/runtime-results-access.md", blobs)

    def test_re_recording_replaces_the_blob_and_removal_drops_it(self):
        self.init_specs()
        old = self.blobs()["contracts/runtime-results-access.md"]
        self.edit_contract()
        self.assertEqual(self.record_reviewed("03-runtime", manual=True)[0], 0)
        new = self.blobs()["contracts/runtime-results-access.md"]
        self.assertNotEqual(old, new)
        (self.root / "contracts/runtime-activity-context.md").unlink()
        args = ["--remove-obsolete", "runtime-activity-context"]
        self.assertEqual(self.cli("record", "03-runtime", *args, "--manual", "gone", "--approved-by", "t")[0], 0)
        self.assertNotIn("contracts/runtime-activity-context.md", self.blobs())

    def test_recording_one_contract_keeps_other_blobs(self):
        self.init_specs()
        before = self.blobs()
        self.edit_contract()
        args = self.review_args("03-runtime", contracts=[CHANGED], steering=False)
        self.assertEqual(self.cli("record", "03-runtime", *args, "--manual", "x", "--approved-by", "t")[0], 0)
        after = self.blobs()
        for key, blob in before.items():
            if key != f"contracts/{CHANGED}.md":
                self.assertEqual(after[key], blob, key)

    def test_steering_blobs_follow_the_current_file_set(self):
        self.init_specs()
        self.write(".kiro/steering/extra.md", "extra\n")
        self.assertEqual(self.record_reviewed("03-runtime", manual=True, contracts=[])[0], 0)
        self.assertIn(".kiro/steering/extra.md", self.blobs())
        (self.root / ".kiro/steering/extra.md").unlink()
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        self.assertEqual(self.record_reviewed("03-runtime", manual=True, contracts=[])[0], 0)
        blobs = self.blobs()
        self.assertNotIn(".kiro/steering/extra.md", blobs)
        self.assertEqual(git(self.root, "cat-file", "blob", blobs[".kiro/steering/tech.md"]), (self.root / ".kiro/steering/tech.md").read_bytes())


class ContextTests(GitCase):
    def setUp(self):
        super().setUp()
        self.write(".kiro/specs/03-runtime/requirements.md", "# Requirements\n\n## R1\n\nThe system calls `get_results` for monitoring.\n\n## R2\n\nOther.\n")
        self.write(".kiro/specs/03-runtime/tasks.md", "# Tasks\n\n- [x] 1. Done\n- [ ] 2. Open\n- [ ] 3. Open too\n")
        self.write("backend/app/modules/runtime/service.py", "def get_results():\n    return []\n")
        self.init_specs()

    def test_verified_diff_for_a_local_uncommitted_edit(self):
        self.edit(f"contracts/{CHANGED}.md", "Body.", "Body.\n\nOperation `get_results` returns a list.")
        context = self.context()
        change = self.change(context)
        self.assertEqual((change["basis"], change["type"], context["action"]), ("verified", "modified", "analyze"))
        self.assertTrue(any(line == "+Operation `get_results` returns a list." for line in change["diff"]))
        self.assertEqual(change["sections"][0]["heading"], "Interface")
        self.assertEqual(change["sections"][0]["added"], 2)
        self.assertEqual(len(context["trigger"]), 12)
        self.assertTrue(context["git"])

    def test_references_point_to_spec_ranges_and_code_without_reading_everything(self):
        self.edit(f"contracts/{CHANGED}.md", "Body.", "Body.\n\nOperation `get_results` returns a list.")
        change = self.change(self.context())
        self.assertIn("get_results", change["terms"])
        self.assertEqual(change["references"]["spec"]["get_results"], [".kiro/specs/03-runtime/requirements.md:5"])
        self.assertEqual(change["references"]["code"]["get_results"], [{"path": "backend/app/modules/runtime/service.py", "count": 1}])

    def test_spec_file_index_has_outline_and_task_counts(self):
        self.edit_contract()
        files = {f["path"]: f for f in self.context()["spec_files"]}
        self.assertEqual(files[".kiro/specs/03-runtime/tasks.md"]["tasks"], {"done": 1, "open": 2})
        outline = files[".kiro/specs/03-runtime/requirements.md"]["outline"]
        self.assertEqual([o["heading"] for o in outline], ["Requirements", "R1", "R2"])
        self.assertEqual(outline[1]["start"], 3)
        self.assertNotIn(".kiro/specs/03-runtime/contract-state.json", files)

    def test_header_changes_are_reported_structurally(self):
        self.edit(f"contracts/{CHANGED}.md", "**Consumers:** `monitoring`", "**Consumers:** `monitoring` (reads results)")
        header = self.change(self.context())["header"]
        self.assertEqual(header, {"consumers": ["`monitoring`", "`monitoring` (reads results)"]})

    def test_status_line_is_not_part_of_the_diff(self):
        self.edit(f"contracts/{CHANGED}.md", "**Status:** Provisional", "**Status:** Agreed (2026-12-20, Maor and Yehli)")
        self.assertEqual(self.context()["action"], "no_changes")
        self.edit_contract()
        change = self.change(self.context())
        self.assertFalse(any("Status" in line for line in change["diff"]))
        self.assertEqual(change["header"]["status"][0], "Provisional")

    def test_unreadable_baselines_fall_back_to_a_full_review_with_the_reason(self):
        self.edit_contract()
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        key = f"contracts/{CHANGED}.md"
        cases = {
            "no_locator": lambda blobs: blobs.pop(key),
            "unavailable": lambda blobs: blobs.update({key: "0" * 40}),
            "mismatch": lambda blobs: blobs.update({key: blobs["AGENTS.md"]}),
        }
        original = path.read_text(encoding="utf-8")
        for basis, mutate in cases.items():
            with self.subTest(basis):
                data = json.loads(original)
                mutate(data["reviewed"]["blobs"])
                path.write_text(json.dumps(data), encoding="utf-8")
                change = self.change(self.context())
                self.assertEqual(change["basis"], basis)
                self.assertNotIn("diff", change)
                self.assertEqual([o["heading"] for o in change["outline"]], ["Interface"])

    def test_git_unavailable_is_reported_and_degrades_to_unavailable(self):
        self.edit_contract()
        os.environ["CONTRACT_SYNC_NO_GIT"] = "1"
        try:
            context = self.context()
        finally:
            os.environ.pop("CONTRACT_SYNC_NO_GIT", None)
        self.assertFalse(context["git"])
        self.assertEqual(self.change(context)["basis"], "unavailable")

    def test_legacy_state_without_blobs_is_a_full_review(self):
        self.edit_contract()
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        del data["reviewed"]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.change(self.context())["basis"], "no_locator")

    def test_new_contract_has_no_baseline(self):
        self.write("contracts/new-thing.md", base.contract_text("experiments", "`participants`, `runtime`"))
        change = self.change(self.context(), ident="new-thing")
        self.assertEqual((change["type"], change["basis"]), ("added", "none"))

    def test_removed_contract_is_reported(self):
        (self.root / f"contracts/{CHANGED}.md").unlink()
        change = self.change(self.context(), ident=CHANGED)
        self.assertEqual((change["type"], change["basis"]), ("removed", "verified"))  # verified baseline is kept

    def test_steering_change_names_the_file_and_diffs_it(self):
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        context = self.context()
        change = self.change(context, "steering", ".kiro/steering/tech.md")
        self.assertEqual(change["basis"], "verified")
        self.assertIn("+steering tech changed", change["diff"])
        self.assertEqual(len(context["changes"]), 1)

    def test_legacy_steering_state_lists_all_files(self):
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        del data["reviewed"]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        change = self.change(self.context(), "steering", "*")
        self.assertEqual((change["type"], change["basis"]), ("unknown_files", "unknown_files"))
        self.assertIn(".kiro/steering/tech.md", change["files"])

    def test_diff_budget_is_shared_and_truncation_is_flagged(self):
        self.edit(f"contracts/{CHANGED}.md", "Body.", "\n".join(f"Line {i}." for i in range(40)))
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech\n" + "\n".join(f"Rule {i}." for i in range(40)))
        context = self.context("03-runtime", "--max-diff-lines", "12")
        shown = sum(len(c.get("diff", [])) for c in context["changes"])
        self.assertEqual(shown, 12)
        self.assertTrue(any(c.get("diff_truncated") for c in context["changes"]))
        self.assertTrue(all(c["diff_lines"] > 0 for c in context["changes"] if "diff" in c))

    def test_review_block_reports_already_complete_and_the_delta_when_moved(self):
        self.edit_contract()
        self.complete_review("03-runtime")
        context = self.context()
        self.assertEqual((context["action"], context["review"]["status"], context["review"]["matches"]), ("already_complete", "complete", True))
        self.edit(f"contracts/{CHANGED}.md", "Body changed.", "Body changed again.")
        context = self.context()
        self.assertEqual(context["action"], "analyze")
        self.assertFalse(context["review"]["matches"])
        self.assertEqual(len(context["review"]["delta"]["added"]), 1)
        self.assertEqual(len(context["review"]["delta"]["removed"]), 1)

    def test_no_changes_means_no_work(self):
        context = self.context()
        self.assertEqual((context["action"], context["trigger"], context["changes"]), ("no_changes", None, []))

    def test_owned_flag(self):
        self.edit_contract()
        self.assertIsNone(self.context()["owned"])
        self.owned("03-runtime")
        self.assertTrue(self.context()["owned"])
        self.owned("04-ai-interaction")
        self.assertFalse(self.context()["owned"])

    def test_invalid_metadata_blocks_context(self):
        self.edit(f"contracts/{CHANGED}.md", "**Status:** Provisional\n", "")
        code, out, _ = self.cli("context", "03-runtime")
        self.assertEqual(code, 2)
        self.assertIn("HEADER_INVALID", out)

    def test_unknown_spec_is_an_error(self):
        self.assertEqual(self.cli("context", "99-none")[0], 2)

    def test_output_is_a_single_compact_json_line(self):
        self.edit_contract()
        code, out, _ = self.cli("context", "03-runtime")
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertNotIn(": ", out.split('"diff"')[0])  # compact separators keep token use low

    def test_context_is_read_only(self):
        self.edit_contract()
        snapshot = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}
        self.context()
        self.assertEqual(snapshot, {p: p.read_bytes() for p in snapshot})

    def test_hebrew_content_round_trips_through_a_real_process(self):
        self.edit(f"contracts/{CHANGED}.md", "Body.", "Body.\n\nשלום עולם `get_results`.")
        done = subprocess.run(
            [sys.executable, "-B", str(base.REAL_ROOT / "scripts" / "contract_sync.py"), "context", "03-runtime", "--root", str(self.root)],
            capture_output=True, timeout=60,
            env={**os.environ, "CONTRACT_SYNC_NO_GIT": ""},
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        diff = json.loads(done.stdout.decode("utf-8"))["changes"][0]["diff"]
        self.assertTrue(any("שלום עולם" in line for line in diff), diff)


if __name__ == "__main__":
    unittest.main()
