"""The run-folder video recompression (decision 28) on a short synthetic video; skipped without ffmpeg."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from clearance_hub import campaign60, recompress

FFMPEG = recompress.find_ffmpeg()
pytestmark = pytest.mark.skipif(FFMPEG is None, reason="no ffmpeg binary available")


def make_video(path: Path, frames: int = 30) -> None:
    # RoboLab's own setting (libx264 ultrafast, CRF 23) on a moving test pattern at 15 Hz.
    subprocess.run([FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                    "-i", "testsrc2=size=192x108:rate=15", "-frames:v", str(frames), "-c:v", "libx264", "-preset", "ultrafast",
                    "-crf", "23", "-pix_fmt", "yuv420p", str(path)], check=True)


def run_folder(tmp_path: Path, episodes=(0, 1), job="1") -> Path:
    folder = tmp_path / "scripted_ref-none" / "Task_A1"
    task = folder / "Task_A1"
    task.mkdir(parents=True)
    for episode in episodes:
        make_video(task / "Pick_up_the_banana_{}.mp4".format(episode))
        make_video(task / "Pick_up_the_banana_{}_viewport.mp4".format(episode), frames=20)
        campaign60.mark_done(folder, episode, {"job": job, "run": episode, "env_id": 0})
    return folder


def test_video_names_match_robolab_suffixes(tmp_path):
    task = tmp_path / "t"
    task.mkdir()
    for name in ("a_b_0.mp4", "a_b_0_viewport.mp4", "a_b_10.mp4", "a_b_1_env0.mp4", ".hidden_0.mp4", "a_b_0.txt"):
        (task / name).write_bytes(b"x")
    assert recompress.video_names(task, 0, 0, envs=1) == ["a_b_0.mp4", "a_b_0_viewport.mp4"]
    assert recompress.video_names(task, 1, 0, envs=1) == []
    assert recompress.video_names(task, 1, 0, envs=2) == ["a_b_1_env0.mp4"]
    assert recompress.video_names(task, 10, 0, envs=1) == ["a_b_10.mp4"]


def test_only_finished_episodes_of_ended_jobs_are_eligible(tmp_path):
    folder = run_folder(tmp_path, episodes=(0, 1))
    campaign60.mark_done(folder, 2, {"job": "77", "run": 2, "env_id": 0})  # a marker whose video is missing
    paths = recompress.eligible_videos(folder, 1, queued={"77"})
    assert sorted(p.name for p, _ in paths) == sorted(
        ["Pick_up_the_banana_0.mp4", "Pick_up_the_banana_0_viewport.mp4", "Pick_up_the_banana_1.mp4", "Pick_up_the_banana_1_viewport.mp4"])
    assert recompress.eligible_videos(folder, 1, queued={"1"}) == []  # the job is still in the queue


def test_a_passing_copy_replaces_the_original_and_a_second_run_skips_it(tmp_path):
    folder = run_folder(tmp_path, episodes=(0,))
    video = folder / "Task_A1" / "Pick_up_the_banana_0.mp4"
    before = video.stat().st_size
    sha_before = recompress.sha256_of(video)
    report = recompress.recompress_folder(folder, FFMPEG, envs=1, queued=set())
    assert report.ok == 2 and report.failed == 0 and report.skipped == 0
    assert video.stat().st_size != before and recompress.sha256_of(video) != sha_before
    assert recompress.frame_count(FFMPEG, video) == 30
    rows = recompress.read_manifest(folder)
    assert [r["status"] for r in rows] == ["OK", "OK"] and rows[0]["original_sha256"] == sha_before
    with open(folder / recompress.MANIFEST, encoding="utf-8") as handle:
        assert handle.readline().split("\t")[:8] == list(recompress.DECISION_COLUMNS)
    assert float(rows[0]["ssim"]) >= 0.97 and rows[0]["setting"].startswith("libx264 preset=slow crf=23")
    assert not list((folder / "Task_A1").glob(".*"))  # no temp files left
    again = recompress.recompress_folder(folder, FFMPEG, envs=1, queued=set())
    assert again.skipped == 2 and again.ok == 0
    assert len(recompress.read_manifest(folder)) == 2
    assert "percent saved" in report.text()


def test_a_copy_with_a_dropped_frame_is_rejected_and_the_original_kept(tmp_path):
    folder = run_folder(tmp_path, episodes=(0,))
    video = folder / "Task_A1" / "Pick_up_the_banana_0.mp4"
    sha_before = recompress.sha256_of(video)
    # Drop frame 3 during the encode (a test-only filter): the frame count check must fail the copy.
    report = recompress.recompress_folder(folder, FFMPEG, envs=1, queued=set(),
                                          video_filter="select='not(eq(n\\,3))',setpts=N/FRAME_RATE/TB")
    assert report.ok == 0 and report.failed == 2
    assert recompress.sha256_of(video) == sha_before
    rows = recompress.read_manifest(folder)
    assert all(r["status"] == "FAIL" and "frames" in r["note"] for r in rows)
    assert not list((folder / "Task_A1").glob(".*"))
    # A failed file is listed, so a second run leaves it alone too.
    again = recompress.recompress_folder(folder, FFMPEG, envs=1, queued=set())
    assert again.skipped == 2


def test_the_backlog_swap_manifest_without_a_header_is_also_read(tmp_path):
    folder = run_folder(tmp_path, episodes=(0,))
    row = "Pick_up_the_banana_0.mp4\t1000\tabc\t400\t0.98\t41.2\tlibx264 preset=slow crf=23\t7.0.2\n"
    (folder / recompress.MANIFEST).write_text(row)
    rows = recompress.read_manifest(folder)
    assert rows[0]["name"] == "Pick_up_the_banana_0.mp4" and rows[0]["status"] == "OK" and rows[0]["ssim"] == "0.98"
    report = recompress.recompress_folder(folder, FFMPEG, envs=1, queued=set())
    assert report.skipped == 1 and report.ok == 1  # the viewport video was not listed
    rows = recompress.read_manifest(folder)
    assert len(rows) == 2 and rows[1]["status"] == "OK"


def test_the_command_line_reports_and_writes_json(tmp_path):
    folder = run_folder(tmp_path, episodes=(0,))
    out = tmp_path / "report.json"
    script = Path(__file__).resolve().parents[1] / "scripts" / "recompress_videos.py"
    env = dict(os.environ, CLEARANCE_TEAM=os.environ.get("CLEARANCE_TEAM", ""))
    result = subprocess.run([os.sys.executable, str(script), str(folder), "--ffmpeg", FFMPEG, "--json", str(out), "--dry-run"],
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr
    assert "2 video(s) considered" in result.stdout
    assert json.load(open(out))[0]["considered"] == 2
    assert not (folder / recompress.MANIFEST).exists()


def test_find_ffmpeg_accepts_either_team_variable(tmp_path, monkeypatch):
    binary = tmp_path / recompress.TEAM_FFMPEG
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/sh\n")
    binary.chmod(0o755)
    monkeypatch.delenv("CLEARANCE_TEAM", raising=False)
    monkeypatch.setenv("TEAM", str(tmp_path))
    assert recompress.find_ffmpeg() == str(binary)
    monkeypatch.delenv("TEAM")
    monkeypatch.setenv("CLEARANCE_TEAM", str(tmp_path))
    assert recompress.find_ffmpeg() == str(binary)
