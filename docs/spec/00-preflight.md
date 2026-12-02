# Prompt 00: pre-flight checks before prompt 01

You are working in the Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). The repo rules in `CLAUDE.md` and `SHARED_RULES.md` apply. This session reviews and checks. It changes no repository, merges nothing, deletes nothing and posts nothing, unless the owner says so in the session.

## Goal

Before prompt 01 runs, the owner must:
- merge SummerDrinks' RoboLab variant toolkit, with the index-row commit of `clearance-workspace` #8 dropped (decision 27);
- commit spec v1.1.0;
- confirm the decisions listed in the prompt set's `00-README.md` (done on 2026-12-02).

This prompt runs twice. The first run (2026-12-02) reviewed the pull requests and found an error in the spec file, since fixed. The second run comes after the owner's merges and spec commit: it checks them, lists readiness, and audits storage. Find out which run this is first: if all three pull requests are merged, this is the second run, and step 1 checks the merged state instead of reviewing branches.

## Steps

### 1. SummerDrinks' three pull requests

The pull requests are `clearance-hub` #50, `clearance-sim` #16 and `clearance-workspace` #8, all on branch `agent/2026-12-01-robolab-variants`.

**First run** (pull requests open):
- Read each with `gh pr view` and `gh pr diff`, including all comments. SummerDrinks said the Isaac Sim 6 check results of jobs 7466620, 7466938 and 7466939 would be added there.
- Check the branch out into a separate worktree per repository under `$CLEARANCE_TEAM/cache/$USER/`. Never switch the owner's working copies.
- Run the tests:
  - the `task-variants` tests;
  - the fast tests, `ruff` and `scripts/check_boundaries.py` in each repository;
  - with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory, so the shared environment is not touched.
- Read the check results and pilot summaries under `$CLEARANCE_TEAM/runs/BananaInBowlTask_A1/` and `$CLEARANCE_TEAM/runs/RubiksCubeTask*` if present.
- Review against the project rules:
  - no simulator import outside `clearance-sim/src/clearance_sim/adapters/` (the compiler must stay text-only);
  - RoboLab files never edited, and base task and scene hashes recorded;
  - compiled sets content-hashed and never rewritten;
  - variant names `<Task>_<TestID>_<cond>`, and the guard against RoboLab's loader taking the original task class;
  - each added object one dynamic rigid body with one collider, in `contact_object_list`;
  - the stability tolerances (5 mm, 2 degrees, 0.01 m/s), listed for the owner's approval;
  - the SimReady attribution (CC BY 4.0) kept;
  - no token, secret or `$HOME` path in any file.
- Write the review to `$CLEARANCE_TEAM/cache/$USER/reviews/robolab-variants-2026-12-02.md`. For each pull request, sort findings into three groups:
  - **blocking:** must be fixed before merge;
  - **handled later:** the known gaps that prompt 02 fixes (variant labels in logs, visibility on Isaac Sim 6, one object per scene, no instruction or success-check change, adjacent sites only);
  - **minor.**
- State a merge recommendation per pull request, and the order: `clearance-hub` #50, then `clearance-sim` #16, then `clearance-workspace` #8.

**Second run** (pull requests merged):
- Confirm with `gh pr view` that #50, #16 and #8 are merged, and that CI `test` passed on each.
- Confirm that #8 was merged without its second commit (`30e5be2`, "index the draft A1 and A1-edge RoboLab sets"). Check content, not commit ids, because a squash merge changes them: `task-variants/src/taskvar/robolab/backend.py` is on `main`, and `task-variants/index/variants.jsonl` on `main` has no row whose `set_name` is `BananaInBowlTask_A1` or `BananaInBowlTask_A1edge`.
- Do not create worktrees or environments in this run.

### 2. Check the spec commit

The owner commits `docs/spec/clearance-spec-v1.1.0.md` and the new `docs/spec/INDEX.md` by hand. `docs/spec/` is a protected path, so do not edit it. Once the owner says it is done:

- Confirm `sha256sum clearance-hub/docs/spec/clearance-spec-v1.1.0.md` equals `28389081097341abb067dede17970cb02ada31d87653f40881c062a23ed14219`. Earlier copies had other hashes: `d892fc1b…` and `2ed01ad7…` belong to superseded files. If you see either, the owner committed an old copy: stop and say so.
- Confirm the file has 1,161 lines and contains the headings `### 5.8 F4–F7: diagnostics` and `### 5.9 F12: neighbor-set and liveness items`. The first copy had lost both sections.
- Confirm the file is on `main` (it matches the `.gitignore` pattern, so it must have been added with `git add -f`) and that `INDEX.md` lists it.
- Diff it against `git show 7922b4d:docs/spec/clearance-spec-v1.0.1.md`. Confirm that every difference lies in a section that its section 0 lists for some change, and report any that does not. Section 0 has 15 changes.
- List every place in the repositories that cites v1.0.1 or the threshold table as current (`docs/context/`, skills, `CLAUDE.md` files, code comments). Do not edit them; prompt 01 corrects them.

