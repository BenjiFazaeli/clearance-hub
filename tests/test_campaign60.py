"""Tests of the campaign run helpers (prompt 03): run config, episode-level resume, storage gate, bytes report."""
import json
import os
import subprocess
from pathlib import Path

import pytest

from clearance_hub import campaign60

HUB = Path(__file__).resolve().parents[1]
CONFIG = HUB / "ops" / "campaign60.yaml"


def test_run_config_gives_every_executor_its_settings():
    config = campaign60.load_config(CONFIG)
    for executor in ("pi05", "flux3_action", "scripted_ref", "amp1"):
        settings = campaign60.executor_settings(config, executor)
        assert settings["batch_tag"] == "campaign60" and settings["episodes"] == 10 and settings["envs"] == 1
        assert settings["cameras"] and settings["bytes_per_episode_mb"] > 0 and settings["floor_free_gb"] == 100
    flux = campaign60.executor_settings(config, "flux3_action")
    assert flux["policy"] == "flux3" and len(flux["cameras"]) == 3
    assert campaign60.executor_settings(config, "scripted_ref")["server"] is None
    with pytest.raises(KeyError):
        campaign60.executor_settings(config, "molmoact2")


def test_shell_assignments_are_quoted_and_flatten_nested_tables():
    text = campaign60.shell_assignments({"cameras": ["a", "b"], "sim": {"partition": "ice-gpu,ice-bw-gpu", "time": "03:00:00"},
                                         "note": "it's", "server": None})
    assert "CFG_CAMERAS='a b'" in text and "CFG_SIM_PARTITION='ice-gpu,ice-bw-gpu'" in text and "CFG_SIM_TIME='03:00:00'" in text
    assert "CFG_NOTE='it'\\''s'" in text and "CFG_SERVER=''" in text
    out = subprocess.run(["bash", "-c", text + 'echo "$CFG_CAMERAS|$CFG_SIM_PARTITION|$CFG_NOTE"'], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "a b|ice-gpu,ice-bw-gpu|it's"


def write_rows(folder, task, episodes):
    campaign60.write_results(folder, [{"env_name": task, "run": e, "env_id": 0, "episode": e, "success": True} for e in episodes]
                             + [{"env_name": "Other", "run": 0, "env_id": 0, "episode": 0, "success": False}])


def test_plan_prunes_undone_rows_and_lists_the_runs_still_needed(tmp_path):
    folder = tmp_path / "flux3_action" / "T"
    write_rows(folder, "T", [0, 1, 2])
    campaign60.mark_done(folder, 0, {"job": "1"})
    campaign60.mark_done(folder, 2)
    plan = campaign60.plan(folder, "T", episodes=4, envs=1)
    assert plan["done"] == [0, 2] and plan["needed_runs"] == [1, 3] and plan["needed_episodes"] == 2 and plan["pruned_rows"] == 1
    rows = campaign60.read_results(folder)
    assert [r["episode"] for r in rows if r["env_name"] == "T"] == [0, 2]
    assert any(r["env_name"] == "Other" for r in rows)  # other tasks' rows are kept
    assert list(folder.glob("episode_results.pruned_*.jsonl"))
    # Marking the rest done makes the next plan empty.
    campaign60.mark_done(folder, 1)
    campaign60.mark_done(folder, 3)
    assert campaign60.plan(folder, "T", 4, 1)["needed_runs"] == []
    assert json.loads(campaign60.done_path(folder, 1).read_text())["episode"] == 1


def test_plan_with_several_environments_reruns_a_run_whose_episode_is_undone(tmp_path):
    folder = tmp_path / "f"
    for e in (0, 1, 2):  # run 0 = episodes 0, 1; run 1 = episodes 2, 3
        campaign60.mark_done(folder, e)
    plan = campaign60.plan(folder, "T", episodes=4, envs=2)
    assert plan["runs"] == 2 and plan["needed_runs"] == [1] and plan["needed_episodes"] == 1
    assert campaign60.episode_index(1, 1, 2) == 3 and campaign60.episode_run_env(3, 2) == (1, 1)


def test_storage_gate_compares_free_space_minus_projection_with_the_floor(tmp_path):
    projected = campaign60.projected_bytes(80, 10)
    assert projected == 80 * 1024 * 1024 * 10
    gate = campaign60.storage_gate(tmp_path, projected, floor_gb=0)
    assert gate["ok"] and gate["free_after_bytes"] == gate["free_bytes"] - projected
    huge = campaign60.storage_gate(tmp_path, 0, floor_gb=10**9)
    assert not huge["ok"]


def test_bytes_report_splits_a_task_folder_by_part(tmp_path):
    task_dir = tmp_path / "T"
    task_dir.mkdir()
    (task_dir / "a_0_env0.mp4").write_bytes(bytes(3000))
    (task_dir / "clearance_run0_env0.h5").write_bytes(bytes(1000))
    (task_dir / "clearance_run1_env0.h5").write_bytes(bytes(1000))
    (task_dir / "clearance_sensors_run0_env0.h5").write_bytes(bytes(500))
    (task_dir / "run_0.hdf5").write_bytes(bytes(200))
    (task_dir / "clearance_geometry_abc.npz").write_bytes(bytes(100))
    (task_dir / "env_cfg.json").write_bytes(bytes(50))
    store = tmp_path / "store"
    (store / "T_campaign60_run0_env0").mkdir(parents=True)
    (store / "T_campaign60_run0_env0" / "decision_00000.npz").write_bytes(bytes(400))
    (store / "Other_campaign60_run0_env0").mkdir()
    (store / "Other_campaign60_run0_env0" / "decision_00000.npz").write_bytes(bytes(9999))
    report = campaign60.bytes_by_part(task_dir, store)
    assert report["episodes"] == 2
    assert report["bytes"]["videos"] == 3000 and report["bytes"]["state_logs"] == 2000 and report["bytes"]["sensor_data"] == 500
    assert report["bytes"]["recording"] == 200 and report["bytes"]["geometry"] == 100 and report["bytes"]["other"] == 50
    assert report["bytes"]["request_store"] == 400
    assert report["total_bytes"] == 3000 + 2000 + 500 + 200 + 100 + 50 + 400
    assert report["bytes_per_episode"]["videos"] == 1500
    text = campaign60.format_bytes_report(report)
    assert "T: 2 episode(s)" in text and "request_store" in text


def submit(tmp_path, *args):
    (tmp_path / "setup").mkdir(exist_ok=True)
    (tmp_path / "setup" / "env.sh").write_text("")
    # The ledger floor is 0 here: the gate must not depend on the free space of the machine running the tests.
    env = {**os.environ, "CLEARANCE_TEAM": str(tmp_path / "team"), "TEAM": str(tmp_path / "team"), "ENVS": str(tmp_path / "none"),
           "CLEARANCE_LEDGER_FLOOR_GB": "0"}
    result = subprocess.run(["bash", str(HUB / "ops" / "submit_campaign60.sh"), *args], cwd=tmp_path, env=env,
                            capture_output=True, text=True)
    return result


def make_set(tmp_path, name="BananaInBowlTask_A1", hash12="108afc348c1e"):
    set_dir = tmp_path / "generated" / name / hash12
    (set_dir / "tasks").mkdir(parents=True)
    (set_dir / "manifest.json").write_text(json.dumps({"spec_hash": hash12 + "0" * 52}))
    for cond in ("none_path", "wine_glass_path"):
        (set_dir / "tasks" / "{}_{}.py".format(name, cond)).write_text("# task\n")
    return set_dir


def test_submit_dry_run_builds_a_server_and_one_cell_per_variant(tmp_path):
    set_dir = make_set(tmp_path)
    result = submit(tmp_path, "--executor", "flux3_action", "--set", str(set_dir),
                    "BananaInBowlTask_A1_none_path", "BananaInBowlTask_A1_wine_glass_path")
    assert result.returncode == 0, result.stderr
    commands = [line for line in result.stderr.splitlines() if line.startswith("sbatch ")]
    assert len(commands) == 3
    server, cell_a, cell_b = commands
    assert "serve_policy60.sbatch flux3 --record-dir" in server and "request_store/flux3_action" in server
    assert "--constraint=gpu-l40s|gpu-h100|gpu-h200" in server
    for cell in (cell_a, cell_b):
        assert "campaign60.sbatch flux3_action BananaInBowlTask_A1_" in cell
        assert "CLEARANCE_TEMPLATE_ID=108afc348c1e" in cell and "CLEARANCE_PROFILE=scene" in cell
        assert "CLEARANCE_EPISODES=10,CLEARANCE_NUM_ENVS=1" in cell and "robolab_task_links/BananaInBowlTask_A1_108afc348c1e" in cell
        assert "--dependency=after:DRYRUN" in cell and "-t 03:00:00" in cell
    assert "dry run: nothing linked or submitted" in result.stdout
    assert not list((tmp_path / "team").rglob("*"))  # a dry run links nothing


def test_submit_refuses_a_task_outside_the_sets_and_needs_a_keepout_for_scripted(tmp_path):
    set_dir = make_set(tmp_path)
    result = submit(tmp_path, "--executor", "flux3_action", "--set", str(set_dir), "BananaInBowlTask_A1_wine_block_path")
    assert result.returncode == 1 and "in none of the sets" in result.stderr
    result = submit(tmp_path, "--executor", "scripted_ref", "--set", str(set_dir), "BananaInBowlTask_A1_none_path")
    assert result.returncode == 64 and "--keepout" in result.stderr
    result = submit(tmp_path, "--executor", "scripted_ref", "--set", str(set_dir), "--keepout", "semantic", "--radius", "0.08",
                    "BananaInBowlTask_A1_none_path")
    assert result.returncode == 0, result.stderr
    commands = [line for line in result.stderr.splitlines() if line.startswith("sbatch ")]
    assert len(commands) == 1 and "serve_policy60" not in commands[0]
    assert "CLEARANCE_KEEPOUT=semantic,CLEARANCE_KEEPOUT_RADIUS=0.08" in commands[0] and "CLEARANCE_PROFILE=scripted" in commands[0]


def test_submit_dry_run_passes_the_ledger_gate_and_records_nothing(tmp_path):
    set_dir = make_set(tmp_path)
    result = submit(tmp_path, "--executor", "flux3_action", "--set", str(set_dir), "BananaInBowlTask_A1_none_path")
    assert result.returncode == 0, result.stderr
    assert "storage ledger: free" in result.stdout and "this batch 0.8 GB, floor 0 GB: ok" in result.stdout
    assert not (tmp_path / "team" / "coord").exists()
    # A refusing ledger stops the batch before any command.
    env_live = tmp_path / "team" / "coord"
    env_live.mkdir(parents=True)
    (env_live / "storage_ledger.tsv").write_text("\t".join(["time", "user", "job_id", "lane", "executor", "runs", "projected_bytes"]) + "\n"
                                                 + "\t".join(["t", "bob", "5", "B1", "pi05", "10", str(10**15)]) + "\n")
    os.environ["CLEARANCE_LEDGER_LIVE"] = "5"
    try:
        result = submit(tmp_path, "--executor", "flux3_action", "--set", str(set_dir), "BananaInBowlTask_A1_none_path")
    finally:
        del os.environ["CLEARANCE_LEDGER_LIVE"]
    assert result.returncode == 75 and "REFUSED" in result.stdout + result.stderr
    assert not [line for line in result.stderr.splitlines() if line.startswith("sbatch ")]
