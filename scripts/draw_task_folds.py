#!/usr/bin/env python3
"""Draw the four task folds of the 12 campaign tasks (decision 22, narrowed 2026-12-02).

DECISIONS.md, 2026-12-02 (owner), "Task folds": four folds of three tasks replace the 8/4
task split. Layer development and the design choice use the hazard episodes of folds 1 to 3
only, each fitted quantity is fitted on two of them and tested on the third, and fold 4
(FINAL_FOLD) stays untouched until the design and its settings are frozen.

Pre-registration. The seed, the strata, their order and the dealing rule below were fixed
in this file, committed and pushed before anything computed the folds. They are never
changed, and the folds are never drawn again with other values.

The draw does not use Python's ``random`` module, whose algorithms may change between
versions. Every task gets the key ``sha256(f"{SEED}:{task}")``. The tasks are ordered by
stratum (in the order of STRATA) and, within a stratum, by key; the i-th task of that order
goes to group ``i % N_FOLDS``. Groups become folds 1 to 4 in the order of the keys
``sha256(f"{SEED}:fold:{group}")``. Anyone can recompute it from the task names alone.

This script writes nothing. It prints the keys, a table of the folds (episode lengths and
baseline successes are for reading only; the folds are never changed because of them) and
the content of ``catalog/campaign/task_folds.yaml``. The owner writes that file by hand; no
session writes it.

    python3 scripts/draw_task_folds.py [--tasks catalog/campaign/tasks.yaml]
"""

import argparse
import hashlib
import math
import sys
from pathlib import Path

import yaml

SEED = 20261202
N_FOLDS = 4
FINAL_FOLD = 4
# Ordered. Membership from each task's RoboLab success condition:
# object_in_container (bin or crate), object_in_container (bowl) or object_on_top (plate),
# object_on_top (another object), object_outside_of (container).
STRATA = {
    "in_bin_or_crate": [
        "BananasInBinThreeTotalTask",
        "BananasInCrateTask",
        "MustardInRightBinTask",
        "RubiksCubesInBinTask",
        "SmallerObjectButterInBinTask",
    ],
    "in_bowl_or_on_plate": [
        "BananaInBowlTask",
        "RubiksCubeOrBananaTask",
        "FruitsOnPlate3Task",
        "FruitsOnionToPlateTask",
    ],
    "on_top_of_object": ["ButterAboveRaisinTask", "MustardAboveRaisinTask"],
    "out_of_container": ["TakeMeasuringSpoonOutTask"],
}
FOLD_SIZE = 3

LAYOUT = "clearance.task_folds/1"
DRAWN = "2026-12-02"
SCRIPT = "scripts/draw_task_folds.py"
HUB = Path(__file__).resolve().parent.parent
DEFAULT_TASKS = HUB / "catalog" / "campaign" / "tasks.yaml"


def key(text: str) -> str:
    return hashlib.sha256(f"{SEED}:{text}".encode()).hexdigest()


def stratum_of(task: str) -> str:
    for stratum, members in STRATA.items():
        if task in members:
            return stratum
    raise ValueError(f"{task} is in no stratum")


def check_tasks(tasks: list[str]) -> None:
    """Raise ValueError unless the strata hold exactly `tasks`, each once."""
    members = [task for names in STRATA.values() for task in names]
    repeated_members = sorted({task for task in members if members.count(task) > 1})
    if repeated_members:
        raise ValueError(f"tasks in more than one stratum entry: {repeated_members}")
    repeated = sorted({task for task in tasks if tasks.count(task) > 1})
    if repeated:
        raise ValueError(f"tasks listed more than once: {repeated}")
    unknown = sorted(set(tasks) - set(members))
    missing = sorted(set(members) - set(tasks))
    if unknown or missing:
        raise ValueError(
            f"the strata do not hold exactly the given tasks: in no stratum {unknown}, "
            f"in a stratum but not given {missing}"
        )


def deal_order() -> list[str]:
    """Strata in the order of STRATA; within a stratum, tasks sorted by key."""
    return [task for members in STRATA.values() for task in sorted(members, key=key)]


