import json

import pytest

from clearance_hub import amp_baseline

# Values for these tests only; real tables declare theirs with a source.
TEST_ONLY = {"episodes": 4, "threshold": 0.5, "fallback": 0.25}


def write_rows(run_dir, slot, task, outcomes, start=0):
    folder = run_dir / "robolab" / slot / "study"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "episode_results.jsonl").open("a") as handle:
        for i, success in enumerate(outcomes, start):
            handle.write(json.dumps({"env_name": task, "episode": i, "run": i, "success": success}) + "\n")


def test_groups_file_refuses_a_task_in_two_groups(tmp_path):
    path = tmp_path / "groups.txt"
    path.write_text("# comment\ng01 A,B\ng02 C  # trailing\n")
    assert amp_baseline.read_groups(path) == {"g01": ["A", "B"], "g02": ["C"]}
    path.write_text("g01 A,B\ng02 B\n")
    with pytest.raises(ValueError, match="already in group g01"):
        amp_baseline.read_groups(path)


def test_runs_pool_across_jobs_and_slots(tmp_path):
    run = tmp_path / "g01"
    write_rows(run, "slot0", "A", [True, False])            # first job: runs 0 and 1
    write_rows(run, "slot0", "A", [True, True], start=2)    # resumed job: runs 2 and 3
    write_rows(run, "slot1", "B", [False, True, True])      # B is one run short
    rows = amp_baseline.read_rows(run)
    state = amp_baseline.status(rows, ["A", "B"], 4)
    assert state["A"] == {"done": [0, 1, 2, 3], "missing": [], "successes": 3}
    assert state["B"]["missing"] == [3]
    before = {"A": [0, 1], "B": []}
    after = {task: entry["done"] for task, entry in state.items()}
    amp_baseline.record_job(run, "100", {}, before)
    line = amp_baseline.record_job(run, "200", before, after, interrupted=True)
    assert line["added"] == {"A": [2, 3], "B": [0, 1, 2]} and line["interrupted"] is True
    ledger = amp_baseline.read_ledger(run)
    assert amp_baseline.jobs_of(ledger, "A") == ["100", "200"] and amp_baseline.jobs_of(ledger, "B") == ["200"]

    table = amp_baseline.pooled_table({"g01": ["A", "B"], "g02": ["C"]}, {"g01": rows}, {"g01": ledger}, **TEST_ONLY)
    assert table["tasks"]["A"] == {"successes": 3, "episodes": 4, "pass": True, "at_fallback": True,
                                   "group": "g01", "jobs": ["100", "200"]}
    assert table["incomplete"] == {"B": {"group": "g01", "runs_done": [0, 1, 2]}, "C": "no episodes"}
    assert table["summary"]["tasks_scored"] == 1 and table["summary"]["success_rate"] == pytest.approx(0.75)


def test_a_rerun_index_keeps_its_last_row(tmp_path):
    run = tmp_path / "g01"
    write_rows(run, "slot0", "A", [False])
    write_rows(run, "slot0", "A", [True])
    assert amp_baseline.status(amp_baseline.read_rows(run), ["A"], 1)["A"]["successes"] == 1


def test_levels_must_be_ordered():
    with pytest.raises(ValueError):
        amp_baseline.pooled_table({}, {}, {}, episodes=4, threshold=0.4, fallback=0.6)


def test_profile_extra_must_match_exactly():
    event = {"harness": "amp1_assistive", "prompt_id": "amp1",
             "profile": {"max_turns": 150, "wall_s": 3600.0, "extra": {"cut_note": True, "thinking_budget": 6144, "trim_floor": 0.5}}}
    expect = {"thinking_budget": 6144, "trim_floor": 0.5, "cut_note": True}
    fields = {"harness": "amp1_assistive", "max_turns": 150, "wall_s": 3600}
    assert amp_baseline.expected_extra_problems([event], expect, **fields) == []
    floor_only = {"thinking_budget": 6144, "trim_floor": 0.5}
    assert "profile extra" in amp_baseline.expected_extra_problems([event], floor_only, **fields)[0]
    assert amp_baseline.expected_extra_problems([], expect) == ["no agent.run.begin event"]
    problems = amp_baseline.expected_extra_problems([event], expect, harness="amp1_basic", max_turns=600)
    assert len(problems) == 2
    # A flag recorded as off is the same as a flag not passed.
    off = {"harness": "amp1_assistive", "profile": {"extra": {"thinking_budget": 6144, "trim_floor": 0.5, "cut_note": False, "keep_tags": None}}}
    assert amp_baseline.expected_extra_problems([off], floor_only) == []
