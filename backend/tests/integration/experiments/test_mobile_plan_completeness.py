"""Batch 9, tasks 9.2 and 9.3: the `mobile_plan` completeness rule and its typed output."""

import copy
import uuid

import pytest

from app.modules.experiments import service
from app.modules.experiments.path_rules import VARIANT_CONTENT_INCOMPLETE
from tests.integration.experiments.conftest import (
    BASE,
    create_experiment,
    create_task,
    create_variant,
)
from tests.integration.experiments.test_get_execution_path import _freeze

INSTRUCTIONS = "instructions"
SCENARIO = "scenario"


def _offer(index: int) -> dict:
    return {
        "company": f"company {index}",
        "plan_name": f"plan {index}",
        "advertised_price": f"{index}0",
        "data_allowance": f"{index}00 GB",
        "marketing_text": "",
        "tabs": {
            "plan_details": f"details {index}",
            "domestic_browsing": "",
            "clarifications": "",
            "countries": [],
        },
    }


def _content() -> dict:
    return {"task_type": "mobile_plan", "schema_version": 1, "offers": [_offer(1), _offer(2)]}


def _with_field(content: dict, key: str, value: str) -> dict:
    """Return a copy of `content` with the offer field at `offers.<i>.<name>[.tabs.<name>]` set."""
    out = copy.deepcopy(content)
    _, index, *path = key.split(".")
    target = out["offers"][int(index)]
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    return out


REQUIRED_OFFER_KEYS = [
    f"offers.{i}.{name}"
    for i in (0, 1)
    for name in ("company", "plan_name", "advertised_price", "data_allowance", "tabs.plan_details")
]


def _setup(client):
    experiment = create_experiment(client)
    task = create_task(client, experiment, task_type="mobile_plan")
    conditions = {
        c["key"]: c["id"]
        for c in client.get(f"{BASE}/experiments/{experiment}").json()["conditions"]
    }
    return experiment, task, conditions


def _variant(client, experiment: str, task: str):
    return client.get(f"{BASE}/experiments/{experiment}").json()["tasks"][0]["variants"][0]


def _preview_path(client, schema_session, experiment, variant_id, conditions):
    path = client.post(f"{BASE}/experiments/{experiment}/paths", json={"name": "p"}).json()["id"]
    response = client.put(
        f"{BASE}/paths/{path}",
        json={
            "name": "p",
            "activities": [{"task_variant_id": variant_id, "condition_id": conditions["ai"]}],
        },
    )
    assert response.status_code == 200, response.text
    return path


def _preview(schema_session, experiment, path):
    preview = service.get_assignment_preview(schema_session, uuid.UUID(experiment))
    (entry,) = [p for p in preview.paths if str(p.path_id) == path]
    return entry


def _complete_variant(client, experiment, task, conditions, schema_session):
    variant_id = create_variant(
        client, task, instructions=INSTRUCTIONS, scenario=SCENARIO, content=_content()
    )
    path = _preview_path(client, schema_session, experiment, variant_id, conditions)
    return variant_id, path


def test_a_complete_variant_reports_nothing_missing_and_is_assignable(client, schema_session):
    experiment, task, conditions = _setup(client)
    variant_id, path = _complete_variant(client, experiment, task, conditions, schema_session)
    assert _variant(client, experiment, task)["missing_fields"] == []
    entry = _preview(schema_session, experiment, path)
    assert entry.assignable and entry.issues == []
    assert service.check_path_assignable(schema_session, path).assignable is True


@pytest.mark.parametrize("key", ["instructions", "scenario", *REQUIRED_OFFER_KEYS])
@pytest.mark.parametrize("blank", ["", "  \n\t "])
def test_each_required_field_makes_the_variant_incomplete_until_it_is_filled(
    client, schema_session, key, blank
):
    experiment, task, conditions = _setup(client)
    variant_id, path = _complete_variant(client, experiment, task, conditions, schema_session)
    complete = {"instructions": INSTRUCTIONS, "scenario": SCENARIO, "content": _content()}

    if key in ("instructions", "scenario"):
        blanked = {**complete, key: blank}
    else:
        blanked = {**complete, "content": _with_field(_content(), key, blank)}
    response = client.patch(f"{BASE}/variants/{variant_id}", json=blanked)
    assert response.status_code == 200, response.text
    assert response.json()["missing_fields"] == [key]

    entry = _preview(schema_session, experiment, path)
    assert not entry.assignable
    assert [i.code for i in entry.issues] == [VARIANT_CONTENT_INCOMPLETE]
    check = service.check_path_assignable(schema_session, path)
    assert (check.assignable, check.reason_code) == (False, VARIANT_CONTENT_INCOMPLETE)

    response = client.patch(f"{BASE}/variants/{variant_id}", json=complete)
    assert response.status_code == 200, response.text
    assert response.json()["missing_fields"] == []
    assert _preview(schema_session, experiment, path).assignable


