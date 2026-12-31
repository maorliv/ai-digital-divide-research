"""Runtime imports nothing from `ai_interaction` (Requirement 9.9, `shared-conventions.md`)."""

import ast
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[3] / "app" / "modules" / "runtime"
DYNAMIC_IMPORTS = {"import_module", "__import__"}


def _imported_modules(tree: ast.AST) -> list[str]:
    modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules.append(node.module or "")
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in DYNAMIC_IMPORTS:
                modules += [
                    a.value
                    for a in node.args
                    if isinstance(a, ast.Constant) and isinstance(a.value, str)
                ]
    return modules


def test_runtime_has_sources():
    assert list(RUNTIME.glob("*.py"))


def test_no_runtime_source_imports_ai_interaction():
    for path in RUNTIME.glob("*.py"):
        for module in _imported_modules(ast.parse(path.read_text(encoding="utf-8"))):
            assert "ai_interaction" not in module.split("."), (path.name, module)
