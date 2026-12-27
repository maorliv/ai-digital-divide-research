"""Runtime start against content shaped like the real Experiments provider (Spec 03, S03-B03
review finding on PR #52): the provider returns its own content model, not Runtime's
`TaskContent`."""

from sqlalchemy import text

from app.core import seeding
from app.main import app
from app.modules.experiments import seed as _seed  # noqa: F401  (registers the seeder)
from app.modules.experiments import service as real_experiments
from app.modules.experiments.task_types import PlainTextContent
from app.modules.runtime.gateways import TaskVariantContent
from app.modules.runtime.router import get_experiments_gateway
from tests.integration.experiments.test_get_execution_path import _freeze
from tests.integration.runtime.test_start_activity import CODE, ENTRY, START, Flow


def test_provider_shaped_content_model_is_accepted(client, participants, experiments):
    """A different Pydantic class than Runtime's `TaskContent` still produces the payload."""
    flow = Flow(participants, experiments, (False,))
    variant = flow.activities[0].task_variant_id
    experiments._contents[(variant, flow.ref)] = TaskVariantContent.model_construct(
        instructions="provider instructions", scenario=None, content=PlainTextContent()
    )
    credential = client.post(ENTRY, json={"participant_code": CODE}).json()["credential"]
    response = client.post(START, json={}, headers={"Authorization": f"Bearer {credential}"})
    assert response.status_code == 200
    # `exclude_none` leaves an absent optional field absent, as the contract requires.
    assert response.json()["content"] == {"task_type": "plain_text", "schema_version": 1}


def test_start_works_against_the_real_experiments_provider(client, session, participants):
    seeding.run_seed(session, "minimum")
    experiment_id, path_id = session.execute(
        text("SELECT experiment_id, id FROM execution_paths ORDER BY name_key LIMIT 1")
    ).one()
    ref = _freeze(session, experiment_id)
    app.dependency_overrides[get_experiments_gateway] = lambda: real_experiments
    participant_id = participants.add_participant(CODE)
    participants.assign(participant_id, experiment_id, path_id, ref)
    credential = client.post(ENTRY, json={"participant_code": CODE}).json()["credential"]
    response = client.post(START, json={}, headers={"Authorization": f"Bearer {credential}"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["position"] == 1
    assert body["content"]["task_type"] == "plain_text"
    assert body["content"]["source_materials"]
