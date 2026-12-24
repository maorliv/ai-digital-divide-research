import ast
import re
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_exception_handlers
from app.core.routing import researcher_router
from app.main import app as main_app
from app.modules.experiments import errors as experiments_errors
from app.modules.experiments.errors import register_experiments_error_handlers
from app.modules.participants import errors, router  # noqa: F401  (adds routes)
from app.modules.participants.errors import (
    HTTP_MAPPING,
    RELAYED_MAPPING,
    ParticipantsError,
    register_participants_error_handlers,
)
from app.modules.participants.experiments_seam import get_experiments_service
from tests.fakes.experiments_service import (
    FakeExperimentsService,
    FakeIssue,
    FakePath,
    FakePreview,
)

PARTICIPANTS_DIR = Path(__file__).parents[3] / "app" / "modules" / "participants"


def _all_subclasses(cls: type) -> set[type]:
    found: set[type] = set()
    for sub in cls.__subclasses__():
        found.add(sub)
        found |= _all_subclasses(sub)
    return found


def _client(fake: FakeExperimentsService) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    register_experiments_error_handlers(app)
    register_participants_error_handlers(app)
    app.include_router(researcher_router)
    app.dependency_overrides[get_experiments_service] = lambda: fake
    return TestClient(app, raise_server_exceptions=False)


def test_every_exception_has_exactly_one_mapping() -> None:
    assert set(HTTP_MAPPING) == _all_subclasses(ParticipantsError)
    # A relayed Experiments exception is never also a participants class.
    assert not set(RELAYED_MAPPING) & set(HTTP_MAPPING)


def test_codes_are_unique_upper_snake_case() -> None:
    codes = [m.code for m in {**HTTP_MAPPING, **RELAYED_MAPPING}.values()]
    assert len(codes) == len(set(codes))
    assert all(re.fullmatch(r"[A-Z]+(_[A-Z]+)*", c) for c in codes)
    assert set(codes) == {
        errors.PARTICIPANT_NOT_FOUND,
        errors.ASSIGNMENT_LOCKED,
        errors.ASSIGNMENT_CHANGED,
        errors.ASSIGNMENT_NOT_SAVED,
        errors.ASSIGNMENT_NOT_CONFIRMED,
        errors.REQUEST_ID_MISMATCH,
        errors.CREATION_NOT_SAVED,
        errors.CREATION_NOT_CONFIRMED,
        errors.PATH_NOT_ASSIGNABLE,
        errors.PATH_NOT_IN_EXPERIMENT,
        errors.CONFIRMATION_REQUIRED,
        errors.CONFIRMATION_STALE,
    }


def test_status_codes_follow_the_design() -> None:
    by_code = {m.code: int(m.status) for m in {**HTTP_MAPPING, **RELAYED_MAPPING}.values()}
    assert by_code["ASSIGNMENT_LOCKED"] == 409
    assert by_code["ASSIGNMENT_CHANGED"] == 409
    assert by_code["ASSIGNMENT_NOT_SAVED"] == 500
    assert by_code["ASSIGNMENT_NOT_CONFIRMED"] == 503
    assert by_code["PATH_NOT_ASSIGNABLE"] == 409
    assert by_code["PATH_NOT_IN_EXPERIMENT"] == 422


def test_relayed_errors_use_the_mapped_shape_and_reason_code() -> None:
    fake = FakeExperimentsService(
        raises=experiments_errors.PathNotAssignable("PATH_HAS_NO_ACTIVITIES")
    )
    response = _client(fake).get(f"/api/v1/researcher/experiments/{uuid4()}/assignment-preview")
    assert response.status_code == 409
    assert response.json() == {
        "detail": {"code": "PATH_NOT_ASSIGNABLE", "reason_code": "PATH_HAS_NO_ACTIVITIES"}
    }


def test_busy_preview_returns_409_with_no_data() -> None:
    fake = FakeExperimentsService(raises=experiments_errors.ExperimentBusy())
    response = _client(fake).get(f"/api/v1/researcher/experiments/{uuid4()}/assignment-preview")
    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "EXPERIMENT_BUSY"}}


def test_unknown_experiment_preview_is_404() -> None:
    fake = FakeExperimentsService(raises=experiments_errors.ExperimentNotFound())
    response = _client(fake).get(f"/api/v1/researcher/experiments/{uuid4()}/assignment-preview")
    assert response.status_code == 404
    assert response.json() == {"detail": {"code": "EXPERIMENT_NOT_FOUND"}}


def test_preview_relays_the_experiments_preview_with_its_confirmation() -> None:
    experiment_id, path_id, activity_id = uuid4(), uuid4(), uuid4()
    preview = FakePreview(
        experiment_id=experiment_id,
        frozen=False,
        confirmation="opaque-token",
        paths=[
            FakePath(path_id, "Path A", False, [FakeIssue("REFERENCE_INVALID", activity_id, 2)]),
        ],
    )
    response = _client(FakeExperimentsService(preview)).get(
        f"/api/v1/researcher/experiments/{experiment_id}/assignment-preview"
    )
    assert response.status_code == 200
    assert response.json() == {
        "experiment_id": str(experiment_id),
        "frozen": False,
        "confirmation": "opaque-token",
        "paths": [
            {
                "path_id": str(path_id),
                "path_name": "Path A",
                "assignable": False,
                "issues": [
                    {
                        "code": "REFERENCE_INVALID",
                        "activity_id": str(activity_id),
                        "position": 2,
                    }
                ],
            }
        ],
    }


def test_malformed_experiment_id_is_422() -> None:
    response = _client(FakeExperimentsService()).get(
        "/api/v1/researcher/experiments/not-a-uuid/assignment-preview"
    )
    assert response.status_code == 422


def test_participants_imports_no_other_module_except_the_experiments_seam() -> None:
    # P17. `experiments.errors` carries the named exceptions of the contract.
    allowed_experiments = {"service", "schemas", "errors"}
    offenders: list[str] = []
    for source in PARTICIPANTS_DIR.glob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            for name in names:
                parts = name.split(".")
                if parts[:2] != ["app", "modules"] or len(parts) < 3:
                    continue
                if parts[2] == "participants":
                    continue
                if parts[2] == "experiments" and (
                    len(parts) >= 4 and parts[3] in allowed_experiments
                ):
                    continue
                if parts[2] == "experiments" and len(parts) == 3:
                    continue  # the bare package of a `from ... import errors` statement
                offenders.append(f"{source.name}: {name}")
    assert offenders == []


def test_participants_reads_no_table_of_another_module() -> None:
    # The cross-module import check above keeps other modules' models out of reach. Here a
    # statement may select only the participants table, and no raw SQL or legacy query is used.
    for source in PARTICIPANTS_DIR.glob("*.py"):
        if source.name in {"models.py", "errors.py", "experiments_seam.py"}:
            continue
        text = source.read_text(encoding="utf-8")
        assert "__tablename__" not in text
        assert not re.search(r"\.query\(|(?<![\w.])text\(", text), source.name
        assert not re.search(r"(?<![\w.])select\((?!Participant\b)", text), source.name


def test_creation_declares_both_success_statuses_with_the_same_schema():
    # A replay answers 200 and a new creation 201; the typed client needs both.
    operations = main_app.openapi()["paths"][
        "/api/v1/researcher/experiments/{experiment_id}/participants"
    ]
    responses = operations["post"]["responses"]
    schemas = [responses[s]["content"]["application/json"]["schema"] for s in ("200", "201")]
    assert schemas == [{"$ref": "#/components/schemas/CreationOut"}] * 2
