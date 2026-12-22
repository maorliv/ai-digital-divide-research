"""Write the OpenAPI document of the backend app to a file, without starting a server.

Used by the frontend `npm run gen:api` command.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/export_openapi.py <output.json>")
        return 2
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    # LF and a trailing newline keep the committed file byte-identical across platforms.
    with output.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
