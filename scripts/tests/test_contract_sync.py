"""Tests for scripts/contract_sync.py.

Every test builds a synthetic repository in a temporary directory, with five
synthetic specs that mirror the 01-05 module topology. No synthetic spec is
ever written under the real .kiro/specs/.

Run: python -m unittest discover -s scripts/tests
"""

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import contract_sync as cs  # noqa: E402

REAL_ROOT = Path(__file__).resolve().parents[2]

STEERING_FILES = (
    "product",
    "research-guardrails",
    "tech",
    "structure",
    "development-workflow",
    "ui-ux-guidelines",
)

SHARED = """# Contract: Shared Conventions

**Status:** Provisional
**Owner:** Joint
**Consumers:** all modules

Intro.

## Proposed decisions

1. First.
7. **Allowed dependency directions.** Permitted list:
   - `participants` to `experiments`
   - `runtime` to `participants` and `experiments`
   - `ai_interaction` to `runtime` and `participants`
   - `monitoring` to `experiments`, `participants`, `runtime` and `ai_interaction`

## Open decisions

1. Something.
"""

# name -> (owner, consumers header text)
CONTRACTS = {
    "experiment-definition-access": (
        "experiments",
        "`participants` (assignment validity), `runtime` (path, content), `monitoring` (labels)",
    ),
    "participant-entry-and-assignment": (
        "participants",
        "`runtime` (entry, assignment, lock), `ai_interaction` (identification), `monitoring` (listing)",
    ),
    "runtime-activity-context": ("runtime", "`ai_interaction`"),
    "runtime-results-access": ("runtime", "`monitoring`"),
    "ai-interaction-records-access": ("ai_interaction", "`monitoring`"),
}

SPECS = {
    "01-experiments": ["experiments"],
    "02-participants": ["participants"],
    "03-runtime": ["runtime"],
    "04-ai-interaction": ["ai_interaction"],
    "05-monitoring": ["monitoring"],
}

EXPECTED_TRACKED = {
    "01-experiments": ["experiment-definition-access", "shared-conventions"],
    "02-participants": [
        "experiment-definition-access",
        "participant-entry-and-assignment",
        "shared-conventions",
    ],
    "03-runtime": [
        "experiment-definition-access",
        "participant-entry-and-assignment",
        "runtime-activity-context",
        "runtime-results-access",
        "shared-conventions",
    ],
    "04-ai-interaction": [
        "ai-interaction-records-access",
        "participant-entry-and-assignment",
        "runtime-activity-context",
        "shared-conventions",
    ],
    "05-monitoring": [
        "ai-interaction-records-access",
        "experiment-definition-access",
        "participant-entry-and-assignment",
        "runtime-results-access",
        "shared-conventions",
    ],
}


def contract_text(owner: str, consumers: str) -> str:
    return (
        "# Contract: Synthetic\n\n"
        "**Status:** Provisional\n"
        f"**Owner:** `{owner}`\n"
        f"**Consumers:** {consumers}\n\n"
        "Intro.\n\n## Interface\n\nBody.\n"
    )


def build_repo(root: Path, reverse: bool = False) -> None:
    files = {
        "AGENTS.md": "agents\n",
        "docs/release-scope.md": "scope\n",
        "contracts/README.md": "readme\n",
        "contracts/shared-conventions.md": SHARED,
    }
    for name in STEERING_FILES:
        files[f".kiro/steering/{name}.md"] = f"steering {name}\n"
    for name, (owner, consumers) in CONTRACTS.items():
        files[f"contracts/{name}.md"] = contract_text(owner, consumers)
    items = sorted(files.items(), reverse=reverse)
    for rel, text in items:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


class RepoTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        build_repo(self.root)
        previous = os.environ.get("CONTRACT_SYNC_NO_GIT")
        os.environ["CONTRACT_SYNC_NO_GIT"] = "1"  # Git is covered by its own tests; keep the rest fast
        self.addCleanup(lambda: os.environ.pop("CONTRACT_SYNC_NO_GIT", None) if previous is None else os.environ.update(CONTRACT_SYNC_NO_GIT=previous))

    # helpers
    def cli(self, command, *args, root=None):
        out, err = io.StringIO(), io.StringIO()
        code = cs.main([command, "--root", str(root or self.root), *args], out, err)
        return code, out.getvalue(), err.getvalue()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def read(self, rel):
        return (self.root / rel).read_bytes().decode("utf-8")

    def edit(self, rel, old, new):
        text = self.read(rel)
        self.assertIn(old, text)
        self.write(rel, text.replace(old, new, 1))

    def review_args(self, spec, contracts=None, steering=True, remove_obsolete=()):
        """Arguments that record exactly the hashes currently on disk, as a reviewer would."""
        analysis = self.analysis()
        state = analysis.states[spec]
        tracked = cs.derive_tracked(state.modules, analysis.contracts)
        args = []
        for name in tracked if contracts is None else contracts:
            args += ["--contract", f"{name}={analysis.contracts[name].hash}"]
        if steering:
            args += ["--steering", analysis.steering_hash]
        for name in remove_obsolete:
            args += ["--remove-obsolete", name]
        return args

    def record_reviewed(self, spec, manual=False, **kwargs):
        """Record the hashes on disk. Over pending changes this needs a review or an explicit manual reason."""
        extra = ["--manual", "test fixture"] if manual else []
        return self.cli("record", spec, *self.review_args(spec, **kwargs), *extra, "--approved-by", "tester")

    def init_specs(self):
        for spec, modules in SPECS.items():
            self.assertEqual(self.cli("init", spec, "--modules", ",".join(modules))[0], 0)
            code, _, err = self.record_reviewed(spec)
            self.assertEqual(code, 0, err)

    def analysis(self, **kwargs):
        return cs.analyze(self.root, **kwargs)

    def found(self, analysis, code, spec=None, subject=None):
        return [
            f
            for f in analysis.findings
            if f.code == code
            and (spec is None or f.spec == spec)
            and (subject is None or f.subject == subject)
        ]

    def state(self, spec):
        return json.loads(self.read(f".kiro/specs/{spec}/contract-state.json"))

    def contract_hash(self, name):
        return self.analysis(with_specs=False).contracts[name].hash

    def steering_hash(self):
        return self.analysis(with_specs=False).steering_hash


