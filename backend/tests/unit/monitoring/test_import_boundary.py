import ast
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[3] / "app"
MONITORING = APP / "modules" / "monitoring"
PROVIDERS = {"participants", "experiments", "runtime", "ai_interaction"}
ALLOWED_PROVIDER_MODULES = {"service", "schemas", "errors"}
FORBIDDEN_FUNCTIONS = {
    "resolve_entry",
    "identify_participant",
    "get_assignment",
    "lock_assignment",
    "get_activity_context",
}
EXTERNAL_CLIENTS = {"httpx", "requests", "urllib", "aiohttp", "openai", "anthropic", "boto3"}
WRITE_CALLS = {"add", "add_all", "commit", "delete", "flush", "merge", "bulk_save_objects"}
WRITE_SQL = re.compile(r"\b(INSERT|UPDATE|DELETE|TRUNCATE|CREATE|DROP|ALTER)\b", re.IGNORECASE)


def _sources():
    return [(p, ast.parse(p.read_text(encoding="utf-8"))) for p in MONITORING.glob("*.py")]


def test_monitoring_has_sources_and_no_models():
    assert _sources()
    assert not (MONITORING / "models.py").exists()


def test_imports_only_provider_service_functions_and_dtos():
    for path, tree in _sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module or ""]
            else:
                continue
            for mod in modules:
                parts = mod.split(".")
                assert parts[0] not in EXTERNAL_CLIENTS, (path.name, mod)
                if parts[:2] == ["app", "modules"] and len(parts) > 2:
                    owner = parts[2]
                    if owner in PROVIDERS:
                        assert len(parts) == 4 and parts[3] in ALLOWED_PROVIDER_MODULES, (
                            path.name,
                            mod,
                        )
                    else:
                        assert owner == "monitoring", (path.name, mod)
                assert mod != "app.db_models", (path.name, mod)


def test_forbidden_provider_functions_are_never_referenced():
    for path, tree in _sources():
        for node in ast.walk(tree):
            names = set()
            if isinstance(node, ast.Name):
                names.add(node.id)
            elif isinstance(node, ast.Attribute):
                names.add(node.attr)
            elif isinstance(node, ast.alias):
                names.add(node.name.split(".")[-1])
            elif isinstance(node, ast.FunctionDef):
                names.add(node.name)
            assert not names & FORBIDDEN_FUNCTIONS, (path.name, names)


def test_no_write_calls_and_no_write_sql():
    for path, tree in _sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in WRITE_CALLS, (path.name, node.func.attr)
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert not WRITE_SQL.search(node.value), (path.name, node.value)


def test_no_export_and_no_other_module_imports_monitoring():
    for path, _ in _sources():
        assert "export" not in path.stem
    for path in APP.rglob("*.py"):
        if MONITORING in path.parents:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                # main.py composes the router in a later batch; nothing else may import it.
                if node.module.startswith("app.modules.monitoring"):
                    assert path.name == "main.py", (path, node.module)
