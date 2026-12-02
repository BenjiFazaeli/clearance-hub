#!/usr/bin/env python3
"""The shared storage ledger (clearance_hub.storage_ledger), for the launchers.

    storage_ledger.py gate --team DIR --batch-bytes N --floor-gb F      exit 0 if the batch fits, 75 if not
    storage_ledger.py add --team DIR --job ID --lane L --executor E --runs N --bytes B
    storage_ledger.py live --team DIR                                   the live rows and their sum

CLEARANCE_LEDGER_LIVE (comma-separated job ids) replaces squeue's list of live jobs (tests, dry runs).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "src"))

from clearance_hub import storage_ledger  # noqa: E402


def live_override():
    value = os.environ.get("CLEARANCE_LEDGER_LIVE")
    if value is None:
        return None
    return {job.strip() for job in value.split(",") if job.strip()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("gate")
    p.add_argument("--team", required=True)
    p.add_argument("--batch-bytes", type=int, required=True)
    p.add_argument("--floor-gb", type=float, required=True)
    p = sub.add_parser("add")
    p.add_argument("--team", required=True)
    p.add_argument("--job", required=True)
    p.add_argument("--lane", required=True)
    p.add_argument("--executor", required=True)
    p.add_argument("--runs", type=int, required=True)
    p.add_argument("--bytes", type=int, required=True)
    p = sub.add_parser("live")
    p.add_argument("--team", required=True)
    args = parser.parse_args()
    if args.command == "gate":
        result = storage_ledger.gate(args.team, args.batch_bytes, args.floor_gb, live_override())
        print(storage_ledger.format_gate(result))
        return 0 if result["ok"] else 75
    if args.command == "add":
        print(storage_ledger.append(args.team, args.job, args.lane, args.executor, args.runs, args.bytes))
        return 0
    rows = storage_ledger.read(args.team)
    live = live_override()
    live = storage_ledger.live_jobs() if live is None else live
    total, live_rows = storage_ledger.committed_bytes(rows, live)
    for row in live_rows:
        print("\t".join(row[c] for c in storage_ledger.COLUMNS))
    print("{} live job(s), {:.1f} GB committed".format(len(live_rows), total / 1024**3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
