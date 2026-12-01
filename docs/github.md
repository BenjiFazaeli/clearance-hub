# GitHub: board, milestones, sprints, discussion

The eight `clearance-*` repos, `clearance-workspace` (the workspace root: `CLAUDE.md`, `setup/`, partner onboarding in its `README.md`) and `clearance-videos` (curated videos of failed baseline episodes; its checkout is on team storage at `$CLEARANCE_TEAM/media/clearance-videos`, never on scratch) are private and owned by BenjiFazaeli. SummerDrinks was invited to every repo on 2026-11-17 (`clearance-workspace` on 2026-11-18, `clearance-videos` on 2026-11-23) as a collaborator (write access: no settings, no access management) and is a Writer on the project, not an admin.

## Where things go

| What | Where |
| --- | --- |
| A unit of work, bug or owner decision | An issue in the repo the change touches (cross-repo or planning items go in `clearance-hub`) |
| Every issue and pull request | The [**DML Fall 2026 Project**](https://github.com/users/BenjiFazaeli/projects/2) board, linked from each repo's Projects tab |
| A question, proposal or thread spanning repos | [clearance-hub Discussions](https://github.com/BenjiFazaeli/clearance-hub/discussions) |
| A decision once it is settled | One line in `DECISIONS.md` (date, decision, reason), linking the thread or issue |
| What is done, with evidence | `PROGRESS.md` (unchanged; the board does not replace it) |

## Project fields

- **Status** (the board's columns):
  - Backlog: not planned for a sprint yet.
  - Ready: planned, and can start.
  - In progress: being worked on.
  - Waiting on owner: needs a human decision, merge, token or setting.
  - In review: PR open, or a result waiting for a check.
  - Done: checks pass. Closing an issue or merging a PR moves it to Done.
- **Milestone**: the execution step from `docs/context/01-project-state.md`. The same eight milestones exist in every repo (all ten), so the board groups them across repos:
  1. Tests and held-out assignments
  2. Transforms and hooks
  3. Baseline filter and priority rollouts
  4. Offline passes
  5. Analysis gate
  6. Baselines (best-of-N, VLM stop, AEGIS)
  7. Layer core and adapters
  8. Calibration, certification, paper
- **Sprint**: one week, Monday to Sunday. Sprint 1 starts 2026-11-16. Add iterations in the field settings when the list runs out.
- **Priority**:
  - P0: blocks the critical path.
  - P1: needed this sprint or the next.
  - P2: later.
- **Executor**: pi0.5, MolmoAct2, FLUX 3 Action, AMP1, or all.
- **Start date** and **Target date**: the planned window of the item. The target date matches the Schedule line of the issue, and every item on the board has both dates (set 2026-11-18). When a schedule changes, change the issue's Schedule line and these two dates together.

Milestones carry due dates in every repo: 1 on 2026-11-20, 2 on 11-22, 3 on 11-27, 4, 5 and 7 on 11-28, 6 on 11-29, and 8 on 12-01. All results, the analysis and the recorded presentation are due on 2026-12-01.

## Views

- **Board**: everything, in Status columns.
- **Current sprint**: the same board, filtered to `sprint:@current`.
- **All items**: a table showing every field, including the two dates. In the view menu you can group it by Repository or Milestone.
- **Roadmap**: a timeline drawing each item from its Start date to its Target date.

The API cannot change a roadmap's settings, so three are set once in the web UI, in the Roadmap view's toolbar:

1. **Date fields**: choose Start date and Target date. Until this is set, the roadmap places items by Sprint (whole-week bars) or not at all.
2. **Markers**: turn on Milestones, which draws the eight milestone due dates, and keep the Sprint iterations.
3. Optional: **Group by** Milestone, and **Zoom** to Month. Then save the view.

## Adding items

Run commands from the workspace root after `source clearance-hub/ops/env.sh`.

```bash
gh issue create -R BenjiFazaeli/clearance-sim --title "..." --body "..." \
  --milestone "2 Transforms and hooks" --project "DML Fall 2026 Project"
gh pr create --base main --project "DML Fall 2026 Project" ...
```

`python3 clearance-hub/scripts/gh_project_setup.py` adds to the board every open issue and PR that is not on it yet: issues land in Backlog, PRs in In review. It also recreates anything missing (repo links, fields, views, milestones) and never changes what exists. `--dry-run` reports what it would do. It needs gh's `project` scope, which the owner adds once at a terminal with `gh auth refresh -h github.com -s project`.

## Branches

`main` is protected in every repo:
- a PR is required, with no approving review needed
- the CI job `test` must pass (not in `clearance-workspace` and `clearance-videos`, which have no CI)
- force pushes and branch deletion are blocked

The owner, as admin, can override; collaborators cannot. Agents work on `agent/<YYYY-MM-DD>` branches and never push to `main` (`AGENTS.md`).
