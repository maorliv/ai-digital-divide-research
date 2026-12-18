"""Tests for the impact-review workflow: trigger sets, review headers, the AI-gating hook and the record gate.

Uses the synthetic repositories from test_contract_sync. Nothing here touches the real .kiro/specs.

Run: python -m unittest discover -s scripts/tests
"""

import io
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

import test_contract_sync as base

cs = base.cs
SPECS = base.SPECS
CHANGED_CONTRACT = "runtime-results-access"  # tracked by 03-runtime and 05-monitoring
CONFIG = ".kiro/settings/contract-sync.local.json"
ANNOUNCEMENT = re.compile(r"^IMPACT-ANALYSIS-NEEDED spec=[a-z0-9-]+ trigger=[0-9a-f]{12}\. Run the impact-analysis skill for this spec once\.$")


class WorkflowCase(base.RepoTestCase):
    def owned(self, *specs):
        self.write(CONFIG, json.dumps({"owned_specs": list(specs)}))

    def config(self):
        return json.loads(self.read(CONFIG))

    def hook(self, session="s1", payload=None):
        data = payload if payload is not None else {"session_id": session, "hook_event_name": "UserPromptSubmit", "prompt": "hi"}
        out, err = io.StringIO(), io.StringIO()
        stdin = io.StringIO(data if isinstance(data, str) else json.dumps(data))
        code = cs.main(["hook", "--root", str(self.root)], out, err, stdin)
        self.assertEqual(code, 0, err.getvalue())
        return out.getvalue()

    def trigger(self, spec):
        a = self.analysis()
        return cs.trigger_set(cs.spec_changes(a.states[spec], a.contracts, a.steering_hash, a.steering_files))

    def changes(self, spec):
        a = self.analysis()
        return cs.spec_changes(a.states[spec], a.contracts, a.steering_hash, a.steering_files)

    def review_path(self, spec):
        return self.root / f".kiro/specs/{spec}/impact-review.md"

    def complete_review(self, spec):
        if not (self.root / CONFIG).exists():
            self.owned(spec)  # review requires a valid local ownership configuration
        self.assertEqual(self.cli("review", spec, "--status", "draft")[0], 0)
        path = self.review_path(spec)
        path.write_bytes(path.read_bytes().replace(b"_pending_", b"analysis done"))
        code, _, err = self.cli("review", spec, "--status", "complete", "--trigger", self.trigger(spec)[:12])
        self.assertEqual(code, 0, err)

    def edit_contract(self, text="Body changed."):
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body.", text)

    def record_cmd(self, spec, *extra):
        return self.cli("record", spec, *self.review_args(spec), *extra, "--approved-by", "tester")


