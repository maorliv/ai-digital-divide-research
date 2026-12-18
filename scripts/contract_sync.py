#!/usr/bin/env python3
"""Deterministic contract and spec synchronization check.

Standard library only. No Git, network or AI dependency. It reads the working
tree, so uncommitted local edits and changes brought in by a Git pull are
detected the same way. See contracts/README.md for the rules this implements.

Commands:
  check    validate metadata and report which specs are out of sync (read-only)
  init     create contract-state.json for a new spec (all entries null)
  record   record hashes into a spec after the author's review. Each hash must be
           given in full (NAME=HASH) and must still match the file; obsolete entries
           are removed with --remove-obsolete. Requires --approved-by
  hash     print the current contract and steering hashes

Exit codes: 0 valid and synchronized, 1 valid but not synchronized,
2 invalid metadata, I/O problem or usage error, 3 internal error.
"""

from __future__ import annotations

import argparse
import datetime
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

DEFAULT_ROOT = Path(__file__).resolve().parent.parent

JOINT = "Joint"
STATE_FILE = "contract-state.json"
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MODULE_TOKEN = r"`[a-z_]+`"

# Files that must exist. Their absence is an error.
MANDATORY_FILES = (
    "AGENTS.md",
    "docs/release-scope.md",
    "contracts/README.md",
    "contracts/shared-conventions.md",
    ".kiro/steering/product.md",
    ".kiro/steering/research-guardrails.md",
    ".kiro/steering/tech.md",
    ".kiro/steering/structure.md",
    ".kiro/steering/development-workflow.md",
    ".kiro/steering/ui-ux-guidelines.md",
)

# The steering hash covers every steering file plus these.
STEERING_DIR = ".kiro/steering"
STEERING_EXTRA_FILES = ("AGENTS.md", "docs/release-scope.md", "contracts/README.md")

SHARED_NAME = "shared-conventions"
SHARED_CONVENTIONS = f"contracts/{SHARED_NAME}.md"
SEVERITY_ORDER = {"ERROR": 0, "UNSYNC": 1, "NOTE": 2}

REVIEW_FILE = "impact-review.md"
LOCAL_CONFIG = ".kiro/settings/contract-sync.local.json"  # untracked: owned specs and hook markers
BLOB_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
VIA_VALUES = ("initial", "review", "manual")
REVIEW_HEADER_RE = re.compile(r"^<!-- contract-sync (\{.*\}) -->$")
SESSION_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


# --------------------------------------------------------------------------
# Findings
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    severity: str  # ERROR (invalid), UNSYNC (not synchronized), NOTE (informational)
    code: str
    detail: str
    spec: str = ""
    subject: str = ""

    def sort_key(self) -> Tuple[int, str, str, str, str]:
        return (SEVERITY_ORDER[self.severity], self.spec, self.code, self.subject, self.detail)

    def render(self) -> str:
        scope = f" [{self.spec}]" if self.spec else ""
        subject = f" {self.subject}:" if self.subject else ""
        return f"{self.severity:<6} {self.code}{scope}{subject} {self.detail}"


def error(findings: List[Finding], code: str, detail: str, spec: str = "", subject: str = "") -> None:
    findings.append(Finding("ERROR", code, detail, spec, subject))


# --------------------------------------------------------------------------
# Normalization and hashing
# --------------------------------------------------------------------------


def split_lines(text: str) -> List[str]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def join_lines(lines: List[str]) -> str:
    return "\n".join(lines) + "\n" if lines else ""


def normalize(data: bytes) -> str:
    """Strict UTF-8, no BOM, LF endings, no trailing spaces/tabs, no trailing blank lines."""
    text = data.decode("utf-8")
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip(" \t") for line in text.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return join_lines(lines)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def short(value: Optional[str]) -> str:
    return "null" if value is None else value[:12]


def read_normalized(root: Path, rel: str, findings: List[Finding]) -> Optional[str]:
    try:
        return normalize((root / rel).read_bytes())
    except UnicodeDecodeError:
        error(findings, "FILE_NOT_UTF8", "file is not valid UTF-8", subject=rel)
    except OSError as exc:
        error(findings, "FILE_UNREADABLE", f"cannot read file ({exc.strerror or exc})", subject=rel)
    return None


def list_markdown(directory: Path, prefix: str, findings: List[Finding], files_only: bool) -> List[str]:
    """Names of *.md files. The match is case-sensitive so every OS sees the same set.

    A file such as UP.MD would be matched by a glob on Windows but not on Linux, so it
    is reported as an error instead of being silently included or skipped.
    """
    names: List[str] = []
    for path in sorted(directory.iterdir(), key=lambda p: p.name):
        if not path.name.lower().endswith(".md") or path.name == ".md":
            continue
        if files_only and not path.is_file():
            continue
        if not path.name.endswith(".md"):
            error(findings, "MD_EXTENSION_INVALID", "extension must be lowercase .md", subject=f"{prefix}/{path.name}")
            continue
        names.append(path.name)
    return names


def compute_steering(root: Path, findings: List[Finding]) -> Tuple[Optional[str], Dict[str, str]]:
    """Aggregate steering hash plus the normalized SHA-256 of each file (to name what changed)."""
    rels: Set[str] = set()
    steering = root / STEERING_DIR
    if steering.is_dir():
        rels.update(f"{STEERING_DIR}/{name}" for name in list_markdown(steering, STEERING_DIR, findings, True))
    rels.update(rel for rel in STEERING_EXTRA_FILES if (root / rel).is_file())
    digest = hashlib.sha256()
    files: Dict[str, str] = {}
    failed = False
    for rel in sorted(rels):
        text = read_normalized(root, rel, findings)
        if text is None:
            failed = True
            continue
        files[rel] = sha256_hex(text.encode("utf-8"))
        digest.update(rel.encode("utf-8") + b"\0" + text.encode("utf-8") + b"\0")
    return (None, {}) if failed else (digest.hexdigest(), files)


def compute_steering_hash(root: Path, findings: List[Finding]) -> Optional[str]:
    return compute_steering(root, findings)[0]


# --------------------------------------------------------------------------
# Dependency rules (parsed from shared-conventions.md, item 7)
# --------------------------------------------------------------------------


def load_rules(root: Path, findings: List[Finding]) -> Optional[Set[Tuple[str, str]]]:
    """Return allowed (consumer, owner) pairs, or None when the list is unusable."""
    if not (root / SHARED_CONVENTIONS).is_file():
        return None  # the missing mandatory file is reported separately
    text = read_normalized(root, SHARED_CONVENTIONS, findings)
    if text is None:
        return None
    lines = split_lines(text)
    subject = "shared-conventions"
    start = next(
        (i for i, line in enumerate(lines) if re.match(r"^\d+\.\s+\*\*Allowed dependency directions", line)),
        None,
    )
    if start is None:
        error(findings, "DEPENDENCY_LIST_INVALID", "allowed dependency directions item not found", subject=subject)
        return None
    items: List[str] = []
    for line in lines[start + 1 :]:
        match = re.match(r"^\s+-\s+(.*)$", line)
        if not match:
            break
        items.append(match.group(1))
    if not items:
        error(findings, "DEPENDENCY_LIST_INVALID", "allowed dependency list is empty", subject=subject)
        return None
    edges: Set[Tuple[str, str]] = set()
    ok = True
    for item in items:
        match = re.fullmatch(rf"({MODULE_TOKEN}) to (.+)", item)
        targets = match.group(2) if match else ""
        if not match or not re.fullmatch(rf"{MODULE_TOKEN}(?:(?:, | and ){MODULE_TOKEN})*", targets):
            error(findings, "DEPENDENCY_LIST_INVALID", f"cannot parse list item: {item}", subject=subject)
            ok = False
            continue
        consumer = match.group(1).strip("`")
        for owner in re.findall(r"`([a-z_]+)`", targets):
            if owner == consumer:
                error(findings, "DEPENDENCY_LIST_INVALID", f"module depends on itself: {consumer}", subject=subject)
                ok = False
            edges.add((consumer, owner))
    if ok and _has_cycle(edges):
        error(findings, "DEPENDENCY_LIST_INVALID", "allowed dependencies contain a cycle", subject=subject)
        ok = False
    return edges if ok else None