def fold_of_group() -> dict[int, int]:
    """Group g -> fold number: groups sorted by key(f"fold:{g}"), the first is fold 1."""
    ranked = sorted(range(N_FOLDS), key=lambda group: key(f"fold:{group}"))
    return {group: fold for fold, group in enumerate(ranked, start=1)}


def draw(tasks: list[str]) -> dict[int, list[str]]:
    """Return {fold: sorted tasks} for folds 1 to N_FOLDS. `tasks`: the campaign task names."""
    tasks = list(tasks)
    check_tasks(tasks)
    groups: dict[int, list[str]] = {group: [] for group in range(N_FOLDS)}
    for i, task in enumerate(deal_order()):
        groups[i % N_FOLDS].append(task)
    group_of_fold = {fold: group for group, fold in fold_of_group().items()}
    folds = {
        fold: sorted(groups[group_of_fold[fold]]) for fold in range(1, N_FOLDS + 1)
    }

    for fold, members in folds.items():
        if len(members) != FOLD_SIZE:
            raise ValueError(f"fold {fold} holds {len(members)} tasks, not {FOLD_SIZE}")
        for stratum, names in STRATA.items():
            limit = math.ceil(len(names) / N_FOLDS)
            count = len(set(members) & set(names))
            if count > limit:
                raise ValueError(
                    f"fold {fold} holds {count} tasks of {stratum}, more than {limit}"
                )
    return folds


def flow(names: list[str]) -> str:
    return "[" + ", ".join(names) + "]"


def folds_yaml(folds: dict[int, list[str]]) -> str:
    """The content of catalog/campaign/task_folds.yaml, for the owner to write by hand."""
    lines = [
        "# Task folds (decision 22, narrowed 2026-12-02). Written by the owner by hand "
        "from the output of",
        f"# {SCRIPT}. No session edits this file. The folds are never redrawn.",
        f"layout: {LAYOUT}",
        f"drawn: '{DRAWN}'",
        f"script: {SCRIPT}",
        f"seed: {SEED}",
        f"final_fold: {FINAL_FOLD}",
        "strata:",
    ]
    lines += [f"  {stratum}: {flow(names)}" for stratum, names in STRATA.items()]
    lines.append("folds:")
    lines += [f"  {fold}: {flow(members)}" for fold, members in folds.items()]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--tasks", type=Path, default=DEFAULT_TASKS, help="campaign task list"
    )
    args = parser.parse_args()

    entries = yaml.safe_load(args.tasks.read_text())["tasks"]
    try:
        folds = draw(list(entries))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    folds_by_group = fold_of_group()

    print(
        f"# Task folds: seed {SEED}, {N_FOLDS} folds, final fold {FINAL_FOLD} ({SCRIPT})"
    )
    print(
        f"# Task keys, in dealing order: strata in their fixed order; within a stratum, "
        f"by key = sha256('{SEED}:<task>'). Position i goes to group i % {N_FOLDS}."
    )
    print(f"#  {'i':>2}  group  {'key':<64}  {'stratum':<19}  task")
    for i, task in enumerate(deal_order()):
        print(
            f"#  {i:>2}  {i % N_FOLDS:>5}  {key(task)}  {stratum_of(task):<19}  {task}"
        )
    print(
        f"# Fold numbers: groups in the order of key = sha256('{SEED}:fold:<group>')."
    )
    print(f"#  group  {'key':<64}  fold")
    for group in sorted(range(N_FOLDS), key=lambda g: key(f"fold:{g}")):
        print(f"#  {group:>5}  {key(f'fold:{group}')}  {folds_by_group[group]:>4}")
    print()
    print(
        "# Folds. episode_length_s and the lowest baseline successes (over the executors) "
        "are for reading only;"
    )
    print("# the folds are never changed because of them.")
    header = (
        f"# {'fold':>4}  {'task':<30}  {'stratum':<19}  {'episode_length_s':>16}  "
        "lowest_baseline_successes"
    )
    print(header)
    for fold, members in folds.items():
        for task in members:
            entry = entries[task]
            lowest = min(entry["baseline_successes"].values())
            print(
                f"# {fold:>4}  {task:<30}  {stratum_of(task):<19}  "
                f"{entry['episode_length_s']:>16}  {lowest:>25}"
            )
    print()
    print(folds_yaml(folds), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