class TriggerSetTests(WorkflowCase):
    def test_unreviewed_entries_are_not_changes(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        self.assertEqual(self.changes("03-runtime"), [])
        self.assertIsNone(self.trigger("03-runtime"))

    def test_null_entries_in_a_partly_reviewed_spec_are_not_changes(self):
        self.init_specs()
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = self.state("03-runtime")
        data["contracts"][CHANGED_CONTRACT] = None
        data["steering_hash"] = None
        path.write_text(json.dumps(data), encoding="utf-8")
        self.edit_contract()
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        self.assertEqual(self.changes("03-runtime"), [])
        self.assertIsNone(self.trigger("03-runtime"))
        self.owned("03-runtime")
        self.assertEqual(self.hook(), "")

    def test_edit_creates_a_change_and_revert_restores_the_trigger(self):
        self.init_specs()
        self.assertIsNone(self.trigger("03-runtime"))
        original = self.read(f"contracts/{CHANGED_CONTRACT}.md")
        self.edit_contract()
        first = self.trigger("03-runtime")
        self.assertRegex(first, r"^[0-9a-f]{64}$")
        self.assertEqual([(c.kind, c.id) for c in self.changes("03-runtime")], [("contract", CHANGED_CONTRACT)])
        self.write(f"contracts/{CHANGED_CONTRACT}.md", original)
        self.assertIsNone(self.trigger("03-runtime"))
        self.edit_contract()
        self.assertEqual(self.trigger("03-runtime"), first)

    def test_trigger_differs_for_different_edits(self):
        self.init_specs()
        self.edit_contract("Body one.")
        one = self.trigger("03-runtime")
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body one.", "Body two.")
        self.assertNotEqual(self.trigger("03-runtime"), one)

    def test_status_only_edit_is_not_a_change(self):
        self.init_specs()
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "**Status:** Provisional", "**Status:** Agreed (2026-12-20, Maor and Yehli)")
        self.assertIsNone(self.trigger("03-runtime"))

    def test_missing_entry_and_obsolete_entry_are_changes(self):
        self.init_specs()
        data = self.state("03-runtime")
        del data["contracts"]["runtime-activity-context"]
        (self.root / ".kiro/specs/03-runtime/contract-state.json").write_text(json.dumps(data), encoding="utf-8")
        (self.root / "contracts/runtime-results-access.md").unlink()
        found = {(c.id, c.old == "none", c.new == "absent") for c in self.changes("03-runtime")}
        self.assertEqual(found, {("runtime-activity-context", True, False), ("runtime-results-access", False, True)})

    def test_changes_name_the_individual_steering_file(self):
        self.init_specs()
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        changes = self.changes("03-runtime")
        self.assertEqual([(c.kind, c.id) for c in changes], [("steering", ".kiro/steering/tech.md")])
        _, out, _ = self.cli("check", "--spec", "03-runtime")
        self.assertIn("changed: .kiro/steering/tech.md", out)

    def test_added_and_removed_steering_files_are_named(self):
        self.init_specs()
        self.write(".kiro/steering/extra.md", "extra\n")
        (self.root / ".kiro/steering/product.md").unlink()
        self.write("contracts/README.md", self.read("contracts/README.md"))  # unchanged on purpose
        ids = {(c.id, c.old, c.new == "absent") for c in self.changes("03-runtime")}
        names = {i[0] for i in ids}
        self.assertEqual(names, {".kiro/steering/extra.md", ".kiro/steering/product.md"})

    def test_legacy_state_without_per_file_hashes_reports_unknown_files(self):
        self.init_specs()
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = self.state("03-runtime")
        del data["reviewed"]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        self.assertEqual([c.id for c in self.changes("03-runtime")], ["*"])
        self.assertIn("changed files unknown", self.cli("check", "--spec", "03-runtime")[1])


class ReviewedStateTests(WorkflowCase):
    def mutate(self, fn):
        self.init_specs()
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = self.state("03-runtime")
        fn(data)
        path.write_text(json.dumps(data), encoding="utf-8")
        return self.analysis()

    def test_initial_record_stores_per_file_steering_hashes(self):
        self.init_specs()
        reviewed = self.state("03-runtime")["reviewed"]
        self.assertEqual(reviewed["via"], "initial")
        self.assertEqual(reviewed["steering_files"], self.analysis().steering_files)
        self.assertNotIn("note", reviewed)

    def test_state_without_reviewed_block_stays_valid(self):
        analysis = self.mutate(lambda d: d.pop("reviewed"))
        self.assertFalse(analysis.has("ERROR"))

    def test_invalid_reviewed_blocks_are_rejected(self):
        cases = {
            "not an object": lambda d: d.update(reviewed=[]),
            "unknown key": lambda d: d["reviewed"].update(extra=1),
            "bad via": lambda d: d["reviewed"].update(via="auto"),
            "bad hash": lambda d: d["reviewed"]["steering_files"].update({"AGENTS.md": "abc"}),
            "multi-line note": lambda d: d["reviewed"].update(note="a\nb"),
            "long note": lambda d: d["reviewed"].update(note="x" * 201),
            "bad blob": lambda d: d["reviewed"].update(blobs={"contracts/x.md": "nothex"}),
        }
        for label, fn in cases.items():
            with self.subTest(label):
                self.setUp()
                analysis = self.mutate(fn)
                self.assertTrue(self.found(analysis, "STATE_INVALID", spec="03-runtime"), label)
                self.assertEqual(analysis.exit_code(), 2)

    def test_valid_blob_ids_are_accepted(self):
        analysis = self.mutate(lambda d: d["reviewed"].update(blobs={"contracts/x.md": "a" * 40, "AGENTS.md": "b" * 64}))
        self.assertFalse(analysis.has("ERROR"))


