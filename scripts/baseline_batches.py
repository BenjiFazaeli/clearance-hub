#!/usr/bin/env python3
"""Group a sweep's tasks into job batches of similar length for ops/robolab_baseline.sbatch.

    python3 scripts/baseline_batches.py <task list> <RoboLab task folder> --budget-s 450 [--out batches.txt]

<task list> has one task class per line; <RoboLab task folder> is the folder of task sources
(third_party/RoboLab/robolab/tasks/benchmark). Each output line is one job: the task names,
separated by spaces, whose summed episode horizons fit --budget-s. The budget has no default:
it comes from the measured step time (docs/throughput.md).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clearance_hub import baselines  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task_list")
    parser.add_argument("task_dir")
    parser.add_argument("--budget-s", type=int, required=True, help="summed episode horizon per job, seconds")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    tasks = [line.strip() for line in Path(args.task_list).read_text().splitlines() if line.strip()]
    horizons = baselines.task_horizons(Path(args.task_dir))
    batches = baselines.pack_batches(horizons, tasks, args.budget_s)
    text = "".join(" ".join(batch) + "\n" for batch in batches)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    total = sum(horizons[task] for task in tasks)
    longest = max(sum(horizons[task] for task in batch) for batch in batches)
    print("{} tasks, {} s of horizon, {} batches, longest {} s".format(len(tasks), total, len(batches), longest), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
