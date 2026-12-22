"""Entry point used by the workflow steps and by developers.

    python scripts/implementation_workflow/cli.py preview --developer Maor [--scope minimum_only]   (no agent, read-only)
    python scripts/implementation_workflow/cli.py select --developer Maor --mode preview --scope full
    python scripts/implementation_workflow/cli.py gate <implement-first|implement-rest|review|fix> --developer Maor
    python scripts/implementation_workflow/cli.py begin|context|publish|mark-implemented|verify|finalize --developer Maor
    python scripts/implementation_workflow/cli.py commit --developer Maor --subject "..." [--kind work|fix]

`select` in preview mode is read-only. Only `select`, `gate`, `context`, `verify`
and `finalize` run in preview mode, and none of them changes the repository.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from implementation_workflow import actions, facts  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--root", help="repository root (default: git toplevel)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def dev_arg(p):
        p.add_argument("--developer", required=True, choices=["Maor", "Yehli"])

    p = sub.add_parser("preview", help="read-only selection, no agent and no workflow needed")
    dev_arg(p)
    p.add_argument("--scope", default="full", choices=["full", "minimum_only"])
    p.add_argument("--authorization", default="none")
    p = sub.add_parser("select")
    dev_arg(p)
    p.add_argument("--mode", required=True, choices=["preview", "execute"])
    p.add_argument("--scope", default="full", choices=["full", "minimum_only"])
    p.add_argument("--authorization", default="none")
    def mode_arg(p):
        p.add_argument("--mode", required=True, choices=["preview", "execute"])

    p = sub.add_parser("gate")
    p.add_argument("stage", choices=["implement-first", "implement-rest", "review", "fix"])
    dev_arg(p)
    mode_arg(p)
    for name in ("begin", "context", "publish", "mark-implemented", "verify", "finalize"):
        p = sub.add_parser(name)
        dev_arg(p)
        mode_arg(p)
    p = sub.add_parser("report-approval", help="record the other developer's verbal approval as a PR comment")
    dev_arg(p)
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--head", required=True, help="approved head commit (7+ hex chars)")
    p.add_argument("--statement", required=True, help='exactly "<Approver> approved PR #<n> verbally"')
    p = sub.add_parser("commit")
    dev_arg(p)
    p.add_argument("--subject", required=True)
    p.add_argument("--kind", default="work", choices=["work", "fix"])
    mode_arg(p)
    a = ap.parse_args(argv)

    root = Path(a.root) if a.root else facts.repo_root()
    if a.cmd == "report-approval":
        return actions.cmd_report_approval(root, a.developer, a.pr, a.head, a.statement)
    if a.cmd == "preview":
        return actions.cmd_select(root, a.developer, "preview", a.scope, a.authorization)
    if a.cmd == "select":
        return actions.cmd_select(root, a.developer, a.mode, a.scope, a.authorization)
    if a.cmd == "gate":
        return actions.cmd_gate(root, a.developer, a.stage, a.mode)
    if a.mode == "preview" and a.cmd not in ("finalize",):
        raise SystemExit("%s is not available in preview mode (read-only)" % a.cmd)
    if a.cmd == "commit":
        return actions.cmd_commit(root, a.developer, a.subject, a.kind)
    fn = {"begin": actions.cmd_begin, "context": actions.cmd_context,
          "publish": actions.cmd_publish, "mark-implemented": actions.cmd_mark_implemented,
          "verify": actions.cmd_verify, "finalize": actions.cmd_finalize}[a.cmd]
    return fn(root, a.developer, a.mode) if a.cmd == "finalize" else fn(root, a.developer)


if __name__ == "__main__":
    sys.exit(main())
