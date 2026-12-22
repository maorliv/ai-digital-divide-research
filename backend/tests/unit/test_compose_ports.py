from pathlib import Path

COMPOSE_FILE = Path(__file__).resolve().parents[3] / "compose.yaml"


def test_postgres_port_is_bound_to_loopback_only():
    ports = [
        line.strip().strip("-").strip().strip('"')
        for line in COMPOSE_FILE.read_text().splitlines()
        if line.strip().startswith("- ") and ":5432" in line
    ]
    assert ports == ["127.0.0.1:5432:5432"]
