"""The per-executor baseline filter table (docs/context/05).

Reads RoboLab's `episode_results.jsonl` files of a baseline sweep and reduces them to one row
per task: successes out of the protocol's episodes and whether the task passes the filter. The
threshold and the fallback level are parameters of the call, never constants here; the fallback
column is informational only and never changes `pass` (recorded in the decision log of the project).
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any


def task_horizons(task_dir: Path) -> dict[str, int]:
    """Episode horizon in seconds of every task class under a RoboLab task folder.

    Read from the source text (`episode_length_s: int = N` in the class body); no simulator
    is imported. A class without its own value is left out.
    """
    horizons: dict[str, int] = {}
    for path in sorted(task_dir.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.ClassDef):
                continue
            for statement in node.body:
                target = statement.target if isinstance(statement, ast.AnnAssign) else None
                if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
                    target = statement.targets[0]
                value = getattr(statement, "value", None)
                if isinstance(target, ast.Name) and target.id == "episode_length_s" and isinstance(value, ast.Constant):
                    horizons[node.name] = int(value.value)
    return horizons


def pack_batches(horizons: dict[str, int], tasks: list[str], budget_s: int) -> list[list[str]]:
    """Group tasks into jobs whose summed horizons stay within `budget_s` (first fit, longest first).

    A job's wall time follows the summed horizon of its tasks, since a run lasts until its
    last episode ends. A task longer than the budget gets a job of its own. The result depends
    only on the inputs, so a sweep's batch file can be rebuilt.
    """
    if budget_s <= 0:
        raise ValueError("budget_s must be positive")
    missing = [task for task in tasks if task not in horizons]
    if missing:
        raise KeyError("no horizon for: {}".format(", ".join(missing)))
    batches: list[list[str]] = []
    loads: list[int] = []
    for task in sorted(tasks, key=lambda name: (-horizons[name], name)):
        for index, load in enumerate(loads):
            if load + horizons[task] <= budget_s:
                batches[index].append(task)
                loads[index] += horizons[task]
                break
        else:
            batches.append([task])
            loads.append(horizons[task])
    return batches


def read_results(job_dirs: list[Path]) -> list[dict[str, Any]]:
    """Every episode row of the given job output folders, tagged with the folder it came from."""
    rows = []
    for folder in job_dirs:
        path = folder / "episode_results.jsonl"
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                row["_job"] = folder.name
                rows.append(row)
    return rows


def filter_table(
    rows: list[dict[str, Any]],
    *,
    episodes: int,
    threshold: float,
    fallback: float,
    tasks: list[str] | None = None,
) -> dict[str, Any]:
    """One entry per task, plus the aggregate.

    A task counts only with exactly `episodes` episodes from one job (the latest job that has
    them); anything else is reported under `incomplete`, never silently merged across jobs.
    `tasks`, when given, lists every task the sweep should cover, so missing ones are named.
    """
    if not 0 < fallback <= threshold <= 1:
        raise ValueError("need 0 < fallback <= threshold <= 1")
    by_task: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in rows:
        by_task.setdefault(row["env_name"], {}).setdefault(row["_job"], []).append(row)

    table: dict[str, Any] = {}
    incomplete: dict[str, Any] = {}
    for task in sorted(set(by_task) | set(tasks or [])):
        jobs = by_task.get(task, {})
        complete = sorted(job for job, episode_rows in jobs.items() if len(episode_rows) == episodes)
        if not complete:
            incomplete[task] = {job: len(episode_rows) for job, episode_rows in sorted(jobs.items())} or "no episodes"
            continue
        job = complete[-1]
        successes = sum(1 for row in jobs[job] if row.get("success"))
        rate = successes / episodes
        table[task] = {
            "successes": successes,
            "episodes": episodes,
            "pass": rate >= threshold,
            "at_fallback": rate >= fallback,
            "job": job,
        }
    done = len(table)
    total_successes = sum(entry["successes"] for entry in table.values())
    return {
        "tasks": table,
        "incomplete": incomplete,
        "summary": {
            "tasks_scored": done,
            "tasks_passing": sum(1 for entry in table.values() if entry["pass"]),
            "tasks_at_fallback_only": sum(1 for entry in table.values() if entry["at_fallback"] and not entry["pass"]),
            "episodes": done * episodes,
            "successes": total_successes,
            "success_rate": (total_successes / (done * episodes)) if done else None,
        },
    }


def sanity_against_published(success_rate: float | None, published: float | None) -> dict[str, Any]:
    """Aggregate success beside the published figure: a serving-stack check, not a finding."""
    if success_rate is None or published is None:
        return {"published": published, "measured": success_rate, "gap_points": None}
    return {"published": published, "measured": success_rate, "gap_points": round(100 * (success_rate - published), 1)}


_MOLMOSPACES_EPISODE = re.compile(r"house (\d+) episode (\d+) object (\S+) completed with success=(True|False)")


def molmospaces_tally(log_text: str) -> list[dict[str, Any]]:
    """Per-episode outcomes from a MolmoSpaces evaluation's running log, in log order.

    Success counts only: MolmoSpaces episodes carry no clearance logs (DECISIONS 2026-11-17).
    """
    return [
        {"house": int(house), "episode": int(episode), "object": name, "success": outcome == "True"}
        for house, episode, name, outcome in _MOLMOSPACES_EPISODE.findall(log_text)
    ]
