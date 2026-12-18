#!/usr/bin/env python3
"""Optional Git helper for contract_sync: store reviewed content as a Git blob and read it back.

Git is only a locator. This module never decides whether content is what was reviewed; the caller
verifies retrieved content against the recorded SHA-256. Every function returns None when Git is
missing, the directory is not a repository, or anything fails, so callers fall back to a full review.

Standard library only. No network. Git runs without a shell, with a timeout, and never searches
above the repository root (GIT_CEILING_DIRECTORIES), so it cannot write into an unrelated repository.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

BLOB_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
TIMEOUT_SECONDS = 15


def disabled() -> bool:
    """CONTRACT_SYNC_NO_GIT=1 switches Git off (used by tests, and by anyone who does not want it)."""
    return os.environ.get("CONTRACT_SYNC_NO_GIT") == "1"


def _git(root: Path, *args: str, stdin: Optional[bytes] = None) -> Optional["subprocess.CompletedProcess[bytes]"]:
    if disabled():
        return None
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_CEILING_DIRECTORIES"] = str(root.resolve().parent)
    try:
        return subprocess.run(
            ["git", "-C", str(root), *args], input=stdin, capture_output=True, timeout=TIMEOUT_SECONDS, env=env
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def available(root: Path) -> bool:
    """True when root is itself the top of a Git repository and Git can run."""
    done = _git(root, "rev-parse", "--git-dir")
    return done is not None and done.returncode == 0


def store_blob(root: Path, rel: str) -> Optional[str]:
    """Write the working-tree file to Git's object store and return its blob id.

    Uses the repository's own filters, so the id equals what a commit of the same content would have.
    Only the object store is written: no index, ref or working-tree change.
    """
    if rel.startswith("-") or not rel:
        return None
    done = _git(root, "hash-object", "-w", f"--path={rel}", "--", rel)
    if done is None or done.returncode != 0:
        return None
    value = done.stdout.decode("ascii", "replace").strip()
    return value if BLOB_RE.fullmatch(value) else None


def read_blob(root: Path, blob_id: str) -> Optional[bytes]:
    """Content of a blob, or None when it is not available (never fetched, or pruned)."""
    if not BLOB_RE.fullmatch(blob_id):
        return None
    done = _git(root, "cat-file", "blob", blob_id)
    return done.stdout if done is not None and done.returncode == 0 else None


def store_blobs(root: Path, rels: List[str]) -> Dict[str, str]:
    """Store several working-tree files with one Git call. Returns {} if any of them cannot be stored."""
    if not rels or any(not rel or rel.startswith("-") or "\n" in rel for rel in rels):
        return {}
    done = _git(root, "hash-object", "-w", "--stdin-paths", stdin=("\n".join(rels) + "\n").encode("utf-8"))
    if done is None or done.returncode != 0:
        return {}
    ids = done.stdout.decode("ascii", "replace").split()
    if len(ids) != len(rels) or not all(BLOB_RE.fullmatch(i) for i in ids):
        return {}
    return dict(zip(rels, ids))


def read_blobs(root: Path, blob_ids: List[str]) -> Dict[str, bytes]:
    """Read several blobs with one Git call. Ids that are missing or invalid are left out."""
    wanted = [b for b in dict.fromkeys(blob_ids) if BLOB_RE.fullmatch(b)]
    if not wanted:
        return {}
    done = _git(root, "cat-file", "--batch", stdin=("\n".join(wanted) + "\n").encode("ascii"))
    if done is None or done.returncode != 0:
        return {}
    data, pos, found = done.stdout, 0, {}
    while pos < len(data):
        end = data.find(b"\n", pos)
        if end < 0:
            break
        header = data[pos:end].decode("ascii", "replace").split()
        pos = end + 1
        if len(header) == 3 and header[1] == "blob" and header[2].isdigit():
            size = int(header[2])
            found[header[0]] = data[pos : pos + size]
            pos += size + 1
    return found
