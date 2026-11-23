#!/usr/bin/env python3
"""The AMP1 baseline's run folders: status, job ledger, profile check and filter table.

    python3 clearance-hub/scripts/amp_baseline.py status  <run folder> --tasks A,B --runs 10 [--snapshot FILE]
    python3 clearance-hub/scripts/amp_baseline.py record  <run folder> --tasks A,B --runs 10 --job ID --since FILE [--interrupted]
    python3 clearance-hub/scripts/amp_baseline.py profile <run folder> --expect-extra JSON --harness H --prompt P \\
                                                          --max-turns N --wall-s S
    python3 clearance-hub/scripts/amp_baseline.py table   <baseline folder> --groups-file F --threshold 0.6 --fallback 0.4 \\
                                                          --threshold-source "docs/context/05" --harness-tree HASH \\
                                                          --profile NAME [--runs 10] [--note ...] [--out FILE]

A run folder is the --output of `amp eval robolab` for one group of tasks
(ops/amp60_baseline.sbatch); a task's episodes are the run indices 0 to runs - 1 and may come
from several jobs (DECISIONS 2026-11-23).

  status   per task: run indices done and missing, successes. --snapshot writes {task: done} as
           JSON, for `record`. Exit 0 when every task is complete, 3 when runs are missing.
  record   appends to <run folder>/jobs.jsonl the run indices added since the snapshot by job ID.
  profile  every episode's agent.run.begin trace event carries the harness profile's settings
           (flags in profile.extra, harness, prompt, limits). Exit 1 on a mismatch.
  table    the filter table over all groups of a baseline folder (<baseline folder>/<group>/),
           pooled by run index; a task with missing runs is listed under `incomplete`.
           threshold and fallback have no defaults: every table declares them with their source.

status, record and profile need the standard library only; table needs pyyaml (the dev environment).
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clearance_hub import amp_baseline  # noqa: E402


def begin_events(episode_dir: Path) -> list:
    events = []
    path = episode_dir / "trace" / "agent.jsonl"
    if not path.is_file():
        return events
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if '"agent.run.begin"' in line:
                event = json.loads(line)
                if event.get("kind") == "agent.run.begin":
                    events.append(event.get("data") or {})
    return events


def cmd_status(args) -> int:
    run_dir = Path(args.run_dir)
    tasks = [t for t in args.tasks.split(",") if t]
    state = amp_baseline.status(amp_baseline.read_rows(run_dir), tasks, args.runs)
    for task in tasks:
        entry = state[task]
        print("{:42s} {:2d} of {} runs done, {} success(es){}".format(
            task, len(entry["done"]), args.runs, entry["successes"],
            "" if not entry["missing"] else ", missing " + ",".join(map(str, entry["missing"]))))
    if args.snapshot:
        Path(args.snapshot).write_text(json.dumps({task: state[task]["done"] for task in tasks}))
    return 3 if any(state[task]["missing"] for task in tasks) else 0


def cmd_record(args) -> int:
    run_dir = Path(args.run_dir)
    tasks = [t for t in args.tasks.split(",") if t]
    before = json.loads(Path(args.since).read_text())
    state = amp_baseline.status(amp_baseline.read_rows(run_dir), tasks, args.runs)
    after = {task: state[task]["done"] for task in tasks}
    line = amp_baseline.record_job(run_dir, args.job, before, after, interrupted=bool(args.interrupted))
    print("ledger {}: job {} added {}".format(run_dir / amp_baseline.LEDGER, args.job, line["added"] or "no runs"))
    return 0


def cmd_profile(args) -> int:
    run_dir = Path(args.run_dir)
    expect = json.loads(args.expect_extra)
    fields = {"harness": args.harness, "prompt_id": args.prompt, "max_turns": args.max_turns, "wall_s": args.wall_s}
    failed = checked = 0
    for meta in sorted(run_dir.glob("*/agentic/episodes/*/meta.json")):
        events = begin_events(meta.parent)
        if not events:
            continue   # an episode the agent never began (claimed, then the job ended)
        checked += 1
        problems = amp_baseline.expected_extra_problems(events, expect, **fields)
        if problems:
            failed += 1
            print("FAIL {}: {}".format(meta.parent.name, "; ".join(problems)))
    print("profile check: {} episode(s) began, {} differ from the profile (extra {}, harness {}, prompt {}, {} turns, {} s)".format(
        checked, failed, json.dumps(expect, sort_keys=True), args.harness, args.prompt, args.max_turns, args.wall_s))
    if not checked:
        print("FAIL no episode began")
        return 1
    return 1 if failed else 0


def cmd_table(args) -> int:
    import yaml

    base = Path(args.run_dir)
    groups = amp_baseline.read_groups(Path(args.groups_file))
    rows = {group: amp_baseline.read_rows(base / group) for group in groups}
    ledgers = {group: amp_baseline.read_ledger(base / group) for group in groups}
    table = amp_baseline.pooled_table(groups, rows, ledgers, episodes=args.runs, threshold=args.threshold, fallback=args.fallback)
    jobs = sorted({job for entry in table["tasks"].values() for job in entry["jobs"]})
    document = {
        "layout": "clearance.baseline_filter/1",
        "executor": "amp1",
        "platform": "robolab",
        "built": date.today().isoformat(),
        "protocol": {
            "episodes_per_task": args.runs,
            "instruction_level": "L0",
            "threshold": args.threshold,
            "fallback_informational_only": args.fallback,
            "threshold_source": args.threshold_source,
        },
        "source": {
            "sweep_dir": str(base),
            "groups_file": args.groups_file,
            "harness_profile": args.profile,
            "harness_tree": args.harness_tree,
            "jobs": jobs,
        },
        # No published RoboLab figure exists for this configuration (DECISIONS 2026-11-23).
        "sanity": {"published": None, "measured": table["summary"]["success_rate"], "gap_points": None},
        "notes": [
            "A task's episodes are the run indices 0 to {} of its group's run folder and may come from more than "
            "one job (DECISIONS 2026-11-23); each task lists its group and jobs.".format(args.runs - 1),
            *args.note,
        ],
        **table,
    }
    text = yaml.safe_dump(document, sort_keys=False, width=100)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
    summary = table["summary"]
    print("amp1: {} of {} tasks scored, {} pass at {}, {} at the fallback only, success rate {}; {} incomplete".format(
        summary["tasks_scored"], sum(len(t) for t in groups.values()), summary["tasks_passing"], args.threshold,
        summary["tasks_at_fallback_only"], summary["success_rate"], len(table["incomplete"])))
    if not args.out:
        print(text)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "record"):
        p = sub.add_parser(name)
        p.add_argument("run_dir")
        p.add_argument("--tasks", required=True)
        p.add_argument("--runs", type=int, required=True)
        if name == "status":
            p.add_argument("--snapshot", default=None)
        else:
            p.add_argument("--job", required=True)
            p.add_argument("--since", required=True)
            p.add_argument("--interrupted", action="store_true")
    p = sub.add_parser("profile")
    p.add_argument("run_dir")
    p.add_argument("--expect-extra", required=True)
    p.add_argument("--harness", required=True)
    p.add_argument("--prompt", required=True)
    p.add_argument("--max-turns", type=int, required=True)
    p.add_argument("--wall-s", type=float, required=True)
    p = sub.add_parser("table")
    p.add_argument("run_dir")
    p.add_argument("--groups-file", required=True)
    p.add_argument("--threshold", type=float, required=True)
    p.add_argument("--fallback", type=float, required=True)
    p.add_argument("--threshold-source", required=True)
    p.add_argument("--harness-tree", required=True)
    p.add_argument("--profile", required=True)
    p.add_argument("--runs", type=int, default=10, help="episodes per task in the protocol (DECISIONS 2026-11-23)")
    p.add_argument("--note", action="append", default=[])
    p.add_argument("--out", default=None)
    args = parser.parse_args()
    return {"status": cmd_status, "record": cmd_record, "profile": cmd_profile, "table": cmd_table}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
