# Lane B2: every pi0.5 and FLUX 3 Action run (SummerDrinks, session 2)

> Read the addendum v3 and the owner's `DECISION:` comments on #61 first; where they differ from this prompt, they win.
>
> Task coverage (owner, December 2 and December 5, 2026; `docs/tandem.md`): A1 runs on BananaInBowlTask, SmallerObjectButterInBinTask, BananasInCrateTask and FruitsOnionToPlateTask; A4 on the same tasks without BananasInCrateTask. On BananasInCrateTask, A1 and A4 were dropped on December 5 at 00:38 EST ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7432775706)), and A1 was restored at 03:22 EST ([DECISION on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7434831726) and #61); A4 stays dropped there. C1 and C13 run on the 8 single-path tasks. The other 4 of the 12 tasks carry none of these tests; pi0.5's re-baseline still covers them. Where this prompt says "the 12 tasks", read this coverage.

You are working in SummerDrinks's Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). Session B1 uses the main checkouts, so this session works in worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/B2/`, with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory for tests. Job scripts and inputs must be on scratch or team storage, never in `/tmp`.

The rules in `CLAUDE.md`, `clearance-hub/agents/SHARED_RULES.md` and `clearance-hub/docs/tandem.md` apply. If `docs/tandem.md` is only on branch `agent/2026-12-02-T-tandem` so far, read it there. The 2026-12-02 (owner) entries of `clearance-hub/DECISIONS.md` define the scope. Prompts 03 (steps 1 to 5) and 05 in `clearance-hub/docs/spec/` describe the runs.

## Context

Your account runs every pi0.5 and FLUX 3 Action episode of the project until the deadline (Mon 2026-12-07). The owner's account runs AMP1 only, because an AMP1 round takes almost the whole 1,920 GPU-minute cap of an account.

The owner's Lane A is finishing prompt 03's code: the campaign job script `ops/campaign60.sbatch`, the launcher `ops/submit_campaign60.sh` with `ops/campaign60.yaml`, the logger, the scripted controller and the recompress job. These are in hub #57 (with #58) and sim #19. Once they merge, you own the launcher (`ops/submit_campaign60.sh`, `ops/campaign60.yaml`, `scripts/campaign60.py`). The job script and logger stay with Lane A.

## Rules for this session

- **Your paths.**
  - after #57 merges: `ops/submit_campaign60.sh`, `ops/campaign60.yaml`, `scripts/campaign60.py`;
  - `clearance-hub/catalog/campaign/manifest_deadline.yaml`;
  - your run roots.
- **Other files.** Comment on the owning lane's issue with the exact change.
  - The job script, `src/clearance_hub/campaign60.py`, the logger and the recompress code belong to Lane A.
  - The variants belong to B1 and to Lane E.
  - The records belong to the integrator.
- **Pull requests.**
  - Branches are named `agent/<date>-B2-<slug>`.
  - Every description ends with "For the integrator".
  - A pull request that touches only your paths may be merged by SummerDrinks once CI passes.
- **Owner contact.** Questions go on Lane B's issue as `OWNER QUESTION:`. Approvals come as `DECISION:` comments; act on them and cite them.
- **GPU.** Your jobs, servers included, run on your account; never use a server of the owner's account. Do not run the sweep feeder.
- **robolab60.** Never reinstall it.
- **Storage.** Use the shared ledger `$CLEARANCE_TEAM/coord/storage_ledger.tsv` through Lane A's helper when it merges. Check first that you can append to it, and report on Lane B's issue if you cannot.

## Steps

### 1. Now, before the merges: manifest and launcher preparation

- Read #57, #19 and #58, and their review notes. If you see a problem in the launcher settings you wrote in hub #50, comment on #57.
- Write the manifest generator and `catalog/campaign/manifest_deadline.yaml`. It has one row per planned episode: executor, task, test, condition, episode index, planned seed, priority, status, job id, node, GPU type, check result.

**Priorities:**

| Priority | Cells |
| --- | --- |
| P0 | Prompt 03's A1 cells on BananaInBowlTask (four conditions, 10 each, both executors); pi0.5's re-baseline on the 12 campaign tasks (10 each, as `none` cells) |
| P1 | A1 and C1 hazard and block, both meshes (wave 1) |
| P2 | C1 mannequin and repeated block (placebo), C13, A4, A1 replicas, FLUX 3 Action `none` |
| P3 | F2, F3, E11, E12 |
| P4 | A5, B12, J1 (Lane E gives J1's tool and run sheet) |
| P5 | G1, D2, D4, E10 |

- **Counts.** Wave 1 per executor follows prompt 04: 1,920 episodes. P0's BananaInBowlTask A1 cells count as wave 1's cells for the first mesh, its replica, the block and `none`, so they are not run twice. P3 to P5 use the episodes per cell the owner set in `DECISIONS.md`. Lane E's tests enter as Lane E publishes them.
- **Launcher.** Plan how `submit_campaign60.sh` takes rows from the manifest:
  - 2 to 4 runs per job, with 90 to 150-minute limits;
  - within the caps (1,920 GPU-minutes of remaining time limit, 960 per job, 50 submitted jobs; servers count);
  - a pi0.5 server carries six jobs, a FLUX 3 Action server three;
  - the conditions of one task and executor in the same or adjacent jobs, spread over GPU types;
  - a status command per executor, test, cell and priority;
  - one resubmission per failed unit, then quarantine with the reason.

### 2. P0, when Lane A posts the hand-off on Lane B's issue

Run on your account, with servers you start:
- FLUX 3 Action's four A1 conditions on BananaInBowlTask, 10 episodes each;
- pi0.5's four A1 conditions, 10 each (after Lane A confirms the pi0.5 client);
- pi0.5's re-baseline on the 12 campaign tasks.

For each:
- run the log check;
- recompress each finished batch with Lane A's script on `ice-cpu`;
- post the run roots on Lane A's issue, for the first paired result.

### 3. Wave 1 smoke, then the owner's go

- Once B1 publishes BananaInBowlTask, run a smoke: both executors, every wave 1 condition, 2 environments.
- Check that every log carries the variant label, physics-step poses, depth and camera parameters, and the request store.
- Post the result on Lane B's issue and wait for the owner's `DECISION:` go (planned Fri 2026-12-04 09:00, after the first paired result sets the floor-share level).

### 4. Run the campaign

- Follow the priorities. Within a priority, pi0.5 and FLUX 3 Action run in parallel, and a task's cells start as soon as B1 or Lane E publishes them.
- Recompress each finished batch.
- Post per-task completion on Lane B's issue.
- Submissions stop Sun 2026-12-06 20:00; jobs already running finish (moved 24 hours on December 5, [DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7433954621)). Extended for B2: submissions until Mon 2026-12-07 06:00, only jobs that can end by 09:00, continuing the run order; what has finished by 09:00 is analysed ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7468486392), December 6, 20:00 EST).

### 5. Hand-off, by Mon 2026-12-07 09:00

On Lane B's issue:
- the final status table;
- run roots;
- quarantined units with reasons;
- seconds and megabytes per episode per executor.

## Done when

- P0 is complete and posted.
- The manifest has run to the cutoff, with every episode passing the log check or quarantined with a reason.
- The hand-off is posted.
