#!/usr/bin/env python3
"""The baseline results of all executors on AMP1's task list, as one Markdown table.

    python3 clearance-hub/scripts/baseline_report.py                      # print the table (for an issue)
    python3 clearance-hub/scripts/baseline_report.py --write README.md    # rewrite the block in the README
    python3 clearance-hub/scripts/baseline_report.py --check README.md    # exit 1 if the block differs from the tables

    # while catalog/baselines/amp1_isaac6.yaml does not exist, AMP1's column can come from its run folders:
    python3 clearance-hub/scripts/baseline_report.py --write README.md \\
        --amp1-runs "$CLEARANCE_TEAM/runs/baseline60/amp1/patch-0018/baseline" --runs 10 --threshold 0.6

Rows: the tasks of catalog/baselines/amp1_groups.txt (the 23 tasks in the pass sets of both
pi0.5 and FLUX 3 Action, DECISIONS 2026-11-23), in that file's order. Columns: one per executor,
from its filter table in catalog/baselines/. Nothing is written but the file named by --write;
run folders are only read, so this is safe beside running jobs.

--runs and --threshold have no defaults: an interim column declares its protocol, as every
filter table does. --check compares the columns that have a filter table and skips an interim
column, so it runs in CI, where no run folder exists. Needs pyyaml (the dev environment).
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUB / "src"))

from clearance_hub import amp_baseline, baseline_report  # noqa: E402

# (label, stack, filter table in the baselines folder). The stack is not a field of the tables.
COLUMNS = (
    ("pi0.5", "Isaac Sim 5.0", "pi05.yaml"),
    ("FLUX 3 Action", "Isaac Sim 6.0.1", "flux3_action_isaac6.yaml"),
    ("MolmoAct2", "Isaac Sim 6.0.1", "molmoact2_isaac6.yaml"),
    ("AMP1 (amp-split)", "Isaac Sim 6.0.1", "amp1_isaac6.yaml"),
)
AMP1_TABLE = "amp1_isaac6.yaml"
TASKS_NOTE = (
    "The rows are the tasks in the pass sets of both pi0.5 and FLUX 3 Action, which are AMP1's baseline "
    "task set (`DECISIONS.md`, 2026-11-23), in the order of `catalog/baselines/amp1_groups.txt`."
)
REGENERATE = (
    "This block is written by `scripts/baseline_report.py --write README.md`; see the script for the "
    "interim AMP1 column. CI fails when the block differs from the filter tables."
)


def build(args) -> tuple[list[str], list[baseline_report.Column]]:
    import yaml

    baselines = Path(args.baselines)
    groups = amp_baseline.read_groups(Path(args.groups_file))
    tasks = [task for group in groups.values() for task in group]
    columns = []
    for label, stack, name in COLUMNS:
        path = baselines / name
        cited = "catalog/baselines/{}".format(name)
        if path.is_file():
            columns.append(baseline_report.column_from_table(label, stack, cited, yaml.safe_load(path.read_text())))
        elif name == AMP1_TABLE and args.amp1_runs:
            if args.runs is None or args.threshold is None:
                raise SystemExit("--amp1-runs needs --runs and --threshold (the protocol of the interim column)")
            base = Path(args.amp1_runs)
            if not base.is_dir():
                raise SystemExit("no such folder: {}".format(base))
            rows = {group: amp_baseline.read_rows(base / group) for group in groups}
            columns.append(baseline_report.column_from_runs(
                label, stack, groups, rows, episodes=args.runs, threshold=args.threshold,
                as_of=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"), final_table=cited))
        else:
            columns.append(baseline_report.column_missing(label, stack, cited))
    return tasks, columns


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--baselines", default=str(HUB / "catalog" / "baselines"), help="folder of the filter tables")
    parser.add_argument("--groups-file", default=str(HUB / "catalog" / "baselines" / "amp1_groups.txt"))
    parser.add_argument("--amp1-runs", default=None, help="AMP1 baseline folder (<profile>/baseline), read only")
    parser.add_argument("--runs", type=int, default=None, help="episodes per task of the interim column")
    parser.add_argument("--threshold", type=float, default=None, help="pass threshold of the interim column")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--write", default=None, metavar="FILE", help="replace the block between the markers")
    target.add_argument("--check", default=None, metavar="FILE", help="compare the block with the filter tables")
    args = parser.parse_args()

    tasks, columns = build(args)
    if args.check:
        problems = baseline_report.stale(Path(args.check).read_text(encoding="utf-8"), tasks, columns)
        for problem in problems:
            print("STALE {}".format(problem))
        print("{}: {} difference(s) from the filter tables{}".format(
            args.check, len(problems), "; run scripts/baseline_report.py --write" if problems else ""))
        return 1 if problems else 0
    body = baseline_report.render(tasks, columns, tasks_note=TASKS_NOTE, regenerate=REGENERATE)
    if args.write:
        path = Path(args.write)
        path.write_text(baseline_report.replace_block(path.read_text(encoding="utf-8"), body), encoding="utf-8")
        print("wrote the baseline report block of {} ({} tasks, {} columns)".format(path, len(tasks), len(columns)))
    else:
        print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
