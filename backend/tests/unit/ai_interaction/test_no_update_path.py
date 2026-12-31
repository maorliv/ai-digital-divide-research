"""No update or delete path (Spec 04, task 4.1; Requirement 7.6; design I-14, AP-15).

The module's routes are `GET` and `POST` only, and no service or repository operation updates
or deletes a record. Checked statically over the module's source.
"""

import ast
import re
from pathlib import Path

from fastapi.routing import APIRoute

import app.modules.ai_interaction as module
from app.modules.ai_interaction.repository import InteractionRepository
from app.modules.ai_interaction.router import router
from app.modules.ai_interaction.service import ChatService

SOURCES = sorted(Path(module.__file__).parent.glob("*.py"))
WRITE_SQL = re.compile(r"\b(UPDATE|DELETE|TRUNCATE)\b", re.IGNORECASE)
WRITE_CALLS = {"delete", "merge", "bulk_update_mappings", "bulk_save_objects"}


def test_the_routes_are_get_and_post_only():
    methods = {m for route in router.routes if isinstance(route, APIRoute) for m in route.methods}
    assert methods == {"GET", "POST"}


def test_no_service_or_repository_operation_updates_or_deletes():
    for cls in (ChatService, InteractionRepository):
        names = [n for n in vars(cls) if not n.startswith("__")]
        assert not [n for n in names if "update" in n or "delete" in n], cls.__name__


def test_the_module_source_has_no_update_or_delete_statement():
    for path in SOURCES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and "sqlalchemy" in node.module:
                assert not {a.name for a in node.names} & {"update", "delete"}, path.name
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in WRITE_CALLS, path.name
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "text"
            ):
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        assert not WRITE_SQL.search(arg.value), path.name