def test_optional_fields_may_stay_blank(client, schema_session):
    experiment, task, conditions = _setup(client)
    variant_id, path = _complete_variant(client, experiment, task, conditions, schema_session)
    # The helper content already leaves marketing text, browsing, clarifications and countries
    # empty; a variant with none of the optional keys at all is equally complete.
    minimal = {
        "task_type": "mobile_plan",
        "offers": [
            {k: v for k, v in _offer(i).items() if k in ("company", "plan_name")}
            | {
                "advertised_price": "1",
                "data_allowance": "2",
                "tabs": {"plan_details": "d"},
            }
            for i in (1, 2)
        ],
    }
    response = client.patch(f"{BASE}/variants/{variant_id}", json={"content": minimal})
    assert response.status_code == 200, response.text
    assert response.json()["missing_fields"] == []
    assert _preview(schema_session, experiment, path).assignable


def test_an_incomplete_draft_is_accepted_and_lists_every_missing_key(client):
    experiment, task, _ = _setup(client)
    create_variant(
        client, task, content={"task_type": "mobile_plan", "offers": [{}, {"company": "x"}]}
    )
    missing = _variant(client, experiment, task)["missing_fields"]
    assert missing[:2] == ["instructions", "scenario"]
    assert "offers.0.company" in missing
    assert "offers.1.company" not in missing
    assert "offers.1.tabs.plan_details" in missing


def test_a_plain_text_path_is_unaffected(client, schema_session):
    experiment = create_experiment(client)
    task = create_task(client, experiment)
    variant_id = create_variant(client, task, instructions="only instructions")
    conditions = {
        c["key"]: c["id"]
        for c in client.get(f"{BASE}/experiments/{experiment}").json()["conditions"]
    }
    path = _preview_path(client, schema_session, experiment, variant_id, conditions)
    assert _preview(schema_session, experiment, path).assignable


def test_content_is_returned_under_a_reference_in_stored_order_and_exactly_as_entered(
    client, schema_session
):
    experiment, task, conditions = _setup(client)
    content = _content()
    content["offers"][0]["company"] = "  second alphabetically ׳©׳׳•׳\r\n  "
    content["offers"][0]["marketing_text"] = "  ׳˜׳§׳¡׳˜\n\n׳©׳•׳¨׳”  "
    content["offers"][0]["tabs"]["countries"] = ["  Atlantis ", "Narnia"]
    content["offers"][1]["company"] = "a first alphabetically"
    variant_id = create_variant(
        client, task, instructions=" keep  me ", scenario="scene\n", content=content
    )
    ref = _freeze(schema_session, experiment)

    result = service.get_task_variant_content(schema_session, uuid.UUID(variant_id), ref)

    assert result.instructions == " keep  me "
    assert result.scenario == "scene\n"
    assert result.content.task_type == "mobile_plan"
    assert result.content.schema_version == 1
    assert result.content.model_dump(mode="json") == content
    assert [o.company for o in result.content.offers] == [
        content["offers"][0]["company"],
        content["offers"][1]["company"],
    ]
    assert set(result.model_dump()) == {"instructions", "scenario", "content"}


def test_mobile_plan_and_plain_text_return_their_own_shapes(client, schema_session):
    experiment, task, _ = _setup(client)
    plain_task = create_task(client, experiment, "plain", description="researcher only")
    plan = create_variant(client, task, instructions="i", scenario="s", content=_content())
    plain = create_variant(client, plain_task, instructions="i")
    ref = _freeze(schema_session, experiment)

    plan_out = service.get_task_variant_content(schema_session, uuid.UUID(plan), ref)
    plain_out = service.get_task_variant_content(schema_session, uuid.UUID(plain), ref)

    assert set(plan_out.content.model_dump()) == {"task_type", "schema_version", "offers"}
    assert set(plain_out.content.model_dump()) == {
        "task_type",
        "schema_version",
        "source_materials",
    }
    assert "researcher only" not in str(plan_out.model_dump())


def test_referenced_content_is_unchanged_by_later_failed_edits(client, schema_session):
    experiment, task, _ = _setup(client)
    variant_id = create_variant(client, task, instructions="i", scenario="s", content=_content())
    ref = _freeze(schema_session, experiment)
    before = service.get_task_variant_content(schema_session, uuid.UUID(variant_id), ref)

    edit = {"content": _with_field(_content(), "offers.0.company", "changed")}
    assert client.patch(f"{BASE}/variants/{variant_id}", json=edit).status_code == 409

    after = service.get_task_variant_content(schema_session, uuid.UUID(variant_id), ref)
    assert after == before
