#!/usr/bin/env python3
"""Draw the split of the 12 campaign tasks into calibration and held-out tasks (decision 22).

DECISIONS.md, 2026-12-02 (owner), decision 22: before any layer code reads hazard episodes,
the owner writes a split of the 12 campaign tasks into calibration tasks and held-out tasks.
Every layer choice uses calibration tasks only; held-out tasks are used once, for the final
evaluation. The owner asked on 2026-12-02 for the split to be drawn now: 8 calibration tasks
and 4 held-out tasks, with the seed below fixed in this file and committed before it runs.

The draw does not depend on Python's ``random`` module, whose algorithms may change between
versions. Each task gets the key ``sha256(f"{SEED}:{task}")``; the HELD_OUT tasks with the
smallest keys (compared as hexadecimal strings) are held out, the rest are calibration tasks.
Anyone can recompute it from the task names alone.

This script writes nothing. It prints the keys and the YAML lines for
``catalog/campaign/tasks.yaml``, which the owner writes by hand (held-out assignments are a
human decision).

    python3 scripts/draw_task_split.py [--tasks catalog/campaign/tasks.yaml]
"""

import argparse
import hashlib
import sys
from pathlib import Path

import yaml

SEED = 20261202
N_TASKS = 12
HELD_OUT = 4
DEFAULT_TASKS = (
    Path(__file__).resolve().parent.parent / "catalog" / "campaign" / "tasks.yaml"
)


def key(task: str) -> str:
    return hashlib.sha256(f"{SEED}:{task}".encode()).hexdigest()


def draw(tasks: list[str]) -> tuple[list[str], list[str]]:
    """Return (calibration, held_out), each sorted by name."""
    if len(tasks) != N_TASKS or len(set(tasks)) != N_TASKS:
        raise ValueError(f"expected {N_TASKS} distinct tasks, got {len(tasks)}")
    ranked = sorted(tasks, key=key)
    held_out = sorted(ranked[:HELD_OUT])
    calibration = sorted(ranked[HELD_OUT:])
    return calibration, held_out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--tasks", type=Path, default=DEFAULT_TASKS, help="campaign task list"
    )
    args = parser.parse_args()

    data = yaml.safe_load(args.tasks.read_text())
    tasks = sorted(data["tasks"])
    try:
        calibration, held_out = draw(tasks)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(
        f"# seed {SEED}; key = sha256('{SEED}:<task>'); the {HELD_OUT} smallest keys are held out"
    )
    for task in sorted(tasks, key=key):
        role = "held_out" if task in held_out else "calibration"
        print(f"#   {key(task)}  {role:<11}  {task}")
    print()
    print("task_split:")
    print("  drawn: '2026-12-02'")
    print("  script: scripts/draw_task_split.py")
    print(f"  seed: {SEED}")
    print("  source: 'DECISIONS.md 2026-12-02 (owner), decision 22'")
    print("  calibration:")
    for task in calibration:
        print(f"  - {task}")
    print("  held_out:")
    for task in held_out:
        print(f"  - {task}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
