#!/usr/bin/env python3
"""Check what an amp-split run left behind, and summarize each episode.

    $SPLIT_ENV/bin/python scripts/check_episode.py <output folder> [--stub-logs DIR] [--expect-vdm-images 3,4,7]

<output folder> is the --output of `amp eval robolab` (ops/episode.sbatch). Adapted from
clearance-hub scripts/check_amp_episode.py; runs in the harness's environment because it reads
traces with the harness's own reader. For every episode:

  - the unit record exists and has a status;
  - the four trace streams (agent, eval, kernel, robot__robolab) exist, hold events, and have no
    malformed, truncated or refused lines;
  - RoboLab's own files exist: a results row, the HDF5 recording, the event log and a video;
  - vision mode vdm: the vision model was asked at least once, no call failed
    (agent.vdm.error), and every key image of the report exists (agent.report missing_images);
    the image count and the shown views of each vision request are printed;
  - with --expect-vdm-images, the vision requests carried exactly those image counts, in order
    (the stand-in's script: 3 at the start, 4 for the first annotated view, 7 for the diff);
  - with --stub-logs (the stand-in's request logs), the coder seat was sent no
    chat_template_kwargs and max_tokens <= 16384, and the vision seat enable_thinking false and
    max_tokens 4096.

It prints status, success, turns, tokens, wall time, model and vision calls, and how the
episode ended. Exit status 0 when every episode passes. With --failed-json FILE it also writes the
failed episodes as a JSON list of {config, task, episode, problems}, which
scripts/amp60/waive_harness_check.py reads (owner DECISION of December 4, 2026, hub #60, item 6).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from amp.trace import reader

STREAMS = ("agent.jsonl", "eval.jsonl", "kernel.jsonl", "robot__robolab.jsonl")
# amp.agents.llm.base: the Aborted error of a model call that the wall-clock deadline interrupted
DEADLINE_CUT = "wall-clock deadline passed during the call"


def robolab_files(out: Path, task: str, episode: int) -> dict[str, bool]:
    """Whether RoboLab's files for one episode exist under <out>/robolab/ (slot or merged folders).
    One RoboLab process runs all of a task's runs as episodes 0..N-1: its row carries "episode"
    (the harness's robolab_rows keys on it), its files the same number."""
    found = {"results row": False, "hdf5 recording": False, "event log": False, "video": False}
    for results in (out / "robolab").glob("*/*/episode_results.jsonl"):
        for line in results.read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if (row.get("env_name") == task or row.get("task") == task) and row.get("episode") == episode:
                found["results row"] = True
        task_dir = results.parent / task
        if (task_dir / f"run_{episode}.hdf5").is_file() and (task_dir / f"run_{episode}.hdf5").stat().st_size > 0:
            found["hdf5 recording"] = True
        if any(task_dir.glob(f"log_{episode}_*.json")):
            found["event log"] = True
        if any(p.stat().st_size > 0 for p in task_dir.glob(f"*_{episode}.mp4")):
            found["video"] = True
    return found


def unit_episode_dirs(rec: dict, agentic: Path, task: str) -> list[Path]:
    """The one episode folder this unit record names: its artifact_uri, else <task>__<episode_id>.
    Not every <task>__* folder: with several runs per task each unit would count all of them."""
    uri = rec.get("artifact_uri")
    if uri and Path(uri).is_dir():
        return [Path(uri)]
    eid = rec.get("episode_id")
    d = agentic / "episodes" / f"{task}__{eid}"
    return [d] if eid and d.is_dir() else []


def images(content) -> int:
    return sum(1 for b in content or [] if isinstance(b, dict) and b.get("type") == "image")


def check_stub_logs(d: Path) -> list[str]:
    problems = []
    rows = []
    for f in sorted(d.glob("stub_*.jsonl")):
        rows += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    coder = [r for r in rows if r["seat"] == "coder"]
    vision = [r for r in rows if r["seat"] == "vision" and r.get("images")]   # amp doctor's call has none
    print(f"      stand-in logs: {len(coder)} coder and {len(vision)} vision requests "
          f"(vision images {[r['images'] for r in vision]})")
    if not coder:
        problems.append("no coder request reached the stand-in")
    if not vision:
        problems.append("no vision request reached the stand-in")
    for r in coder:
        if r.get("chat_template_kwargs"):
            problems.append(f"coder request sent chat_template_kwargs {r['chat_template_kwargs']}")
        if (r.get("max_tokens") or 0) > 16384:
            problems.append(f"coder request asked max_tokens {r['max_tokens']}")
        if r.get("images"):
            problems.append(f"coder request carried {r['images']} image(s)")
    for r in vision:
        if r.get("chat_template_kwargs") != {"enable_thinking": False}:
            problems.append(f"vision request sent chat_template_kwargs {r.get('chat_template_kwargs')}")
        if r.get("max_tokens") != 4096:
            problems.append(f"vision request asked max_tokens {r.get('max_tokens')}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("output", type=Path, help="the run folder given to amp eval robolab --output")
    ap.add_argument("--stub-logs", type=Path, default=None, help="folder of the stand-in's stub_*.jsonl")
    ap.add_argument("--expect-vdm-images", default=None, help="comma-separated image counts, in order")
    ap.add_argument("--failed-json", type=Path, default=None,
                    help="write the failed episodes here as a JSON list of {config, task, episode, problems}")
    a = ap.parse_args(argv)
    out = a.output.resolve()

    units = sorted(out.glob("*/agentic/units/*.json"))
    if not units:
        print(f"FAIL  no unit records under {out}/<config>/agentic/units/")
        return 1
    failed = 0
    failed_episodes: list[dict] = []
    for unit in units:
        problems: list[str] = []
        rec = json.loads(unit.read_text())
        task, _, index = unit.stem.rpartition("__")
        episode = int(index)
        agentic = unit.parent.parent
        if not rec.get("status"):
            problems.append("unit record has no status")

        episode_dirs = unit_episode_dirs(rec, agentic, task)
        calls = Counter()
        end = {}
        if not episode_dirs:
            problems.append(f"no episode folder with traces for episode_id {rec.get('episode_id')!r}")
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

            requests = [e for e in trace.by_kind("agent.vdm.request") if e.kind == "agent.vdm.request"]
            errors = [e for e in trace.by_kind("agent.vdm.error") if e.kind == "agent.vdm.error"]
            counts = [images(e.data.get("content")) for e in requests]
            calls["vision requests"] += len(requests)
            for e in requests:
                d = e.data
                print(f"      vision call {d.get('call')} (turn {d.get('turn')}): mode {d.get('mode')}, "
                      f"{images(d.get('content'))} images, cams {d.get('cams')}, views {d.get('views')}")
            # A vision call cut off by the episode's own wall-clock limit is the limit, not a failure.
            cut = [e for e in errors if DEADLINE_CUT in str(e.data.get("error") or "")]
            errors = [e for e in errors if e not in cut]
            for e in cut:
                print(f"      vision call cut by the wall-clock limit (turn {e.data.get('turn')}): "
                      f"{json.dumps(e.data)[:300]}")
            calls["vision errors"] += len(errors)
            for e in errors:
                print(f"      vision ERROR (turn {e.data.get('turn')}): {json.dumps(e.data)[:400]}")
            if a.expect_vdm_images is not None:
                want = [int(x) for x in a.expect_vdm_images.split(",") if x]
                if counts != want:
                    problems.append(f"vision requests carried {counts} images, expected {want}")
            if not requests and rec.get("status") != "skipped":
                problems.append("vision mode vdm: no vision request in the trace")
            if errors:
                problems.append(f"{len(errors)} vision call(s) failed (agent.vdm.error)")
            for e in trace.by_kind("agent.report"):
                if e.kind == "agent.report" and e.data.get("missing_images"):
                    problems.append(f"report names missing images {e.data['missing_images']}")
            for e in trace.by_kind("agent.run.end"):
                if e.kind == "agent.run.end":
                    end = e.data
        totals = end.get("totals") or {}
        for what, ok in robolab_files(out, task, episode).items():
            if not ok:
                problems.append(f"RoboLab {what} missing")

        print(f"{'FAIL' if problems else 'PASS'}  {unit.parent.parent.parent.name} {task} episode {episode}: "
              f"status={rec.get('status')} success={rec.get('success')} score={rec.get('score')} "
              f"end={rec.get('end')} ({rec.get('end_reason') or end.get('end_reason')}) turns={rec.get('turns')} "
              f"wall_s={rec.get('wall_s')} tokens={rec.get('tokens')} "
              f"model_responses={calls['model responses']} vision_calls={calls['vision requests']} "
              f"vision_s={totals.get('vdm_s')} trace_events={calls['events']}")
        for p in problems:
            print(f"      - {p}")
        failed += bool(problems)
        if problems:
            failed_episodes.append({"config": unit.parent.parent.parent.name, "task": task, "episode": episode,
                                    "problems": problems})
    if a.failed_json is not None:
        a.failed_json.write_text(json.dumps(failed_episodes, indent=1) + "\n")
    if a.stub_logs is not None:
        stub = check_stub_logs(a.stub_logs)
        print(f"{'FAIL' if stub else 'PASS'}  stand-in request logs")
        for p in stub:
            print(f"      - {p}")
        failed += bool(stub)
    print(f"{len(units)} episode(s), {failed} with problems")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
