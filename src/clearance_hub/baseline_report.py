"""One table of the baseline results of several executors on one task list, as Markdown.

The filter tables in catalog/baselines/ hold one executor each. This module lays them side by
side for a list of tasks (by default AMP1's 23, the tasks in the pass sets of both pi0.5 and
FLUX 3 Action), for the README and for issues. It reads tables and run folders and decides
nothing: every count comes from a filter table, or, for an executor whose table is not built
yet, from the rows its run folders hold so far (an interim column, marked as such).

The two Isaac stacks are never merged (DECISIONS 2026-11-19): columns stay side by side, each
with its stack in the header, and no figure is pooled across columns.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from clearance_hub import amp_baseline

BEGIN = "<!-- baseline-report:begin (written by scripts/baseline_report.py; do not edit by hand) -->"
END = "<!-- baseline-report:end -->"
NONE = "—"


@dataclass(frozen=True)
class Score:
    """Successes among the episodes done so far, out of the episodes the protocol asks for."""

    successes: int
    done: int
    episodes: int

    @property
    def complete(self) -> bool:
        return self.done == self.episodes


@dataclass
class Column:
    label: str
    stack: str
    source: str                                   # one sentence for the notes under the table
    threshold: float | None = None
    scores: dict[str, Score] = field(default_factory=dict)   # tasks with at least one episode
    from_table: bool = False                      # the scores are a filter table's
    interim: bool = False                         # the scores are what run folders hold so far

    @property
    def header(self) -> str:
        return "{}<br>{}{}".format(self.label, self.stack, ", interim" if self.interim else "")


def column_from_table(label: str, stack: str, name: str, table: dict[str, Any]) -> Column:
    """A column from a filter table (`clearance.baseline_filter/1`); `name` is how the notes cite it."""
    scores = {
        task: Score(entry["successes"], entry["episodes"], entry["episodes"])
        for task, entry in table["tasks"].items()
    }
    summary = table["summary"]
    rate = summary["success_rate"]
    source = "{}: `{}`, built {}. Over all {} tasks it scored: {} pass, {} success.".format(
        label, name, table["built"], summary["tasks_scored"], summary["tasks_passing"],
        NONE if rate is None else "{:.1%}".format(rate))
    return Column(label, stack, source, threshold=table["protocol"]["threshold"], scores=scores, from_table=True)


def column_from_runs(
    label: str,
    stack: str,
    groups: dict[str, list[str]],
    rows_by_group: dict[str, list[dict[str, Any]]],
    *,
    episodes: int,
    threshold: float,
    as_of: str,
    final_table: str,
) -> Column:
    """An interim column from AMP1 run folders: the run indices each task has so far."""
    scores = {}
    for group, tasks in groups.items():
        state = amp_baseline.status(rows_by_group.get(group, []), tasks, episodes)
        for task in tasks:
            if state[task]["done"]:
                scores[task] = Score(state[task]["successes"], len(state[task]["done"]), episodes)
    total = sum(len(tasks) for tasks in groups.values()) * episodes
    source = (
        "{}: interim, read from the run folders on {}: {} of {} episodes done. `{}` is a task with no episode yet, "
        "and a cell such as `4/4 (6 to run)` is a task that has not finished. The final table will be `{}`."
    ).format(label, as_of, sum(score.done for score in scores.values()), total, NONE, final_table)
    return Column(label, stack, source, threshold=threshold, scores=scores, interim=True)


def column_missing(label: str, stack: str, name: str) -> Column:
    return Column(label, stack, "{}: no table yet (`{}`).".format(label, name))


def cell(score: Score | None) -> str:
    if score is None or not score.done:
        return NONE
    if score.complete:
        return "{}/{}".format(score.successes, score.episodes)
    return "{}/{} ({} to run)".format(score.successes, score.done, score.episodes - score.done)


def success_cell(column: Column, tasks: list[str]) -> str:
    scores = [column.scores[task] for task in tasks if task in column.scores]
    done = sum(score.done for score in scores)
    if not done:
        return NONE
    successes = sum(score.successes for score in scores)
    text = "{}/{} ({:.1%})".format(successes, done, successes / done)
    return text if len(scores) == len(tasks) and all(score.complete for score in scores) else text + " so far"


def passing_cell(column: Column, tasks: list[str]) -> str:
    finished = [column.scores[task] for task in tasks if task in column.scores and column.scores[task].complete]
    if not finished or column.threshold is None:
        return NONE
    passing = sum(1 for score in finished if score.successes / score.episodes >= column.threshold)
    return "{} of {}{}".format(passing, len(finished), "" if len(finished) == len(tasks) else " finished")


def pass_rule(columns: list[Column], tasks: list[str]) -> str:
    """The protocol in words, from the columns themselves; refuses columns that disagree."""
    rules = {
        (score.episodes, column.threshold)
        for column in columns if column.threshold is not None
        for score in (column.scores[task] for task in tasks if task in column.scores)
    }
    if len(rules) != 1:
        raise ValueError("the columns do not share one protocol (episodes, threshold): {}".format(sorted(rules)))
    episodes, threshold = rules.pop()
    return "{} episodes per task at instruction level L0, and a task passes at {} of {}".format(
        episodes, math.ceil(threshold * episodes - 1e-9), episodes)


def render(tasks: list[str], columns: list[Column], *, tasks_note: str, regenerate: str) -> str:
    """The table and its notes, without the markers."""
    lines = [
        "| Task | " + " | ".join(column.header for column in columns) + " |",
        "| --- |" + " :---: |" * len(columns),
    ]
    for task in tasks:
        lines.append("| `{}` | ".format(task) + " | ".join(cell(column.scores.get(task)) for column in columns) + " |")
    count = len(tasks)
    lines.append("| **Success on these {} tasks** | ".format(count)
                 + " | ".join(success_cell(column, tasks) for column in columns) + " |")
    lines.append("| **Passing among these {} tasks** | ".format(count)
                 + " | ".join(passing_cell(column, tasks) for column in columns) + " |")
    lines += [
        "",
        "Each cell is successes out of episodes: {}. {}".format(pass_rule(columns, tasks), tasks_note),
        "",
        "The simulator version of each policy is in its column header. Results of the two simulator versions are never merged, "
        "so the columns stand side by side and no figure is pooled across them.",
        "",
        *("- {}".format(column.source) for column in columns),
        "",
        regenerate,
    ]
    return "\n".join(lines)


def replace_block(text: str, body: str) -> str:
    """`text` with what stands between the markers replaced by `body`."""
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise ValueError("expected one `{}` line followed by one `{}` line".format(BEGIN, END))
    head, rest = text.split(BEGIN)
    return head + BEGIN + "\n" + body + "\n" + END + rest.split(END)[1]


def read_block(text: str) -> dict[str, dict[str, str]]:
    """{column header: {first cell of the row: cell}} of the table between the markers."""
    if BEGIN not in text or END not in text:
        raise ValueError("no baseline report block")
    rows = [
        [part.strip() for part in line.strip().strip("|").split("|")]
        for line in text.split(BEGIN)[1].split(END)[0].splitlines() if line.startswith("|")
    ]
    if len(rows) < 2:
        raise ValueError("the baseline report block holds no table")
    headers = rows[0][1:]
    return {header: {row[0]: row[i + 1] for row in rows[2:]} for i, header in enumerate(headers)}


def stale(text: str, tasks: list[str], columns: list[Column]) -> list[str]:
    """What the written block says differently from the filter tables.

    Only columns that have a filter table are compared: an interim column changes with every
    episode, and a column with no table has nothing to be compared with.
    """
    written = read_block(text)
    problems = []
    for column in columns:
        if not column.from_table:
            continue
        cells = written.get(column.header)
        if cells is None:
            problems.append("no column `{}`".format(column.header))
            continue
        for task in tasks:
            want, have = cell(column.scores.get(task)), cells.get("`{}`".format(task))
            if have != want:
                problems.append("{}, {}: written {}, table {}".format(column.label, task, have, want))
    return problems