class HashingTests(RepoTestCase):
    def test_sha256_known_answer(self):
        self.assertEqual(
            cs.sha256_hex(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_contract_hash_known_answer(self):
        text = (
            "# Contract: X\r\n\r\n**Status:** Provisional  \r\n**Owner:** `runtime`\r\n"
            "**Consumers:** `monitoring`\r\n\r\n## Body\r\n\r\nText.  \r\n\r\n\r\n"
        )
        contract = cs.parse_contract("x", cs.normalize(text.encode()), None, None, [])
        self.assertEqual(
            contract.hash,
            "df9430b7566d2e46a195e73eb1d77aa1006fc889a9c1262fac6a798d06c5dab2",
        )
        self.assertEqual(len(contract.hash), 64)

    def test_steering_hash_known_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_bytes(b"hello\r\n")
            (root / "contracts").mkdir()
            (root / "contracts" / "README.md").write_bytes(b"world  \n\n")
            self.assertEqual(
                cs.compute_steering_hash(root, []),
                "af3be2e0991a41efd79cbd767e4b76fe5037c1d20d0cb25fd9bc7bce795297a4",
            )

    def test_normalization_does_not_change_contract_hash(self):
        name = "runtime-results-access"
        before = self.contract_hash(name)
        original = self.read(f"contracts/{name}.md")
        variants = {
            "crlf": original.replace("\n", "\r\n"),
            "trailing spaces": original.replace("Body.", "Body.   \t"),
            "trailing blank lines": original + "\n\n\n",
            "bom": "\ufeff" + original,
            "no final newline": original.rstrip("\n"),
        }
        for label, text in variants.items():
            with self.subTest(label):
                self.write(f"contracts/{name}.md", text)
                self.assertEqual(self.contract_hash(name), before)

    def test_content_changes_alter_contract_hash(self):
        name = "runtime-results-access"
        before = self.contract_hash(name)
        self.edit(f"contracts/{name}.md", "Body.", "Body changed.")
        self.assertNotEqual(self.contract_hash(name), before)

    def test_header_changes_other_than_status_alter_hash(self):
        name = "runtime-activity-context"
        before = self.contract_hash(name)
        self.edit(f"contracts/{name}.md", "**Consumers:** `ai_interaction`", "**Consumers:** `ai_interaction` (chat)")
        self.assertNotEqual(self.contract_hash(name), before)

    def test_status_change_does_not_alter_hash(self):
        name = "runtime-activity-context"
        before = self.contract_hash(name)
        self.edit(f"contracts/{name}.md", "**Status:** Provisional", "**Status:** Agreed (2026-12-20, Maor and Yehli)")
        analysis = self.analysis(with_specs=False)
        self.assertEqual(analysis.contracts[name].hash, before)
        self.assertEqual(analysis.contracts[name].status, "Agreed")

    def test_invalid_utf8_is_an_error(self):
        (self.root / "contracts" / "runtime-results-access.md").write_bytes(b"\xff\xfe bad")
        analysis = self.analysis(with_specs=False)
        self.assertTrue(self.found(analysis, "FILE_NOT_UTF8"))
        self.assertEqual(analysis.exit_code(), 2)

    def test_steering_hash_is_64_hex(self):
        self.assertRegex(self.steering_hash(), r"^[0-9a-f]{64}$")

    def test_steering_files_all_affect_hash(self):
        targets = [f".kiro/steering/{n}.md" for n in STEERING_FILES]
        targets += ["AGENTS.md", "docs/release-scope.md", "contracts/README.md"]
        for rel in targets:
            with self.subTest(rel):
                before = self.steering_hash()
                self.write(rel, self.read(rel) + "more\n")
                self.assertNotEqual(self.steering_hash(), before)

    def test_steering_normalization_does_not_change_hash(self):
        before = self.steering_hash()
        rel = ".kiro/steering/tech.md"
        self.write(rel, self.read(rel).replace("\n", "  \r\n") + "\n\n")
        self.assertEqual(self.steering_hash(), before)

    def test_contract_changes_do_not_affect_steering_hash(self):
        before = self.steering_hash()
        self.edit("contracts/runtime-results-access.md", "Body.", "Body changed.")
        self.assertEqual(self.steering_hash(), before)

    def test_steering_hash_detects_added_and_renamed_files(self):
        before = self.steering_hash()
        self.write(".kiro/steering/extra.md", "extra\n")
        added = self.steering_hash()
        self.assertNotEqual(added, before)
        (self.root / ".kiro/steering/extra.md").rename(self.root / ".kiro/steering/renamed.md")
        self.assertNotEqual(self.steering_hash(), added)

    def test_steering_hash_independent_of_creation_order(self):
        with tempfile.TemporaryDirectory() as other:
            build_repo(Path(other), reverse=True)
            self.assertEqual(cs.analyze(Path(other), with_specs=False).steering_hash, self.steering_hash())


class MandatoryFileTests(RepoTestCase):
    def test_each_mandatory_file_is_required(self):
        for rel in cs.MANDATORY_FILES:
            with self.subTest(rel):
                backup = self.read(rel)
                (self.root / rel).unlink()
                analysis = self.analysis()
                self.assertTrue(self.found(analysis, "MISSING_FILE", subject=rel))
                self.assertEqual(analysis.exit_code(), 2)
                code, out, _ = self.cli("check")
                self.assertEqual(code, 2)
                self.assertIn("MISSING_FILE", out)
                self.write(rel, backup)

    def test_missing_steering_directory_reports_every_steering_file(self):
        for name in STEERING_FILES:
            (self.root / f".kiro/steering/{name}.md").unlink()
        analysis = self.analysis()
        self.assertEqual(len(self.found(analysis, "MISSING_FILE")), len(STEERING_FILES))

    def test_clean_repo_is_valid(self):
        analysis = self.analysis()
        self.assertEqual(analysis.exit_code(), 0)
        self.assertEqual(len(analysis.contracts), 6)

    def test_real_repository_contracts_are_valid(self):
        analysis = cs.analyze(REAL_ROOT, with_specs=False)
        errors = [f.render() for f in analysis.findings if f.severity == "ERROR"]
        self.assertEqual(errors, [])


class HeaderValidationTests(RepoTestCase):
    def assert_header_error(self, name, old, new, code="HEADER_INVALID"):
        self.edit(f"contracts/{name}.md", old, new)
        analysis = self.analysis(with_specs=False)
        self.assertTrue(self.found(analysis, code, subject=name), [f.render() for f in analysis.findings])
        if code == "HEADER_INVALID":
            self.assertNotIn(name, analysis.contracts)
        self.assertEqual(analysis.exit_code(), 2)

    name = "runtime-results-access"

    def test_missing_status(self):
        self.assert_header_error(self.name, "**Status:** Provisional\n", "")

    def test_duplicate_status(self):
        self.assert_header_error(self.name, "**Status:** Provisional\n", "**Status:** Provisional\n**Status:** Provisional\n")

    def test_unknown_status_value(self):
        self.assert_header_error(self.name, "**Status:** Provisional", "**Status:** Draft")

    def test_agreed_requires_valid_date(self):
        self.assert_header_error(self.name, "**Status:** Provisional", "**Status:** Agreed (2026-13-40, Maor)")

    def test_agreed_requires_approvers(self):
        self.assert_header_error(self.name, "**Status:** Provisional", "**Status:** Agreed (2026-12-20,   )")

    def test_agreed_status_is_accepted(self):
        self.edit(f"contracts/{self.name}.md", "**Status:** Provisional", "**Status:** Agreed (2026-12-20, Maor and Yehli)")
        self.assertIn(self.name, self.analysis(with_specs=False).contracts)

    def test_unknown_owner(self):
        self.assert_header_error(self.name, "**Owner:** `runtime`", "**Owner:** `bogus`")

    def test_owner_must_be_backticked(self):
        self.assert_header_error(self.name, "**Owner:** `runtime`", "**Owner:** runtime")

    def test_unknown_consumer(self):
        self.assert_header_error(self.name, "**Consumers:** `monitoring`", "**Consumers:** `bogus`")

    def test_duplicate_consumer(self):
        self.assert_header_error(self.name, "**Consumers:** `monitoring`", "**Consumers:** `monitoring`, `monitoring`")

    def test_consumer_equal_to_owner(self):
        self.assert_header_error(self.name, "**Consumers:** `monitoring`", "**Consumers:** `runtime`")

    def test_malformed_consumers(self):
        self.assert_header_error(self.name, "**Consumers:** `monitoring`", "**Consumers:** monitoring")

    def test_singular_consumer_label_is_rejected(self):
        self.assert_header_error(self.name, "**Consumers:**", "**Consumer:**")

    def test_joint_requires_all_modules(self):
        self.assert_header_error(self.name, "**Owner:** `runtime`", "**Owner:** Joint")

    def test_all_modules_requires_joint(self):
        self.assert_header_error(self.name, "**Consumers:** `monitoring`", "**Consumers:** all modules")

    def test_pair_not_in_allowed_directions(self):
        name = "ai-interaction-records-access"
        self.assert_header_error(name, "**Consumers:** `monitoring`", "**Consumers:** `runtime`", code="CONTRACT_DEPENDENCY_NOT_ALLOWED")

    def test_parentheticals_with_commas_and_backticks_are_ignored(self):
        self.edit(
            "contracts/runtime-results-access.md",
            "**Consumers:** `monitoring`",
            "**Consumers:** `monitoring` (reads `runtime`, and more)",
        )
        analysis = self.analysis(with_specs=False)
        self.assertEqual(analysis.contracts[self.name].consumers, ("monitoring",))

    def test_module_named_only_inside_parentheses_is_not_a_second_consumer(self):
        self.edit("contracts/runtime-results-access.md", "**Consumers:** `monitoring`", "**Consumers:** `monitoring` (`monitoring` again)")
        self.assertEqual(self.analysis(with_specs=False).contracts[self.name].consumers, ("monitoring",))

    def test_indented_or_quoted_status_line_does_not_count(self):
        self.edit(f"contracts/{self.name}.md", "**Status:** Provisional", "  **Status:** Provisional")
        analysis = self.analysis(with_specs=False)
        self.assertTrue(self.found(analysis, "HEADER_INVALID", subject=self.name))

    def test_status_without_space_after_label_is_accepted(self):
        self.edit(f"contracts/{self.name}.md", "**Status:** Provisional", "**Status:**Provisional")
        self.assertIn(self.name, self.analysis(with_specs=False).contracts)

    def test_header_ends_at_first_section_heading(self):
        before = self.analysis(with_specs=False).contracts[self.name].hash
        self.edit(f"contracts/{self.name}.md", "Body.", "**Status:** appears in body\nBody.")
        contract = self.analysis(with_specs=False).contracts[self.name]
        self.assertNotEqual(contract.hash, before)  # the body line is hashed; only the header Status line is excluded

    def test_contract_file_name_must_be_kebab_case(self):
        self.write("contracts/Bad_Name.md", contract_text("runtime", "`monitoring`"))
        self.assertTrue(self.found(self.analysis(with_specs=False), "CONTRACT_NAME_INVALID"))


class DependencyRuleTests(RepoTestCase):
    shared = "contracts/shared-conventions.md"

    def assert_rules_invalid(self):
        analysis = self.analysis(with_specs=False)
        self.assertTrue(self.found(analysis, "DEPENDENCY_LIST_INVALID"))
        self.assertEqual(analysis.exit_code(), 2)

    def test_cycle_is_rejected(self):
        self.edit(self.shared, "   - `participants` to `experiments`", "   - `participants` to `experiments`\n   - `experiments` to `participants`")
        self.assert_rules_invalid()

    def test_self_dependency_is_rejected(self):
        self.edit(self.shared, "   - `participants` to `experiments`", "   - `participants` to `participants`")
        self.assert_rules_invalid()

    def test_unparseable_item(self):
        self.edit(self.shared, "   - `participants` to `experiments`", "   - participants depends on experiments")
        self.assert_rules_invalid()

    def test_missing_list_heading(self):
        self.edit(self.shared, "**Allowed dependency directions.**", "**Something else.**")
        self.assert_rules_invalid()

    def test_empty_list(self):
        text = self.read(self.shared)
        head, _, _ = text.partition("   - `participants`")
        self.write(self.shared, head + "\n## Open decisions\n")
        self.assert_rules_invalid()

    def test_new_direction_requires_change_to_shared_conventions(self):
        # runtime -> ai_interaction is not allowed until shared-conventions lists it.
        self.edit("contracts/ai-interaction-records-access.md", "**Consumers:** `monitoring`", "**Consumers:** `runtime`")
        self.assertTrue(self.found(self.analysis(with_specs=False), "CONTRACT_DEPENDENCY_NOT_ALLOWED"))
        self.edit(self.shared, "   - `runtime` to `participants` and `experiments`", "   - `runtime` to `participants`, `experiments` and `ai_interaction`")
        self.assertEqual(self.found(self.analysis(with_specs=False), "CONTRACT_DEPENDENCY_NOT_ALLOWED"), [])

    def test_allowed_edge_without_contract_is_only_a_note(self):
        self.edit(self.shared, "   - `participants` to `experiments`", "   - `participants` to `experiments`\n   - `monitoring` to `participants`")
        (self.root / "contracts/participant-entry-and-assignment.md").write_bytes(
            contract_text("participants", "`runtime`, `ai_interaction`").encode()
        )
        analysis = self.analysis(with_specs=False)
        notes = self.found(analysis, "ALLOWED_EDGE_WITHOUT_CONTRACT")
        self.assertEqual([n.severity for n in notes], ["NOTE"])
        self.assertEqual(analysis.exit_code(), 0)


class StateValidationTests(RepoTestCase):
    spec = "03-runtime"

    def state_path(self):
        return self.root / ".kiro/specs" / self.spec / "contract-state.json"

    def assert_state_invalid(self, code="STATE_INVALID"):
        analysis = self.analysis()
        self.assertTrue(self.found(analysis, code, spec=self.spec), [f.render() for f in analysis.findings])
        self.assertEqual(analysis.exit_code(), 2)

    def mutate(self, fn):
        data = self.state(self.spec)
        fn(data)
        self.state_path().write_text(json.dumps(data), encoding="utf-8")

    def setUp(self):
        super().setUp()
        self.init_specs()

    def test_missing_state_file(self):
        self.state_path().unlink()
        self.assert_state_invalid("STATE_FILE_MISSING")

    def test_malformed_json(self):
        self.state_path().write_text("{not json", encoding="utf-8")
        self.assert_state_invalid()

    def test_duplicate_json_keys(self):
        self.state_path().write_text('{"modules": ["runtime"], "modules": ["runtime"], "contracts": {}, "steering_hash": null}')
        self.assert_state_invalid()

    def test_top_level_must_be_object(self):
        self.state_path().write_text("[]")
        self.assert_state_invalid()

    def test_unknown_key(self):
        self.mutate(lambda d: d.update(extra=1))
        self.assert_state_invalid()

    def test_missing_key(self):
        self.mutate(lambda d: d.pop("steering_hash"))
        self.assert_state_invalid()

    def test_modules_must_be_non_empty_list(self):
        self.mutate(lambda d: d.update(modules=[]))
        self.assert_state_invalid()

    def test_modules_must_be_known(self):
        self.mutate(lambda d: d.update(modules=["bogus"]))
        self.assert_state_invalid()

    def test_modules_must_be_unique(self):
        self.mutate(lambda d: d.update(modules=["runtime", "runtime"]))
        self.assert_state_invalid()

    def test_contract_hash_must_be_full_sha256(self):
        self.mutate(lambda d: d["contracts"].update({"shared-conventions": "abc123abc123"}))
        self.assert_state_invalid()

    def test_contract_hash_must_be_lowercase_hex(self):
        self.mutate(lambda d: d["contracts"].update({"shared-conventions": "G" * 64}))
        self.assert_state_invalid()

    def test_steering_hash_must_be_valid(self):
        self.mutate(lambda d: d.update(steering_hash="nope"))
        self.assert_state_invalid()

    def test_obsolete_entries_are_not_invalid_metadata(self):
        self.mutate(lambda d: d["contracts"].update({"no-such-contract": None, "ai-interaction-records-access": None}))
        analysis = self.analysis()
        self.assertFalse(analysis.has("ERROR"), [f.render() for f in analysis.findings])
        self.assertEqual(analysis.exit_code(), 1)


class SynchronizationTests(RepoTestCase):
    def test_derived_tracked_sets_match_topology(self):
        contracts = self.analysis(with_specs=False).contracts
        for spec, modules in SPECS.items():
            with self.subTest(spec):
                self.assertEqual(cs.derive_tracked(modules, contracts), EXPECTED_TRACKED[spec])

    def test_spec_covering_two_modules_tracks_the_union(self):
        contracts = self.analysis(with_specs=False).contracts
        tracked = cs.derive_tracked(["experiments", "ai_interaction"], contracts)
        self.assertEqual(
            tracked,
            sorted(set(EXPECTED_TRACKED["01-experiments"]) | set(EXPECTED_TRACKED["04-ai-interaction"])),
        )

    def test_init_creates_null_entries_and_check_reports_unreviewed(self):
        code, out, _ = self.cli("init", "03-runtime", "--modules", "runtime")
        self.assertEqual(code, 0)
        self.assertEqual(
            self.state("03-runtime"),
            {"modules": ["runtime"], "contracts": {n: None for n in EXPECTED_TRACKED["03-runtime"]}, "steering_hash": None},
        )
        analysis = self.analysis()
        self.assertEqual(len(self.found(analysis, "UNREVIEWED", spec="03-runtime")), 5)
        self.assertTrue(self.found(analysis, "STEERING_UNREVIEWED", spec="03-runtime"))
        self.assertEqual(analysis.exit_code(), 1)

    def test_record_all_makes_every_spec_synchronized(self):
        self.init_specs()
        code, out, _ = self.cli("check")
        self.assertEqual(code, 0, out)
        self.assertIn("specs checked: 5", out)
        self.assertIn("RESULT: OK", out)
        analysis = self.analysis()
        self.assertEqual(self.state("03-runtime")["steering_hash"], analysis.steering_hash)
        self.assertEqual(self.state("03-runtime")["contracts"]["shared-conventions"], analysis.contracts["shared-conventions"].hash)

    def test_contract_edit_makes_only_dependent_specs_stale(self):
        self.init_specs()
        self.edit("contracts/runtime-results-access.md", "Body.", "Body changed.")
        analysis = self.analysis()
        stale = {f.spec for f in self.found(analysis, "STALE", subject="runtime-results-access")}
        self.assertEqual(stale, {"03-runtime", "05-monitoring"})
        self.assertEqual(len(self.found(analysis, "STALE")), 2)
        self.assertEqual(analysis.exit_code(), 1)

    def test_shared_conventions_edit_makes_all_specs_stale(self):
        self.init_specs()
        self.edit("contracts/shared-conventions.md", "1. Something.", "1. Something else.")
        stale = {f.spec for f in self.found(self.analysis(), "STALE", subject="shared-conventions")}
        self.assertEqual(stale, set(SPECS))

    def test_wording_only_edit_is_a_false_alert_cleared_by_recording(self):
        self.init_specs()
        self.edit("contracts/runtime-results-access.md", "Body.", "Body, reworded.")
        self.assertEqual(self.cli("check")[0], 1)
        for spec in ("03-runtime", "05-monitoring"):
            self.assertEqual(self.record_reviewed(spec, contracts=["runtime-results-access"], steering=False, manual=True)[0], 0)
        self.assertEqual(self.cli("check")[0], 0)

    def test_status_only_change_keeps_specs_synchronized(self):
        self.init_specs()
        self.edit("contracts/runtime-results-access.md", "**Status:** Provisional", "**Status:** Agreed (2026-12-20, Maor and Yehli)")
        self.assertEqual(self.cli("check")[0], 0)

    def test_steering_edit_makes_every_spec_steering_stale(self):
        self.init_specs()
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech changed")
        analysis = self.analysis()
        self.assertEqual({f.spec for f in self.found(analysis, "STEERING_STALE")}, set(SPECS))
        self.assertEqual(analysis.exit_code(), 1)

    def test_contracts_readme_edit_makes_every_spec_steering_stale(self):
        self.init_specs()
        self.write("contracts/README.md", "changed process\n")
        self.assertEqual({f.spec for f in self.found(self.analysis(), "STEERING_STALE")}, set(SPECS))

    def test_missing_entry_is_reported(self):
        self.init_specs()
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = self.state("03-runtime")
        del data["contracts"]["runtime-activity-context"]
        path.write_text(json.dumps(data), encoding="utf-8")
        analysis = self.analysis()
        self.assertTrue(self.found(analysis, "ENTRY_MISSING", spec="03-runtime", subject="runtime-activity-context"))
        self.assertEqual(analysis.exit_code(), 1)

    def test_new_contract_makes_dependent_specs_miss_an_entry(self):
        self.init_specs()
        self.edit("contracts/shared-conventions.md", "   - `participants` to `experiments`", "   - `participants` to `experiments`\n   - `monitoring` to `participants`")
        self.write("contracts/new-thing.md", contract_text("experiments", "`participants`, `runtime`"))
        analysis = self.analysis()
        missing = {f.spec for f in self.found(analysis, "ENTRY_MISSING", subject="new-thing")}
        self.assertEqual(missing, {"01-experiments", "02-participants", "03-runtime"})

    def test_deleted_contract_is_unsynchronized_not_invalid(self):
        self.init_specs()
        (self.root / "contracts/runtime-activity-context.md").unlink()
        analysis = self.analysis()
        found = self.found(analysis, "OBSOLETE_ENTRY", subject="runtime-activity-context")
        self.assertEqual({f.spec for f in found}, {"03-runtime", "04-ai-interaction"})
        self.assertTrue(all(f.severity == "UNSYNC" for f in found))
        self.assertFalse(analysis.has("ERROR"), [f.render() for f in analysis.findings])
        self.assertEqual(analysis.exit_code(), 1)

    def test_removed_consumer_is_unsynchronized_not_invalid(self):
        self.init_specs()
        self.edit("contracts/experiment-definition-access.md", ", `monitoring` (labels)", "")
        analysis = self.analysis()
        obsolete = self.found(analysis, "OBSOLETE_ENTRY")
        self.assertEqual([(f.spec, f.subject, f.severity) for f in obsolete], [("05-monitoring", "experiment-definition-access", "UNSYNC")])
        self.assertFalse(analysis.has("ERROR"), [f.render() for f in analysis.findings])
        self.assertEqual(analysis.exit_code(), 1)
        self.assertEqual(self.cli("check", "--require-agreed")[0], 1)

    def test_removed_consumer_does_not_break_other_specs_state_files(self):
        self.init_specs()
        before = {spec: self.read(f".kiro/specs/{spec}/contract-state.json") for spec in SPECS}
        self.edit("contracts/experiment-definition-access.md", ", `monitoring` (labels)", "")
        self.cli("check")
        self.assertEqual(before, {spec: self.read(f".kiro/specs/{spec}/contract-state.json") for spec in SPECS})

    def test_invalid_contract_file_is_not_reported_as_obsolete(self):
        self.init_specs()
        self.edit("contracts/runtime-activity-context.md", "**Status:** Provisional\n", "")
        analysis = self.analysis()
        self.assertEqual(self.found(analysis, "OBSOLETE_ENTRY"), [])
        self.assertEqual(analysis.exit_code(), 2)

    def test_require_agreed_fails_while_provisional(self):
        self.init_specs()
        self.assertEqual(self.cli("check", "--require-agreed")[0], 1)
        code, out, _ = self.cli("check", "--require-agreed")
        self.assertIn("NOT_AGREED", out)

    def test_require_agreed_passes_when_all_tracked_contracts_agreed(self):
        for name in list(CONTRACTS) + ["shared-conventions"]:
            self.edit(f"contracts/{name}.md", "**Status:** Provisional", "**Status:** Agreed (2026-12-20, Maor and Yehli)")
        self.init_specs()
        self.assertEqual(self.cli("check", "--require-agreed")[0], 0)

    def test_check_single_spec_ignores_invalid_state_of_other_specs(self):
        self.init_specs()
        (self.root / ".kiro/specs/05-monitoring/contract-state.json").write_text("{broken", encoding="utf-8")
        self.assertEqual(self.cli("check", "--spec", "03-runtime")[0], 0)
        self.assertEqual(self.cli("check")[0], 2)

    def test_check_single_spec(self):
        self.init_specs()
        self.edit("contracts/ai-interaction-records-access.md", "Body.", "Body changed.")
        self.assertEqual(self.cli("check", "--spec", "01-experiments")[0], 0)
        self.assertEqual(self.cli("check", "--spec", "04-ai-interaction")[0], 1)
        self.assertEqual(self.cli("check", "--spec", "99-missing")[0], 2)

    def test_spec_directory_without_state_file_is_an_error(self):
        (self.root / ".kiro/specs/06-new").mkdir(parents=True)
        code, out, _ = self.cli("check")
        self.assertEqual(code, 2)
        self.assertIn("STATE_FILE_MISSING [06-new]", out)

    def test_no_specs_directory_is_valid(self):
        code, out, _ = self.cli("check")
        self.assertEqual((code, "specs checked: 0" in out), (0, True))

    def test_local_uncommitted_edit_is_detected_without_git(self):
        self.init_specs()
        self.assertFalse((self.root / ".git").exists())
        self.edit(".kiro/steering/product.md", "steering product", "edited locally")
        self.assertEqual(self.cli("check")[0], 1)


class CommandTests(RepoTestCase):
    def test_exit_code_precedence_invalid_over_unsynchronized(self):
        self.init_specs()
        self.edit("contracts/runtime-results-access.md", "Body.", "changed")
        self.assertEqual(self.cli("check")[0], 1)
        self.write("contracts/shared-conventions.md", self.read("contracts/shared-conventions.md").replace("**Owner:** Joint", "**Owner:** Nobody"))
        self.assertEqual(self.cli("check")[0], 2)

    def test_output_is_deterministic_and_sorted(self):
        self.init_specs()
        self.edit("contracts/runtime-results-access.md", "Body.", "changed")
        self.edit(".kiro/steering/tech.md", "steering tech", "changed")
        first = self.cli("check")[1]
        second = self.cli("check")[1]
        self.assertEqual(first, second)
        self.assertNotIn("\r", first)
        lines = first.splitlines()
        self.assertEqual(lines[-2:], ["specs checked: 5", "RESULT: NOT SYNCHRONIZED"])
        expected = [f.render() for f in sorted(self.analysis().findings, key=cs.Finding.sort_key)]
        self.assertEqual(lines[:-2], expected)
        self.assertGreater(len(expected), 2)

    def test_output_line_format(self):
        self.init_specs()
        self.edit("contracts/runtime-results-access.md", "Body.", "changed")
        analysis = self.analysis()
        current = analysis.contracts["runtime-results-access"].hash[:12]
        recorded = self.state("03-runtime")["contracts"]["runtime-results-access"][:12]
        _, out, _ = self.cli("check", "--spec", "03-runtime")
        self.assertIn(f"UNSYNC STALE [03-runtime] runtime-results-access: recorded {recorded} current {current}", out)

    def test_init_refuses_to_overwrite(self):
        self.assertEqual(self.cli("init", "03-runtime", "--modules", "runtime")[0], 0)
        before = self.read(".kiro/specs/03-runtime/contract-state.json")
        code, _, err = self.cli("init", "03-runtime", "--modules", "runtime")
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)
        self.assertEqual(self.read(".kiro/specs/03-runtime/contract-state.json"), before)

    def test_init_rejects_unknown_modules_and_bad_names(self):
        self.assertEqual(self.cli("init", "03-runtime", "--modules", "bogus")[0], 2)
        self.assertEqual(self.cli("init", "Bad_Name", "--modules", "runtime")[0], 2)
        self.assertFalse((self.root / ".kiro/specs").exists())

    def test_init_is_blocked_by_invalid_contracts(self):
        self.edit("contracts/runtime-results-access.md", "**Status:** Provisional\n", "")
        self.assertEqual(self.cli("init", "03-runtime", "--modules", "runtime")[0], 2)

    def test_state_file_format_is_stable(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        raw = self.read(".kiro/specs/03-runtime/contract-state.json")
        self.assertTrue(raw.endswith("}\n"))
        self.assertNotIn("\r", raw)
        keys = [line.split('"')[1] for line in raw.splitlines() if line.startswith('  "')]
        self.assertEqual(keys, ["modules", "contracts", "steering_hash"])
        names = [line.split('"')[1] for line in raw.splitlines() if line.startswith('    "') and '": ' in line]
        self.assertEqual(len(names), 5)
        self.assertEqual(names, sorted(names))

    def test_record_requires_explicit_developer_approval(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        path = ".kiro/specs/03-runtime/contract-state.json"
        before = self.read(path)
        args = self.review_args("03-runtime")
        self.assertEqual(self.cli("record", "03-runtime", *args)[0], 2)  # no --approved-by
        self.assertEqual(self.cli("record", "03-runtime", *args, "--approved-by", "   ")[0], 2)
        self.assertEqual(self.cli("record", "03-runtime", *args, "--approved-by", "Maor\nforged line")[0], 2)
        self.assertEqual(self.read(path), before)

    def test_record_requires_a_target(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        code, _, err = self.cli("record", "03-runtime", "--approved-by", "tester")
        self.assertEqual(code, 2)
        self.assertIn("choose what to record", err)

    def test_record_reports_approver_and_changes(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        code, out, _ = self.record_reviewed("03-runtime")
        self.assertEqual(code, 0)
        self.assertIn("developer approval from: tester", out)
        self.assertIn("contract shared-conventions: null ->", out)
        self.assertIn("steering: null ->", out)

    def test_record_single_contract_changes_only_that_entry(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        self.assertEqual(self.record_reviewed("03-runtime", contracts=["shared-conventions"], steering=False)[0], 0)
        data = self.state("03-runtime")
        self.assertEqual(data["contracts"]["shared-conventions"], self.contract_hash("shared-conventions"))
        self.assertIsNone(data["steering_hash"])
        self.assertTrue(all(v is None for k, v in data["contracts"].items() if k != "shared-conventions"))

    def test_record_steering_only(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        self.assertEqual(self.record_reviewed("03-runtime", contracts=[])[0], 0)
        data = self.state("03-runtime")
        self.assertEqual(data["steering_hash"], self.steering_hash())
        self.assertTrue(all(v is None for v in data["contracts"].values()))

    def test_record_rejects_untracked_contract(self):
        self.cli("init", "01-experiments", "--modules", "experiments")
        path = ".kiro/specs/01-experiments/contract-state.json"
        before = self.read(path)
        hashed = self.contract_hash("runtime-results-access")
        code, _, err = self.cli("record", "01-experiments", "--contract", f"runtime-results-access={hashed}", "--approved-by", "tester")
        self.assertEqual(code, 2)
        self.assertIn("not tracked", err)
        self.assertEqual(self.read(path), before)

    def test_record_refuses_when_metadata_is_invalid_and_leaves_file_unchanged(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        path = ".kiro/specs/03-runtime/contract-state.json"
        args = self.review_args("03-runtime")
        before = self.read(path)
        self.edit("contracts/runtime-results-access.md", "**Status:** Provisional\n", "")
        self.assertEqual(self.cli("record", "03-runtime", *args, "--approved-by", "tester")[0], 2)
        self.assertEqual(self.read(path), before)

    def test_record_refuses_when_this_specs_state_is_invalid(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        args = self.review_args("03-runtime")
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        path.write_text("{not json", encoding="utf-8")
        code, out, _ = self.cli("record", "03-runtime", *args, "--approved-by", "tester")
        self.assertEqual(code, 2)
        self.assertIn("STATE_INVALID", out)
        self.assertEqual(path.read_text(encoding="utf-8"), "{not json")

    def test_record_unknown_spec(self):
        self.assertEqual(self.cli("record", "99-none", "--steering", "a" * 64, "--approved-by", "tester")[0], 2)

    def test_record_leaves_no_temporary_files(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        self.record_reviewed("03-runtime")
        self.assertEqual([p.name for p in (self.root / ".kiro/specs/03-runtime").iterdir()], ["contract-state.json"])

    def test_record_adds_missing_entry_and_keeps_modules(self):
        self.init_specs()
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        data = self.state("03-runtime")
        del data["contracts"]["runtime-activity-context"]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.record_reviewed("03-runtime", contracts=["runtime-activity-context"], steering=False, manual=True)[0], 0)
        after = self.state("03-runtime")
        self.assertEqual(after["contracts"]["runtime-activity-context"], self.contract_hash("runtime-activity-context"))
        self.assertEqual(after["modules"], ["runtime"])
        self.assertEqual(self.cli("check", "--spec", "03-runtime")[0], 0)


    def test_hash_command_lists_contracts_and_steering(self):
        code, out, _ = self.cli("hash")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines), 7)
        self.assertTrue(lines[-1].startswith("steering "))
        for line in lines:
            self.assertRegex(line.split()[-1], r"^[0-9a-f]{64}$")

    def test_hash_command_reports_errors(self):
        (self.root / "AGENTS.md").unlink()
        code, out, _ = self.cli("hash")
        self.assertEqual(code, 2)
        self.assertIn("MISSING_FILE", out)

    def test_invalid_root_is_an_error_not_a_crash(self):
        code, out, _ = self.cli("check", root=self.root / "does-not-exist")
        self.assertEqual(code, 2)
        self.assertIn("MISSING_FILE", out)

    def test_usage_errors_exit_2(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(cs.main([], out, err), 2)
        self.assertEqual(cs.main(["bogus"], out, err), 2)

    def test_unexpected_exception_exits_3(self):
        original = cs.analyze
        cs.analyze = lambda *a, **k: 1 / 0
        try:
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(cs.main(["check", "--root", str(self.root)], out, err), 3)
            self.assertIn("ZeroDivisionError", err.getvalue())
        finally:
            cs.analyze = original


class RecordBindingTests(RepoTestCase):
    """L2: recording is bound to the exact hashes the developer reviewed."""

    spec = "03-runtime"
    name = "runtime-results-access"

    def setUp(self):
        super().setUp()
        self.init_specs()
        self.path = ".kiro/specs/03-runtime/contract-state.json"
        self.before = self.read(self.path)

    def record(self, *args):
        return self.cli("record", self.spec, *args, "--manual", "test fixture", "--approved-by", "tester")

    def test_contract_edited_after_review_is_refused(self):
        reviewed = self.contract_hash(self.name)
        self.edit(f"contracts/{self.name}.md", "Body.", "Body edited after the review.")
        code, _, err = self.record("--contract", f"{self.name}={reviewed}")
        self.assertEqual(code, 2)
        self.assertIn("changed after the review", err)
        self.assertEqual(self.read(self.path), self.before)

    def test_steering_edited_after_review_is_refused(self):
        reviewed = self.steering_hash()
        self.edit(".kiro/steering/tech.md", "steering tech", "steering tech edited after the review")
        code, _, err = self.record("--steering", reviewed)
        self.assertEqual(code, 2)
        self.assertIn("changed after the review", err)
        self.assertEqual(self.read(self.path), self.before)

    def test_one_stale_hash_blocks_the_whole_write(self):
        reviewed = self.contract_hash(self.name)
        self.edit(f"contracts/{self.name}.md", "Body.", "Body edited.")
        other = self.contract_hash("runtime-activity-context")
        self.edit("contracts/runtime-activity-context.md", "Body.", "Body edited too.")
        fresh = self.contract_hash("runtime-activity-context")
        code, _, _ = self.record("--contract", f"{self.name}={self.contract_hash(self.name)}", "--contract", f"runtime-activity-context={other}")
        self.assertEqual(code, 2)
        self.assertEqual(self.read(self.path), self.before)
        self.assertNotEqual(reviewed, self.contract_hash(self.name))
        self.assertNotEqual(other, fresh)

    def test_matching_hash_is_recorded(self):
        self.edit(f"contracts/{self.name}.md", "Body.", "Body edited.")
        self.assertEqual(self.cli("check", "--spec", self.spec)[0], 1)
        code, _, err = self.record("--contract", f"{self.name}={self.contract_hash(self.name)}")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.state(self.spec)["contracts"][self.name], self.contract_hash(self.name))

    def test_all_flag_no_longer_exists(self):
        code, _, _ = self.record("--all")
        self.assertEqual(code, 2)
        self.assertEqual(self.read(self.path), self.before)

    def test_short_or_malformed_hashes_are_rejected(self):
        for value in (self.contract_hash(self.name)[:12], "G" * 64, "", self.contract_hash(self.name).upper()):
            with self.subTest(value=value):
                self.assertEqual(self.record("--contract", f"{self.name}={value}")[0], 2)
        self.assertEqual(self.record("--contract", self.name)[0], 2)  # no =HASH
        self.assertEqual(self.record("--steering", "abc")[0], 2)
        self.assertEqual(self.read(self.path), self.before)

    def test_duplicate_contract_argument_is_rejected(self):
        h = self.contract_hash(self.name)
        self.assertEqual(self.record("--contract", f"{self.name}={h}", "--contract", f"{self.name}={h}")[0], 2)
        self.assertEqual(self.read(self.path), self.before)

    def test_unknown_contract_name_is_rejected(self):
        code, _, err = self.record("--contract", f"no-such-contract={'a' * 64}")
        self.assertEqual(code, 2)
        self.assertIn("not tracked", err)

    def test_recording_never_touches_other_specs(self):
        others = {s: self.read(f".kiro/specs/{s}/contract-state.json") for s in SPECS if s != self.spec}
        self.edit(f"contracts/{self.name}.md", "Body.", "Body edited.")
        self.assertEqual(self.record("--contract", f"{self.name}={self.contract_hash(self.name)}")[0], 0)
        self.assertEqual(others, {s: self.read(f".kiro/specs/{s}/contract-state.json") for s in others})


class ObsoleteEntryTests(RepoTestCase):
    """M1: obsolete entries are removed through a reviewed, approved record."""

    def setUp(self):
        super().setUp()
        self.init_specs()
        self.edit("contracts/experiment-definition-access.md", ", `monitoring` (labels)", "")
        self.path = ".kiro/specs/05-monitoring/contract-state.json"

    def remove(self, *names, spec="05-monitoring", extra=()):
        args = []
        for name in names:
            args += ["--remove-obsolete", name]
        return self.cli("record", spec, *args, *extra, "--manual", "test fixture", "--approved-by", "tester")

    def test_obsolete_entry_is_removed_with_approval(self):
        self.assertEqual(self.cli("check", "--spec", "05-monitoring")[0], 1)
        code, out, err = self.remove("experiment-definition-access")
        self.assertEqual(code, 0, err)
        self.assertIn("removed obsolete entry", out)
        self.assertNotIn("experiment-definition-access", self.state("05-monitoring")["contracts"])
        self.assertEqual(self.cli("check", "--spec", "05-monitoring")[0], 0)

    def test_removal_requires_approval(self):
        before = self.read(self.path)
        self.assertEqual(self.cli("record", "05-monitoring", "--remove-obsolete", "experiment-definition-access")[0], 2)
        self.assertEqual(self.read(self.path), before)

    def test_tracked_contract_cannot_be_removed(self):
        before = self.read(self.path)
        code, _, err = self.remove("runtime-results-access")
        self.assertEqual(code, 2)
        self.assertIn("not an obsolete entry", err)
        self.assertEqual(self.read(self.path), before)

    def test_entry_that_does_not_exist_cannot_be_removed(self):
        self.assertEqual(self.remove("never-existed")[0], 2)

    def test_deleted_contract_entry_is_removed(self):
        (self.root / "contracts/runtime-results-access.md").unlink()
        self.assertEqual(self.remove("runtime-results-access", spec="03-runtime")[0], 0)
        self.assertNotIn("runtime-results-access", self.state("03-runtime")["contracts"])
        analysis = self.analysis()
        self.assertEqual(self.found(analysis, "OBSOLETE_ENTRY", spec="03-runtime"), [])
        self.assertFalse(analysis.has("ERROR"))

    def test_removal_and_recording_in_one_reviewed_command(self):
        self.edit("contracts/runtime-results-access.md", "Body.", "Body edited.")
        args = self.review_args("05-monitoring", contracts=["runtime-results-access"], steering=False, remove_obsolete=["experiment-definition-access"])
        self.assertEqual(self.cli("record", "05-monitoring", *args, "--manual", "test fixture", "--approved-by", "tester")[0], 0)
        self.assertEqual(self.cli("check", "--spec", "05-monitoring")[0], 0)

    def test_failed_removal_leaves_everything_unchanged(self):
        before = self.read(self.path)
        code, _, _ = self.remove("experiment-definition-access", "runtime-results-access")
        self.assertEqual(code, 2)
        self.assertEqual(self.read(self.path), before)

    def test_removal_does_not_touch_other_entries_or_modules(self):
        before = self.state("05-monitoring")
        self.remove("experiment-definition-access")
        after = self.state("05-monitoring")
        self.assertEqual(after.pop("reviewed")["via"], "manual")
        before.pop("reviewed", None)
        del before["contracts"]["experiment-definition-access"]
        self.assertEqual(after, before)


class SharedConventionsRoleTests(RepoTestCase):
    """M2: Joint / all modules is reserved for shared-conventions, which must use it."""

    shared = "contracts/shared-conventions.md"

    def test_shared_conventions_cannot_be_demoted(self):
        self.edit(self.shared, "**Owner:** Joint", "**Owner:** `runtime`")
        self.edit(self.shared, "**Consumers:** all modules", "**Consumers:** `monitoring`")
        analysis = self.analysis()
        self.assertTrue(self.found(analysis, "HEADER_INVALID", subject="shared-conventions"))
        self.assertEqual(analysis.exit_code(), 2)

    def test_other_contract_cannot_be_joint(self):
        self.edit("contracts/runtime-results-access.md", "**Owner:** `runtime`", "**Owner:** Joint")
        self.edit("contracts/runtime-results-access.md", "**Consumers:** `monitoring`", "**Consumers:** all modules")
        analysis = self.analysis()
        found = self.found(analysis, "HEADER_INVALID", subject="runtime-results-access")
        self.assertTrue(any("only shared-conventions" in f.detail for f in found))
        self.assertNotIn("runtime-results-access", analysis.contracts)
        self.assertEqual(analysis.exit_code(), 2)

    def test_shared_conventions_is_tracked_by_every_spec(self):
        contracts = self.analysis(with_specs=False).contracts
        for spec, modules in SPECS.items():
            self.assertIn("shared-conventions", cs.derive_tracked(modules, contracts), spec)

    def test_real_shared_conventions_satisfies_the_rule(self):
        analysis = cs.analyze(REAL_ROOT, with_specs=False)
        self.assertEqual(analysis.contracts["shared-conventions"].owner, cs.JOINT)
        self.assertIsNone(analysis.contracts["shared-conventions"].consumers)


class IoFailureTests(RepoTestCase):
    """M3: I/O problems are exit 2 with a message, never a traceback and exit 3."""

    def assert_io_exit(self, *argv):
        code, out, err = self.cli(*argv)
        self.assertEqual(code, 2, err)
        self.assertIn("I/O problem", err)
        self.assertNotIn("Traceback", err)

    def test_init_when_specs_path_is_a_file(self):
        (self.root / ".kiro/specs").write_text("not a directory")
        self.assert_io_exit("init", "03-runtime", "--modules", "runtime")

    def test_record_when_replace_fails_leaves_state_and_no_temp_file(self):
        self.cli("init", "03-runtime", "--modules", "runtime")
        directory = self.root / ".kiro/specs/03-runtime"
        before = (directory / "contract-state.json").read_bytes()
        args = self.review_args("03-runtime")
        original = cs.os.replace

        def denied(*a, **k):
            raise PermissionError(13, "Access denied")

        cs.os.replace = denied
        try:
            self.assert_io_exit("record", "03-runtime", *args, "--approved-by", "tester")
        finally:
            cs.os.replace = original
        self.assertEqual((directory / "contract-state.json").read_bytes(), before)
        self.assertEqual([p.name for p in directory.iterdir()], ["contract-state.json"])

    def test_init_when_link_fails_leaves_no_temp_file(self):
        original = cs.os.link

        def denied(*a, **k):
            raise PermissionError(13, "Access denied")

        cs.os.link = denied
        try:
            self.assert_io_exit("init", "03-runtime", "--modules", "runtime")
        finally:
            cs.os.link = original
        self.assertEqual(list((self.root / ".kiro/specs/03-runtime").iterdir()), [])

    def test_unreadable_contract_directory_entry_is_an_error_not_a_crash(self):
        (self.root / "contracts/folder.md").mkdir()
        code, out, _ = self.cli("check")
        self.assertEqual(code, 2)
        self.assertIn("FILE_UNREADABLE", out)

    def test_internal_errors_still_exit_3(self):
        original = cs.analyze
        cs.analyze = lambda *a, **k: 1 / 0
        try:
            self.assertEqual(self.cli("check")[0], 3)
        finally:
            cs.analyze = original


class InitExclusiveTests(RepoTestCase):
    """L1: init never replaces an existing state file, even when it loses a race."""

    def test_write_state_exclusive_refuses_existing_file(self):
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        path.parent.mkdir(parents=True)
        path.write_text("precious", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            cs.write_state(path, cs.State("03-runtime", ["runtime"], {}, None), exclusive=True)
        self.assertEqual(path.read_text(encoding="utf-8"), "precious")
        self.assertEqual([p.name for p in path.parent.iterdir()], ["contract-state.json"])

    def test_init_that_loses_a_race_does_not_overwrite(self):
        path = self.root / ".kiro/specs/03-runtime/contract-state.json"
        path.parent.mkdir(parents=True)
        path.write_text("created by the other init", encoding="utf-8")
        original = cs.Path.exists
        cs.Path.exists = lambda self_: False if self_ == path else original(self_)  # the early check sees no file
        try:
            code, _, err = self.cli("init", "03-runtime", "--modules", "runtime")
        finally:
            cs.Path.exists = original
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)
        self.assertEqual(path.read_text(encoding="utf-8"), "created by the other init")
        self.assertEqual([p.name for p in path.parent.iterdir()], ["contract-state.json"])

    def test_exclusive_write_creates_a_complete_file(self):
        self.assertEqual(self.cli("init", "03-runtime", "--modules", "runtime")[0], 0)
        self.assertEqual(self.state("03-runtime")["modules"], ["runtime"])


class MarkdownExtensionTests(RepoTestCase):
    """L7: the set of hashed files does not depend on the operating system's case rules."""

    def test_uppercase_extension_in_steering_is_an_error(self):
        self.write(".kiro/steering/extra.MD", "x\n")
        analysis = self.analysis(with_specs=False)
        self.assertTrue(self.found(analysis, "MD_EXTENSION_INVALID", subject=".kiro/steering/extra.MD"))
        self.assertEqual(analysis.exit_code(), 2)

    def test_uppercase_extension_in_contracts_is_an_error(self):
        self.write("contracts/extra.Md", contract_text("runtime", "`monitoring`"))
        analysis = self.analysis(with_specs=False)
        self.assertTrue(self.found(analysis, "MD_EXTENSION_INVALID", subject="contracts/extra.Md"))
        self.assertNotIn("extra", analysis.contracts)

    def test_wrong_case_file_does_not_change_the_hash(self):
        before = self.steering_hash()
        self.write(".kiro/steering/extra.MD", "x\n")
        self.assertEqual(self.steering_hash(), before)

    def test_other_extensions_and_nested_files_are_ignored(self):
        before = self.steering_hash()
        self.write(".kiro/steering/notes.txt", "x\n")
        self.write(".kiro/steering/sub/nested.md", "x\n")
        self.write("contracts/notes.txt", "x\n")
        analysis = self.analysis(with_specs=False)
        self.assertEqual(analysis.steering_hash, before)
        self.assertEqual(analysis.exit_code(), 0)

    def test_directory_named_like_steering_file_is_ignored(self):
        before = self.steering_hash()
        (self.root / ".kiro/steering/folder.md").mkdir()
        self.assertEqual(self.steering_hash(), before)

    def test_swapping_content_between_two_steering_files_changes_the_hash(self):
        before = self.steering_hash()
        a, b = ".kiro/steering/product.md", ".kiro/steering/tech.md"
        text_a, text_b = self.read(a), self.read(b)
        self.write(a, text_b)
        self.write(b, text_a)
        self.assertNotEqual(self.steering_hash(), before)


class CommandLineProcessTests(RepoTestCase):
    """The real entry point: argument parsing, UTF-8 output and exit codes through a subprocess."""

    def run_script(self, *args):
        import subprocess

        return subprocess.run(
            [sys.executable, "-B", str(REAL_ROOT / "scripts" / "contract_sync.py"), *args],
            capture_output=True,
            timeout=60,
        )

    def test_check_exit_code_and_output_encoding(self):
        done = self.run_script("check", "--root", str(self.root))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(b"RESULT: OK\n", done.stdout)
        self.assertNotIn(b"\r", done.stdout)

    def test_hash_prints_full_hashes(self):
        done = self.run_script("hash", "--root", str(self.root))
        self.assertEqual(done.returncode, 0)
        for line in done.stdout.decode("utf-8").splitlines():
            self.assertRegex(line.split()[-1], r"^[0-9a-f]{64}$")

    def test_usage_error_exit_code(self):
        self.assertEqual(self.run_script("record", "x", "--root", str(self.root)).returncode, 2)

    def test_io_problem_exit_code(self):
        (self.root / ".kiro/specs").write_text("not a directory")
        done = self.run_script("init", "03-runtime", "--modules", "runtime", "--root", str(self.root))
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertNotIn(b"Traceback", done.stderr)

    def test_unsynchronized_exit_code(self):
        self.assertEqual(self.cli("init", "03-runtime", "--modules", "runtime")[0], 0)
        self.assertEqual(self.run_script("check", "--root", str(self.root)).returncode, 1)

class StructureTests(unittest.TestCase):
    def test_script_has_only_standard_library_imports(self):
        import ast

        source = (REAL_ROOT / "scripts" / "contract_sync.py").read_text(encoding="utf-8")
        imported = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.add(node.module.split(".")[0])
        imported.discard("__future__")
        local = {"contract_git"}  # optional helper that stores Git baselines; the core works without it
        stdlib = set(sys.stdlib_module_names)
        self.assertTrue(imported - local <= stdlib, imported - local - stdlib)
        self.assertTrue({"socket", "urllib", "http", "ftplib", "smtplib"}.isdisjoint(imported), "no network access")
        self.assertNotIn('["git"', source, "the core never runs Git itself; contract_git does")


if __name__ == "__main__":
    unittest.main()