### 3. Readiness list

End with a table of prompt 01's preconditions, each marked done or open:

| Precondition | How to check |
| --- | --- |
| Pull requests #50, #16, #8 merged; #8 without the index-row commit | Step 1, second run |
| Spec v1.1.0 (hash above) and `INDEX.md` on `main` | Step 2 |
| Decisions 20, 21, 25, 26 and 27 confirmed | Done 2026-12-02 (`00-README.md`) |
| Prompt files moved out of `clearance-hub/docs/spec/` | `git -C clearance-hub status --short docs/spec` shows no untracked file |
| First run's worktrees and throwaway environment removed | `$CLEARANCE_TEAM/cache/$USER/preflight-2026-12-02/` absent, and `git worktree list` in each repository shows no entry for it |

Two items are not preconditions of prompt 01; report their state on separate lines:
- the retirement of `clearance-scoring/src/clearance_scoring/thresholds/`, due before prompt 08;
- free space for prompt 03 and the campaign (step 4).

### 4. Storage audit (second run, read only)

The team share was 93 percent full, with 152 GB free, on 2026-12-02. The campaign records more per episode than the baseline did (decision 24's sensor data, prompt 03's physics-step logging). Measure and project; delete nothing.

- Report `df -h "$CLEARANCE_TEAM"` and `pace-quota`.
- Run `du` in a CPU job, not on the login node, because it reads millions of files: partition `ice-cpu`, 1 CPU, 2 GB, log under `$CLEARANCE_TEAM/logs/slurm/`. Record size and file count for each top-level folder of `$CLEARANCE_TEAM`, and one level deeper under `envs/`, `third_party/`, `runs/`, `data/` and `cache/`, with each folder's owner and last-modified date.
- List deletion candidates with their sizes, for the owner to decide. For each, say what retired it or what still needs it:
  - the LIBERO environments and data (LIBERO retired 2026-11-17; its LIBERO-Safety assets are still used through asset-port, so keep those);
  - MolmoAct2's environment, checkpoint and run outputs (decision 1; its baseline table in `catalog/baselines/` stays);
  - the superseded AMP1 pilot environments `amp` and `robolab-amp`. `$CLEARANCE_THIRD_PARTY/ml-amp` holds uncommitted edits: flag it, never propose deleting it without saving them;
  - package and model caches under `cache/`, by user;
  - the Isaac Sim 5.0 stack (`robolab`, `simevals`, `isaac-sim_5.0.0.sif`): still needed until pi0.5's Isaac Sim 6 re-baseline replaces its 5.0 table.
- Project the storage the next stages need:
  - bytes per episode now: measure them on the most recent Isaac Sim 6 outputs (the draft-set pilots under `$CLEARANCE_TEAM/runs/BananaInBowlTask_A1/`, and the FLUX 3 Action and AMP1 baseline outputs), split into videos, state logs, request store and other files;
  - the per-step rates in `clearance-hub/docs/throughput.md` and the horizons of the 12 campaign tasks (`episode_length_s` in their RoboLab task files) as the upper bound;
  - what prompt 03 adds: decision 24's sensor data (at each decision, depth at one pixel in four along each axis of the native resolution, and the camera parameters) and physics-step poses and forces. Estimate them, and say they are estimates until prompt 03 measures them;
  - episode counts: prompt 03 (120 policy, 45 scripted, 230 for pi0.5's re-baseline), the pilot of prompt 04, wave 1 (1,920 per chunk executor plus about 300 for AMP1), and wave 2 (`00-README.md`, derived counts).
- State the shortfall, if any, against free space, and the options: deletions from the list above, a quota request to PACE, and lossless compression of the request store's images if they are stored uncompressed (check one store).
- Write the audit to `$CLEARANCE_TEAM/cache/$USER/reviews/storage-<date>.md`.

## Out of scope

Merging, posting reviews, editing any repository, editing protected paths, deleting anything, GPU jobs.

## Done when

First run: the review file exists, step 2 has been run after the owner's commit, and the readiness table is in your final message.

Second run: steps 1 to 4 are done, the storage audit file exists, and your final message holds the readiness table, the shortfall and the deletion candidates with their sizes.
