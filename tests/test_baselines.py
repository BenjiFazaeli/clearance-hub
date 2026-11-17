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
