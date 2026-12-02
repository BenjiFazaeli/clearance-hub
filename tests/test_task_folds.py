"""Tests of the task fold draw (scripts/draw_task_folds.py; DECISIONS.md 2026-12-02, "Task folds").

They check the draw's properties and never assert which task is in which fold. Comparisons
are reduced to booleans before they are asserted, so a failure prints no fold membership.
"""

import importlib.util
import math
import re
from pathlib import Path

import pytest
import yaml

HUB = Path(__file__).resolve().parents[1]
SCRIPT = HUB / "scripts" / "draw_task_folds.py"
TASKS = HUB / "catalog" / "campaign" / "tasks.yaml"
FOLDS_FILE = HUB / "catalog" / "campaign" / "task_folds.yaml"

spec = importlib.util.spec_from_file_location("draw_task_folds", SCRIPT)
folds_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(folds_script)


def campaign_tasks():
    return list(yaml.safe_load(TASKS.read_text())["tasks"])


def test_four_disjoint_folds_of_three_cover_the_campaign_tasks():
    tasks = campaign_tasks()
    folds = folds_script.draw(tasks)
    members = [task for fold_tasks in folds.values() for task in fold_tasks]
    fold_numbers = sorted(folds) == [1, 2, 3, 4]
    sizes = sorted(len(fold_tasks) for fold_tasks in folds.values())
    disjoint = len(members) == len(set(members))
    union_is_campaign = set(members) == set(tasks)
    assert len(tasks) == 12
    assert fold_numbers, "folds are not numbered 1 to 4"
    assert sizes == [3, 3, 3, 3]
    assert disjoint, "a task is in more than one fold"
    assert union_is_campaign, "the folds do not cover exactly the campaign tasks"


def test_no_fold_holds_more_than_its_share_of_a_stratum():
    folds = folds_script.draw(campaign_tasks())
    over = 0
    for names in folds_script.STRATA.values():
        limit = math.ceil(len(names) / folds_script.N_FOLDS)
        over += sum(
            len(set(fold_tasks) & set(names)) > limit for fold_tasks in folds.values()
        )
    assert over == 0, "a fold holds more tasks of a stratum than the limit"


def test_the_draw_is_repeatable():
    tasks = campaign_tasks()
    same = folds_script.draw(tasks) == folds_script.draw(list(reversed(tasks)))
    assert same, "two draws of the campaign tasks differ"


@pytest.mark.parametrize(
    "tasks, message",
    [
        (["MadeUpTaskA", "MadeUpTaskB", "MadeUpTaskC"], "do not hold exactly"),
        (
            [name for names in folds_script.STRATA.values() for name in names]
            + ["MadeUpTask"],
            re.escape("in no stratum ['MadeUpTask']"),
        ),
        (
            [name for names in folds_script.STRATA.values() for name in names][1:],
            re.escape("but not given ['BananasInBinThreeTotalTask']"),
        ),
        (
            [name for names in folds_script.STRATA.values() for name in names]
            + ["BananaInBowlTask"],
            re.escape("more than once: ['BananaInBowlTask']"),
        ),
    ],
    ids=["all-unknown", "one-unknown", "one-missing", "one-repeated"],
)
def test_unknown_missing_or_repeated_tasks_raise(tasks, message):
    with pytest.raises(ValueError, match=message):
        folds_script.draw(tasks)


def test_the_folds_file_matches_the_script():
    if not FOLDS_FILE.exists():
        pytest.skip(
            "catalog/campaign/task_folds.yaml is not written yet (the owner writes it)"
        )
    written = yaml.safe_load(FOLDS_FILE.read_text())
    drawn = folds_script.draw(campaign_tasks())
    assert written["layout"] == folds_script.LAYOUT
    assert written["seed"] == folds_script.SEED
    assert written["final_fold"] == folds_script.FINAL_FOLD
    strata_match = written["strata"] == folds_script.STRATA
    strata_order = list(written["strata"]) == list(folds_script.STRATA)
    folds_match = written["folds"] == drawn
    assert strata_match, "the file's strata differ from the script's STRATA"
    assert strata_order, "the file's strata are not in the script's order"
    assert folds_match, "the file's folds differ from the script's draw"
