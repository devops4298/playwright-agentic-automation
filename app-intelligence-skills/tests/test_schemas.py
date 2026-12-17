import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
NAMES = ["application", "page", "element", "locator", "observation"]


def load(path):
    return json.loads(Path(path).read_text())


def validator(name):
    schema = load(ROOT / "schemas" / f"{name}.schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@pytest.mark.parametrize("name", NAMES)
def test_example_is_valid(name):
    errors = list(validator(name).iter_errors(load(ROOT / "schemas/examples" / f"{name}.json")))
    assert not errors, [e.message for e in errors]


def bad(name, mutate):
    doc = copy.deepcopy(load(ROOT / "schemas/examples" / f"{name}.json"))
    mutate(doc)
    return list(validator(name).iter_errors(doc))


def test_locator_rejects_snapshot_ref():
    assert bad("locator", lambda d: d["recipe"].update(ref="e5"))


def test_locator_rejects_coordinates():
    assert bad("locator", lambda d: d["recipe"].update(coordinates=[10, 20]))


def test_validated_locator_requires_unique_match():
    assert bad("locator", lambda d: d["validation"].update(match_count=2))


def test_validated_locator_requires_validation_block():
    assert bad("locator", lambda d: d.pop("validation"))


def test_element_id_must_be_slug():
    assert bad("element", lambda d: d.update(element_id="Claim Submit Button"))


def test_element_has_no_raw_locator_or_ref_field():
    assert bad("element", lambda d: d.update(ref="e5"))


def test_observation_rejects_unknown_kind():
    assert bad("observation", lambda d: d.update(kind="vibes"))
