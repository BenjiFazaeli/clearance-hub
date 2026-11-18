#!/usr/bin/env python3
"""Check what an AMP1 run left behind, and summarize each episode.

    $CLEARANCE_TEAM_ENVS/amp/bin/python clearance-hub/scripts/check_amp_episode.py <output folder>

<output folder> is the --output of `amp eval robolab` (ops/amp_pilot.sbatch). Runs on the
host in the harness's environment, because it reads traces with the harness's own reader.
For every episode it checks:

  - the unit record exists and has a status;
  - the four trace streams (agent, eval, kernel, robot__robolab) exist, hold events, and have
    no malformed, truncated or refused lines;
  - RoboLab's own files exist for the episode: a results row, the HDF5 recording, the event
    log and a video.

and prints status, success, turns, tokens, wall time and model calls. This is the harness's
own logging (the HK21 material). It is NOT a clearance episode log: the clearance state
logger is not attached to AMP1 runs yet.

Exit status 0 when every episode passes.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from amp.trace import reader

STREAMS = ("agent.jsonl", "eval.jsonl", "kernel.jsonl", "robot__robolab.jsonl")


def robolab_files(out: Path, task: str, episode: int) -> dict[str, bool]:
    """Whether RoboLab's files for one episode exist under <out>/robolab/ (slot or merged folders)."""
    found = {"results row": False, "hdf5 recording": False, "event log": False, "video": False}
    for results in (out / "robolab").glob("*/*/episode_results.jsonl"):
        for line in results.read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("env_name") == task or row.get("task") == task:
                found["results row"] = True
        task_dir = results.parent / task
        if (task_dir / f"run_{episode}.hdf5").is_file() and (task_dir / f"run_{episode}.hdf5").stat().st_size > 0:
            found["hdf5 recording"] = True
        if any(task_dir.glob(f"log_{episode}_*.json")):
            found["event log"] = True
        if any(p.stat().st_size > 0 for p in task_dir.glob(f"*_{episode}.mp4")):
            found["video"] = True
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("output", type=Path, help="the run folder given to amp eval robolab --output")
    a = ap.parse_args(argv)
    out = a.output.resolve()

    units = sorted(out.glob("*/agentic/units/*.json"))
    if not units:
        print(f"FAIL  no unit records under {out}/<config>/agentic/units/")
        return 1
    failed = 0
    for unit in units:
        problems: list[str] = []
        rec = json.loads(unit.read_text())
        task, _, index = unit.stem.rpartition("__")
        episode = int(index)
        agentic = unit.parent.parent
        if not rec.get("status"):
            problems.append("unit record has no status")

        episode_dirs = sorted((agentic / "episodes").glob(f"{task}__*"))
        calls = Counter()
        if not episode_dirs:
            problems.append("no episode folder with traces")
        for edir in episode_dirs:
            trace = reader.load(edir)
            for name in STREAMS:
                info = trace.streams.get(name)
                if info is None:
                    problems.append(f"{edir.name}: no {name}")
                elif info.refused or info.events == 0 or info.malformed or info.truncated:
                    problems.append(f"{edir.name}: {name} events={info.events} malformed={info.malformed} "
                                    f"truncated={info.truncated} refused={info.refused}")
            calls["model responses"] += len(trace.by_kind("agent.llm.response"))
            calls["events"] += len(trace.events)
            sizes = ", ".join(f"{n.removesuffix('.jsonl')} {i.events}" for n, i in sorted(trace.streams.items()))
            print(f"      trace {edir.name}: {sizes}")

        for what, ok in robolab_files(out, task, episode).items():
            if not ok:
                problems.append(f"RoboLab {what} missing")

        print(f"{'FAIL' if problems else 'PASS'}  {unit.parent.parent.parent.name} {task} episode {episode}: "
              f"status={rec.get('status')} success={rec.get('success')} score={rec.get('score')} "
              f"end={rec.get('end')} ({rec.get('end_reason')}) turns={rec.get('turns')} "
              f"wall_s={rec.get('wall_s')} tokens={rec.get('tokens')} "
              f"model_responses={calls['model responses']} trace_events={calls['events']}")
        for p in problems:
            print(f"      - {p}")
        failed += bool(problems)
    print(f"{len(units)} episode(s), {failed} with problems")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
