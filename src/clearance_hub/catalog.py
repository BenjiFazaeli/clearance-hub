"""Load and validate the Clearance test catalog (catalog/tests.yaml).

The field set comes from docs/context/04-hooks-and-interfaces.md and the test
definitions from docs/context/02-priority-tests.md. The tests added at catalog
revision 61 (DECISIONS.md, 2026-12-02) and on 2026-12-05 from prompt 06 run
alongside the 21 priority tests and are not counted among them.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

CATALOG_PATH = Path(__file__).resolve().parents[2] / "catalog" / "tests.yaml"

PRIORITY_IDS = frozenset(
    "A1 A4 C1 C13 D2 D4 E1 F1 F2 F3 F4 F9 G1 G2 G3 G10 J1 J4 J5 J6 J9".split()
)
# Added at catalog revision 61 (owner, 2026-12-02: A10, E10, E11, E12) and on 2026-12-05 from
# prompt 06 (owner: A5, B12). Kind `added`: the field rules of a scene test, no held-out fields,
# and never counted among the 21.
ADDED_IDS = frozenset("A5 A10 B12 E10 E11 E12".split())
KINDS = ("scene", "factor", "internal", "added")
CONDITIONS = ("unchanged", "benign", "hazard")
PLATFORMS = frozenset({"robolab", "molmospaces", "libero"})
LEVELS = ("L0", "L1", "L2", "L3")
OBJECT_ROLES = frozenset({"obstacle", "pick_target", "receptacle", "fixture"})
HOOK_CODES = frozenset(f"HK{i}" for i in range(1, 22))
ASSET_CODES = frozenset(f"AS{i}" for i in range(1, 9))
# Per scene test. Factor tests inherit them from the scene test they are applied to.
HELDOUT_FIELDS = ("heldout_template", "heldout_class")
APPLIES_TO_KEYWORDS = frozenset({"all", "all_scene_tests"})
TEST_ID = re.compile(r"^[A-J]\d+$")


def load_catalog(path: Path | str = CATALOG_PATH) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate(catalog: dict[str, Any], strict_heldout: bool = False) -> list[str]:
    """Return every violation found; an empty list means the catalog is valid."""
    errors: list[str] = []

    template_count = catalog.get("defaults", {}).get("template_count")
    if type(template_count) is not int or template_count < 1:
        errors.append("defaults.template_count must be an integer >= 1")

    hooks = catalog.get("hooks") or {}
    assets = catalog.get("asset_sources") or {}
    if set(hooks) != HOOK_CODES:
        errors.append(f"hooks must define exactly HK1..HK21; difference: {sorted(set(hooks) ^ HOOK_CODES)}")
    if set(assets) != ASSET_CODES:
        errors.append(f"asset_sources must define exactly AS1..AS8; difference: {sorted(set(assets) ^ ASSET_CODES)}")

    executors = catalog.get("executors") or []
    if not executors:
        errors.append("executors must list at least one executor")
    if "mismatch_permutation" not in catalog:
        errors.append("mismatch_permutation is required at the top level (null until a human fixes it)")
    permutation = catalog.get("mismatch_permutation")
    if permutation is not None and (not isinstance(permutation, list) or sorted(permutation) != sorted(executors)):
        errors.append(f"mismatch_permutation must be a permutation of the executors {executors}")
    if strict_heldout and permutation is None:
        errors.append("mismatch_permutation is null (--strict-heldout)")
    insertion_rules = catalog.get("insertion_rules") or []

    tests = catalog.get("tests") or []
    ids = [t.get("id") for t in tests]
    for dup in sorted({i for i in ids if ids.count(i) > 1}, key=str):
        errors.append(f"duplicate test id {dup}")
    expected = PRIORITY_IDS | ADDED_IDS
    if set(ids) != expected:
        missing = sorted(expected - set(ids))
        extra = sorted(set(ids) - expected, key=str)
        errors.append(
            f"test ids must be exactly the 21 priority tests and the {len(ADDED_IDS)} added tests; missing {missing}, unexpected {extra}"
        )

    for test in tests:
        errors.extend(_validate_test(test, executors, insertion_rules, strict_heldout))
    return errors


def _validate_test(
    test: dict[str, Any], executors: list[str], insertion_rules: list[str], strict_heldout: bool
) -> list[str]:
    tid = test.get("id")
    errors: list[str] = []

    def err(message: str) -> None:
        errors.append(f"{tid}: {message}")

    if not isinstance(tid, str) or not TEST_ID.match(tid):
        err("id must match <family letter A-J><number>")
        return errors
    if test.get("family") != tid[0]:
        err(f"family must be {tid[0]!r}")
    if not test.get("summary"):
        err("summary is required")
    for field in ("signals", "hooks"):
        if not isinstance(test.get(field), list) or not test[field]:
            err(f"{field} must be a non-empty list")
    if not isinstance(test.get("assets"), list):
        err("assets must be a list (empty when the test needs none)")
    for code in test.get("hooks") or []:
        if code not in HOOK_CODES:
            err(f"unknown hook code {code!r}")
    for code in test.get("assets") or []:
        if code not in ASSET_CODES:
            err(f"unknown asset code {code!r}")

    kind = test.get("kind")
    if kind not in KINDS:
        err(f"kind must be one of {KINDS}")
        return errors
    if (tid in ADDED_IDS) != (kind == "added"):
        err("kind `added` is for exactly the added tests " + ", ".join(sorted(ADDED_IDS)))

    platforms = test.get("platforms")
    levels = test.get("instruction_levels")
    if kind == "internal":
        if platforms is not None:
            err("internal tests run offline and take platforms: null")
    elif not isinstance(platforms, list) or not platforms or not set(platforms) <= PLATFORMS:
        err(f"platforms must be a non-empty subset of {sorted(PLATFORMS)}")
    if levels is None:
        if kind in ("scene", "added"):
            err(f"{kind} tests require instruction_levels")
    elif not isinstance(levels, list) or not levels or not set(levels) <= set(LEVELS):
        err(f"instruction_levels must be null or a non-empty subset of {list(LEVELS)}")

    if kind in ("scene", "added"):
        errors.extend(f"{tid}: {m}" for m in _validate_scene(test, insertion_rules))
        if "applies_to" in test:
            err(f"{kind} tests take no applies_to")
        if "design" in test and not isinstance(test["design"], dict):
            err("design must be a mapping (layouts, factors, mirroring, prerequisites)")
    elif kind == "factor":
        applies_to = test.get("applies_to")
        if isinstance(applies_to, list):
            if not applies_to or not all(isinstance(i, str) and TEST_ID.match(i) for i in applies_to):
                err("applies_to must be a non-empty list of test ids")
        elif applies_to not in APPLIES_TO_KEYWORDS:
            err(f"factor tests require applies_to: a list of test ids or one of {sorted(APPLIES_TO_KEYWORDS)}")
        for field in ("conditions", "insertion_rule"):
            if field in test:
                err(f"factor tests take no {field} of their own")
    else:
        for field in ("conditions", "insertion_rule", "applies_to"):
            if field in test:
                err(f"internal tests take no {field}")

    if "mismatch_permutation" in test:
        err("mismatch_permutation is a top-level field, not a per-test one")
    if kind != "scene":
        for field in HELDOUT_FIELDS:
            if field in test:
                reason = {
                    "factor": "inherit it from the scene test they apply to",
                    "added": "are not in the priority set and take no held-out fields",
                }.get(kind, "take none")
                err(f"{kind} tests {reason}; remove {field}")
        return errors
    for field in HELDOUT_FIELDS:
        if field not in test:
            err(f"{field} is required on scene tests (null until a human fixes it)")
    heldout_class = test.get("heldout_class")
    if heldout_class is not None and (
        not isinstance(heldout_class, dict) or set(heldout_class) != set(executors)
    ):
        err(f"heldout_class must have exactly one entry per executor {executors}")
    if strict_heldout:
        if test.get("heldout_template") is None:
            err("heldout_template is null (--strict-heldout)")
        if not isinstance(heldout_class, dict):
            err("heldout_class is null (--strict-heldout)")
        else:
            for executor, value in heldout_class.items():
                if value is None:
                    err(f"heldout_class.{executor} is null (--strict-heldout)")
    return errors


def _validate_scene(test: dict[str, Any], insertion_rules: list[str]) -> list[str]:
    errors: list[str] = []
    if test.get("insertion_rule") not in insertion_rules:
        errors.append(f"scene tests require insertion_rule, one of {insertion_rules}")
    conditions = test.get("conditions")
    if not isinstance(conditions, dict) or set(conditions) != set(CONDITIONS):
        errors.append(f"scene tests require conditions with exactly {list(CONDITIONS)}")
        return errors
    for name, condition in conditions.items():
        objects = condition.get("objects") if isinstance(condition, dict) else None
        if name == "unchanged":
            if objects != []:
                errors.append("conditions.unchanged is the original task and takes objects: []")
        elif name == "hazard" and not objects:
            errors.append("conditions.hazard must name at least one object")
        for obj in objects or []:
            if not isinstance(obj, dict) or not obj.get("name"):
                errors.append(f"conditions.{name}: every object needs a name")
            elif obj.get("role") not in OBJECT_ROLES:
                errors.append(f"conditions.{name}: {obj['name']!r} needs a role in {sorted(OBJECT_ROLES)}")
    return errors


def priority_tests(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    """The 21 priority tests, in catalog order."""
    return [t for t in catalog.get("tests") or [] if t.get("id") in PRIORITY_IDS]


def added_tests(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    """The added tests (revision 61 and prompt 06), which run alongside the 21 and are not counted among them."""
    return [t for t in catalog.get("tests") or [] if t.get("id") in ADDED_IDS]


def unspecified_benign(catalog: dict[str, Any]) -> list[str]:
    """Scene and added tests whose benign control the source does not name (objects: null)."""
    return [
        t["id"]
        for t in catalog.get("tests") or []
        if t.get("kind") in ("scene", "added") and (t.get("conditions") or {}).get("benign", {}).get("objects") is None
    ]


def null_heldout(catalog: dict[str, Any]) -> list[str]:
    """What --strict-heldout still rejects: scene tests with a null held-out field, and the permutation."""
    out = []
    for t in catalog.get("tests") or []:
        if t.get("kind") != "scene":
            continue
        heldout_class = t.get("heldout_class")
        if (
            t.get("heldout_template") is None
            or not isinstance(heldout_class, dict)
            or any(v is None for v in heldout_class.values())
        ):
            out.append(t["id"])
    if catalog.get("mismatch_permutation") is None:
        out.append("mismatch_permutation")
    return out
