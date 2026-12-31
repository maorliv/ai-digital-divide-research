import ast
import inspect
from pathlib import Path
from uuid import uuid4

import pytest

from app.modules.ai_interaction.errors import (
    CHAT_UNAVAILABLE,
    INVALID_CREDENTIAL,
    Refusal,
    TechnicalFailure,
)
from app.modules.ai_interaction.gateways import ParticipantsGateway, RuntimeGateway

MODULE = Path(__file__).resolve().parents[3] / "app" / "modules" / "ai_interaction"
# Stands for the caller's session; only its identity is checked.
SESSION = object()


class InvalidCredential(Exception):
    pass


class NotAssigned(Exception):
    pass


class ActivityNotFound(Exception):
    pass


class Ctx:
    ai_access_allowed = True
    activity_active = False


def _raiser(exc):
    def fn(*_args):
        raise exc

    return fn


def test_identify_returns_participant_id():
    pid = uuid4()
    assert ParticipantsGateway(lambda _c: pid).identify("c") == pid


def test_invalid_credential_becomes_refusal():
    with pytest.raises(Refusal) as err:
        ParticipantsGateway(_raiser(InvalidCredential())).identify("c")
    assert err.value.code == INVALID_CREDENTIAL


def test_unexpected_identify_error_becomes_technical_failure():
    with pytest.raises(TechnicalFailure):
        ParticipantsGateway(_raiser(RuntimeError("boom"))).identify("c")


def test_context_is_mapped_to_dto():
    ctx = RuntimeGateway(lambda _db, _p, _a: Ctx()).get_context(SESSION, uuid4(), uuid4())
    assert (ctx.ai_access_allowed, ctx.activity_active) == (True, False)


def test_context_read_receives_the_session_first():
    seen = []
    participant_id, activity_id = uuid4(), uuid4()

    def context(*args):
        seen.append(args)
        return Ctx()

    RuntimeGateway(context).get_context(SESSION, participant_id, activity_id)

    assert seen == [(SESSION, participant_id, activity_id)]


def test_default_binding_has_the_runtime_provider_signature():
    # The fakes take (db, participant_id, activity_id); so must the real provider, or the
    # default binding fails at call time with a TypeError that only the real app shows.
    from app.modules.runtime.service import get_activity_context

    positional = [
        name
        for name, parameter in inspect.signature(get_activity_context).parameters.items()
        if parameter.default is inspect.Parameter.empty
    ]
    assert positional == ["db", "participant_id", "activity_id"]


@pytest.mark.parametrize("exc", [NotAssigned(), ActivityNotFound()])
def test_named_runtime_errors_become_refusal(exc):
    with pytest.raises(Refusal) as err:
        RuntimeGateway(_raiser(exc)).get_context(SESSION, uuid4(), uuid4())
    assert err.value.code == CHAT_UNAVAILABLE


def test_unexpected_runtime_error_becomes_technical_failure():
    with pytest.raises(TechnicalFailure):
        RuntimeGateway(_raiser(ValueError("boom"))).get_context(SESSION, uuid4(), uuid4())


def test_unresolvable_provider_fails_closed():
    # The default binding of a provider that is not merged raises ImportError at call time.
    with pytest.raises(TechnicalFailure):
        RuntimeGateway(_raiser(ImportError())).get_context(SESSION, uuid4(), uuid4())


def test_no_module_file_imports_another_module_or_reads_foreign_tables():
    for path in MODULE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                parts = node.module.split(".")
                if parts[:2] == ["app", "modules"] and len(parts) > 2:
                    assert parts[2] == "ai_interaction", (path.name, node.module)
                assert node.module != "app.db_models", path.name
    assert "ForeignKey" not in (MODULE / "models.py").read_text(encoding="utf-8")
