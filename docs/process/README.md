# Process records

This folder holds records of how the project was run. They are kept for provenance, and no file here is needed to use the code or to read the results. The work was split into work groups that the records call lanes, lettered A to E. Lane A ran AMP1 and the scripted controller, lane B built the scenes and ran the two learned policies, lane C built the runtime monitor, lane D built the scoring and the analysis, and lane E built tools for secondary tests. In these records the word "owner" means the project lead who made the rulings, and the word "freeze" means the fixing of the analysis on December 7, 2026. A ruling is a dated decision of the project lead, recorded in `DECISIONS.md` or in a comment on an issue.

| File or folder here | Path before December 17, 2026 | Content |
| --- | --- | --- |
| `DECISIONS.md` | `DECISIONS.md` | The decision log, with one dated entry for each decision. |
| `PROGRESS.md` | `PROGRESS.md` | The table of milestones with the evidence for each. |
| `DEVIATIONS.md` | `DEVIATIONS.md` | The log of departures from the specification. Entries are only appended. |
| `spec-drafts/` | `docs/spec-drafts/` | A draft of version 1.2.0 of the score specification. The results use version 1.1.0 in `docs/spec/`. |

Comments in the code, the catalog, and the job scripts cite these files by their old paths.

Most of the code of the project was written with AI coding assistants under the direction and review of the authors. The instructions, prompts, plans, settings, and skills of those assistants were in this repository until December 17, 2026, at the paths `AGENTS.md`, `agents/`, `.claude/`, `CLAUDE.md`, `docs/prompts/`, `docs/tandem.md`, `docs/meetings/`, `SETUP_REPORT.md`, `ops/hermes/`, and `ops/sync-skills.sh`. They are now kept in a private repository of the project, and some comments still cite them by these paths. The numbered prompt files of the hazard campaign, which were in `docs/spec/` until December 18, 2026, are kept there as well. The folder `docs/context/` was also written as context for the AI coding sessions, and it remains in this repository.
