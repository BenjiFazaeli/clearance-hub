"""Recompress the episode videos of a finished run folder (decision 28, owner 2026-12-02).

RoboLab records episode videos with libx264 at preset ultrafast, CRF 23. This re-encodes them at
preset slow and the same CRF (the saving comes from the preset: 29 to 43 percent of the original
size on the backlog trial, job 7470942) and replaces an original only after the copy passes three
checks: it decodes with no error, it has the same frame count, and its mean SSIM against the
original is at least ``min_ssim`` (0.97). The replacement is a rename on the same filesystem, so
the names the episode logs refer to (``frames_ref``) stay valid. Every outcome, pass or fail, goes
into the run folder's ``recompress_manifest.tsv``; a later run skips what the manifest lists.

Only finished episodes are touched: those with a done marker (``done/episode_NNN.json``, written
by ops/campaign60.sbatch after the log check) whose job is no longer in the queue. The request
store is never re-encoded (decision 28, amended: lossless compression only; ``scripts/npz_deflate.py``).

Sibling: ``ops/video_recompress.sbatch`` is the two-phase tool for the pre-campaign backlog (a
verified hidden copy first, the swap after the owner's approval). It uses the same ffmpeg setting
and checks; its swap writes decision 28's eight manifest columns without a header, which
``read_manifest`` also reads. This module is for campaign run folders, where the done marker and
the ended job are the approval.
"""

from __future__ import annotations

import csv
import glob
import hashlib
import os
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence

from clearance_hub.campaign60 import DONE_DIR

MANIFEST = "recompress_manifest.tsv"
# Decision 28's row first (name, original bytes, original sha256, new bytes, SSIM, PSNR, setting, ffmpeg
# version), as ops/video_recompress.sbatch's swap writes it; then this tool's own columns.
DECISION_COLUMNS = ("name", "original_bytes", "original_sha256", "new_bytes", "ssim", "psnr_db", "setting", "ffmpeg_version")
COLUMNS = DECISION_COLUMNS + ("status", "episode", "frames", "seconds", "note")
DEFAULT_CRF = 23
DEFAULT_MIN_SSIM = 0.97
# The imageio-ffmpeg static binary of the team's RoboLab environments; used when no ffmpeg is given.
TEAM_FFMPEG = "envs/robolab60/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2"


def find_ffmpeg(explicit: str | None = None) -> str | None:
    """An ffmpeg binary: the one given, the team environment's static binary, or one on PATH."""
    if explicit:
        return explicit if os.access(explicit, os.X_OK) else None
    team = os.environ.get("CLEARANCE_TEAM") or os.environ.get("TEAM")   # setup/env.sh sets TEAM, ops/env.sh CLEARANCE_TEAM
    if team and os.access(os.path.join(team, TEAM_FFMPEG), os.X_OK):
        return os.path.join(team, TEAM_FFMPEG)
    return shutil.which("ffmpeg")


def ffmpeg_version(ffmpeg: str) -> str:
    out = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True, check=False).stdout
    match = re.search(r"ffmpeg version (\S+)", out)
    return match.group(1) if match else "unknown"


def setting_text(crf: int) -> str:
    return "libx264 preset=slow crf={} pix_fmt=yuv420p faststart video-only".format(crf)


def sha256_of(path: str | os.PathLike[str]) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# --- which videos ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class DoneEpisode:
    episode: int
    run: int
    env_id: int
    job: str | None


def done_episodes(folder: str | os.PathLike[str]) -> list[DoneEpisode]:
    """The done markers of a run folder, with the run, environment and job each records."""
    import json

    out = []
    for path in sorted(glob.glob(str(Path(folder) / DONE_DIR / "episode_*.json"))):
        with open(path, encoding="utf-8") as handle:
            record = json.load(handle)
        try:
            out.append(DoneEpisode(int(record["episode"]), int(record["run"]), int(record["env_id"]),
                                   str(record["job"]) if record.get("job") is not None else None))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def queued_jobs() -> set[str]:
    """Job ids in the Slurm queue (any user, any state); empty when squeue is unavailable."""
    try:
        out = subprocess.run(["squeue", "-h", "-o", "%i"], capture_output=True, text=True, check=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.strip().split("_")[0] for line in out.splitlines() if line.strip()}


