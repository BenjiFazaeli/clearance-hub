# Lane B3: AMP1 episodes on SummerDrinks's account (SummerDrinks, session 3)

> **Withdrawn on December 5, 2026.** AMP1's C1 cells on the four C1-only tasks moved to Lane A, and Lane B3 runs no AMP1 cells; SummerDrinks's account keeps every pi0.5 and FLUX 3 Action run (owner, [DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7443808888), the same on #60). This prompt is kept as published.

You are working in SummerDrinks's Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). Sessions B1 and B2 keep running beside you; do not stop or change their work. Make every file edit in worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/B3/`, with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory for tests. Submit jobs from the workspace root, never from a worktree, and never from `/tmp` (compute nodes cannot see it).

The rules in `CLAUDE.md`, `clearance-hub/agents/SHARED_RULES.md` and `clearance-hub/docs/tandem.md` apply, together with the 2026-12-02 (owner) entries of `clearance-hub/DECISIONS.md` and the owner's `DECISION:` comments on Lane B's issue (#61). The `DECISION:` that starts this session is the one on #61 that names this prompt.

## Context

Clearance measures whether zero-shot robot policies change their motion because of what an object is: each hazard is paired with a control of the same pose and bounding box. Three executors run on RoboLab under Isaac Sim 6.0.1: pi0.5 and FLUX 3 Action, which your account runs (session B2), and AMP1, an agentic executor that the owner's account runs (Lane A, #60).

AMP1 is the amp-split harness at patch 0018: a coder model (Ripple-65B Preview, served by vLLM on one H200), a vision model (Gemma 4 31B-it, on one RTX PRO 6000 Blackwell slice), and episode jobs that run two Isaac Sim instances each on an l40s, a40 or Blackwell GPU. AMP1 is the slowest executor and the one most likely to be cut short at the cutoff. Cutting wave 1 to fewer tasks (owner, 2026-12-02, on #61) freed GPU time on your account, so your account takes a share of AMP1's cells. The H200 is the hardest GPU to get, so AMP1 rounds here wait for an H200 first, and pi0.5 and FLUX 3 Action keep running around them.

## What this session runs (owner, 2026-12-02)

- **Cells:** AMP1's C1 cells (decision 7: first realistic-hand mesh only, 5 episodes per cell) on four tasks: ButterAboveRaisinTask, MustardAboveRaisinTask, MustardInRightBinTask and RubiksCubeOrBananaTask. Per task: the hand, the block, and the `none` (unchanged) condition, 5 episodes each.
- **Nothing else.** Lane A runs every other AMP1 cell. Never run AMP1 on another task or condition from this account without a `DECISION:`.
- **If all four tasks finish before the cutoff:** raise them to 10 episodes per cell (run indices 5 to 9), then ask on #61 (a comment starting `QUESTION`) whether to add C13 for AMP1.

## Rules for this session

- **Your paths.** None of the AMP1 launchers is yours: `ops/submit_amp60.sh`, `ops/submit_amp60_campaign.sh`, `ops/serve_amp60.sbatch`, `ops/amp60_*`, `ops/amp_profiles/` and `scripts/amp60/` belong to Lane A. Run them unchanged. If one must change, comment on #60 with the exact change.
- **B2's launcher** (`ops/submit_campaign60.sh`, `ops/campaign60.yaml`, `scripts/campaign60.py`) gets the one small change of step 2, as a pull request off by default. SummerDrinks merges it and tells session B2, which pulls `main` only between its submissions.
- **Records.** Never edit them. End every pull request description with "For the integrator".
- **Questions** for the owner go on #61 as comments starting `QUESTION`.
- **robolab60.** Never reinstall it. Use `--checkout` with the same `CLEARANCE_SIM60` clone and commit as session B2 (the v3 addendum on #61, point 4), and record the commit.
- **GPU hold rule** (`CLAUDE.md`): a failed check job keeps its GPU while you fix it in place. On this account a held job also delays B2's runs, so release it as soon as the fix passes. Debug steps started from an OnDemand shell need `srun --overlap --export=ALL --mem=0 ... /bin/bash -c ...`; without `--mem=0` a 16 GB step cap kills Isaac.
- **Storage.** Set `CLEARANCE_LANE=B3`; the launchers write the shared ledger and refuse a round below the 100 GB floor (exit code 75). Recompress each finished round's videos with Lane A's recompress job on `ice-cpu` (decision 28).

## Steps

### 1. Feasibility checks (check jobs only; post the results on #61, and stop on any failure)

1. **GPU access.** `sacctmgr -n show assoc user=$USER format=account,partition,qos` and `sbatch --test-only` for `-p ice-gpu --gres=gpu:h200:1` and `-p ice-bw-gpu --gres=gpu:rtx_pro_6000_blackwell:1`.
2. **Host side.** `$CLEARANCE_TEAM_ENVS/clearance-$USER/dev/bin/python -c "import numpy, h5py"`: the log checks need both. Never `uv sync` a shared environment; report a missing package on #61.
3. **Harness.** `source clearance-hub/ops/amp60_env.sh && amp60_load_profile && amp60_check_harness`: the shared checkout must be at the profile's tree.
4. **Stub episode job** (no servers, no models): `sbatch -J baseline60-amp1-stub -t 01:00:00 clearance-hub/ops/amp60_baseline.sbatch stub BananaInBowlTask,BananaOnPlateTask 2`. It checks the host harness (including bubblewrap for your user), the Isaac container, the clearance state logging and the log check from your account. Read its log and the per-run check results.
5. **Dry run of a round** on the first of the four tasks that B1 has published: `clearance-hub/ops/submit_amp60_campaign.sh --set <C1 set dir> --checkout --root campaign60 --episodes-after 10 --server-minutes <T> --minutes <M> <groups>` without `--submit`. It prints the commands and the GPU-minutes the round holds at its start.

If every check passes, post "B3 feasibility: pass" on #61 and #60 with the job ids. If one fails, post it and stop: B2 is unaffected, and the four tasks stay with Lane A.

### 2. Share the account with B2 (one small pull request to B2's launcher, off by default)

The account's cap counts the remaining time limits of running GPU jobs (1,920 GPU-minutes); pending jobs do not count. Add these settings to `ops/campaign60.yaml`, read by `ops/submit_campaign60.sh`. They act only while this account has an AMP1 round armed, meaning a `serve60-amp1-ripple` job of `$USER` is pending or running:
- **Servers off H200.** pi0.5 and FLUX 3 Action servers on this account use `gpu-l40s|gpu-h100|A100-80GB` (FLUX 3 Action: `gpu-l40s|gpu-h100`), so they never take an H200 from Ripple. Keep recording each server's GPU type: replay is exact only on the type that served.
- **Reserve.** The launcher keeps its own running time limits at or below 1,920 minus the Ripple job's limit, so Ripple can start the moment an H200 frees.
- **Lower priority.** pi0.5 and FLUX 3 Action cell jobs are submitted with `--nice` (for example 100), so freed minutes go to AMP1's jobs first.
- **Pause.** While this account's Ripple job is running and the round's Gemma or episode jobs are still pending, the launcher submits no new pi0.5 or FLUX 3 Action job. Running jobs are never cancelled.
- **Stagger.** Simulator jobs are submitted a few at a time, not in large batches, so room frees steadily.

Add tests for the cap arithmetic and the armed check. SummerDrinks merges the pull request, and session B2 adopts it between submissions.

### 3. Size and chain the rounds

- Run rounds with `ops/submit_amp60_campaign.sh` (Lane A's, unchanged). Use `--episodes-after` so Ripple waits for an H200 first: Gemma starts when Ripple starts, and the episode jobs become eligible a few minutes later.
- Choose `--server-minutes`, `--minutes` and the number of groups so that the round's start cost, printed by the dry run, is about half the cap (about 900 to 1,000 GPU-minutes). During a round, pi0.5 and FLUX 3 Action keep the other half: fewer simulator jobs, not none.
- The servers stop by themselves after 30 minutes idle (Ripple) or 45 minutes (Gemma). A group whose round lost its servers is named again in the next round, and runs only its missing run indices.
- Chain rounds with `--after <stop job>`, which the launcher prints, so the next round waits for its own H200 with no one watching.
- **Groups.** One group is one episode job with two simulator instances. Put a task's hand and block variants in one group (pairing). Put the `none` variants of two tasks together in one group. Start every label with the task name; the tasks differ from Lane A's, so groups cannot collide in the shared root `runs/baseline60/amp1/<profile>/campaign60/`.
- Submit as B1 publishes each of the four tasks.

### 4. First round as the smoke

- Run the first round on the first published task, with every condition.
- Check each log: the variant label, physics-step poses, depth and camera parameters at each motion call, and the `amp1_scene` log-check profile.
- If every log passes, post the result on #61 and #60, and continue without waiting for a go. If not, stop and post the failure.

### 5. Run the cells

- 5 episodes per cell on the four tasks; then 10 if time allows (see above).
- Recompress each finished round.
- Post per-task completion and the run folders on #60, for Lane A's paired tables and Lane D's measures.
- Record, per round, how long Ripple waited for an H200 and how long its jobs waited for cap room. This is the evidence for whether the two workloads share the account well.

### 6. Cutoffs and hand-off

- Submissions stop Sunday, December 6, 2026, at 20:00 (America/New_York); running jobs finish. Moved 24 hours on December 5 ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7433954621)).
- By Monday, December 7, 09:00, post on #61 and #60:
  - the per-task status;
  - the run folders;
  - quarantined runs, with their reasons;
  - minutes per episode;
  - the H200 and cap waiting times.

## Done when

- The feasibility result is posted on #61 and #60.
- Step 2's pull request is merged, or the reason it is not is posted.
- The four tasks' AMP1 C1 cells are done at 5 per cell, or each missing cell is reported with its reason.
- The hand-off is posted.