class ReviewCommandTests(WorkflowCase):
    def setUp(self):
        super().setUp()
        self.init_specs()
        self.edit_contract()
        self.owned("03-runtime")
        self.path = self.review_path("03-runtime")

    def test_draft_creates_script_owned_header_and_skeleton(self):
        code, out, _ = self.cli("review", "03-runtime", "--status", "draft")
        self.assertEqual(code, 0)
        review = cs.read_review(self.path.parent)
        self.assertEqual((review.status, review.trigger_set), ("draft", self.trigger("03-runtime")))
        self.assertEqual(len(review.changes), 1)
        self.assertIn("## Findings", review.body)
        self.assertIn(self.trigger("03-runtime")[:12], out)

    def test_review_needs_pending_changes(self):
        self.write(f"contracts/{CHANGED_CONTRACT}.md", self.read(f"contracts/{CHANGED_CONTRACT}.md").replace("Body changed.", "Body."))
        self.assertEqual(self.cli("review", "03-runtime", "--status", "draft")[0], 2)
        self.assertFalse(self.path.exists())

    def test_complete_needs_a_draft_and_a_filled_body(self):
        trigger = self.trigger("03-runtime")[:12]
        self.assertEqual(self.cli("review", "03-runtime", "--status", "complete", "--trigger", trigger)[0], 2)
        self.cli("review", "03-runtime", "--status", "draft")
        code, _, err = self.cli("review", "03-runtime", "--status", "complete", "--trigger", trigger)
        self.assertEqual(code, 2)
        self.assertIn("pending", err)
        self.assertEqual(cs.read_review(self.path.parent).status, "draft")

    def test_complete_refuses_a_trigger_that_moved(self):
        self.cli("review", "03-runtime", "--status", "draft")
        self.path.write_bytes(self.path.read_bytes().replace(b"_pending_", b"done"))
        stale = self.trigger("03-runtime")[:12]
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body changed.", "Body changed again.")
        code, _, err = self.cli("review", "03-runtime", "--status", "complete", "--trigger", stale)
        self.assertEqual(code, 2)
        self.assertIn("moved", err)
        self.assertEqual(cs.read_review(self.path.parent).status, "draft")

    def test_complete_requires_a_well_formed_trigger(self):
        self.cli("review", "03-runtime", "--status", "draft")
        self.path.write_bytes(self.path.read_bytes().replace(b"_pending_", b"done"))
        for value in ("abc", "zz" * 8, ""):
            self.assertEqual(self.cli("review", "03-runtime", "--status", "complete", "--trigger", value)[0], 2)
        self.assertEqual(self.cli("review", "03-runtime", "--status", "complete")[0], 2)

    def test_complete_then_draft_again_is_a_no_op(self):
        self.complete_review("03-runtime")
        before = self.path.read_bytes()
        code, out, _ = self.cli("review", "03-runtime", "--status", "draft")
        self.assertEqual(code, 0)
        self.assertIn("nothing to analyze", out)
        self.assertEqual(self.path.read_bytes(), before)

    def test_moved_trigger_reopens_the_review_and_prints_the_delta(self):
        self.complete_review("03-runtime")
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body changed.", "Body changed again.")
        code, out, _ = self.cli("review", "03-runtime", "--status", "draft")
        self.assertEqual(code, 0)
        self.assertIn("  added contract|runtime-results-access|", out)
        self.assertIn("  removed contract|runtime-results-access|", out)
        review = cs.read_review(self.path.parent)
        self.assertEqual(review.status, "draft")
        self.assertIn("analysis done", review.body)  # the earlier body is kept for the reassessment

    def test_spec_not_owned_by_this_developer_is_refused(self):
        self.owned("04-ai-interaction")
        code, _, err = self.cli("review", "03-runtime", "--status", "draft")
        self.assertEqual(code, 2)
        self.assertIn("owned_specs", err)
        self.assertFalse(self.path.exists())

    def test_owned_spec_is_accepted(self):
        self.owned("03-runtime")
        self.assertEqual(self.cli("review", "03-runtime", "--status", "draft")[0], 0)

    def test_hand_edited_header_makes_the_review_invalid(self):
        self.complete_review("03-runtime")
        self.path.write_bytes(self.path.read_bytes().replace(b'"status":"complete"', b'"status":"bogus"'))
        self.assertIsNone(cs.read_review(self.path.parent))
        self.assertIn("REVIEW_INVALID", self.cli("check")[1])

    def test_review_for_a_different_spec_name_is_ignored(self):
        self.complete_review("03-runtime")
        other = self.root / ".kiro/specs/05-monitoring/impact-review.md"
        other.write_bytes(self.path.read_bytes())
        self.assertIsNone(cs.read_review(other.parent))

    def test_check_reports_review_status_notes_without_changing_the_exit_code(self):
        self.cli("review", "03-runtime", "--status", "draft")
        _, out, _ = self.cli("check", "--spec", "03-runtime")
        self.assertIn("NOTE   REVIEW_STATUS [03-runtime]", out)
        self.assertIn("draft review matches the current changes", out)
        self.complete_review("03-runtime")
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body changed.", "Body changed again.")
        self.assertIn("is outdated for", self.cli("check", "--spec", "03-runtime")[1])

    def test_leftover_review_is_a_note(self):
        self.complete_review("03-runtime")
        self.assertEqual(self.record_cmd("03-runtime", "--manual", "fixture")[0], 0)
        self.review_path("03-runtime").write_bytes(b"leftover")
        self.assertIn("REVIEW_INVALID", self.cli("check", "--spec", "03-runtime")[1])