def video_names(task_dir: str | os.PathLike[str], run: int, env_id: int, envs: int) -> list[str]:
    """RoboLab's sensor and viewport videos of one episode (robolab/eval/episode.py naming)."""
    suffix = "_{}_env{}".format(run, env_id) if envs > 1 else "_{}".format(run)
    found = []
    for name in sorted(os.listdir(task_dir)):
        if name.startswith(".") or not name.endswith(".mp4"):
            continue
        stem = name[:-4]
        if stem.endswith(suffix) or stem.endswith(suffix + "_viewport"):
            found.append(name)
    return found


def eligible_videos(folder: str | os.PathLike[str], envs: int, queued: Iterable[str]) -> list[tuple[Path, int]]:
    """(video path, episode) of every finished episode whose job has left the queue, in every task folder."""
    folder = Path(folder)
    queued = set(queued)
    done = [d for d in done_episodes(folder) if d.job is None or d.job not in queued]
    task_dirs = [p for p in sorted(folder.iterdir()) if p.is_dir() and p.name != DONE_DIR and not p.name.startswith(".")]
    out: list[tuple[Path, int]] = []
    for task_dir in task_dirs:
        for d in done:
            for name in video_names(task_dir, d.run, d.env_id, envs):
                out.append((task_dir / name, d.episode))
    return out


# --- ffmpeg ---------------------------------------------------------------------------------------


def frame_count(ffmpeg: str, path: str | os.PathLike[str]) -> int:
    """Video packets of the first video stream, without decoding (framecrc prints one line per packet)."""
    out = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-map", "0:v", "-c", "copy", "-f", "framecrc", "-"],
                         capture_output=True, text=True, check=False).stdout
    return sum(1 for line in out.splitlines() if line and not line.startswith("#"))


def decode_errors(ffmpeg: str, path: str | os.PathLike[str]) -> str:
    out = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-map", "0:v", "-f", "null", "-"],
                         capture_output=True, text=True, check=False)
    return (out.stderr or "").strip()[:200]


def quality(ffmpeg: str, copy: str | os.PathLike[str], original: str | os.PathLike[str]) -> tuple[float | None, float | None]:
    """(mean SSIM, PSNR in dB) of the copy against the original over the whole video."""
    out = subprocess.run(
        [ffmpeg, "-nostdin", "-hide_banner", "-i", str(copy), "-i", str(original),
         "-lavfi", "[0:v]split[a0][a1];[1:v]split[b0][b1];[a0][b0]ssim;[a1][b1]psnr", "-f", "null", "-"],
        capture_output=True, text=True, check=False).stderr
    ssim = re.findall(r"All:([0-9.]+)", out)
    psnr = re.findall(r"average:([0-9.]+|inf)", out)
    return (float(ssim[-1]) if ssim else None, (float("inf") if psnr[-1] == "inf" else float(psnr[-1])) if psnr else None)


def encode(ffmpeg: str, src: str | os.PathLike[str], dst: str | os.PathLike[str], crf: int, video_filter: str | None = None) -> bool:
    """Re-encode src to dst (mp4, libx264 preset slow). `video_filter` is for tests only (a dropped frame)."""
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-map", "0:v", "-map_metadata", "0"]
    if video_filter:
        command += ["-vf", video_filter]
    command += ["-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-f", "mp4", str(dst)]
    return subprocess.run(command, capture_output=True, text=True, check=False).returncode == 0


# --- the manifest and the pass ---------------------------------------------------------------------


@dataclass
class Row:
    status: str
    name: str
    episode: int
    original_bytes: int
    original_sha256: str
    new_bytes: int
    frames: int
    ssim: float | None
    psnr_db: float | None
    seconds: float
    setting: str
    ffmpeg_version: str
    note: str = ""


def read_manifest(folder: str | os.PathLike[str]) -> list[dict]:
    """The folder's manifest rows: this tool's (with a header) or the backlog swap's eight bare columns."""
    path = Path(folder) / MANIFEST
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as handle:
        lines = [line.rstrip("\n") for line in handle if line.strip()]
    if not lines:
        return []
    if lines[0].split("\t")[0] == "name":
        return list(csv.DictReader(lines, delimiter="\t"))
    rows = []
    for line in lines:
        fields = line.split("\t")
        # A header-less manifest holds the backlog swap's eight columns of decision 28, and the rows
        # this tool appended after it (every column).
        columns = {len(DECISION_COLUMNS): DECISION_COLUMNS, len(COLUMNS): COLUMNS}.get(len(fields))
        if columns is None:
            raise ValueError("manifest line has {} fields, not {} (decision 28) or {}: {!r}".format(
                len(fields), len(DECISION_COLUMNS), len(COLUMNS), line))
        row = dict(zip(columns, fields, strict=True))
        row.setdefault("status", "OK")
        rows.append(row)
    return rows


