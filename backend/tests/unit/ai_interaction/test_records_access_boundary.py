"""Boundaries of `list_interactions` (Spec 04, task 4.2; Requirements 12.7 to 12.10; design I-10,
JD-7).

No participant route exposes the operation, it consults neither Runtime nor the authorizer, and
the module imports nothing from `monitoring`. Checked statically over the module's source.
"""

import ast
import inspect
from pathlib import Path

from fastapi.routing import APIRoute

import app.modules.ai_interaction as module
from app.core.config import Settings
from app.main import create_app
from app.modules.ai_interaction import router as router_module
from app.modules.ai_interaction import service
from app.modules.ai_interaction.router import router

SOURCES = sorted(Path(module.__file__).parent.glob("*.py"))


def _imported_modules(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
        elif (
            # A dynamic import, as Runtime resolves its providers.
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "import_module"
        ):
            names.update(
                arg.value
                for arg in node.args
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            )
    return names


def test_the_module_imports_nothing_from_monitoring():
    for path in SOURCES:
        imported = _imported_modules(path)
        assert not [name for name in imported if "monitoring" in name.split(".")], path.name


def test_the_module_router_does_not_expose_list_interactions():
    assert "list_interactions" not in inspect.getsource(router_module)
    for route in router.routes:
        assert isinstance(route, APIRoute)
        assert route.endpoint is not service.list_interactions


def test_no_application_route_is_list_interactions():
    app = create_app(Settings(_env_file=None, release_scope="full"))
    for route in app.routes:
        assert getattr(route, "endpoint", None) is not service.list_interactions


def test_list_interactions_consults_no_runtime_and_no_access_check():
    body = inspect.getsource(service.list_interactions).split('"""')[-1]
    for name in ("runtime", "authoriz", "get_context", "ai_access", "commit", "rollback"):
        assert name not in body.lower(), name
