"""ops/submit_amp60_campaign.sh: the AMP1 round launcher for campaign variants (dry runs against a stand-in)."""
import json
import os
import subprocess
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]


def make_set(tmp_path, name="BananaInBowlTask_A1", hash12="108afc348c1e"):
    set_dir = tmp_path / "generated" / name / hash12
    (set_dir / "tasks").mkdir(parents=True)
    (set_dir / "manifest.json").write_text(json.dumps({"spec_hash": hash12 + "0" * 52}))
    for cond in ("none_path", "wine_glass_path"):
        (set_dir / "tasks" / "{}_{}.py".format(name, cond)).write_text("# task\n")
    return set_dir


def submit_amp(tmp_path, *args, stand_in=True):
    (tmp_path / "setup").mkdir(exist_ok=True)
    (tmp_path / "setup" / "env.sh").write_text("")
    launcher = tmp_path / "launcher.sh"
    launcher.write_text("#!/usr/bin/env bash\necho \"ARGS: $*\"\nenv | grep '^CLEARANCE_AMP_' | sort\n")
    launcher.chmod(0o755)
    env = {**os.environ, "CLEARANCE_TEAM": str(tmp_path / "team"), "TEAM": str(tmp_path / "team"), "ENVS": str(tmp_path / "none")}
    if stand_in:
        env["CLEARANCE_SUBMIT_AMP60"] = str(launcher)
    (tmp_path / "team").mkdir(exist_ok=True)
    # The run config with a storage floor of 0: the dry run must not depend on the free space of the test machine.
    config = tmp_path / "campaign60.yaml"
    config.write_text((HUB / "ops" / "campaign60.yaml").read_text().replace("floor_free_gb: 10 ", "floor_free_gb: 0 "))
    return subprocess.run(["bash", str(HUB / "ops" / "submit_amp60_campaign.sh"), "--config", str(config), *args],
                          cwd=tmp_path, env=env, capture_output=True, text=True)


def test_amp_campaign_round_hands_the_variant_settings_to_the_harness_launcher(tmp_path):
    set_dir = make_set(tmp_path)
    result = submit_amp(tmp_path, "--set", str(set_dir), "--minutes", "90",
                        "a1_glass_none=BananaInBowlTask_A1_wine_glass_path,BananaInBowlTask_A1_none_path")
    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "ARGS: --root campaign60 --runs 10 --minutes 90 a1_glass_none=BananaInBowlTask_A1_wine_glass_path,BananaInBowlTask_A1_none_path" in out
    assert "CLEARANCE_AMP_TASK_DIRS=" + str(tmp_path / "team" / "cache") in out and "robolab_task_links/BananaInBowlTask_A1_108afc348c1e" in out
    assert "CLEARANCE_AMP_TEMPLATE_ID=108afc348c1e" in out and "CLEARANCE_AMP_RESEED=1" in out
    assert "CLEARANCE_AMP_CAMERAS=over_shoulder_left_camera over_shoulder_right_camera wrist_cam" in out
    assert "CLEARANCE_AMP_DEPTH_CAMERAS=over_shoulder_left_camera over_shoulder_right_camera wrist_cam" in out
    assert "CLEARANCE_AMP_CHECK_PROFILE=amp1_scene" in out and "CLEARANCE_AMP_LOG=1" in out and "CLEARANCE_AMP_INSTR_LEVEL=L0" in out
    assert "CLEARANCE_AMP_MEM=72G" in out
    assert "CLEARANCE_AMP_SIM_SRC" not in out
    assert not list((tmp_path / "team" / "cache").rglob("*")) if (tmp_path / "team" / "cache").exists() else True  # a dry run links nothing


def test_amp_campaign_round_refuses_bad_groups_and_the_baseline_root(tmp_path):
    set_dir = make_set(tmp_path)
    result = submit_amp(tmp_path, "--set", str(set_dir), "a1=BananaInBowlTask_A1_wine_block_path,BananaInBowlTask_A1_none_path")
    assert result.returncode == 1 and "in none of the sets" in result.stderr
    result = submit_amp(tmp_path, "--set", str(set_dir), "BananaInBowlTask_A1_none_path")
    assert result.returncode == 64 and "<label>=<TaskA>,<TaskB>" in result.stderr
    result = submit_amp(tmp_path, "--set", str(set_dir), "a1=BananaInBowlTask_A1_none_path")
    assert result.returncode == 64 and "two or more" in result.stderr
    result = submit_amp(tmp_path, "--set", str(set_dir), "--root", "baseline", "a1=BananaInBowlTask_A1_none_path,BananaInBowlTask_A1_wine_glass_path")
    assert result.returncode == 64 and "never go under the baseline root" in result.stderr
    result = submit_amp(tmp_path, "--set", str(set_dir), "--checkout", "--runs", "3",
                        "a1=BananaInBowlTask_A1_none_path,BananaInBowlTask_A1_wine_glass_path")
    assert result.returncode == 0, result.stderr
    assert "--runs 3" in result.stdout and "CLEARANCE_AMP_SIM_SRC=" in result.stdout and "clearance-sim/src\n" in result.stdout
