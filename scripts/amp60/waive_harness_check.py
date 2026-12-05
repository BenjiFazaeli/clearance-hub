#!/usr/bin/env python3
"""Waive the harness log check for AMP1 episodes whose own state log passes.

Owner DECISION of December 4, 2026 (hub #60, item 6): an AMP1 episode whose only failure is the
harness log check counts as valid when its state log passes.

    python3 scripts/amp60/waive_harness_check.py <failed.json> <state_ok.txt> --job ID --record FILE

<failed.json>  the episodes the harness log check failed (scripts/amp60/check_episode.py --failed-json):
               a JSON list of {config, task, episode, problems}
<state_ok.txt> one line "<task> <run>" for every clearance state log of the run folder that passed
               clearance-sim scripts/check_robolab_log.py in this job (ops/amp60_baseline.sbatch writes it)
--record       the run folder's record of waived episodes (JSON lines); an episode already in it is not
               added again, since every job of a folder checks all of the folder's episodes

Exit 0 when every failed episode has a passing state log: each is printed and recorded. Exit 1 when one
has none, or when either list is missing: the harness log check then stands, and nothing is recorded.
Only the harness log check is waived; the harness's exit status, the profile check and the state log
checks still fail the job.
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path


def passing_logs(path: Path) -> set[tuple[str, int]]:
    ok = set()
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            ok.add((parts[0], int(parts[1])))
    return ok


def waive(failed: list[dict], ok: set[tuple[str, int]]) -> tuple[list[dict], list[dict]]:
    """Split the failed episodes into those with a passing state log and those without."""
    waived, standing = [], []
    for ep in failed:
        (waived if (ep["task"], int(ep["episode"])) in ok else standing).append(ep)
    return waived, standing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("failed", type=Path, help="check_episode.py --failed-json output")
    ap.add_argument("state_ok", type=Path, help='lines "<task> <run>" of the state logs that passed')
    ap.add_argument("--job", required=True, help="the Slurm job that ran the checks")
    ap.add_argument("--record", type=Path, required=True, help="JSON lines record of waived episodes")
    a = ap.parse_args(argv)
    if not a.failed.is_file():
        print(f"harness log check not waived: no list of failed episodes ({a.failed})")
        return 1
    if not a.state_ok.is_file():
        print(f"harness log check not waived: no state log passed ({a.state_ok} missing)")
        return 1
    failed = json.loads(a.failed.read_text())
    if not failed:
        print("harness log check not waived: it failed without naming an episode")
        return 1
    waived, standing = waive(failed, passing_logs(a.state_ok))
    for ep in standing:
        print(f"harness log check stands: {ep['task']} episode {ep['episode']} has no passing state log "
              f"({'; '.join(ep['problems'])})")
    if standing:
        return 1
    seen = set()
    if a.record.is_file():
        for line in a.record.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            seen.add((r.get("config"), r.get("task"), r.get("episode")))
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    with a.record.open("a") as f:
        for ep in waived:
            print(f"valid (state log passes; harness log check waived): {ep['task']} episode {ep['episode']}: "
                  f"{'; '.join(ep['problems'])}")
            key = (ep["config"], ep["task"], int(ep["episode"]))
            if key in seen:
                continue
            f.write(json.dumps({"config": ep["config"], "task": ep["task"], "episode": int(ep["episode"]),
                                "problems": ep["problems"], "job": a.job, "time": now,
                                "rule": "owner DECISION 2026-12-04, hub #60 item 6"}, sort_keys=True) + "\n")
    print(f"harness log check waived for {len(waived)} episode(s): each state log passes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
