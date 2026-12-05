"""Owner DECISION of December 4, 2026 (hub #60, item 6): campaign episode jobs end without the debug hold, and
an AMP1 episode whose only failure is the harness log check counts as valid when its state log passes."""
import json
import os
import subprocess
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
WAIVE = HUB / "scripts" / "amp60" / "waive_harness_check.py"


def failed_episode(task, episode, problem="report names missing images ['0004_banana_closeup.png']"):
    return {"config": "amp1_assistive__cfg", "task": task, "episode": episode, "problems": [problem]}


def run_waive(tmp_path, failed, ok_lines, job="7000001"):
    failed_json = tmp_path / "harness_failed.json"
    state_ok = tmp_path / "state_logs_ok.txt"
    record = tmp_path / "harness_check_waived.jsonl"
    if failed is not None:
        failed_json.write_text(json.dumps(failed))
    if ok_lines is not None:
        state_ok.write_text("".join(line + "\n" for line in ok_lines))
    result = subprocess.run([sys.executable, str(WAIVE), str(failed_json), str(state_ok), "--job", job,
                             "--record", str(record)], capture_output=True, text=True)
    return result, record


def records(record):
    return [json.loads(line) for line in record.read_text().splitlines()] if record.exists() else []


def test_an_episode_failing_only_the_harness_check_is_valid_when_its_state_log_passes(tmp_path):
    failed = [failed_episode("BananaInBowlTask_A1_none_path", 2)]
    ok = ["BananaInBowlTask_A1_none_path %d" % i for i in range(10)]
    result, record = run_waive(tmp_path, failed, ok)
    assert result.returncode == 0, result.stdout
    assert "valid (state log passes; harness log check waived): BananaInBowlTask_A1_none_path episode 2" in result.stdout
    rows = records(record)
    assert [(r["task"], r["episode"], r["job"]) for r in rows] == [("BananaInBowlTask_A1_none_path", 2, "7000001")]
    assert rows[0]["problems"] == failed[0]["problems"] and "hub #60 item 6" in rows[0]["rule"]


def test_a_later_job_of_the_folder_does_not_record_the_same_episode_twice(tmp_path):
    failed = [failed_episode("BananaInBowlTask_A1_none_path", 2)]
    ok = ["BananaInBowlTask_A1_none_path 2"]
    assert run_waive(tmp_path, failed, ok)[0].returncode == 0
    result, record = run_waive(tmp_path, failed, ok, job="7000002")
    assert result.returncode == 0
    assert len(records(record)) == 1


def test_the_check_stands_when_a_failed_episode_has_no_passing_state_log(tmp_path):
    failed = [failed_episode("T_C1_hand1_real_beside", 0), failed_episode("T_C1_hand1_real_beside", 1)]
    # Run 1's state log failed (or was never written), so it is not in the list; the same run index of another
    # task does not count either.
    result, record = run_waive(tmp_path, failed, ["T_C1_hand1_real_beside 0", "T_C1_hand_block_beside 1"])
    assert result.returncode == 1
    assert "harness log check stands: T_C1_hand1_real_beside episode 1" in result.stdout
    assert records(record) == []   # all or nothing: the job fails, nothing is counted valid by this job


def test_the_check_stands_without_either_list_or_without_a_named_episode(tmp_path):
    cases = [(None, ["T 0"]),                     # check_episode.py ended before writing its list
             ([failed_episode("T", 0)], None),    # no state log passed
             ([], ["T 0"])]                       # failed without naming an episode
    for i, (failed, ok) in enumerate(cases):
        folder = tmp_path / str(i)
        folder.mkdir()
        result, record = run_waive(folder, failed, ok)
        assert result.returncode == 1 and "not waived" in result.stdout and records(record) == [], (i, result.stdout)


def gpu_hold_exit_after(tmp_path, prelude):
    """Run gpu_hold_exit on a failure after the prelude, as a job's EXIT trap would (ended after 5 s)."""
    env = {k: v for k, v in os.environ.items() if k not in ("CLEARANCE_HOLD_FAIL_MIN", "SLURM_STEP_ID", "GPU_HOLD_OFF")}
    env.update({"SLURM_JOB_ID": "7000003", "CLEARANCE_TEAM": str(tmp_path)})
    cmd = 'source "$1"; ' + prelude + '; start=$SECONDS; gpu_hold_exit 1; echo "held $((SECONDS - start))"'
    return subprocess.run(["timeout", "5", "bash", "-c", cmd, "x", str(HUB / "ops" / "gpu_hold.sh")],
                          env=env, capture_output=True, text=True)


def test_campaign_jobs_default_to_no_hold_and_a_check_job_can_ask_for_one(tmp_path):
    default = 'export CLEARANCE_HOLD_FAIL_MIN="${CLEARANCE_HOLD_FAIL_MIN:-0}"'
    for script in ("ops/campaign60.sbatch", "ops/amp60_baseline.sbatch"):
        assert default in (HUB / script).read_text(), script
    # The default the job scripts set: a failure returns at once.
    result = gpu_hold_exit_after(tmp_path, default)
    assert result.returncode == 0 and "held 0" in result.stdout and "GPU-HOLD" not in result.stdout
    # A job that sets the hold still blocks (the timeout ends it here).
    result = gpu_hold_exit_after(tmp_path, "export CLEARANCE_HOLD_FAIL_MIN=1")
    assert result.returncode == 124 and "GPU-HOLD job 7000003" in result.stdout


def test_the_amp1_job_script_keeps_the_hold_for_stub_runs_and_passes_the_failed_list():
    text = (HUB / "ops" / "amp60_baseline.sbatch").read_text()
    assert 'if [ "$mode" = real ]; then export CLEARANCE_HOLD_FAIL_MIN="${CLEARANCE_HOLD_FAIL_MIN:-0}"; fi' in text
    assert '--failed-json "$tmp_in/harness_failed.json"' in text
    assert "waive_harness_check.py" in text and '--record "$out/harness_check_waived.jsonl"' in text
    for script in ("ops/amp60_baseline.sbatch", "ops/campaign60.sbatch"):
        assert subprocess.run(["bash", "-n", str(HUB / script)]).returncode == 0
