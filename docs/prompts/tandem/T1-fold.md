# T1: integrator fold (owner's account; each morning and evening, and when a lane waits on a record)

You are working in the Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). The repo rules and `clearance-hub/docs/tandem.md` apply. You are the integrator: the only session that edits the shared records (`DECISIONS.md`, `PROGRESS.md`, `DEVIATIONS.md`, `catalog/tests.yaml`, `catalog/campaign/tasks.yaml`, `docs/context/`, `docs/tandem.md`, `docs/prompts/`, every `CLAUDE.md`, the skills). Work in your own worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/T/`, with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory for tests.

## Steps

1. **Read what changed since the last fold.** `docs/tandem.md` records the time of the last fold.
   - Find the pull requests merged since then in all nine repositories, and read their "For the integrator" sections.
   - Find the `DECISION:` comments by BenjiFazaeli on the five lane issues (`lane-A` to `lane-E`) since then.
   - Find the open `OWNER QUESTION:` comments, and SummerDrinks's comments starting with `QUESTION` (owner, December 2, 2026), that have no answer yet.
2. **Append the records.**
   - `DECISIONS.md`: one line per owner ruling, dated with the comment's date, `(owner)`, citing the comment URL.
   - `PROGRESS.md`: rows with the next free numbers. The evidence column gives the pull requests and job ids.
   - `DEVIATIONS.md`: the entries proposed in merged pull requests.
   - Catalog: only changes the owner approved in a `DECISION:` comment. Held-out fields only as the owner wrote them. Never write `catalog/campaign/task_folds.yaml`; the owner writes it.
3. **Update the status table in `docs/tandem.md`.** For each lane:
   - its last merged pull request;
   - jobs running and pending per account (`squeue` for both users);
   - the ledger's outstanding projected bytes, and current free space;
   - episodes done per executor, test and priority (P0 to P5), from the manifest and the run roots;
   - time left to each cutoff.
4. **Update the workspace `CLAUDE.md` position line.**
5. **Open one pull request** named `agent/<date>-T-fold-<hhmm>`. List the unanswered owner questions in its description, and record the fold time.

## Rules

- Never change a lane's files. Never edit protected paths.
- If two lanes' proposed entries contradict each other, record neither; put the contradiction to the owner.

## Done when

The pull request is open, and your final message lists the unanswered owner questions, each lane's state, and anything that puts a cutoff at risk.
