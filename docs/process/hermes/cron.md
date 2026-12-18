# Hermes status-report cron prompt

Schedule: every 2 hours while an agent run is active. Prompt text:

---

First run `cd /storage/ice1/5/6/mfazaeli3/DML_F26/main_proj && source clearance-hub/ops/env.sh`; all paths below are relative to that directory.

Write a status report for the Clearance build. Do not change any files except appending the report to `clearance-hub/runs/status/<YYYY-MM-DD>.md`.

1. Read `clearance-hub/PROGRESS.md`, `DEVIATIONS.md` and `DECISIONS.md`.
2. Run `squeue -u $USER -o "%i %j %T %M %L"` and `cat "$CLEARANCE_STATE_DIR/workbench_jobid"`. Report whether the workbench is running and its time left.
3. For each repo in `clearance-hub/repos.yaml`, report the current branch, the last commit on any `agent/*` branch (`git log -1 --format='%h %ci %s' agent/<date>`), and uncommitted changes (`git status --short | wc -l`).
4. Report milestones finished since the last report, the milestone in progress, and new `DEVIATIONS.md` entries.
5. Report anything blocked or waiting on a human (missing spec, failing golden test, expired workbench, failed job).

Format: a dated heading, then sections Workbench, Milestones, Repos, Deviations, Needs a human. Plain technical language, no more than 40 lines.
