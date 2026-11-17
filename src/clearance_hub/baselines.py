"""The per-executor baseline filter table (docs/context/05).

Reads RoboLab's `episode_results.jsonl` files of a baseline sweep and reduces them to one row
per task: successes out of the protocol's episodes and whether the task passes the filter. The
threshold and the fallback level are parameters of the call, never constants here; the fallback
column is informational only and never changes `pass` (DECISIONS 2026-11-17).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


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
