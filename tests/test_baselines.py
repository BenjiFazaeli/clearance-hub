"""Tests of the baseline filter table."""
import json

import pytest

from clearance_hub import baselines

# Values for these tests only; real tables declare theirs with a source.
TEST_ONLY = dict(episodes=4, threshold=0.75, fallback=0.5)


def rows(task, job, successes, episodes=4):
    return [{"env_name": task, "run": 0, "env_id": i, "success": i < successes, "_job": job} for i in range(episodes)]


def test_pass_and_fallback_columns_are_separate():
    table = baselines.filter_table(rows("A", "1", 3) + rows("B", "1", 2) + rows("C", "1", 1), **TEST_ONLY)
    assert table["tasks"]["A"] == {"successes": 3, "episodes": 4, "pass": True, "at_fallback": True, "job": "1"}
    assert table["tasks"]["B"]["pass"] is False and table["tasks"]["B"]["at_fallback"] is True
    assert table["tasks"]["C"]["at_fallback"] is False
    summary = table["summary"]
    assert (summary["tasks_passing"], summary["tasks_at_fallback_only"]) == (1, 1)
    assert summary["success_rate"] == pytest.approx(6 / 12)


def test_incomplete_and_missing_tasks_are_named_not_scored():
    table = baselines.filter_table(rows("A", "1", 4) + rows("B", "1", 2, episodes=3), tasks=["A", "B", "C"], **TEST_ONLY)
    assert set(table["tasks"]) == {"A"}
    assert table["incomplete"] == {"B": {"1": 3}, "C": "no episodes"}
    assert table["summary"]["tasks_scored"] == 1


def test_latest_complete_job_wins_and_jobs_are_never_merged():
    table = baselines.filter_table(rows("A", "100", 0) + rows("A", "200", 4) + rows("A", "300", 1, episodes=2), **TEST_ONLY)
    assert table["tasks"]["A"]["job"] == "200" and table["tasks"]["A"]["successes"] == 4


def test_levels_must_be_ordered():
    with pytest.raises(ValueError):
        baselines.filter_table([], episodes=4, threshold=0.4, fallback=0.6)


def test_read_results_tags_rows_with_their_job(tmp_path):
    job = tmp_path / "7001"
    job.mkdir()
    (job / "episode_results.jsonl").write_text("\n".join(json.dumps({"env_name": "A", "success": True}) for _ in range(2)) + "\n")
    (tmp_path / "7002").mkdir()  # a job that wrote nothing
    found = baselines.read_results([job, tmp_path / "7002"])
    assert [row["_job"] for row in found] == ["7001", "7001"]


def test_sanity_gap_is_in_points():
    assert baselines.sanity_against_published(0.30, 0.28)["gap_points"] == 2.0
    assert baselines.sanity_against_published(None, 0.28)["gap_points"] is None
    assert baselines.sanity_against_published(0.30, None)["gap_points"] is None


def test_task_horizons_read_from_source_text(tmp_path):
    (tmp_path / "a.py").write_text("class ATask(Task):\n    episode_length_s: int = 60\n\nclass Helper:\n    pass\n")
    (tmp_path / "b.py").write_text("class BTask(Task):\n    episode_length_s = 180\n")
    assert baselines.task_horizons(tmp_path) == {"ATask": 60, "BTask": 180}


def test_batches_fit_the_budget_and_cover_every_task_once():
    horizons = {"A": 300, "B": 180, "C": 120, "D": 60, "E": 60, "F": 30}
    batches = baselines.pack_batches(horizons, list(horizons), budget_s=240)
    assert sorted(task for batch in batches for task in batch) == sorted(horizons)
    assert batches[0] == ["A"]  # longer than the budget: alone
    assert all(sum(horizons[task] for task in batch) <= 240 for batch in batches[1:])
    assert batches == baselines.pack_batches(horizons, list(reversed(horizons)), budget_s=240)


def test_batches_refuse_a_task_without_a_horizon():
    with pytest.raises(KeyError, match="B"):
        baselines.pack_batches({"A": 60}, ["A", "B"], budget_s=100)


def test_molmospaces_tally_reads_episode_outcomes_from_the_running_log():
    log = (
        "INFO pipeline.py:1056] Worker 0 house 1 episode 0 object remote_2_0_2 completed with success=False\n"
        "INFO pipeline.py:257] Successfully saved trajectory data for house_1 in 1.32s\n"
        "INFO pipeline.py:1056] Worker 0 house 4 episode 2 object mug_7 completed with success=True\n"
    )
    assert baselines.molmospaces_tally(log) == [
        {"house": 1, "episode": 0, "object": "remote_2_0_2", "success": False},
        {"house": 4, "episode": 2, "object": "mug_7", "success": True},
    ]