def _has_cycle(edges: Set[Tuple[str, str]]) -> bool:
    graph: Dict[str, List[str]] = {}
    for consumer, owner in sorted(edges):
        graph.setdefault(consumer, []).append(owner)
        graph.setdefault(owner, [])
    state: Dict[str, int] = {}  # 1 visiting, 2 done

    def visit(node: str) -> bool:
        state[node] = 1
        for nxt in graph[node]:
            if state.get(nxt) == 1 or (state.get(nxt) is None and visit(nxt)):
                return True
        state[node] = 2
        return False

    return any(state.get(n) is None and visit(n) for n in sorted(graph))


# --------------------------------------------------------------------------
# Contracts
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Contract:
    name: str
    status: str  # "Provisional" or "Agreed"
    owner: str  # module name or JOINT
    consumers: Optional[Tuple[str, ...]]  # None means "all modules"
    hash: str


def parse_contract(
    name: str,
    text: str,
    known: Optional[Set[str]],
    edges: Optional[Set[Tuple[str, str]]],
    findings: List[Finding],
) -> Optional[Contract]:
    lines = split_lines(text)
    header_end = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    header = lines[:header_end]
    problems: List[str] = []
    values: Dict[str, str] = {}
    status_index = -1
    for key in ("Status", "Owner", "Consumers"):
        prefix = f"**{key}:**"
        indexes = [i for i, line in enumerate(header) if line.startswith(prefix)]
        if len(indexes) != 1:
            problems.append(f"header must contain exactly one '{prefix}' line (found {len(indexes)})")
            continue
        values[key] = header[indexes[0]][len(prefix) :].strip()
        if key == "Status":
            status_index = indexes[0]

    status = ""
    if "Status" in values:
        match = re.fullmatch(r"Provisional|Agreed \((\d{4}-\d{2}-\d{2}), (.+)\)", values["Status"])
        if not match:
            problems.append("Status must be 'Provisional' or 'Agreed (YYYY-MM-DD, approvers)'")
        else:
            status = "Provisional" if values["Status"] == "Provisional" else "Agreed"
            if status == "Agreed":
                try:
                    datetime.date.fromisoformat(match.group(1))
                except ValueError:
                    problems.append(f"Status has an invalid date: {match.group(1)}")
                if not match.group(2).strip():
                    problems.append("Status has no approvers")

    owner = ""
    if "Owner" in values:
        raw = values["Owner"]
        if raw == JOINT:
            owner = JOINT
        elif re.fullmatch(MODULE_TOKEN, raw):
            owner = raw.strip("`")
            if known is not None and owner not in known:
                problems.append(f"unknown owner module: {owner}")
        else:
            problems.append("Owner must be one backticked module or 'Joint'")

    consumers: Optional[Tuple[str, ...]] = ()
    consumers_ok = False
    if "Consumers" in values:
        raw = values["Consumers"]
        if raw == "all modules":
            consumers, consumers_ok = None, True
        else:
            # Parenthetical purposes are for readers only; remove them before parsing.
            stripped = re.sub(r"\([^()]*\)", "", raw)
            if re.fullmatch(rf"\s*{MODULE_TOKEN}(?:\s*,\s*{MODULE_TOKEN})*\s*", stripped):
                names = re.findall(r"`([a-z_]+)`", stripped)
                if len(set(names)) != len(names):
                    problems.append("duplicate consumer modules")
                else:
                    consumers, consumers_ok = tuple(names), True
                    for consumer in names:
                        if known is not None and consumer not in known:
                            problems.append(f"unknown consumer module: {consumer}")
                        if consumer == owner:
                            problems.append(f"consumer is the owner: {consumer}")
            else:
                problems.append("Consumers must be 'all modules' or backticked modules separated by commas")

    if owner and consumers_ok:
        if (owner == JOINT) != (consumers is None):
            problems.append("Owner 'Joint' and Consumers 'all modules' must be used together")
        elif name == SHARED_NAME and owner != JOINT:
            problems.append(f"{SHARED_NAME} must have Owner 'Joint' and Consumers 'all modules'")
        elif name != SHARED_NAME and owner == JOINT:
            problems.append(f"only {SHARED_NAME} may use Owner 'Joint' and Consumers 'all modules'")
        elif owner != JOINT and consumers is not None and edges is not None:
            for consumer in consumers:
                if (consumer, owner) not in edges:
                    error(
                        findings,
                        "CONTRACT_DEPENDENCY_NOT_ALLOWED",
                        f"{consumer} -> {owner} is not in the allowed dependency directions",
                        subject=name,
                    )

    for problem in problems:
        error(findings, "HEADER_INVALID", problem, subject=name)
    if problems or status_index < 0 or not owner or not status or not consumers_ok:
        return None
    hashed = join_lines(lines[:status_index] + lines[status_index + 1 :])
    return Contract(name, status, owner, consumers, sha256_hex(hashed.encode("utf-8")))


def load_contracts(
    root: Path,
    known: Optional[Set[str]],
    edges: Optional[Set[Tuple[str, str]]],
    findings: List[Finding],
) -> Tuple[Dict[str, Contract], Set[str]]:
    contracts: Dict[str, Contract] = {}
    all_names: Set[str] = set()
    directory = root / "contracts"
    if not directory.is_dir():
        return contracts, all_names
    for file_name in list_markdown(directory, "contracts", findings, False):
        if file_name == "README.md":
            continue
        path = directory / file_name
        name = path.stem
        all_names.add(name)
        if not KEBAB_RE.fullmatch(name):
            error(findings, "CONTRACT_NAME_INVALID", "file name must be kebab-case", subject=path.name)
            continue
        text = read_normalized(root, f"contracts/{path.name}", findings)
        if text is None:
            continue
        contract = parse_contract(name, text, known, edges, findings)
        if contract is not None:
            contracts[name] = contract
    return contracts, all_names


def derive_tracked(modules: List[str], contracts: Dict[str, Contract]) -> List[str]:
    """Contracts a spec tracks: its modules own them or consume them."""
    mods = set(modules)
    return [
        name
        for name, contract in sorted(contracts.items())
        if contract.consumers is None or contract.owner in mods or mods & set(contract.consumers)
    ]


# --------------------------------------------------------------------------
# Spec state files
# --------------------------------------------------------------------------


@dataclass
class State:
    spec: str
    modules: List[str]
    contracts: Dict[str, Optional[str]]
    steering_hash: Optional[str]
    reviewed: Dict[str, object] = field(default_factory=dict)


def _no_duplicate_keys(pairs: List[Tuple[str, object]]) -> Dict[str, object]:
    result: Dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key '{key}'")
        result[key] = value
    return result


def _is_hash_or_null(value: object) -> bool:
    return value is None or (isinstance(value, str) and bool(HASH_RE.fullmatch(value)))


def _reviewed_problems(value: object) -> List[str]:
    """Validate the optional 'reviewed' block: per-file steering hashes, how the last record happened."""
    if not isinstance(value, dict):
        return ["'reviewed' must be an object"]
    problems = [f"unknown key 'reviewed.{key}'" for key in sorted(set(value) - {"steering_files", "via", "note", "blobs"})]
    for key, pattern in (("steering_files", HASH_RE), ("blobs", BLOB_RE)):
        if key in value:
            block = value[key]
            if not isinstance(block, dict) or not all(
                isinstance(k, str) and k and not any(ord(c) < 32 for c in k) and isinstance(v, str) and pattern.fullmatch(v)
                for k, v in block.items()
            ):
                problems.append(f"'reviewed.{key}' must map file paths to valid hashes")
    if "via" in value and value["via"] not in VIA_VALUES:
        problems.append("'reviewed.via' must be initial, review or manual")
    if "note" in value:
        note = value["note"]
        if not (isinstance(note, str) and 0 < len(note) <= 200 and not any(ord(c) < 32 for c in note)):
            problems.append("'reviewed.note' must be a single line of at most 200 characters")
    return problems


