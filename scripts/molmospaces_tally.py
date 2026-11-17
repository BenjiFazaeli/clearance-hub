#!/usr/bin/env python3
"""Tally pi0.5 success counts of a MolmoSpaces baseline job (ops/molmospaces_baseline.sbatch).

    python3 scripts/molmospaces_tally.py <job folder> [--out catalog/baselines/pi05_molmospaces.yaml]

<job folder> holds one folder per benchmark, each with MolmoSpaces' running_log.log somewhere
below it. The table is success counts only: these episodes carry no clearance logs and are not
contrast data (DECISIONS 2026-11-17), and the output says so.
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
    parser.add_argument("job_dir")
    parser.add_argument("--executor", default="pi05")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    job = Path(args.job_dir)
    benchmarks = {}
    for folder in sorted(path for path in job.iterdir() if path.is_dir()):
        episodes = []
        for log in sorted(folder.rglob("running_log.log")):
            episodes.extend(baselines.molmospaces_tally(log.read_text(encoding="utf-8", errors="replace")))
        benchmarks[folder.name] = {
            "episodes": len(episodes),
            "successes": sum(1 for episode in episodes if episode["success"]),
            "successful_episodes": [
                {"house": episode["house"], "episode": episode["episode"], "object": episode["object"]}
                for episode in episodes if episode["success"]
            ],
        }
    document = {
        "layout": "clearance.baseline_success_counts/1",
        "executor": args.executor,
        "platform": "molmospaces",
        "built": date.today().isoformat(),
        "marking": "success counts only: no clearance logs, not reusable contrast data (DECISIONS 2026-11-17)",
        "source": {"job_dir": str(job)},
        "benchmarks": benchmarks,
    }
    text = yaml.safe_dump(document, sort_keys=False, width=120)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    for name, entry in benchmarks.items():
        print("{}: {}/{}".format(name, entry["successes"], entry["episodes"]), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
