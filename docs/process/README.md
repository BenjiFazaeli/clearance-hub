# Process records

This folder holds the records of how the project was run with AI coding agents. The records are kept for provenance, and no file here is needed to use the code or to read the results. The work was split into work groups that the records call lanes, lettered A to E. Lane A ran AMP1 and the scripted controller, lane B built the scenes and ran the two learned policies, lane C built the runtime monitor, lane D built the scoring and the analysis, and lane E built tools for secondary tests. In these records the word "owner" means the project lead who made the rulings, and the word "freeze" means the fixing of the analysis on December 7, 2026.

These files were at other paths until December 17, 2026. Comments in the code, the catalog, and the job scripts still cite them by their old paths, and the table below gives the path that each citation now refers to.

| File or folder here | Path before the move | Content |
| --- | --- | --- |
| `DECISIONS.md` | `DECISIONS.md` | The decision log, with one dated entry for each decision. |
| `PROGRESS.md` | `PROGRESS.md` | The table of milestones with the evidence for each. |
| `DEVIATIONS.md` | `DEVIATIONS.md` | The log of departures from the specification. Entries are only appended. |
| `SETUP_REPORT.md` | `SETUP_REPORT.md` | The report of the first setup of the workspace on the cluster. |
| `CLAUDE.md` | `CLAUDE.md` | The instructions that the coding agent loaded in this repository. |
| `tandem.md` | `docs/tandem.md` | The plan that assigned the lanes to two cluster accounts, with the run order and the cutoff times. |
| `prompts/` | `docs/prompts/` | The prompts that started the agent session of each lane. |
| `meetings/` | `docs/meetings/` | The brief for the team meeting of November 19, 2026. |
| `spec-drafts/` | `docs/spec-drafts/` | A draft of version 1.2.0 of the score specification. The results use version 1.1.0 in `docs/spec/`. |
| `hermes/` | `ops/hermes/` | The prompt of a scheduled status report for an agent harness. |

Some agent files remain outside this folder because continuous integration rejects a change to them. They are `AGENTS.md`, `agents/SHARED_RULES.md`, `.claude/settings.json`, `.claude/hooks/`, and the numbered prompt files in `docs/spec/`. The folder `.claude/skills/` also remains in place because the project tooling reads it there.