def append_row(folder: str | os.PathLike[str], row: Row) -> None:
    path = Path(folder) / MANIFEST
    new = not path.exists()
    with open(path, "a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
        if new:
            writer.writeheader()
        record = asdict(row)
        record["ssim"] = "" if row.ssim is None else "{:.6f}".format(row.ssim)
        record["psnr_db"] = "" if row.psnr_db is None else "{:.3f}".format(row.psnr_db)
        record["seconds"] = "{:.2f}".format(row.seconds)
        writer.writerow(record)


def recompress_video(ffmpeg: str, path: Path, episode: int, crf: int, min_ssim: float, video_filter: str | None = None) -> Row:
    """Encode, check and (on pass) replace one video; the manifest row either way. Never leaves a temp file."""
    started = time.perf_counter()
    original_bytes = path.stat().st_size
    sha = sha256_of(path)
    tmp = path.with_name(".{}.recompress.{}.tmp".format(path.stem, os.getpid()))
    setting, version = setting_text(crf), ffmpeg_version(ffmpeg)
    frames = frame_count(ffmpeg, path)
    try:
        if not encode(ffmpeg, path, tmp, crf, video_filter):
            return Row("FAIL", path.name, episode, original_bytes, sha, 0, frames, None, None, time.perf_counter() - started,
                       setting, version, "ffmpeg failed")
        new_bytes = tmp.stat().st_size
        errors = decode_errors(ffmpeg, tmp)
        copy_frames = frame_count(ffmpeg, tmp)
        ssim, psnr = quality(ffmpeg, tmp, path)
        problems = []
        if errors:
            problems.append("decode: " + errors)
        if frames <= 0 or copy_frames != frames:
            problems.append("frames {} != {}".format(copy_frames, frames))
        if ssim is None or ssim < min_ssim:
            problems.append("ssim {} < {}".format(ssim, min_ssim))
        if problems:
            return Row("FAIL", path.name, episode, original_bytes, sha, new_bytes, frames, ssim, psnr,
                       time.perf_counter() - started, setting, version, "; ".join(problems))
        os.replace(tmp, path)  # same directory, same filesystem: an atomic rename
        return Row("OK", path.name, episode, original_bytes, sha, new_bytes, frames, ssim, psnr, time.perf_counter() - started,
                   setting, version)
    finally:
        if tmp.exists():
            tmp.unlink()


@dataclass
class Report:
    folder: str
    considered: int
    skipped: int
    ok: int
    failed: int
    original_bytes: int
    new_bytes: int
    seconds: float

    @property
    def saving(self) -> float:
        return 1.0 - self.new_bytes / self.original_bytes if self.original_bytes else 0.0

    def text(self) -> str:
        return ("{}: {} video(s) considered, {} already listed, {} replaced, {} failed; {:.1f} -> {:.1f} MB ({:.0f} percent "
                "saved), {:.1f} s of encoding ({:.1f} s per video)").format(
            self.folder, self.considered, self.skipped, self.ok, self.failed, self.original_bytes / 1e6, self.new_bytes / 1e6,
            100 * self.saving, self.seconds, self.seconds / self.ok if self.ok else 0.0)


def recompress_folder(folder: str | os.PathLike[str], ffmpeg: str, envs: int = 1, crf: int = DEFAULT_CRF,
                      min_ssim: float = DEFAULT_MIN_SSIM, queued: Iterable[str] | None = None,
                      video_filter: str | None = None, dry_run: bool = False) -> Report:
    """One pass over a run folder: every eligible video not yet in the manifest."""
    folder = Path(folder)
    listed = {row["name"] for row in read_manifest(folder)}
    queued_now = set(queued) if queued is not None else queued_jobs()
    candidates = eligible_videos(folder, envs, queued_now)
    report = Report(str(folder), len(candidates), 0, 0, 0, 0, 0, 0.0)
    for path, episode in candidates:
        if path.name in listed:
            report.skipped += 1
            continue
        if dry_run:
            continue
        row = recompress_video(ffmpeg, path, episode, crf, min_ssim, video_filter)
        append_row(folder, row)
        listed.add(path.name)
        if row.status == "OK":
            report.ok += 1
            report.original_bytes += row.original_bytes
            report.new_bytes += row.new_bytes
            report.seconds += row.seconds
        else:
            report.failed += 1
    return report


def recompress_folders(folders: Sequence[str], ffmpeg: str, **options) -> list[Report]:
    return [recompress_folder(folder, ffmpeg, **options) for folder in folders]