class HookTests(WorkflowCase):
    """The hook decides whether AI runs. It must be silent unless a new analysis is needed."""

    def setUp(self):
        super().setUp()
        self.init_specs()
        self.owned("03-runtime", "04-ai-interaction")

    def test_silent_when_synchronized(self):
        self.assertEqual(self.hook(), "")
        self.assertEqual(self.hook("other"), "")

    def test_silent_when_nothing_was_ever_reviewed(self):
        self.cli("init", "06-new", "--modules", "runtime")
        self.owned("06-new")
        self.assertEqual(self.hook(), "")

    def test_announces_once_per_session(self):
        """Regression for S4: repeated prompts must not re-trigger analysis."""
        self.edit_contract()
        first = self.hook("s1")
        self.assertRegex(first.strip(), ANNOUNCEMENT)
        self.assertIn("spec=03-runtime", first)
        self.assertEqual(self.hook("s1"), "")
        self.assertEqual(self.hook("s1"), "")

    def test_announces_again_in_a_new_session_while_unanalyzed(self):
        self.edit_contract()
        self.hook("s1")
        self.assertNotEqual(self.hook("s2"), "")
        self.assertEqual(self.hook("s2"), "")

    def test_a_new_change_is_announced_again_in_the_same_session(self):
        self.edit_contract("Body one.")
        self.hook("s1")
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body one.", "Body two.")
        self.assertNotEqual(self.hook("s1"), "")

    def test_complete_review_silences_every_session(self):
        self.edit_contract()
        self.complete_review("03-runtime")
        for session in ("s1", "s2", "s3"):
            self.assertEqual(self.hook(session), "")

    def test_draft_review_does_not_silence_the_hook(self):
        self.edit_contract()
        self.cli("review", "03-runtime", "--status", "draft")
        self.assertNotEqual(self.hook("s1"), "")

    def test_outdated_complete_review_is_announced(self):
        self.edit_contract()
        self.complete_review("03-runtime")
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body changed.", "Body changed again.")
        self.assertNotEqual(self.hook("s1"), "")

    def test_resolution_clears_the_marker(self):
        self.edit_contract()
        self.hook("s1")
        self.assertIn("03-runtime", self.config()["announced"])
        self.assertEqual(self.record_cmd("03-runtime", "--manual", "fixture")[0], 0)
        self.assertEqual(self.hook("s1"), "")
        self.assertNotIn("03-runtime", self.config()["announced"])

    def test_other_developers_specs_are_silent(self):
        self.edit_contract()
        self.owned("04-ai-interaction")  # 03-runtime and 05-monitoring are stale but not ours
        self.assertEqual(self.hook(), "")

    def test_one_spec_is_announced_per_prompt(self):
        self.edit("contracts/runtime-activity-context.md", "Body.", "Body changed.")  # tracked by 03 and 04
        self.owned("03-runtime", "04-ai-interaction")
        names = []
        for _ in range(3):
            out = self.hook("s1")
            names.append(re.search(r"spec=([a-z0-9-]+)", out).group(1) if out else None)
        self.assertEqual(names, ["03-runtime", "04-ai-interaction", None])

    def test_missing_config_prints_one_notice_per_session_only_when_something_is_pending(self):
        (self.root / CONFIG).unlink(missing_ok=True)
        self.assertEqual(self.hook(), "")
        self.edit_contract()
        first = self.hook("s1")
        self.assertIn("owned_specs is not configured", first)
        self.assertEqual(self.hook("s1"), "")
        self.assertNotEqual(self.hook("s2"), "")

    def test_invalid_metadata_prints_one_notice_per_session(self):
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "**Status:** Provisional\n", "")
        first = self.hook("s1")
        self.assertIn("metadata is invalid", first)
        self.assertIn("contract_sync.py check", first)
        self.assertEqual(self.hook("s1"), "")
        self.assertNotEqual(self.hook("s2"), "")

    def test_output_is_always_one_line_of_validated_text(self):
        self.edit_contract()
        out = self.hook("s1")
        self.assertEqual(len(out.splitlines()), 1)
        self.assertRegex(out.strip(), ANNOUNCEMENT)

    def test_unknown_or_malformed_session_ids_are_handled(self):
        self.edit_contract()
        self.assertNotEqual(self.hook(payload={"prompt": "x"}), "")  # no session_id: treated as "unknown"
        self.assertEqual(self.hook(payload={"prompt": "x"}), "")
        self.assertEqual(self.config()["announced"]["03-runtime"]["session"], "unknown")
        self.hook(payload={"session_id": "bad id\nwith newline"})
        self.assertEqual(self.config()["announced"]["03-runtime"]["session"], "unknown")

    def test_garbage_or_empty_stdin_never_fails(self):
        self.edit_contract()
        for payload in ("", "not json", "[1,2]", "null"):
            self.setUp()
            self.edit_contract()
            self.assertIn("IMPACT-ANALYSIS-NEEDED", self.hook(payload=payload))

    def test_internal_errors_are_silent_and_exit_zero(self):
        original = cs.analyze
        cs.analyze = lambda *a, **k: 1 / 0
        try:
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(cs.main(["hook", "--root", str(self.root)], out, err, io.StringIO("{}")), 0)
            self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))
        finally:
            cs.analyze = original

    def test_corrupt_local_config_is_treated_as_missing(self):
        self.write(CONFIG, "{broken")
        self.edit_contract()
        self.assertIn("owned_specs is not configured", self.hook("s1"))

    def test_hook_never_modifies_tracked_project_files(self):
        self.edit_contract()
        tracked = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".kiro/settings" not in p.as_posix()}
        self.hook("s1")
        self.hook("s2")
        self.assertEqual(tracked, {p: p.read_bytes() for p in tracked})

    def test_real_process_with_stdin_json_and_without_stdin(self):
        self.edit_contract()
        script = str(base.REAL_ROOT / "scripts" / "contract_sync.py")
        payload = json.dumps({"session_id": "real-1", "hook_event_name": "UserPromptSubmit"}).encode()

        def run(stdin_bytes):
            return subprocess.run(
                [sys.executable, "-B", script, "hook", "--root", str(self.root)],
                input=stdin_bytes, capture_output=True, timeout=30,
            )

        first, second = run(payload), run(payload)
        self.assertEqual((first.returncode, second.returncode), (0, 0))
        self.assertRegex(first.stdout.decode().strip(), ANNOUNCEMENT)
        self.assertEqual(second.stdout, b"")
        closed = subprocess.run(
            [sys.executable, "-B", script, "hook", "--root", str(self.root)],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=30,
        )
        self.assertEqual(closed.returncode, 0)


