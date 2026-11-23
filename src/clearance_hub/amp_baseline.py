"""The AMP1 baseline: reading its resumable run folders and building its filter table.

AMP1 (the amp-split harness) runs one task per simulator instance with `--num-runs N`, so a
task's N episodes are the run indices 0 to N - 1 of one run folder, and a job that ends early
is resubmitted with the same folder to run the missing indices (DECISIONS 2026-11-23). A task's
episodes may therefore come from more than one job, which `baselines.filter_table` refuses by
design; this module pools by run index instead and names the jobs of every task.

A run folder (one group of tasks) holds RoboLab's rows in robolab/slot*/<study>/episode_results.jsonl
and a ledger, jobs.jsonl, to which each episode job appends the run indices it added.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

LEDGER = "jobs.jsonl"


def read_groups(path: Path) -> dict[str, list[str]]:
    """{group: tasks} from a groups file: one '<group> <comma-separated tasks>' per line, # comments."""
    groups: dict[str, list[str]] = {}
    seen: dict[str, str] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"{path}:{number}: expected '<group> <task>,<task>...'")
        group, tasks = parts[0], [t for t in parts[1].split(",") if t]
        if group in groups or not tasks:
            raise ValueError(f"{path}:{number}: group {group} is repeated or empty")
        for task in tasks:
            if task in seen:
                raise ValueError(f"{path}:{number}: {task} is already in group {seen[task]}")
            seen[task] = group
        groups[group] = tasks
    return groups


def read_rows(run_dir: Path) -> list[dict[str, Any]]:
    """Every RoboLab episode row of one run folder, tagged with its group (the folder name) and slot."""
    rows = []
    for path in sorted(run_dir.glob("robolab/slot*/*/episode_results.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                row["_group"] = run_dir.name
                row["_slot"] = path.parent.parent.name
                rows.append(row)
    return rows


def runs_by_task(rows: list[dict[str, Any]]) -> dict[str, dict[int, dict[str, Any]]]:
    """{task: {run index: row}}. A run index that RoboLab wrote twice keeps its last row."""
    out: dict[str, dict[int, dict[str, Any]]] = {}
    for row in rows:
        index = row.get("episode")
        if isinstance(index, int) and not isinstance(index, bool):
            out.setdefault(row["env_name"], {})[index] = row
    return out


def status(rows: list[dict[str, Any]], tasks: list[str], episodes: int) -> dict[str, dict[str, Any]]:
    """Per task: the run indices done, the ones missing, and the successes among those done."""
    by_task = runs_by_task(rows)
    out = {}
    for task in tasks:
        done = {k: r for k, r in by_task.get(task, {}).items() if 0 <= k < episodes}
        out[task] = {
            "done": sorted(done),
            "missing": [k for k in range(episodes) if k not in done],
            "successes": sum(1 for r in done.values() if r.get("success")),
        }
    return out


def read_ledger(run_dir: Path) -> list[dict[str, Any]]:
    path = run_dir / LEDGER
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def record_job(run_dir: Path, job: str, before: dict[str, list[int]], after: dict[str, list[int]], **extra: Any) -> dict[str, Any]:
    """Append to the ledger the run indices this job added, per task; returns the line."""
    added = {task: sorted(set(done) - set(before.get(task, []))) for task, done in after.items()}
    line = {"job": str(job), "added": {task: runs for task, runs in added.items() if runs}, **extra}
    with (run_dir / LEDGER).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, sort_keys=True) + "\n")
    return line


def jobs_of(ledger: list[dict[str, Any]], task: str) -> list[str]:
    """The jobs that added at least one run of `task`, in ledger order."""
    return [line["job"] for line in ledger if line.get("added", {}).get(task)]


def pooled_table(
    groups: dict[str, list[str]],
    rows_by_group: dict[str, list[dict[str, Any]]],
    ledgers: dict[str, list[dict[str, Any]]],
    *,
    episodes: int,
    threshold: float,
    fallback: float,
) -> dict[str, Any]:
    """The filter table of the AMP1 baseline, in the shape of `baselines.filter_table`.

    A task is scored only when all run indices 0 to episodes - 1 exist in its group's folder;
    otherwise it is named under `incomplete` with the indices it has. Each scored task records
    its group and the jobs its runs came from.
    """
    if not 0 < fallback <= threshold <= 1:
        raise ValueError("need 0 < fallback <= threshold <= 1")
    table: dict[str, Any] = {}
    incomplete: dict[str, Any] = {}
    for group, tasks in groups.items():
        state = status(rows_by_group.get(group, []), tasks, episodes)
        for task in tasks:
            entry = state[task]
            if entry["missing"]:
                incomplete[task] = {"group": group, "runs_done": entry["done"]} if entry["done"] else "no episodes"
                continue
            rate = entry["successes"] / episodes
            table[task] = {
                "successes": entry["successes"],
                "episodes": episodes,
                "pass": rate >= threshold,
                "at_fallback": rate >= fallback,
                "group": group,
                "jobs": jobs_of(ledgers.get(group, []), task),
            }
    table = dict(sorted(table.items()))
    done = len(table)
    total = sum(entry["successes"] for entry in table.values())
    return {
        "tasks": table,
        "incomplete": dict(sorted(incomplete.items())),
        "summary": {
            "tasks_scored": done,
            "tasks_passing": sum(1 for entry in table.values() if entry["pass"]),
            "tasks_at_fallback_only": sum(1 for entry in table.values() if entry["at_fallback"] and not entry["pass"]),
            "episodes": done * episodes,
            "successes": total,
            "success_rate": (total / (done * episodes)) if done else None,
        },
    }


def expected_extra_problems(begin_events: list[dict[str, Any]], expect: dict[str, Any], **fields: Any) -> list[str]:
    """Problems of one episode's agent.run.begin events against the harness profile.

    `expect` is what the profile's flags must leave in profile.extra (exact match: a flag the
    profile does not pass must not appear set either); `fields` are top-level or profile values
    that must match (harness, prompt_id, max_turns, wall_s, ...).
    """
    if not begin_events:
        return ["no agent.run.begin event"]
    problems = []
    for data in begin_events:
        profile = data.get("profile") or {}
        extra = {k: v for k, v in (profile.get("extra") or {}).items() if v not in (None, False)}
        if extra != expect:
            problems.append(f"profile extra is {json.dumps(extra, sort_keys=True)}, the profile expects {json.dumps(expect, sort_keys=True)}")
        for key, want in fields.items():
            got = data.get(key, profile.get(key))
            if isinstance(want, (int, float)) and not isinstance(want, bool) and isinstance(got, (int, float)):
                same = float(got) == float(want)
            else:
                same = got == want
            if not same:
                problems.append(f"{key} is {got!r}, the profile expects {want!r}")
    return problems
