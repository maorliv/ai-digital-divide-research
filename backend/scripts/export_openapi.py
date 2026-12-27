"""Write the OpenAPI document of the backend app to a file, without starting a server.

Used by the frontend `npm run gen:api` command. The document always describes the Full V1
composition, so the generated types and their drift check cover every route (Spec 04 JD-4).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/export_openapi.py <output.json>")
        return 2
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    app = create_app(get_settings().model_copy(update={"release_scope": "full"}))
    # LF and a trailing newline keep the committed file byte-identical across platforms.
    with output.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