class RecordGateTests(WorkflowCase):
    """Recording over a pending change needs a matching complete review, or a visible manual reason."""

    def setUp(self):
        super().setUp()
        self.init_specs()
        self.edit_contract()
        self.state_path = ".kiro/specs/03-runtime/contract-state.json"
        self.before = self.read(self.state_path)

    def refused(self, *extra):
        code, _, err = self.record_cmd("03-runtime", *extra)
        self.assertEqual(code, 2, err)
        self.assertEqual(self.read(self.state_path), self.before)
        return err

    def test_pending_change_without_review_is_refused(self):
        self.assertIn("complete impact review", self.refused("--no-tests", "none apply"))

    def test_draft_review_is_refused(self):
        self.cli("review", "03-runtime", "--status", "draft")
        self.assertIn("complete impact review", self.refused("--no-tests", "none apply"))

    def test_review_for_older_changes_is_refused(self):
        self.complete_review("03-runtime")
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body changed.", "Body changed again.")
        self.assertIn("complete impact review", self.refused("--no-tests", "none apply"))

    def test_review_needs_tests_or_a_reason(self):
        self.complete_review("03-runtime")
        self.assertIn("exactly one of", self.refused())

    def test_tests_and_no_tests_together_are_refused(self):
        self.complete_review("03-runtime")
        self.assertEqual(self.record_cmd("03-runtime", "--tests", "exit 0", "--no-tests", "x")[0], 2)
        self.assertEqual(self.read(self.state_path), self.before)

    def test_partial_coverage_is_refused(self):
        self.edit("contracts/runtime-activity-context.md", "Body.", "Body changed.")
        self.complete_review("03-runtime")
        only = ["--contract", f"{CHANGED_CONTRACT}={self.contract_hash(CHANGED_CONTRACT)}"]
        code, _, err = self.cli("record", "03-runtime", *only, "--no-tests", "none apply", "--approved-by", "tester")
        self.assertEqual(code, 2)
        self.assertIn("runtime-activity-context", err)
        self.assertEqual(self.read(self.state_path), self.before)

    def test_steering_changes_must_be_covered(self):
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        self.complete_review("03-runtime")
        args = ["--contract", f"{CHANGED_CONTRACT}={self.contract_hash(CHANGED_CONTRACT)}"]
        code, _, err = self.cli("record", "03-runtime", *args, "--no-tests", "none apply", "--approved-by", "tester")
        self.assertEqual(code, 2)
        self.assertIn("steering", err)

    def test_failing_tests_block_the_record_and_keep_the_review(self):
        self.complete_review("03-runtime")
        code, _, err = self.record_cmd("03-runtime", "--tests", "exit 3")
        self.assertEqual(code, 2)
        self.assertIn("tests failed", err)
        self.assertEqual(self.read(self.state_path), self.before)
        self.assertTrue(self.review_path("03-runtime").exists())

    def test_tests_that_time_out_block_the_record(self):
        self.complete_review("03-runtime")
        command = f'"{sys.executable}" -c "import time; time.sleep(4)"'
        code, _, err = self.record_cmd("03-runtime", "--tests", command, "--tests-timeout", "1")
        self.assertEqual(code, 2)
        self.assertIn("timed out", err)
        self.assertEqual(self.read(self.state_path), self.before)

    def test_complete_review_with_passing_tests_records_and_removes_the_review(self):
        self.complete_review("03-runtime")
        code, out, err = self.record_cmd("03-runtime", "--tests", "exit 0")
        self.assertEqual(code, 0, err)
        reviewed = self.state("03-runtime")["reviewed"]
        self.assertEqual(reviewed["via"], "review")
        self.assertIn("tests passed: exit 0", reviewed["note"])
        self.assertFalse(self.review_path("03-runtime").exists())
        self.assertEqual(self.cli("check", "--spec", "03-runtime")[0], 0)
        self.owned("03-runtime")  # 05-monitoring is still stale but belongs to someone else
        self.assertEqual(self.hook("s1"), "")

    def test_no_tests_reason_is_stored(self):
        self.complete_review("03-runtime")
        self.assertEqual(self.record_cmd("03-runtime", "--no-tests", "docs only")[0], 0)
        self.assertEqual(self.state("03-runtime")["reviewed"]["note"], "no tests: docs only")

    def test_review_record_also_updates_per_file_steering_hashes(self):
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        self.complete_review("03-runtime")
        self.assertEqual(self.record_cmd("03-runtime", "--no-tests", "docs only")[0], 0)
        self.assertEqual(self.state("03-runtime")["reviewed"]["steering_files"], self.analysis().steering_files)

    def test_removing_obsolete_entries_is_part_of_the_reviewed_set(self):
        self.edit("contracts/runtime-results-access.md", "**Consumers:** `monitoring`", "**Consumers:** `monitoring`")
        (self.root / "contracts/runtime-activity-context.md").unlink()
        self.complete_review("03-runtime")
        args = self.review_args("03-runtime", contracts=[CHANGED_CONTRACT, "experiment-definition-access"])
        code, _, err = self.cli("record", "03-runtime", *args, "--no-tests", "x", "--approved-by", "tester")
        self.assertEqual(code, 2)
        self.assertIn("runtime-activity-context", err)
        args += ["--remove-obsolete", "runtime-activity-context"]
        self.assertEqual(self.cli("record", "03-runtime", *args, "--no-tests", "x", "--approved-by", "tester")[0], 0)

    def test_manual_record_is_allowed_with_a_stored_reason(self):
        code, _, err = self.record_cmd("03-runtime", "--manual", "wording-only edit")
        self.assertEqual(code, 0, err)
        reviewed = self.state("03-runtime")["reviewed"]
        self.assertEqual((reviewed["via"], reviewed["note"]), ("manual", "wording-only edit"))

    def test_manual_needs_a_single_line_reason(self):
        for reason in ("", "   ", "line\nbreak", "x" * 201):
            with self.subTest(reason=reason):
                self.assertEqual(self.record_cmd("03-runtime", "--manual", reason)[0], 2)
                self.assertEqual(self.read(self.state_path), self.before)

    def test_manual_does_not_need_a_review_but_still_binds_hashes(self):
        stale = self.contract_hash(CHANGED_CONTRACT)
        self.edit(f"contracts/{CHANGED_CONTRACT}.md", "Body changed.", "Body changed again.")
        code, _, err = self.cli("record", "03-runtime", "--contract", f"{CHANGED_CONTRACT}={stale}", "--manual", "x", "--approved-by", "t")
        self.assertEqual(code, 2)
        self.assertIn("changed after the review", err)

    def test_manual_with_tests_still_runs_them(self):
        code, _, err = self.record_cmd("03-runtime", "--manual", "x", "--tests", "exit 1")
        self.assertEqual(code, 2)
        self.assertIn("tests failed", err)

    def test_initial_record_needs_no_gate_and_no_flags(self):
        self.cli("init", "06-new", "--modules", "runtime")
        code, _, err = self.cli("record", "06-new", *self.review_args("06-new"), "--approved-by", "tester")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.state("06-new")["reviewed"]["via"], "initial")

    def test_gate_does_not_apply_to_unchanged_contracts(self):
        """A pending change on one contract does not block recording an unrelated, unchanged contract."""
        code, _, err = self.cli(
            "record", "03-runtime", "--contract", f"shared-conventions={self.contract_hash('shared-conventions')}", "--approved-by", "tester"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(self.state("03-runtime")["reviewed"]["via"], "initial")

    def test_a_failed_record_keeps_the_review_file(self):
        self.complete_review("03-runtime")
        before = self.review_path("03-runtime").read_bytes()
        self.assertEqual(self.record_cmd("03-runtime")[0], 2)  # neither --tests nor --no-tests
        self.assertEqual(self.review_path("03-runtime").read_bytes(), before)


class EndToEndTests(WorkflowCase):
    def test_full_loop_from_change_to_synchronization(self):
        self.init_specs()
        self.owned("03-runtime")
        self.assertEqual(self.hook("s1"), "")
        self.edit_contract()
        announcement = self.hook("s1")
        trigger = re.search(r"trigger=([0-9a-f]{12})", announcement).group(1)
        self.assertEqual(self.hook("s1"), "")  # repeated prompt: no second analysis
        self.assertEqual(self.cli("check")[0], 1)

        code, out, _ = self.cli("review", "03-runtime", "--status", "draft")
        self.assertIn(trigger, out)
        path = self.review_path("03-runtime")
        path.write_bytes(path.read_bytes().replace(b"_pending_", b"reviewed"))
        self.assertEqual(self.cli("review", "03-runtime", "--status", "complete", "--trigger", trigger)[0], 0)
        for session in ("s1", "s2"):
            self.assertEqual(self.hook(session), "")  # analyzed but unresolved: no repeated AI

        code, out, err = self.record_cmd("03-runtime", "--no-tests", "no code yet")
        self.assertEqual(code, 0, err)
        self.assertFalse(path.exists())
        self.assertEqual(self.cli("check", "--spec", "03-runtime")[0], 0)
        self.assertEqual(self.hook("s3"), "")


if __name__ == "__main__":
    unittest.main()
