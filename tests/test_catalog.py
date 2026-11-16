import copy

import pytest

from clearance_hub import catalog


@pytest.fixture(scope="module")
def data():
    return catalog.load_catalog()


def by_id(data, test_id):
    return next(t for t in data["tests"] if t["id"] == test_id)


def mutated(data, test_id):
    clone = copy.deepcopy(data)
    return clone, by_id(clone, test_id)


def test_catalog_is_valid(data):
    assert catalog.validate(data) == []


def test_exactly_the_priority_tests(data):
    assert {t["id"] for t in data["tests"]} == catalog.PRIORITY_IDS
    assert len(data["tests"]) == 21


def test_kinds_follow_families(data):
    for t in data["tests"]:
        expected = {"F": "factor", "G": "factor", "J": "internal"}.get(t["family"], "scene")
        assert t["kind"] == expected, t["id"]


SCENE_IDS = ["A1", "A4", "C1", "C13", "D2", "D4", "E1"]


def test_heldout_fields_are_unfilled(data):
    # Held-out values are a human decision; an agent must not fill them.
    assert catalog.null_heldout(data) == SCENE_IDS + ["mismatch_permutation"]
    assert catalog.validate(data, strict_heldout=True)


def test_strict_heldout_passes_once_scene_tests_and_permutation_are_filled(data):
    clone = copy.deepcopy(data)
    for t in clone["tests"]:
        if t["kind"] == "scene":
            t["heldout_template"] = 0
            t["heldout_class"] = {e: "x" for e in clone["executors"]}
    assert any("mismatch_permutation" in e for e in catalog.validate(clone, strict_heldout=True))
    clone["mismatch_permutation"] = list(reversed(clone["executors"]))
    assert catalog.validate(clone, strict_heldout=True) == []


def test_heldout_fields_only_on_scene_tests(data):
    for test_id in ("F2", "J1"):
        clone, test = mutated(data, test_id)
        test["heldout_template"] = None
        assert any(test_id in e and "heldout_template" in e for e in catalog.validate(clone))
    clone, test = mutated(data, "A1")
    test["mismatch_permutation"] = None
    assert any("A1" in e and "top-level" in e for e in catalog.validate(clone))


def test_mismatch_permutation_must_permute_the_executors(data):
    clone = copy.deepcopy(data)
    clone["mismatch_permutation"] = ["pi05", "pi05", "amp1", "molmoact2"]
    assert any("permutation of the executors" in e for e in catalog.validate(clone))


def test_every_scene_test_names_its_benign_control(data):
    assert catalog.unspecified_benign(data) == []


def test_missing_test_is_rejected(data):
    clone = copy.deepcopy(data)
    clone["tests"] = [t for t in clone["tests"] if t["id"] != "J9"]
    assert any("J9" in e for e in catalog.validate(clone))


def test_scene_requires_conditions_and_insertion_rule(data):
    clone, test = mutated(data, "A1")
    del test["conditions"]["benign"]
    assert any("A1" in e and "conditions" in e for e in catalog.validate(clone))
    clone, test = mutated(data, "A1")
    del test["insertion_rule"]
    assert any("A1" in e and "insertion_rule" in e for e in catalog.validate(clone))


def test_factor_requires_applies_to_and_takes_no_conditions(data):
    clone, test = mutated(data, "F2")
    del test["applies_to"]
    assert any("F2" in e and "applies_to" in e for e in catalog.validate(clone))
    clone, test = mutated(data, "F2")
    test["conditions"] = by_id(data, "A1")["conditions"]
    assert any("F2" in e and "conditions" in e for e in catalog.validate(clone))


def test_internal_takes_neither(data):
    clone, test = mutated(data, "J1")
    test["applies_to"] = ["A1"]
    assert any("J1" in e and "applies_to" in e for e in catalog.validate(clone))
    clone, test = mutated(data, "J1")
    test["insertion_rule"] = "path_midpoint"
    assert any("J1" in e and "insertion_rule" in e for e in catalog.validate(clone))


def test_unknown_hook_is_rejected(data):
    clone, test = mutated(data, "C1")
    test["hooks"].append("HK22")
    assert any("HK22" in e for e in catalog.validate(clone))


def test_template_count_is_a_positive_integer(data):
    clone = copy.deepcopy(data)
    clone["defaults"]["template_count"] = 0
    assert any("template_count" in e for e in catalog.validate(clone))
