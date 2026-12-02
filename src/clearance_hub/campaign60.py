"""Campaign runs on Isaac Sim 6.0.1 (prompt 03): run folders, episode-level resume, the storage gate
and the bytes-per-episode report. Used by ops/campaign60.sbatch through scripts/campaign60.py.

A campaign run folder is $CLEARANCE_TEAM/runs/campaign60/<executor>/<variant>/, named by what it holds
and not by a job id. RoboLab writes its episode_results.jsonl there and the task's files under
<variant>/. An episode counts as done once its log check passed and <folder>/done/episode_<n>.json
exists; a job that starts on a folder prunes every result row of the task whose episode has no done
marker, so RoboLab (which skips runs with a saved row) runs exactly the unfinished episodes again.
Episode n is run n // envs, environment n % envs; with one environment per run (the default) the
resume is exact at episode level. Episode identity never comes from a job id: the batch tag is fixed
by the run config, the policy noise key is (seed, episode name, decision) and the simulator is
seeded with seed + run.
"""

from __future__ import annotations

import glob
import json
import math
import os
import shutil
import time
from pathlib import Path
from typing import Any, Iterable

import yaml

DONE_DIR = "done"
RESULTS_FILE = "episode_results.jsonl"
LAYOUT = "clearance.campaign60/1"


