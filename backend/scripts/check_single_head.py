"""Fail unless the Alembic history has exactly one head."""

import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    heads = ScriptDirectory.from_config(cfg).get_heads()
    if len(heads) != 1:
        print(f"Expected exactly one Alembic head, found {len(heads)}: {heads}")
        return 1
    print(f"OK: single Alembic head {heads[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
