import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from clearance_hub import baseline_report

HUB = Path(__file__).resolve().parents[1]
SCRIPT = HUB / "scripts" / "baseline_report.py"

# Values for these tests only; real tables declare theirs with a source.
TEST_ONLY = {"episodes": 4, "threshold": 0.5}
TASKS = ["A", "B", "C"]
NOTES = {"tasks_note": "Rows: test tasks.", "regenerate": "Written by a test."}


def table(successes, built="2026-01-01"):
    """A filter table in the layout of `baselines.filter_table`, with the fields the report reads."""
    episodes, threshold = TEST_ONLY["episodes"], TEST_ONLY["threshold"]
    tasks = {
        task: {"successes": n, "episodes": episodes, "pass": n / episodes >= threshold}
        for task, n in successes.items()
    }
    total = sum(successes.values())
    return {
        "built": built,
        "protocol": {"episodes_per_task": episodes, "threshold": threshold},
        "tasks": tasks,
        "summary": {
            "tasks_scored": len(tasks),
            "tasks_passing": sum(1 for entry in tasks.values() if entry["pass"]),
            "success_rate": total / (len(tasks) * episodes),
        },
    }


def rows(task, outcomes):
    return [{"env_name": task, "episode": i, "success": success} for i, success in enumerate(outcomes)]


def interim(rows_by_group):
    return baseline_report.column_from_runs(
        "Y", "stack 2", {"g01": ["A", "B"], "g02": ["C"]}, rows_by_group, as_of="a test time",
        final_table="y.yaml", **TEST_ONLY)


def test_a_table_column_counts_only_the_listed_tasks():
    column = baseline_report.column_from_table("X", "stack 1", "x.yaml", table({"A": 4, "B": 1, "C": 2, "Other": 0}))
    assert [baseline_report.cell(column.scores.get(task)) for task in TASKS] == ["4/4", "1/4", "2/4"]
    assert baseline_report.success_cell(column, TASKS) == "7/12 (58.3%)"
    assert baseline_report.passing_cell(column, TASKS) == "2 of 3"
    assert "Over all 4 tasks it scored: 2 pass, 43.8% success" in column.source


def test_an_interim_column_marks_what_is_not_finished():
    column = interim({"g01": rows("A", [True, True, False, True]) + rows("B", [True, False])})
    assert column.header == "Y<br>stack 2, interim"
    assert [baseline_report.cell(column.scores.get(task)) for task in TASKS] == ["3/4", "1/2 (2 to run)", "—"]
    assert baseline_report.success_cell(column, TASKS) == "4/6 (66.7%) so far"
    assert baseline_report.passing_cell(column, TASKS) == "1 of 1 finished"     # B is not decided on 2 runs
    assert "6 of 12 episodes done" in column.source


def test_a_column_with_no_episode_is_empty():
    for column in (interim({}), baseline_report.column_missing("Z", "stack 2", "z.yaml")):
        assert baseline_report.cell(column.scores.get("A")) == "—"
        assert baseline_report.success_cell(column, TASKS) == "—"
        assert baseline_report.passing_cell(column, TASKS) == "—"


def test_the_block_round_trips_and_goes_stale_with_the_tables():
    scored = {"A": 4, "B": 1, "C": 2}
    columns = [
        baseline_report.column_from_table("X", "stack 1", "x.yaml", table(scored)),
        interim({"g01": rows("A", [True])}),
    ]
    body = baseline_report.render(TASKS, columns, **NOTES)
    assert "4 episodes per task at instruction level L0, and a task passes at 2 of 4" in body
    text = baseline_report.replace_block(
        "before\n{}\nPREVIOUS BLOCK\n{}\nafter\n".format(baseline_report.BEGIN, baseline_report.END), body)
    assert text.startswith("before\n") and text.endswith("\nafter\n") and "PREVIOUS BLOCK" not in text
    assert baseline_report.read_block(text)["X<br>stack 1"]["`B`"] == "1/4"
    assert baseline_report.stale(text, TASKS, columns) == []

    # The table changes: the written block is stale. The interim column is never compared.
    rebuilt = [baseline_report.column_from_table("X", "stack 1", "x.yaml", table({**scored, "B": 3})), interim({})]
    assert baseline_report.stale(text, TASKS, rebuilt) == ["X, B: written 1/4, table 3/4"]
    # The interim column's table arrives: its header changes, so the block must be written again.
    final = [columns[0], baseline_report.column_from_table("Y", "stack 2", "y.yaml", table(scored))]
    assert baseline_report.stale(text, TASKS, final) == ["no column `Y<br>stack 2`"]


def test_columns_must_share_one_protocol():
    other = table({"A": 4})
    other["protocol"]["threshold"] = 0.75
    columns = [
        baseline_report.column_from_table("X", "stack 1", "x.yaml", table({"A": 4})),
        baseline_report.column_from_table("W", "stack 1", "w.yaml", other),
    ]
    with pytest.raises(ValueError, match="do not share one protocol"):
        baseline_report.render(["A"], columns, **NOTES)


def test_replace_block_needs_both_markers():
    with pytest.raises(ValueError, match="expected one"):
        baseline_report.replace_block("no markers here", "body")


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


def test_script_writes_an_interim_column_and_checks_it(tmp_path):
    baselines = tmp_path / "baselines"
    baselines.mkdir()
    (baselines / "pi05.yaml").write_text(yaml.safe_dump(table({"A": 4, "B": 3})))
    groups = baselines / "groups.txt"
    groups.write_text("g01 A,B\n")
    folder = tmp_path / "runs" / "g01" / "robolab" / "slot0" / "study"
    folder.mkdir(parents=True)
    (folder / "episode_results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows("A", [True, False])))
    readme = tmp_path / "README.md"
    readme.write_text("# x\n{}\n{}\n".format(baseline_report.BEGIN, baseline_report.END))
    common = ["--baselines", baselines, "--groups-file", groups]

    refused = run(*common, "--amp1-runs", tmp_path / "runs", "--write", readme)
    assert refused.returncode != 0 and "--runs and --threshold" in refused.stderr
    done = run(*common, "--amp1-runs", tmp_path / "runs", "--runs", 4, "--threshold", 0.5, "--write", readme)
    assert done.returncode == 0, done.stderr
    written = baseline_report.read_block(readme.read_text())
    assert written["pi0.5<br>Isaac Sim 5.0"] == {
        "`A`": "4/4", "`B`": "3/4", "**Success on these 2 tasks**": "7/8 (87.5%)",
        "**Passing among these 2 tasks**": "2 of 2"}
    assert written["AMP1 (amp-split)<br>Isaac Sim 6.0.1, interim"]["`A`"] == "1/2 (2 to run)"
    assert written["MolmoAct2<br>Isaac Sim 6.0.1"]["`A`"] == "—"      # no table in this folder

    assert run(*common, "--check", readme).returncode == 0            # without the run folders, as in CI
    (baselines / "pi05.yaml").write_text(yaml.safe_dump(table({"A": 4, "B": 2})))
    check = run(*common, "--check", readme)
    assert check.returncode == 1 and "STALE pi0.5, B: written 3/4, table 2/4" in check.stdout


def test_the_readme_block_matches_the_filter_tables():
    """The README's table is the filter tables' numbers. After a table changes: scripts/baseline_report.py --write."""
    check = run("--check", HUB / "README.md")
    assert check.returncode == 0, check.stdout + check.stderr