def load_config(path: str | os.PathLike[str]) -> dict:
    with open(path, encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    if not isinstance(config, dict) or config.get("layout") != LAYOUT:
        raise ValueError("{} is not a {} run config".format(path, LAYOUT))
    for key in ("batch_tag", "seed", "episodes_per_cell", "envs_per_run", "storage", "executors"):
        if key not in config:
            raise ValueError("run config lacks {!r}".format(key))
    return config


def executor_settings(config: dict, executor: str) -> dict:
    """The flat settings of one executor: the run-wide defaults with the executor's entry on top."""
    executors = config["executors"]
    if executor not in executors:
        raise KeyError("executor {!r} is not in the run config ({})".format(executor, ", ".join(sorted(executors))))
    settings = {
        "executor": executor,
        "batch_tag": str(config["batch_tag"]),
        "seed": int(config["seed"]),
        "episodes": int(config["episodes_per_cell"]),
        "envs": int(config["envs_per_run"]),
        "instr_level": str(config.get("instr_level", "L0")),
        "hold_steps": int(config.get("hold_steps", 2)),
        "hold_steps_source": str(config.get("hold_steps_source", "")),
        "render": str(config.get("render", "ngx_dlssq")),
        "floor_free_gb": float(config["storage"]["floor_free_gb"]),
    }
    entry = dict(executors[executor])
    for key in ("policy", "cameras"):
        if key not in entry:
            raise ValueError("executor {!r} lacks {!r} in the run config".format(executor, key))
    settings.update(entry)
    settings["cameras"] = list(entry["cameras"])
    settings["bytes_per_episode_mb"] = float(config["storage"]["bytes_per_episode_mb"][executor])
    return settings


SHELL_PREFIX = "CFG_"


def shell_assignments(settings: dict, prefix: str = SHELL_PREFIX) -> str:
    """The settings as `CFG_KEY=value` lines a bash script can eval (lists become space-separated words).

    The prefix keeps them apart from the workspace's own variables (setup/env.sh sets ENVS, TEAM, ...).
    """
    lines = []
    for key, value in sorted(settings.items()):
        if isinstance(value, dict):
            for sub, inner in sorted(value.items()):
                lines.append("{}{}_{}={}".format(prefix, key.upper(), sub.upper(), _quote(inner)))
        else:
            lines.append("{}{}={}".format(prefix, key.upper(), _quote(value)))
    return "\n".join(lines) + "\n"


def _quote(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        value = " ".join(str(v) for v in value)
    if isinstance(value, bool):
        value = int(value)
    text = str(value) if value is not None else ""
    return "'" + text.replace("'", "'\\''") + "'"


# --- run folders and resume ---------------------------------------------------------------------


def cell_name(executor: str, keepout: str | None = None) -> str:
    """The folder under the campaign root: the executor, with the keep-out mode for the scripted reference."""
    return "{}-{}".format(executor, keepout) if keepout else executor


def run_dir(root: str | os.PathLike[str], executor: str, variant: str, keepout: str | None = None) -> Path:
    return Path(root) / cell_name(executor, keepout) / variant


def episode_index(run: int, env_id: int, envs: int) -> int:
    return int(run) * int(envs) + int(env_id)


def episode_run_env(episode: int, envs: int) -> tuple[int, int]:
    return int(episode) // int(envs), int(episode) % int(envs)


def done_path(folder: str | os.PathLike[str], episode: int) -> Path:
    return Path(folder) / DONE_DIR / "episode_{:03d}.json".format(int(episode))


def done_episodes(folder: str | os.PathLike[str]) -> set[int]:
    out = set()
    for path in glob.glob(str(Path(folder) / DONE_DIR / "episode_*.json")):
        stem = Path(path).stem
        try:
            out.add(int(stem.split("_", 1)[1]))
        except (IndexError, ValueError):
            continue
    return out


def read_results(folder: str | os.PathLike[str]) -> list[dict]:
    path = Path(folder) / RESULTS_FILE
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_results(folder: str | os.PathLike[str], rows: Iterable[dict]) -> None:
    path = Path(folder) / RESULTS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".jsonl.tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    os.replace(tmp, path)


def plan(folder: str | os.PathLike[str], task: str, episodes: int, envs: int) -> dict:
    """Prune the task's result rows to done episodes and list the runs still needed.

    Rows of other tasks in the same folder are kept. The pruned rows go to
    episode_results.pruned_<time>.jsonl beside the file, so nothing is lost.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    done = done_episodes(folder)
    rows = read_results(folder)
    kept = [row for row in rows if row.get("env_name") != task or int(row.get("episode", -1)) in done]
    pruned = [row for row in rows if row not in kept]
    if pruned:
        backup = folder / "episode_results.pruned_{}.jsonl".format(time.strftime("%Y%m%dT%H%M%S"))
        with open(backup, "w", encoding="utf-8") as handle:
            for row in pruned:
                handle.write(json.dumps(row) + "\n")
        write_results(folder, kept)
    runs = int(math.ceil(int(episodes) / int(envs)))
    needed_runs = []
    for run in range(runs):
        indices = [episode_index(run, env, envs) for env in range(envs) if episode_index(run, env, envs) < episodes]
        if any(index not in done for index in indices):
            needed_runs.append(run)
    return {
        "task": task,
        "episodes": int(episodes),
        "envs": int(envs),
        "runs": runs,
        "done": sorted(index for index in done if index < episodes),
        "needed_runs": needed_runs,
        "needed_episodes": sum(1 for index in range(episodes) if index not in done),
        "pruned_rows": len(pruned),
    }


def mark_done(folder: str | os.PathLike[str], episode: int, info: dict | None = None) -> Path:
    """Write the done marker of one episode (after its log check passed)."""
    path = done_path(folder, episode)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"episode": int(episode), "written": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    record.update(info or {})
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(record, handle, sort_keys=True, indent=1)
    os.replace(tmp, path)
    return path


# --- storage gate --------------------------------------------------------------------------------


def projected_bytes(bytes_per_episode_mb: float, episodes: int) -> int:
    return int(round(float(bytes_per_episode_mb) * 1024 * 1024 * int(episodes)))


def storage_gate(team_dir: str | os.PathLike[str], projected: int, floor_gb: float) -> dict:
    """Free space on the team share against the projection and the owner's floor (DECISIONS 2026-12-02)."""
    usage = shutil.disk_usage(str(team_dir))
    floor = int(round(float(floor_gb) * 1024**3))
    left = usage.free - int(projected)
    return {
        "free_bytes": int(usage.free),
        "projected_bytes": int(projected),
        "floor_bytes": floor,
        "free_after_bytes": int(left),
        "ok": left >= floor,
    }


# --- bytes per episode ----------------------------------------------------------------------------

PARTS = (
    ("videos", "*.mp4"),
    ("state_logs", "clearance_run*.h5"),
    ("sensor_data", "clearance_sensors_run*.h5"),
    ("recording", "run_*.hdf5"),
    ("geometry", "clearance_geometry_*.npz"),
)


def bytes_by_part(task_dir: str | os.PathLike[str], request_store: str | os.PathLike[str] | None = None,
                  task: str | None = None) -> dict:
    """Bytes of the task folder split into parts, per episode (one clearance_run*.h5 per episode).

    `request_store` is the server's record dir; its folders named after the task's episodes are
    the request store of this task. The physics-step streams inside the state logs are measured
    separately when h5py is available (they are datasets, not files).
    """
    task_dir = Path(task_dir)
    name = task or task_dir.name
    totals: dict[str, int] = {}
    seen = set()
    for part, pattern in PARTS:
        files = [Path(p) for p in glob.glob(str(task_dir / pattern))]
        totals[part] = sum(p.stat().st_size for p in files)
        seen.update(str(p) for p in files)
    totals["other"] = sum(p.stat().st_size for p in task_dir.iterdir() if p.is_file() and str(p) not in seen)
    episodes = len(glob.glob(str(task_dir / "clearance_run*.h5")))
    totals["request_store"] = 0
    if request_store and Path(request_store).is_dir():
        for folder in Path(request_store).iterdir():
            if folder.is_dir() and folder.name.startswith(name + "_"):
                totals["request_store"] += sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    totals["physics_streams_in_logs"] = _physics_stream_bytes(task_dir)
    # A part is None when it was not measured (the physics streams without h5py): no per-episode figure either.
    per_episode = {part: (value / episodes if episodes and value is not None else None) for part, value in totals.items()}
    total = sum(value for part, value in totals.items() if part != "physics_streams_in_logs")
    return {"task": name, "episodes": episodes, "bytes": totals, "bytes_per_episode": per_episode,
            "total_bytes": total, "total_per_episode": (total / episodes if episodes else None)}


def _physics_stream_bytes(task_dir: Path) -> int | None:
    try:
        import h5py
    except ImportError:
        return None
    total = 0
    for path in glob.glob(str(task_dir / "clearance_run*.h5")):
        try:
            with h5py.File(path, "r") as handle:
                streams = handle.get("streams")
                if streams is None:
                    continue
                for key, dataset in streams.items():
                    if key.startswith("physics.") or ".pair_" in key:
                        total += dataset.id.get_storage_size()
        except OSError:
            continue  # not an HDF5 file (or unreadable): nothing to count
    return total


def format_bytes_report(report: dict) -> str:
    lines = ["{}: {} episode(s), {:.1f} MB in all, {} MB per episode".format(
        report["task"], report["episodes"], report["total_bytes"] / 2**20,
        "n/a" if report["total_per_episode"] is None else "{:.1f}".format(report["total_per_episode"] / 2**20))]
    for part, value in report["bytes"].items():
        per = report["bytes_per_episode"][part]
        if value is None:
            lines.append("  {:<26} not measured".format(part))
            continue
        lines.append("  {:<26} {:>9.1f} MB  {} MB per episode".format(
            part, value / 2**20, "n/a" if per is None else "{:.2f}".format(per / 2**20)))
    return "\n".join(lines)
