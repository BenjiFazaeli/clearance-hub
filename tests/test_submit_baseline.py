"""Smoke test of ops/submit_baseline.sh: the sbatch commands it would run, per stack (--dry-run, no Slurm)."""
import os
import subprocess
from pathlib import Path

import pytest

from clearance_hub import feeder

HUB = Path(__file__).resolve().parents[1]


def submit(tmp_path, *args):
    (tmp_path / "setup").mkdir(exist_ok=True)
    (tmp_path / "setup" / "env.sh").write_text("")
    env = {**os.environ, "CLEARANCE_TEAM": str(tmp_path / "team")}
    result = subprocess.run(["bash", str(HUB / "ops" / "submit_baseline.sh"), "--dry-run", *args],
                            cwd=tmp_path, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return [line for line in result.stderr.splitlines() if line.startswith("sbatch ")]


def sbatch_options(words):
    """{option: value} of the resource options in an sbatch command or the feeder's option tuple."""
    found, words = {}, list(words)
    alias = {"-p": "--partition", "-t": "--time"}
    while words:
        word = words.pop(0)
        if word in ("--parsable", "--dry-run"):
            continue  # flags without a value
        if word.startswith("--") and "=" in word:
            key, value = word.split("=", 1)
        elif word.startswith("-") and words:
            key, value = word, words.pop(0)
        else:
            continue
        found[alias.get(key, key)] = value
    return found


def test_isaac6_targets_the_same_gpus_as_the_feeder(tmp_path):
    (command,) = submit(tmp_path, "--stack", "isaac6", "--policy", "flux3", "TaskA", "TaskB")
    feeder_gpus = sbatch_options(feeder.STACKS["isaac6"].sim_resources)
    assert feeder_gpus and all(sbatch_options(command.split())[key] == value for key, value in feeder_gpus.items())
    assert "ice-bw-gpu" in command and "gpu-rtxpro-blackwell" in command
    assert "robolab60_baseline.sbatch" in command and command.endswith("TaskA TaskB")
    assert "runs/servers60/flux3_*" in command and "CLEARANCE_RETRY_WAIT_MINUTES=0" in command


def test_isaac5_stays_on_the_rtx_6000(tmp_path):
    (command,) = submit(tmp_path, "--stack", "isaac5", "--policy", "pi05", "TaskA")
    assert "--gres=gpu:rtx_6000:1" in command and "constraint" not in command
    assert "ops/robolab_baseline.sbatch" in command and "runs/servers/pi05_*" in command


def test_batch_file_and_server_chain(tmp_path):
    batch = tmp_path / "batches.txt"
    batch.write_text("TaskA TaskB\nTaskC\n")
    server, array = submit(tmp_path, "--stack", "isaac6", "--policy", "molmoact2", "--server",
                           "--batch-file", str(batch), "--retry-wait", "20")
    assert "serve_policy60.sbatch molmoact2" in server
    assert "--array=0-1%4" in array and "--dependency=after:DRY-" in array
    assert "CLEARANCE_RETRY_WAIT_MINUTES=20" in array and "runs/servers60/molmoact2_DRY-" in array


def test_bad_stack_is_refused(tmp_path):
    with pytest.raises(AssertionError):
        submit(tmp_path, "--stack", "isaac7", "--policy", "pi05", "TaskA")
