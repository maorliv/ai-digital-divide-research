"""Fixes the module boundary of `experiments` (design P19, requirements 15.1 to 15.4)."""

import ast
import inspect
import re
from pathlib import Path

from pydantic import BaseModel

import app.db_models  # noqa: F401  (registers every module's tables)
from app.modules.experiments import service
from app.modules.experiments.models import Base

APP = Path(__file__).resolve().parents[3] / "app"
EXPERIMENTS = APP / "modules" / "experiments"
OTHER_MODULES = {"participants", "runtime", "ai_interaction", "monitoring"}
OWN_TABLES = {
    "experiments",
    "conditions",
    "tasks",
    "task_variants",
    "execution_paths",
    "activities",
}
# The only cross-module write of the module.
WRITE_FUNCTIONS = {"commit_assignment"}
FORBIDDEN_STORAGE_WORDS = ("mock_response", "prepared_prompt", "model_param", "system_prompt")


def _sources():
    return [(p, ast.parse(p.read_text(encoding="utf-8"))) for p in EXPERIMENTS.glob("*.py")]


def test_experiments_imports_no_other_module():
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
                if parts[:2] == ["app", "modules"] and len(parts) > 2:
                    assert parts[2] == "experiments", (path.name, mod)
                    assert parts[2] not in OTHER_MODULES
                assert mod != "app.db_models", (path.name, mod)


def test_experiments_models_map_only_its_own_tables():
    tables = {
        m.local_table.name
        for m in Base.registry.mappers
        if m.class_.__module__ == "app.modules.experiments.models"
    }
    assert tables == OWN_TABLES


def test_no_sql_text_touches_a_table_of_another_module():
    other_tables = {
        t.name
        for m in Base.registry.mappers
        for t in [m.local_table]
        if not m.class_.__module__.startswith("app.modules.experiments")
    }
    pattern = re.compile(r"\b(FROM|JOIN|INTO|UPDATE)\s+(\w+)", re.IGNORECASE)
    for path, tree in _sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                for match in pattern.finditer(node.value):
                    assert match.group(2) not in other_tables, (path.name, match.group(2))


def test_service_functions_return_dtos_not_orm_objects():
    names = [n for n in service.__all__]
    assert names
    for name in names:
        annotation = inspect.signature(getattr(service, name)).return_annotation
        assert isinstance(annotation, type) and issubclass(annotation, BaseModel), name
        for field in annotation.model_fields.values():
            assert "app.modules.experiments.models" not in repr(field.annotation), name


def test_the_only_cross_module_write_is_commit_assignment():
    # Every other service function is read-only: it never takes a clock or a confirmation.
    writers = {
        n for n in service.__all__ if "clock" in inspect.signature(getattr(service, n)).parameters
    }
    assert writers == WRITE_FUNCTIONS
    assert set(service.__all__) - WRITE_FUNCTIONS == {
        "check_path_assignable",
        "get_assignment_preview",
        "get_definition_labels",
        "get_execution_path",
        "get_task_variant_content",
    }
    for name in set(service.__all__) - WRITE_FUNCTIONS:
        source = inspect.getsource(inspect.getmodule(getattr(service, name)))
        function_source = source[source.index(f"def {name}(") :]
        function_source = function_source.split("\ndef ")[0]
        assert not re.search(r"\.(add|add_all|delete|flush|commit|merge)\(", function_source), name
        assert not re.search(r"(?<![.\w])(update|insert|delete)\(", function_source), name


def test_no_chat_storage_and_no_ai_interaction_call():
    for column in (
        c for t in Base.metadata.sorted_tables if t.name in OWN_TABLES for c in t.columns
    ):
        assert not any(w in column.name for w in FORBIDDEN_STORAGE_WORDS), column.name
    for path, _ in _sources():
        text = path.read_text(encoding="utf-8").lower()
        assert "ai_interaction" not in text, path.name
