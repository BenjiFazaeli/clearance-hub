"""The shared storage ledger of campaign submissions (Lane A follow-up, 2026-12-02).

Every launcher that submits episode jobs appends one row per job to
``$CLEARANCE_TEAM/coord/storage_ledger.tsv``: time, user, job id, lane, executor, runs and the bytes
the job is projected to write. Before a batch, a launcher sums the projections of the ledger's jobs
that are still pending or running for any user, and refuses the batch when the team share's free
space, less that sum and the batch's own projection, would fall below the owner's floor
(DECISIONS 2026-12-02: 100 GB). The file is created with a header row, group-writable, so every
account's launchers share it.
"""

from __future__ import annotations

import datetime as dt
import getpass
import os
import shutil
import subprocess
from pathlib import Path

LEDGER = Path("coord") / "storage_ledger.tsv"
# The column names are the contract of $CLEARANCE_TEAM/coord/README.md (the integrator's), which created the file.
COLUMNS = ("time", "user", "job_id", "lane", "executor", "runs", "projected_bytes")
LIVE_STATES = "PD,R,CF,CG,S,RQ"   # pending, running, configuring, completing, suspended, requeued


def ledger_path(team_dir: str | os.PathLike[str]) -> Path:
    return Path(team_dir) / LEDGER


def append(team_dir: str | os.PathLike[str], job: str, lane: str, executor: str, runs: int, projected_bytes: int,
           user: str | None = None, now: dt.datetime | None = None) -> Path:
    """Append one job's row; create the file (header, group-writable) and its folder if missing."""
    path = ledger_path(team_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    row = (
        (now or dt.datetime.now().astimezone()).isoformat(timespec="seconds"),
        user or getpass.getuser(),
        str(job), str(lane), str(executor), str(int(runs)), str(int(projected_bytes)),
    )
    for value in row:
        if "\t" in value or "\n" in value:
            raise ValueError("ledger values hold no tab or newline: {!r}".format(value))
    with open(path, "a", encoding="utf-8") as handle:
        if new:
            handle.write("\t".join(COLUMNS) + "\n")
        handle.write("\t".join(row) + "\n")
    if new:
        try:
            os.chmod(path, 0o664)
        except OSError:
            pass
    return path


def read(team_dir: str | os.PathLike[str]) -> list[dict]:
    """The ledger's rows; an empty list if there is no ledger yet."""
    path = ledger_path(team_dir)
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as handle:
        header = None
        for line in handle:
            line = line.rstrip("\n")
            if not line.strip():
                continue
            fields = line.split("\t")
            if header is None:
                header = fields
                if header != list(COLUMNS):
                    raise ValueError("{} has columns {}, expected {}".format(path, header, list(COLUMNS)))
                continue
            if len(fields) != len(COLUMNS):
                raise ValueError("{}: a row has {} fields, not {}: {!r}".format(path, len(fields), len(COLUMNS), line))
            rows.append(dict(zip(COLUMNS, fields, strict=True)))
    return rows


def live_jobs() -> set[str]:
    """Job ids pending or running for any user (squeue); an empty set if squeue is unavailable."""
    try:
        out = subprocess.run(["squeue", "-h", "-a", "-t", LIVE_STATES, "-o", "%i"], capture_output=True, text=True,
                             check=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.strip() for line in out.splitlines() if line.strip()}


def committed_bytes(rows: list[dict], live: set[str]) -> tuple[int, list[dict]]:
    """The projected bytes of the ledger's jobs that are still live, and those rows."""
    live_rows = [row for row in rows if row["job_id"] in live]
    return sum(int(row["projected_bytes"]) for row in live_rows), live_rows


def gate(team_dir: str | os.PathLike[str], batch_bytes: int, floor_gb: float, live: set[str] | None = None) -> dict:
    """Free space, less the live ledger's commitments and this batch, against the owner's floor."""
    rows = read(team_dir)
    live = live_jobs() if live is None else live
    committed, live_rows = committed_bytes(rows, live)
    usage = shutil.disk_usage(str(_existing(team_dir)))
    floor = int(round(float(floor_gb) * 1024**3))
    left = usage.free - committed - int(batch_bytes)
    return {
        "free_bytes": int(usage.free),
        "committed_bytes": int(committed),
        "committed_jobs": [row["job_id"] for row in live_rows],
        "committed_users": sorted({row["user"] for row in live_rows}),
        "batch_bytes": int(batch_bytes),
        "floor_bytes": floor,
        "free_after_bytes": int(left),
        "ok": left >= floor,
    }


def _existing(path: str | os.PathLike[str]) -> Path:
    """The path, or its nearest existing ancestor (a team folder not made yet shares its share's space)."""
    p = Path(path).resolve()
    while not p.exists() and p.parent != p:
        p = p.parent
    return p


def format_gate(result: dict) -> str:
    gib = 1024**3
    return ("storage ledger: free {:.1f} GB, committed {:.1f} GB by {} live job(s){}, this batch {:.1f} GB, "
            "floor {:.0f} GB: {}").format(
        result["free_bytes"] / gib, result["committed_bytes"] / gib, len(result["committed_jobs"]),
        " of " + ", ".join(result["committed_users"]) if result["committed_users"] else "",
        result["batch_bytes"] / gib, result["floor_bytes"] / gib, "ok" if result["ok"] else "REFUSED")