def load_state(spec_dir: Path, known: Optional[Set[str]], findings: List[Finding]) -> Optional[State]:
    spec = spec_dir.name
    path = spec_dir / STATE_FILE
    if not path.is_file():
        error(findings, "STATE_FILE_MISSING", f"{STATE_FILE} is missing", spec=spec)
        return None
    try:
        data = json.loads(path.read_bytes().decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except UnicodeDecodeError:
        error(findings, "STATE_INVALID", "file is not valid UTF-8", spec=spec)
        return None
    except (ValueError, OSError) as exc:
        error(findings, "STATE_INVALID", f"cannot parse JSON: {exc}", spec=spec)
        return None

    problems: List[str] = []
    if not isinstance(data, dict):
        problems.append("top level must be a JSON object")
    else:
        expected = {"modules", "contracts", "steering_hash"}
        for key in sorted(expected - set(data)):
            problems.append(f"missing key '{key}'")
        for key in sorted(set(data) - expected - {"reviewed"}):
            problems.append(f"unknown key '{key}'")
        if "reviewed" in data:
            problems.extend(_reviewed_problems(data["reviewed"]))
        modules = data.get("modules")
        if "modules" in data:
            if not isinstance(modules, list) or not modules or not all(isinstance(m, str) for m in modules):
                problems.append("'modules' must be a non-empty list of strings")
            else:
                if len(set(modules)) != len(modules):
                    problems.append("'modules' contains duplicates")
                for module in modules:
                    if known is not None and module not in known:
                        problems.append(f"unknown module '{module}'")
        entries = data.get("contracts")
        if "contracts" in data:
            if not isinstance(entries, dict):
                problems.append("'contracts' must be an object")
            else:
                for key, value in entries.items():
                    if not _is_hash_or_null(value):
                        problems.append(f"contract '{key}' must be null or a 64-character lowercase hex hash")
        if "steering_hash" in data and not _is_hash_or_null(data["steering_hash"]):
            problems.append("'steering_hash' must be null or a 64-character lowercase hex hash")
    if problems:
        for problem in problems:
            error(findings, "STATE_INVALID", problem, spec=spec)
        return None
    return State(spec, list(data["modules"]), dict(data["contracts"]), data["steering_hash"], dict(data.get("reviewed") or {}))


def write_state(path: Path, state: State, exclusive: bool = False) -> None:
    """Write the state file atomically. With exclusive=True an existing file is never replaced."""
    payload: Dict[str, object] = {
        "modules": state.modules,
        "contracts": dict(sorted(state.contracts.items())),
        "steering_hash": state.steering_hash,
    }
    if state.reviewed:
        reviewed = state.reviewed
        payload["reviewed"] = {
            key: (dict(sorted(reviewed[key].items())) if isinstance(reviewed[key], dict) else reviewed[key])
            for key in ("steering_files", "blobs", "via", "note")
            if key in reviewed
        }
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    atomic_write(path, text.encode("utf-8"), exclusive)


def atomic_write(path: Path, data: bytes, exclusive: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile("wb", dir=path.parent, prefix=".tmp-", suffix=".tmp", delete=False)
    try:
        with handle:
            handle.write(data)
        if exclusive:
            os.link(handle.name, path)  # atomic; raises FileExistsError when the target exists
            os.unlink(handle.name)
        else:
            os.replace(handle.name, path)
    except BaseException:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise


def obsolete_entries(state: State, tracked: List[str]) -> List[str]:
    """Entries in a spec's state file for contracts it no longer tracks."""
    return sorted(key for key in state.contracts if key not in tracked)


@dataclass(frozen=True)
class Change:
    """One pending difference between what a spec last reviewed and what exists now."""

    kind: str  # "contract" or "steering"
    id: str  # contract name, steering file path, or "*" when the files are unknown
    old: str  # recorded hash, or "none" when the spec has no entry
    new: str  # current hash, or "absent"

    def line(self) -> str:
        return f"{self.kind}|{self.id}|{self.old}|{self.new}"


def never_reviewed(state: State) -> bool:
    return state.steering_hash is None and all(value is None for value in state.contracts.values())


def spec_changes(
    state: State,
    contracts: Dict[str, Contract],
    steering_hash: Optional[str],
    steering_files: Dict[str, str],
) -> List[Change]:
    """Pending changes that need impact analysis. Null entries are an initial review, not a change."""
    if never_reviewed(state):
        return []
    tracked = derive_tracked(state.modules, contracts)
    changes: List[Change] = []
    for name in tracked:
        recorded, current = state.contracts.get(name, "none"), contracts[name].hash
        if name not in state.contracts:
            changes.append(Change("contract", name, "none", current))
        elif recorded is not None and recorded != current:
            changes.append(Change("contract", name, recorded, current))
    for name in obsolete_entries(state, tracked):
        if state.contracts[name] is not None:
            changes.append(Change("contract", name, state.contracts[name] or "none", "absent"))
    if state.steering_hash is not None and steering_hash is not None and state.steering_hash != steering_hash:
        recorded_files = state.reviewed.get("steering_files")
        found: List[Change] = []
        if isinstance(recorded_files, dict):
            for path in sorted(set(recorded_files) | set(steering_files)):
                old, new = recorded_files.get(path, "none"), steering_files.get(path, "absent")
                if old != new:
                    found.append(Change("steering", path, old, new))
        changes.extend(found or [Change("steering", "*", state.steering_hash, steering_hash)])
    return sorted(changes, key=lambda c: (c.kind, c.id))


def trigger_set(changes: List[Change]) -> Optional[str]:
    """One hash identifying exactly this set of pending changes. None when nothing is pending."""
    if not changes:
        return None
    return sha256_hex(("\n".join(sorted(c.line() for c in changes)) + "\n").encode("utf-8"))


@dataclass
class Review:
    spec: str
    status: str  # "draft" (analysis incomplete) or "complete"
    trigger_set: str
    changes: List[str]
    body: str


def parse_review(text: str, spec: str) -> Optional[Review]:
    first, _, body = text.partition("\n")
    match = REVIEW_HEADER_RE.match(first.strip())
    if not match:
        return None
    try:
        data = json.loads(match.group(1))
    except ValueError:
        return None
    if (
        not isinstance(data, dict)
        or data.get("spec") != spec
        or data.get("status") not in ("draft", "complete")
        or not (isinstance(data.get("trigger_set"), str) and HASH_RE.fullmatch(data["trigger_set"]))
        or not (isinstance(data.get("changes"), list) and all(isinstance(x, str) for x in data["changes"]))
    ):
        return None
    return Review(spec, data["status"], data["trigger_set"], list(data["changes"]), body)


def read_review(spec_dir: Path) -> Optional[Review]:
    """The spec's impact review, or None when absent or its script-written header is not valid."""
    try:
        text = (spec_dir / REVIEW_FILE).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return parse_review(text.replace("\r\n", "\n"), spec_dir.name)


def render_review(spec: str, status: str, trigger: str, changes: List[Change], body: str) -> str:
    header = {"spec": spec, "status": status, "trigger_set": trigger, "changes": [c.line() for c in changes]}
    return "<!-- contract-sync " + json.dumps(header, ensure_ascii=False, separators=(",", ":")) + " -->\n" + body


def evaluate_spec(
    state: State,
    contracts: Dict[str, Contract],
    all_names: Set[str],
    steering_hash: Optional[str],
    require_agreed: bool,
    findings: List[Finding],
    steering_files: Optional[Dict[str, str]] = None,
) -> None:
    spec = state.spec
    tracked = derive_tracked(state.modules, contracts)
    for key in obsolete_entries(state, tracked):
        # Not invalid metadata: a contract change (deleted, or a consumer removed) must not
        # break another spec's file. The spec lead removes the entry with `record --remove-obsolete`.
        if key not in all_names:
            detail = "contract no longer exists; entry is obsolete"
        elif key in contracts:
            detail = "contract is no longer tracked by this spec's modules; entry is obsolete"
        else:
            continue  # the contract file is invalid; that is reported as an error elsewhere
        findings.append(Finding("UNSYNC", "OBSOLETE_ENTRY", detail, spec, key))
    for name in tracked:
        contract = contracts[name]
        if name not in state.contracts:
            findings.append(Finding("UNSYNC", "ENTRY_MISSING", "no entry in contract-state.json", spec, name))
        elif state.contracts[name] is None:
            findings.append(Finding("UNSYNC", "UNREVIEWED", "recorded hash is null", spec, name))
        elif state.contracts[name] != contract.hash:
            findings.append(
                Finding(
                    "UNSYNC",
                    "STALE",
                    f"recorded {short(state.contracts[name])} current {short(contract.hash)}",
                    spec,
                    name,
                )
            )
        if require_agreed and contract.status != "Agreed":
            findings.append(Finding("UNSYNC", "NOT_AGREED", "contract is still Provisional", spec, name))
    if steering_hash is not None:
        if state.steering_hash is None:
            findings.append(Finding("UNSYNC", "STEERING_UNREVIEWED", "recorded steering hash is null", spec, "steering"))
        elif state.steering_hash != steering_hash:
            names = [c.id for c in spec_changes(state, contracts, steering_hash, steering_files or {}) if c.kind == "steering"]
            where = "changed files unknown, review all steering" if names == ["*"] else "changed: " + ", ".join(names)
            findings.append(
                Finding(
                    "UNSYNC",
                    "STEERING_STALE",
                    f"recorded {short(state.steering_hash)} current {short(steering_hash)}; {where}",
                    spec,
                    "steering",
                )
            )


# --------------------------------------------------------------------------
# Analysis
# --------------------------------------------------------------------------


@dataclass
class Analysis:
    findings: List[Finding] = field(default_factory=list)
    contracts: Dict[str, Contract] = field(default_factory=dict)
    known: Optional[Set[str]] = None
    steering_hash: Optional[str] = None
    steering_files: Dict[str, str] = field(default_factory=dict)
    states: Dict[str, Optional[State]] = field(default_factory=dict)

    def has(self, severity: str) -> bool:
        return any(f.severity == severity for f in self.findings)

    def exit_code(self) -> int:
        if self.has("ERROR"):
            return 2
        return 1 if self.has("UNSYNC") else 0


def note_review(spec_dir: Path, state: State, result: "Analysis", findings: List[Finding]) -> None:
    """Informational notes about the spec's impact review file. They never change the exit code."""
    if not (spec_dir / REVIEW_FILE).is_file():
        return
    review = read_review(spec_dir)
    trigger = trigger_set(spec_changes(state, result.contracts, result.steering_hash, result.steering_files))
    if review is None:
        text = "impact-review.md has no valid script-written header; it is ignored"
        findings.append(Finding("NOTE", "REVIEW_INVALID", text, state.spec, REVIEW_FILE))
    elif trigger is None:
        text = "no pending changes; delete the impact review"
        findings.append(Finding("NOTE", "REVIEW_LEFTOVER", text, state.spec, REVIEW_FILE))
    else:
        match = "matches" if review.trigger_set == trigger else "is outdated for"
        findings.append(Finding("NOTE", "REVIEW_STATUS", f"{review.status} review {match} the current changes", state.spec, REVIEW_FILE))


def analyze(
    root: Path,
    spec: Optional[str] = None,
    require_agreed: bool = False,
    with_specs: bool = True,
) -> Analysis:
    result = Analysis()
    findings = result.findings
    for rel in MANDATORY_FILES:
        if not (root / rel).is_file():
            error(findings, "MISSING_FILE", "mandatory file is missing", subject=rel)
    edges = load_rules(root, findings)
    result.known = None if edges is None else {module for pair in edges for module in pair}
    result.contracts, all_names = load_contracts(root, result.known, edges, findings)
    result.steering_hash, result.steering_files = compute_steering(root, findings)

    if edges is not None:
        for consumer, owner in sorted(edges):
            covered = any(
                c.owner == owner and c.consumers is not None and consumer in c.consumers
                for c in result.contracts.values()
            )
            if not covered:
                findings.append(
                    Finding("NOTE", "ALLOWED_EDGE_WITHOUT_CONTRACT", f"{consumer} -> {owner} has no contract", subject="")
                )

    if with_specs:
        specs_dir = root / ".kiro" / "specs"
        names = sorted(d.name for d in specs_dir.iterdir() if d.is_dir()) if specs_dir.is_dir() else []
        if spec is not None:
            if spec in names:
                names = [spec]
            else:
                error(findings, "SPEC_NOT_FOUND", "no such spec directory", spec=spec)
                names = []
        for name in names:
            state = load_state(specs_dir / name, result.known, findings)
            result.states[name] = state
            if state is not None:
                evaluate_spec(
                    state, result.contracts, all_names, result.steering_hash, require_agreed, findings, result.steering_files
                )
                note_review(specs_dir / name, state, result, findings)
    return result


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def emit(out, line: str = "") -> None:
    out.write(line + "\n")


def print_findings(out, findings: List[Finding], only: Optional[str] = None) -> None:
    for finding in sorted(findings, key=Finding.sort_key):
        if only is None or finding.severity == only:
            emit(out, finding.render())


def cmd_check(args, out, err) -> int:
    result = analyze(Path(args.root), spec=args.spec, require_agreed=args.require_agreed)
    print_findings(out, result.findings)
    code = result.exit_code()
    emit(out, f"specs checked: {len(result.states)}")
    emit(out, {0: "RESULT: OK", 1: "RESULT: NOT SYNCHRONIZED", 2: "RESULT: INVALID"}[code])
    return code


def cmd_hash(args, out, err) -> int:
    result = analyze(Path(args.root), with_specs=False)
    for name, contract in sorted(result.contracts.items()):
        emit(out, f"contract {name} {contract.hash}")
    if result.steering_hash is not None:
        emit(out, f"steering {result.steering_hash}")
    print_findings(out, result.findings, only="ERROR")
    return 2 if result.has("ERROR") else 0


def cmd_init(args, out, err) -> int:
    root = Path(args.root)
    result = analyze(root, with_specs=False)
    if result.has("ERROR"):
        print_findings(out, result.findings, only="ERROR")
        return 2
    if not KEBAB_RE.fullmatch(args.spec):
        emit(err, f"ERROR invalid spec name '{args.spec}': use kebab-case")
        return 2
    modules = sorted({m.strip() for m in args.modules.split(",") if m.strip()})
    unknown = [m for m in modules if result.known is None or m not in result.known]
    if not modules or unknown:
        emit(err, f"ERROR invalid modules: {', '.join(unknown) if unknown else 'none given'}")
        return 2
    path = root / ".kiro" / "specs" / args.spec / STATE_FILE
    if path.exists():
        emit(err, f"ERROR {STATE_FILE} already exists for spec '{args.spec}'; init never overwrites")
        return 2
    tracked = derive_tracked(modules, result.contracts)
    path.parent.mkdir(parents=True, exist_ok=True)  # failures here are I/O problems, not "already exists"
    try:
        write_state(path, State(args.spec, modules, {name: None for name in tracked}, None), exclusive=True)
    except FileExistsError:
        # Lost a race with another init after the check above.
        emit(err, f"ERROR {STATE_FILE} already exists for spec '{args.spec}'; init never overwrites")
        return 2
    emit(out, f"created .kiro/specs/{args.spec}/{STATE_FILE}")
    emit(out, f"tracked contracts: {', '.join(tracked)}")
    return 0


def _parse_expected(items: List[str], problems: List[str]) -> Dict[str, str]:
    """Parse NAME=HASH pairs. The hash must be the full 64-character hash that was reviewed."""
    expected: Dict[str, str] = {}
    for item in items:
        name, sep, value = item.partition("=")
        if not sep or not KEBAB_RE.fullmatch(name) or not HASH_RE.fullmatch(value):
            problems.append(f"--contract needs NAME=<64-hex hash>, got '{item}'")
        elif name in expected:
            problems.append(f"--contract given twice for {name}")
        else:
            expected[name] = value
    return expected


def _one_line(value: str, limit: int = 200) -> Optional[str]:
    value = value.strip()
    return value if value and len(value) <= limit and not any(ord(c) < 32 for c in value) else None


def run_tests(command: str, root: Path, timeout: int) -> Tuple[bool, str]:
    """Run the developer-supplied test command. Returns (passed, detail on failure)."""
    # The command runs in its own process group so a timeout can end the shell and every descendant.
    options: Dict[str, object] = {}
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    try:
        proc = subprocess.Popen(
            command, shell=True, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **options
        )
    except OSError as exc:
        return False, str(exc)
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        try:
            proc.communicate(timeout=10)
        except (subprocess.TimeoutExpired, OSError, ValueError):
            pass
        return False, f"timed out after {timeout}s"
    if proc.returncode == 0:
        return True, ""
    tail = output.decode("utf-8", "replace").splitlines()[-20:]
    return False, f"exit code {proc.returncode}\n" + "\n".join(tail)
def _kill_tree(proc: "subprocess.Popen") -> None:
    """Terminate the shell and all its descendants, then reap the shell."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
    else:
        import signal

        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def cmd_record(args, out, err) -> int:
    """Record reviewed hashes. Every hash is bound to the value the developer reviewed.

    The recorded value must equal both the hash given on the command line and the current
    hash, so a file edited after the review is refused instead of silently recorded.
    Recording over a pending change additionally needs a complete impact review for exactly
    those changes (and passing tests), or an explicit --manual reason that stays visible in Git.
    """
    root = Path(args.root)
    approver = args.approved_by.strip()
    if not approver or any(ord(ch) < 32 for ch in approver):
        emit(err, "ERROR --approved-by must be a single line naming the developer who approved recording")
        return 2
    removals = sorted(set(args.remove_obsolete or []))
    if not (args.contract or args.steering or removals):
        emit(err, "ERROR choose what to record: --contract NAME=HASH, --steering HASH or --remove-obsolete NAME")
        return 2
    problems: List[str] = []
    expected = _parse_expected(args.contract or [], problems)
    if args.steering is not None and not HASH_RE.fullmatch(args.steering):
        problems.append("--steering needs a 64-character lowercase hex hash")
    if args.tests is not None and args.no_tests is not None:
        problems.append("give --tests or --no-tests, not both")
    if problems:
        for problem in problems:
            emit(err, f"ERROR {problem}")
        return 2

    result = analyze(root, spec=args.spec)
    if result.has("ERROR"):
        print_findings(out, result.findings, only="ERROR")
        return 2
    state = result.states.get(args.spec)
    if state is None or result.steering_hash is None:
        emit(err, f"ERROR cannot record for spec '{args.spec}'")
        return 2

    tracked = derive_tracked(state.modules, result.contracts)
    obsolete = obsolete_entries(state, tracked)
    for name in sorted(expected):
        if name not in tracked:
            problems.append(f"not tracked by spec '{args.spec}': {name}")
        elif expected[name] != result.contracts[name].hash:
            problems.append(
                f"{name}: reviewed {short(expected[name])} but current is {short(result.contracts[name].hash)}; "
                "the file changed after the review, review it again"
            )
    if args.steering is not None and args.steering != result.steering_hash:
        problems.append(
            f"steering: reviewed {short(args.steering)} but current is {short(result.steering_hash)}; "
            "the files changed after the review, review them again"
        )
    for name in removals:
        if name not in obsolete:
            problems.append(f"not an obsolete entry of spec '{args.spec}': {name}")
    if problems:
        for problem in problems:
            emit(err, f"ERROR {problem}")
        return 2

    # Gate: recording over a pending change must be backed by a review (or an explicit manual reason).
    changes = spec_changes(state, result.contracts, result.steering_hash, result.steering_files)
    changed = {(c.kind, c.id) for c in changes}
    touches_pending = any(("contract", name) in changed for name in list(expected) + removals) or (
        args.steering is not None and any(c.kind == "steering" for c in changes)
    )
    via, note = "initial", None
    if touches_pending:
        if args.manual is not None:
            note = _one_line(args.manual)
            via = "manual"
            if note is None:
                problems.append("--manual needs a one-line reason of at most 200 characters")
        else:
            review = read_review(root / ".kiro" / "specs" / args.spec)
            if review is None or review.status != "complete" or review.trigger_set != trigger_set(changes):
                problems.append(
                    "pending changes need a complete impact review for exactly these changes "
                    "(run the impact-analysis skill), or --manual REASON"
                )
            else:
                covered = set(expected) | set(removals)
                missing = [f"{c.kind} {c.id}" for c in changes if c.kind == "contract" and c.id not in covered]
                if args.steering is None and any(c.kind == "steering" for c in changes):
                    missing.append("steering")
                if missing:
                    problems.append("the review covers the whole change set; also record: " + ", ".join(missing))
                if (args.tests is None) == (args.no_tests is None):
                    problems.append("give exactly one of --tests CMD or --no-tests REASON")
                elif args.no_tests is not None and _one_line(args.no_tests) is None:
                    problems.append("--no-tests needs a one-line reason of at most 200 characters")
                via = "review"
                if args.tests is not None:
                    note = _one_line(f"tests passed: {args.tests}") or "tests passed"
                elif args.no_tests is not None:
                    note = _one_line(f"no tests: {args.no_tests}")
    if problems:
        for problem in problems:
            emit(err, f"ERROR {problem}")
        return 2
    if args.tests is not None:
        passed, detail = run_tests(args.tests, root, args.tests_timeout)
        if not passed:
            emit(err, f"ERROR tests failed, nothing recorded: {detail}")
            return 2
        # The tests may take long; refuse if the reviewed files or the spec state moved meanwhile.
        after = analyze(root, spec=args.spec)
        state_after = after.states.get(args.spec)
        same = (
            not after.has("ERROR")
            and state_after == state
            and after.steering_hash == result.steering_hash
            and all(name in after.contracts and after.contracts[name].hash == value for name, value in expected.items())
            and trigger_set(spec_changes(state_after, after.contracts, after.steering_hash, after.steering_files))
            == trigger_set(changes)
        )
        if not same:
            emit(err, "ERROR reviewed files or spec state changed while the tests ran, nothing recorded; review again")
            return 2

    updated = dict(state.contracts)
    changes_made: List[str] = []
    for name in sorted(expected):
        changes_made.append(f"contract {name}: {short(updated.get(name))} -> {short(expected[name])}")
        updated[name] = expected[name]
    for name in removals:
        changes_made.append(f"contract {name}: removed obsolete entry")
        del updated[name]
    steering = state.steering_hash
    reviewed = dict(state.reviewed)
    if args.steering is not None:
        changes_made.append(f"steering: {short(steering)} -> {short(args.steering)}")
        steering = args.steering
        reviewed["steering_files"] = dict(result.steering_files)
    reviewed["via"] = via
    if note:
        reviewed["note"] = note
    else:
        reviewed.pop("note", None)
    changes_made.extend(_store_baselines(root, state, reviewed, expected, removals, args.steering is not None, result, err))
    spec_dir = root / ".kiro" / "specs" / args.spec
    write_state(spec_dir / STATE_FILE, State(state.spec, state.modules, updated, steering, reviewed))
    emit(out, f"recorded for spec '{args.spec}' with developer approval from: {approver} (via {via})")
    for change in changes_made:
        emit(out, f"  {change}")
    if via == "review":
        try:
            (spec_dir / REVIEW_FILE).unlink()
            emit(out, f"  removed {REVIEW_FILE}")
        except OSError as exc:
            emit(err, f"WARNING recorded, but could not delete {REVIEW_FILE}: {exc.strerror or exc}")
    return 0


def contract_hash_of(text: str) -> Optional[str]:
    """Contract hash of already-normalized text, or None when the header has no single Status line."""
    lines = split_lines(text)
    end = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    indexes = [i for i, line in enumerate(lines[:end]) if line.startswith("**Status:**")]
    if len(indexes) != 1:
        return None
    i = indexes[0]
    return sha256_hex(join_lines(lines[:i] + lines[i + 1 :]).encode("utf-8"))


def _git_module():
    try:
        import contract_git
    except ImportError:
        return None
    return contract_git


def _store_baselines(root, state, reviewed, expected, removals, steering_recorded, result, err) -> List[str]:
    """Store Git blobs of what was just reviewed, so a later review can diff against it.

    Best effort: without Git the entry is simply missing and the next review is a full review.
    A blob is kept only when its content hashes to the recorded value, so a file that was edited
    in the meantime is never trusted. Git is a locator; SHA-256 stays the proof.
    """
    blobs = dict(reviewed.get("blobs") or {})
    old_files = state.reviewed.get("steering_files")
    targets: Dict[str, Tuple[str, str]] = {}  # path -> (kind, expected sha256)
    for name in removals:
        blobs.pop(f"contracts/{name}.md", None)
    for name, value in expected.items():
        blobs.pop(f"contracts/{name}.md", None)
        targets[f"contracts/{name}.md"] = ("contract", value)
    if steering_recorded:
        for rel in set(old_files if isinstance(old_files, dict) else ()) | set(result.steering_files):
            blobs.pop(rel, None)
        for rel, value in result.steering_files.items():
            targets[rel] = ("file", value)
    git = _git_module()
    stored = 0
    if git is not None and targets and git.available(root):
        stored_ids = git.store_blobs(root, sorted(targets))
        contents = git.read_blobs(root, list(stored_ids.values()))
        for rel, blob in stored_ids.items():
            kind, value = targets[rel]
            try:
                text = normalize(contents[blob])
            except (KeyError, UnicodeDecodeError):
                continue
            digest = contract_hash_of(text) if kind == "contract" else sha256_hex(text.encode("utf-8"))
            if digest == value:
                blobs[rel] = blob
                stored += 1
    if blobs:
        reviewed["blobs"] = dict(sorted(blobs.items()))
    else:
        reviewed.pop("blobs", None)
    if len(targets) > stored:
        emit(
            err,
            f"WARNING no baseline stored for {len(targets) - stored} of {len(targets)} files "
            "(Git unavailable or the file changed); the next review of them will be a full review",
        )
    return [f"baselines stored: {stored}"] if targets else []


# --------------------------------------------------------------------------
# Context for the impact-analysis Skill
# --------------------------------------------------------------------------

HEADING_RE = re.compile(r"^(#{1,3}) +(.+?) *$")
TASK_RE = re.compile(r"^\s*- \[([ xX])\]")
TERM_RE = re.compile(r"`([^`\n]{3,60})`")
CODE_SUFFIXES = (".py", ".ts", ".tsx")
SKIP_DIRS = {"node_modules", ".venv", "__pycache__", "dist", "generated", ".git"}
MAX_SCANNED_FILES = 2000


def _outline(lines: List[str], levels: Tuple[int, ...] = (2,)) -> List[Dict[str, object]]:
    heads = []
    for number, line in enumerate(lines, 1):
        match = HEADING_RE.match(line)
        if match and len(match.group(1)) in levels:
            heads.append((number, match.group(2)))
    return [
        {"heading": title, "start": start, "end": (heads[i + 1][0] - 1 if i + 1 < len(heads) else len(lines))}
        for i, (start, title) in enumerate(heads)
    ]


def _sections(lines: List[str]) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {"(top)": []}
    current = "(top)"
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            sections.setdefault(current, [])
        sections[current].append(line)
    return sections


def _header_fields(lines: List[str]) -> Dict[str, str]:
    end = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    found: Dict[str, str] = {}
    for key in ("Status", "Owner", "Consumers"):
        prefix = f"**{key}:**"
        value = next((line[len(prefix) :].strip() for line in lines[:end] if line.startswith(prefix)), None)
        if value is not None:
            found[key.lower()] = value
    return found


def _without_status(lines: List[str]) -> List[str]:
    end = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    index = next((i for i, line in enumerate(lines[:end]) if line.startswith("**Status:**")), None)
    return lines if index is None else lines[:index] + lines[index + 1 :]


def _diff_info(old: List[str], new: List[str], budget: int) -> Tuple[Dict[str, object], int]:
    diff = list(difflib.unified_diff(old, new, "recorded", "current", n=2, lineterm=""))
    old_sections, new_sections = _sections(old), _sections(new)
    ranges = {o["heading"]: [o["start"], o["end"]] for o in _outline(new)}
    sections = []
    for heading in list(new_sections) + [h for h in old_sections if h not in new_sections]:
        before, after = old_sections.get(heading, []), new_sections.get(heading, [])
        if before == after:
            continue
        added = removed = 0
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
            if tag != "equal":
                removed += i2 - i1
                added += j2 - j1
        entry: Dict[str, object] = {"heading": heading, "added": added, "removed": removed}
        if heading in ranges:
            entry["lines"] = ranges[heading]
        sections.append(entry)
    shown = diff[: max(budget, 0)]
    info = {"sections": sections, "diff": shown, "diff_lines": len(diff), "diff_truncated": len(shown) < len(diff)}
    return info, len(shown)


def _terms(name: str, lines: List[str]) -> List[str]:
    terms = [name]
    for line in lines:
        for match in TERM_RE.finditer(line):
            term = match.group(1).strip()
            if term and term not in terms:
                terms.append(term)
    return terms[:12]


def _scan_code(root: Path, modules: List[str], terms: List[str]) -> Dict[str, List[Dict[str, object]]]:
    directories = []
    for module in modules:
        for rel in (f"backend/app/modules/{module}", f"frontend/src/features/{module.replace('_', '-')}"):
            if (root / rel).is_dir():
                directories.append(rel)
    if (root / "backend/tests").is_dir():
        directories.append("backend/tests")
    hits: Dict[str, List[Dict[str, object]]] = {}
    scanned = 0
    for rel in directories:
        for folder, names, files in os.walk(root / rel):
            names[:] = sorted(n for n in names if n not in SKIP_DIRS)
            for file_name in sorted(files):
                if not file_name.endswith(CODE_SUFFIXES) or scanned >= MAX_SCANNED_FILES:
                    continue
                scanned += 1
                try:
                    text = (Path(folder) / file_name).read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                path = (Path(folder) / file_name).relative_to(root).as_posix()
                for term in terms:
                    count = text.count(term)
                    if count:
                        hits.setdefault(term, []).append({"path": path, "count": count})
    return {t: sorted(v, key=lambda h: (-h["count"], h["path"]))[:8] for t, v in hits.items()}


def _spec_files(root: Path, spec_dir: Path) -> List[Dict[str, object]]:
    files = []
    for path in sorted(spec_dir.iterdir(), key=lambda p: p.name):
        if not path.is_file() or not path.name.endswith(".md") or path.name == REVIEW_FILE:
            continue
        try:
            lines = split_lines(normalize(path.read_bytes()))
        except (OSError, UnicodeDecodeError):
            continue
        entry: Dict[str, object] = {
            "path": path.relative_to(root).as_posix(),
            "lines": len(lines),
            "outline": _outline(lines, (1, 2, 3))[:60],
        }
        marks = [m.group(1) for m in map(TASK_RE.match, lines) if m]
        if marks:
            entry["tasks"] = {"done": sum(1 for m in marks if m in "xX"), "open": sum(1 for m in marks if m == " ")}
        files.append(entry)
    return files


def _spec_hits(root: Path, spec_files: List[Dict[str, object]], terms: List[str]) -> Dict[str, List[str]]:
    hits: Dict[str, List[str]] = {}
    for entry in spec_files:
        try:
            lines = split_lines(normalize((root / str(entry["path"])).read_bytes()))
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(lines, 1):
            for term in terms:
                found = hits.setdefault(term, [])
                if term in line and len(found) < 10:
                    found.append(f"{entry['path']}:{number}")
    return {t: v for t, v in hits.items() if v}


def _change_type(change: Change) -> str:
    if change.id == "*":
        return "unknown_files"
    return "added" if change.old == "none" else "removed" if change.new == "absent" else "modified"


def _baseline(root: Path, state: State, change: Change, git) -> Tuple[str, Optional[str]]:
    """Previously reviewed text and how it was obtained. The text is trusted only if it hashes to the recorded value."""
    if change.id == "*":
        return "unknown_files", None
    if change.old == "none":
        return "none", None
    removed = change.new == "absent"
    key = f"contracts/{change.id}.md" if change.kind == "contract" else change.id
    blobs = state.reviewed.get("blobs")
    blob = blobs.get(key) if isinstance(blobs, dict) else None
    if not blob:
        return ("removed", None) if removed else ("no_locator", None)
    data = git.read_blob(root, blob) if git is not None else None
    if data is None:
        return ("removed", None) if removed else ("unavailable", None)
    try:
        text = normalize(data)
    except UnicodeDecodeError:
        return ("removed", None) if removed else ("mismatch", None)
    digest = contract_hash_of(text) if change.kind == "contract" else sha256_hex(text.encode("utf-8"))
    if digest == change.old:
        return "verified", text
    return ("removed", None) if removed else ("mismatch", None)


def build_context(root: Path, result: "Analysis", state: State, max_diff_lines: int) -> Dict[str, object]:
    spec_dir = root / ".kiro" / "specs" / state.spec
    changes = spec_changes(state, result.contracts, result.steering_hash, result.steering_files)
    trigger = trigger_set(changes)
    review = read_review(spec_dir)
    config_owned = owned_specs(load_local_config(root))
    git = _git_module()
    git_ok = bool(git is not None and git.available(root))
    context: Dict[str, object] = {
        "spec": state.spec,
        "modules": state.modules,
        "owned": None if config_owned is None else state.spec in config_owned,
        "trigger": trigger[:12] if trigger else None,
        "git": git_ok,
        "changes": [],
    }
    block: Dict[str, object] = {"exists": review is not None}
    if review is not None:
        block["status"] = review.status
        block["matches"] = trigger is not None and review.trigger_set == trigger
        if not block["matches"]:
            now = {c.line() for c in changes}
            block["delta"] = {"added": sorted(now - set(review.changes)), "removed": sorted(set(review.changes) - now)}
    context["review"] = block
    if trigger is None:
        context["action"] = "no_changes"
        return context
    context["action"] = "already_complete" if block.get("matches") and block.get("status") == "complete" else "analyze"
    spec_files = _spec_files(root, spec_dir)
    context["spec_files"] = spec_files
    budget = max_diff_lines
    for change in changes:
        basis, old_text = _baseline(root, state, change, git if git_ok else None)
        rel = f"contracts/{change.id}.md" if change.kind == "contract" else change.id
        current = None if change.id == "*" or change.new == "absent" else read_normalized(root, rel, [])
        entry: Dict[str, object] = {
            "kind": change.kind,
            "id": change.id,
            "type": _change_type(change),
            "old": short(change.old),
            "new": short(change.new),
            "basis": basis,
        }
        new_lines = split_lines(current) if current is not None else []
        if old_text is not None and (current is not None or change.new == "absent"):
            old_lines = split_lines(old_text)
            if change.kind == "contract":
                delta = {
                    k: [_header_fields(old_lines).get(k), _header_fields(new_lines).get(k)]
                    for k in ("status", "owner", "consumers")
                    if _header_fields(old_lines).get(k) != _header_fields(new_lines).get(k)
                }
                if delta:
                    entry["header"] = delta
                old_lines, new_lines_cmp = _without_status(old_lines), _without_status(new_lines)
            else:
                new_lines_cmp = new_lines
            info, used = _diff_info(old_lines, new_lines_cmp, budget)
            budget -= used
            entry.update(info)
            changed = [line[1:] for line in info["diff"] if line[:1] in "+-" and not line.startswith(("+++", "---"))]
            terms = _terms(change.id, changed)
        else:
            if current is not None:
                entry["outline"] = _outline(new_lines)
            if change.id == "*":
                entry["files"] = sorted(result.steering_files)
            terms = _terms(change.id, new_lines)
        if change.id != "*":
            references: Dict[str, object] = {}
            spec_hits = _spec_hits(root, spec_files, terms)
            code_hits = _scan_code(root, state.modules, terms)
            if spec_hits:
                references["spec"] = spec_hits
            if code_hits:
                references["code"] = code_hits
            entry["terms"] = terms
            entry["references"] = references
        context["changes"].append(entry)  # type: ignore[union-attr]
    return context


def cmd_context(args, out, err) -> int:
    root = Path(args.root)
    result = analyze(root, spec=args.spec)
    if result.has("ERROR"):
        print_findings(out, result.findings, only="ERROR")
        return 2
    state = result.states.get(args.spec)
    if state is None:
        emit(err, f"ERROR cannot build context for spec '{args.spec}'")
        return 2
    context = build_context(root, result, state, args.max_diff_lines)
    emit(out, json.dumps(context, ensure_ascii=False, separators=(",", ":")))
    return 0


# --------------------------------------------------------------------------
# Impact review and hook (the AI gate)
# --------------------------------------------------------------------------

REVIEW_SKELETON = """# Impact review: {spec}

## Findings
_pending_

## Plan
_pending_

## Corrective tasks added
_none yet_
"""


def load_local_config(root: Path) -> Dict[str, object]:
    try:
        data = json.loads((root / LOCAL_CONFIG).read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def owned_specs(config: Dict[str, object]) -> Optional[List[str]]:
    owned = config.get("owned_specs")
    if isinstance(owned, list) and all(isinstance(x, str) for x in owned):
        return list(owned)
    return None


def cmd_review(args, out, err) -> int:
    """Create or update the script-owned header of a spec's impact review.

    The header (spec, status, trigger_set, changes) is always recomputed here, so the AI cannot forge
    what a review covers. The body below the header belongs to the Skill.
    """
    root = Path(args.root)
    result = analyze(root, spec=args.spec)
    if result.has("ERROR"):
        print_findings(out, result.findings, only="ERROR")
        return 2
    state = result.states.get(args.spec)
    if state is None:
        emit(err, f"ERROR cannot review spec '{args.spec}'")
        return 2
    owned = owned_specs(load_local_config(root))
    if owned is None:
        emit(err, f"ERROR owned_specs is missing or invalid; create {LOCAL_CONFIG} with " + '{"owned_specs": ["<spec-name>"]}')
        return 2
    if args.spec not in owned:
        emit(err, f"ERROR spec '{args.spec}' is not in owned_specs of this workspace; it belongs to another developer")
        return 2
    changes = spec_changes(state, result.contracts, result.steering_hash, result.steering_files)
    trigger = trigger_set(changes)
    if trigger is None:
        emit(err, f"ERROR spec '{args.spec}' has no pending changes")
        return 2
    spec_dir = root / ".kiro" / "specs" / args.spec
    old = read_review(spec_dir)
    if args.status == "complete":
        if not args.trigger or not re.fullmatch(r"[0-9a-f]{12,64}", args.trigger) or not trigger.startswith(args.trigger):
            emit(err, "ERROR the changes moved since the analysis started; run --status draft again and reassess the delta")
            return 2
        if old is None:
            emit(err, "ERROR no draft review exists; start with --status draft")
            return 2
        if "_pending_" in old.body or "## Findings" not in old.body or "## Plan" not in old.body:
            emit(err, "ERROR the review body still has pending sections (## Findings and ## Plan must be filled in)")
            return 2
        body = old.body
    else:
        if old is not None and old.status == "complete" and old.trigger_set == trigger:
            emit(out, f"review for '{args.spec}' is already complete for these changes (trigger {trigger[:12]}); nothing to analyze; resume approval or corrective work from the existing review")
            return 0
        body = old.body if old is not None else REVIEW_SKELETON.format(spec=args.spec)
    atomic_write(spec_dir / REVIEW_FILE, render_review(args.spec, args.status, trigger, changes, body).encode("utf-8"))
    emit(out, f"review {args.status} for '{args.spec}' trigger {trigger[:12]} ({len(changes)} changes)")
    if args.status == "draft" and old is not None:
        before, now = set(old.changes), {c.line() for c in changes}
        for line in sorted(now - before):
            emit(out, f"  added {line}")
        for line in sorted(before - now):
            emit(out, f"  removed {line}")
    return 0


def read_hook_input(stream) -> Dict[str, object]:
    """The hook payload from stdin. A bounded wait guarantees a hook can never hang a prompt."""
    if stream is None or getattr(stream, "isatty", lambda: False)():
        return {}
    box: List[str] = []

    def grab() -> None:
        try:
            box.append(stream.read())
        except Exception:
            pass

    worker = threading.Thread(target=grab, daemon=True)
    worker.start()
    worker.join(0.5)
    try:
        data = json.loads(box[0]) if box else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _marker(config: Dict[str, object], key: str) -> Dict[str, object]:
    value = config.get(key)
    return dict(value) if isinstance(value, dict) else {}


def run_hook(root: Path, stdin, out) -> None:
    """Print an instruction only when AI analysis is needed and has not already been requested.

    Silent when: everything is synchronized, the spec was never reviewed, a complete review already
    covers the pending changes, the spec belongs to another developer, or this exact change was
    already announced in this session. Output contains only validated names, fixed words and hex.
    """
    payload = read_hook_input(stdin)
    session = payload.get("session_id")
    session = session if isinstance(session, str) and SESSION_RE.fullmatch(session) else "unknown"
    result = analyze(root)
    config = load_local_config(root)
    announced, notices = _marker(config, "announced"), _marker(config, "notices")
    lines: List[str] = []
    if result.has("ERROR"):
        codes = sorted(f"{f.code}|{f.spec}|{f.subject}" for f in result.findings if f.severity == "ERROR")
        fingerprint = sha256_hex("\n".join(codes).encode("utf-8"))
        if notices.get("invalid") != {"fp": fingerprint, "session": session}:
            notices["invalid"] = {"fp": fingerprint, "session": session}
            lines.append("contract-sync: metadata is invalid. Tell the developer to run: python scripts/contract_sync.py check")
    else:
        pending: Dict[str, str] = {}
        for name, state in sorted(result.states.items()):
            if state is None or not KEBAB_RE.fullmatch(name):
                continue
            trigger = trigger_set(spec_changes(state, result.contracts, result.steering_hash, result.steering_files))
            if trigger is not None:
                pending[name] = trigger
        owned = owned_specs(config)
        if pending and owned is None:
            if notices.get("config") != {"session": session}:
                notices["config"] = {"session": session}
                lines.append(
                    "contract-sync: owned_specs is not configured. Tell the developer to create "
                    f"{LOCAL_CONFIG} with " + '{"owned_specs": ["<spec-name>"]}.'
                )
        elif owned is not None:
            for name, trigger in pending.items():
                if name not in owned:
                    continue
                review = read_review(root / ".kiro" / "specs" / name)
                if review is not None and review.status == "complete" and review.trigger_set == trigger:
                    continue  # already analyzed; unresolved repair work is not a reason to run AI again
                if announced.get(name) == {"trigger": trigger, "session": session}:
                    continue
                announced[name] = {"trigger": trigger, "session": session}
                lines.append(
                    f"IMPACT-ANALYSIS-NEEDED spec={name} trigger={trigger[:12]}. "
                    "Run the impact-analysis skill for this spec once."
                )
                break  # one spec per prompt spreads the cost
        announced = {k: v for k, v in announced.items() if k in pending}
    if lines or announced != _marker(config, "announced") or notices != _marker(config, "notices"):
        config["announced"], config["notices"] = announced, notices
        text = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
        atomic_write(root / LOCAL_CONFIG, text.encode("utf-8"))
    for line in lines:
        emit(out, line)


def cmd_hook(args, out, err) -> int:
    try:
        run_hook(Path(args.root), args.stdin, out)
    except Exception:
        pass  # a hook must never break the developer's prompt
    return 0


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=str(DEFAULT_ROOT), help="repository root (default: parent of scripts/)")
    parser = argparse.ArgumentParser(prog="contract_sync.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", parents=[common], help="validate metadata and report stale specs")
    check.add_argument("--spec", help="check only this spec")
    check.add_argument("--require-agreed", action="store_true", help="also fail on tracked contracts that are Provisional")

    sub.add_parser("hash", parents=[common], help="print current contract and steering hashes")

    init = sub.add_parser("init", parents=[common], help="create contract-state.json for a new spec")
    init.add_argument("spec")
    init.add_argument("--modules", required=True, help="comma-separated modules the spec covers")

    record = sub.add_parser(
        "record",
        parents=[common],
        help="record reviewed hashes; run only with explicit developer approval",
    )
    record.add_argument("spec")
    record.add_argument("--approved-by", required=True, help="developer who reviewed and explicitly approved recording")
    record.add_argument("--contract", action="append", metavar="NAME=HASH", help="contract and the full hash that was reviewed (repeatable)")
    record.add_argument("--steering", metavar="HASH", help="steering hash that was reviewed")
    record.add_argument("--remove-obsolete", action="append", metavar="NAME", help="remove an obsolete entry (repeatable)")
    record.add_argument("--manual", metavar="REASON", help="record over pending changes without an impact review; the reason is stored")
    record.add_argument("--tests", metavar="CMD", help="test command that must pass before anything is recorded")
    record.add_argument("--no-tests", metavar="REASON", help="state why no tests apply (needed with a review unless --tests is given)")
    record.add_argument("--tests-timeout", type=int, default=900, help="seconds before --tests is stopped (default 900)")

    review = sub.add_parser("review", parents=[common], help="create or update the script-owned header of impact-review.md")
    review.add_argument("spec")
    review.add_argument("--status", required=True, choices=("draft", "complete"))
    review.add_argument("--trigger", help="trigger hash (12+ hex) the analysis was done for; required with complete")

    sub.add_parser("hook", parents=[common], help="print an instruction only when AI impact analysis is needed")

    context = sub.add_parser("context", parents=[common], help="print bounded JSON for the impact-analysis skill")
    context.add_argument("spec")
    context.add_argument("--max-diff-lines", type=int, default=300, help="total diff lines across all changes (default 300)")
    return parser


COMMANDS = {"check": cmd_check, "hash": cmd_hash, "init": cmd_init, "record": cmd_record, "review": cmd_review, "hook": cmd_hook, "context": cmd_context}


def main(argv: Optional[List[str]] = None, stdout=None, stderr=None, stdin=None) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    if stdout is None and hasattr(out, "reconfigure"):
        out.reconfigure(encoding="utf-8", newline="\n")
    if stderr is None and hasattr(err, "reconfigure"):
        err.reconfigure(encoding="utf-8", newline="\n")
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    args.stdin = stdin if stdin is not None else sys.stdin
    try:
        return COMMANDS[args.command](args, out, err)
    except OSError as exc:  # documented as an I/O problem, not an internal error
        emit(err, f"ERROR I/O problem: {exc}")
        return 2
    except Exception:  # internal bug: make it distinguishable from the documented exit codes
        traceback.print_exc(file=err)
        return 3


if __name__ == "__main__":
    sys.exit(main())
