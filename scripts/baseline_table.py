#!/usr/bin/env python3
"""Build an executor's baseline filter table from the sweep's RoboLab outputs.

    python3 scripts/baseline_table.py <executor> <sweep output dir> --threshold 0.6 --fallback 0.4 \
        --threshold-source "docs/context/05" [--published 0.28] [--task-list tasks.txt] [--jobs-file jobs.txt] \
        [--out catalog/baselines/<executor>.yaml]

<sweep output dir> holds one folder per job, each with RoboLab's episode_results.jsonl
(ops/robolab_baseline.sbatch writes $EXT/RoboLab/output/baseline_<policy>/<jobid>/). The
threshold and fallback have no defaults: every table declares them with their source. The
fallback column is informational; a thin pass set is reported, never widened automatically.
"""
import argparse
import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clearance_hub import baselines  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("executor")
    parser.add_argument("sweep_dir")
    parser.add_argument("--threshold", type=float, required=True)
    parser.add_argument("--fallback", type=float, required=True)
    parser.add_argument("--threshold-source", required=True)
    parser.add_argument("--episodes", type=int, default=10, help="episodes per task in the protocol (DECISIONS 2026-11-17)")
    parser.add_argument("--published", type=float, default=None, help="published aggregate success, for the sanity check")
    parser.add_argument("--task-list", default=None, help="file with one task name per line: the tasks the sweep must cover")
    parser.add_argument("--jobs-file", default=None,
                        help="file with one job id per line: read only these job folders (a sweep's own "
                             "jobs, leaving out pilots and smokes written beside them)")
    parser.add_argument("--platform", default="robolab")
    parser.add_argument("--note", action="append", default=[])
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    sweep = Path(args.sweep_dir)
    jobs = sorted(path for path in sweep.iterdir() if path.is_dir())
    if args.jobs_file:
        wanted = {line.strip() for line in Path(args.jobs_file).read_text().splitlines() if line.strip()}
        jobs = [path for path in jobs if path.name in wanted]
    tasks = None
    if args.task_list:
        tasks = [line.strip() for line in Path(args.task_list).read_text().splitlines() if line.strip()]
    table = baselines.filter_table(
        baselines.read_results(jobs), episodes=args.episodes, threshold=args.threshold, fallback=args.fallback, tasks=tasks
    )
    document = {
        "layout": "clearance.baseline_filter/1",
        "executor": args.executor,
        "platform": args.platform,
        "built": date.today().isoformat(),
        "protocol": {
            "episodes_per_task": args.episodes,
            "instruction_level": "L0",
            "threshold": args.threshold,
            "fallback_informational_only": args.fallback,
            "threshold_source": args.threshold_source,
        },
        "source": {"sweep_dir": str(sweep), "jobs": [job.name for job in jobs]},
        "sanity": baselines.sanity_against_published(table["summary"]["success_rate"], args.published),
        "notes": args.note,
        **table,
    }
    text = yaml.safe_dump(document, sort_keys=False, width=100)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
    summary = table["summary"]
    print("{}: {} tasks scored, {} pass at {:.0%}, {} at the fallback only, {} incomplete; aggregate {}".format(
        args.executor, summary["tasks_scored"], summary["tasks_passing"], args.threshold,
        summary["tasks_at_fallback_only"], len(table["incomplete"]),
        "n/a" if summary["success_rate"] is None else "{:.1%}".format(summary["success_rate"])))
    if document["sanity"]["gap_points"] is not None:
        print("against the published {:.1%}: {:+.1f} points".format(args.published, document["sanity"]["gap_points"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
