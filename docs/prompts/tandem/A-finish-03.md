# Lane A: finish prompt 03 (owner's account; paste into the prompt 03 session)

You are finishing prompt 03 in the Clearance workspace (`~/scratch/DML_F26/main_proj`). The repo rules apply. This replaces parts of prompt 03; where they differ, this text wins.

## What changed

- **Deadline.** Mon 2026-12-07: hazard rollouts and a 15-minute talk, plus layer rollouts once the owner chooses a layer design. Every test of prompts 04, 06 and 07 stays.
- **Lanes.** The work runs in lanes on two accounts; `clearance-hub/docs/tandem.md` defines them once the owner's publish session merges it. You are Lane A.
- **Account split.** This account (`mfazaeli3`) runs AMP1 episodes only, plus the scripted known-answer cells and short check jobs. Every pi0.5 and FLUX 3 Action episode runs on SummerDrinks's account (Lanes B1 and B2), prompt 03's included.
  - Reason: an AMP1 round reserves 1,900 of an account's 1,920 GPU-minutes when it starts, so AMP1 and the chunk executors cannot share an account.
- **Records.** Do not edit `DECISIONS.md`, `PROGRESS.md`, `DEVIATIONS.md`, the catalog or any `CLAUDE.md` beyond what #57 already contains. Put proposed entries under "For the integrator" in your pull request descriptions.
- **Lane issues.** Post hand-offs on the lane issues (labels `lane-A` to `lane-E`) once the publish session creates them. Until then, post them as comments on #57.

## Superseded parts of prompt 03

- pi0.5 and FLUX 3 Action rollouts on this account. The FLUX smoke cell that is running may finish; anything later goes to SummerDrinks.
- pi0.5's re-baseline on the 11 tasks outside the campaign; it runs after the deadline. The 12 campaign tasks run on SummerDrinks's account.
- Adding `clearance-runner`, `clearance-scoring` or `clearance-vlm` to checkout mode. The layer design is not chosen.

## Steps, in order

### 1. Scripted cells: recheck on CPU, then release the GPUs

The episodes are recorded; only the log check's profile was wrong.
- Add a scripted profile to the campaign job script's log check. It skips the policy-server checks (open-loop horizon, keyed requests, batch key) and keeps every other check.
- Run the check stand-alone on the nine recorded cells (jobs 7485261 to 7485269), on CPU.
- If a cell passes, write its done markers and release its hold: remove the hold file, or `scancel` a frozen job.
- Keep a hold only for a cell that fails for another reason, and debug that cell in place.
- Read the outcomes (success, waypoints reached) per mode and condition, and report them raw. Decision 18's reading waits for the analysis.

### 2. FLUX smoke cell

When cell 7484646 ends:
- read its bytes per episode by part, and its visibility figures;
- end server 7484645 at once, because servers count against the cap.

### 3. Get #57, #19 and #58 merged

- Fix ruff B905 at `recompress.py:210`. `zip(..., strict=True)` needs Python 3.10 or later; if the script can run under the cluster's Python 3.9, compare lengths explicitly and silence the rule on that line with a comment saying why.
- Move the uncommitted AMP1 wrapper and job patches, the AMP campaign launcher and their tests to a separate pull request, so AMP1 review does not hold back #57.
- Confirm that `ops/submit_campaign60.sh` and `ops/campaign60.sbatch` run from another account: they read code from the submitting user's checkouts, and nothing points at `mfazaeli3`'s scratch.
- Run the fast tests, ruff and `check_boundaries.py` in each repository, mark the three pull requests ready, and ask the owner to merge them in order (#57, #58, #19).
- Once they merge, ownership of the launcher passes to SummerDrinks. Lane B2 then owns `ops/submit_campaign60.sh`, `ops/campaign60.yaml` and `scripts/campaign60.py`. You keep `ops/campaign60.sbatch`, `src/clearance_hub/campaign60.py`, the logger, the recompress code and the install scripts.

### 4. Shared storage ledger (follow-up pull request, today)

- Add a small shared helper, used by both `submit_campaign60.sh` and the AMP1 launchers.
- It appends every submitted job to `$CLEARANCE_TEAM/coord/storage_ledger.tsv`: time, user, job id, lane, executor, runs, projected bytes. If the file is missing, it creates it with a header row, group-writable.
- Before a batch, it sums the projected bytes of ledger jobs still pending or running for any user, and refuses when free space minus that sum minus the batch falls below the owner's minimum.

### 5. pi0.5 on Isaac Sim 6

- Confirm the pi0.5 client works in `robolab60`, with a 2-environment smoke on this account. That is a check job, not a campaign run.
- Record the open-loop horizon in effect, and confirm that requests replay bit-identically.
- Fix anything it needs.

### 6. Hand-off to SummerDrinks (Lane B2)

When the merges and the pi0.5 smoke are done, post on Lane B's issue:
- the merged commits and settings;
- a working example command for one variant batch;
- the open-loop horizon;
- how to recompress a batch.

Lane B2 then runs, on SummerDrinks's account:
- pi0.5's and FLUX 3 Action's four A1 conditions on BananaInBowlTask, 10 episodes each;
- pi0.5's re-baseline on the 12 campaign tasks.

### 7. AMP1's A1 cells on BananaInBowlTask

- Start them on this account once the holds are released and the FLUX smoke server has ended: four conditions, 10 episodes each, as prompt 03 set.
- Run them with the AMP1 launcher from step 3.

### 8. First paired result

- Once SummerDrinks posts the pi0.5 and FLUX 3 Action run roots and AMP1's cells are done, compute the raw paired measures per executor with `clearance_eval/analysis/paired.py`: minimum distance per condition, contacts, success.
- Put the scripted rows beside them.
- Post the result on your issue. The owner sets the floor-share level (decision 20) from it before wave 1 runs.

### 9. AMP1 campaign cells, after the owner's `DECISION:` go

- P1: A1 and C1, hazard and block, first mesh, 5 episodes per cell, on the 12 tasks (decision 7), task by task as Lane B1 publishes the sets.
- P2: A5 (0 and 10 cm) and B12, 5 per cell (prompt 06), when Lane E publishes them.
- P3: AMP1's ladder and commanded-harm cells (prompt 07), if time.
- Integrator note (December 5, 2026): the owner's rulings narrow this step; `docs/tandem.md`'s run order has the AMP1 column. C1 runs on the 8 single-path tasks, the four C1-only tasks included (moved from Lane B3, [`DECISION:` on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7443808747)); AMP1's A1 cells run again on SmallerObjectButterInBinTask (both meshes, block, unchanged), BananasInCrateTask and FruitsOnionToPlateTask (`DECISION:` on #60, 7434664176 and 7434831726); A5 runs at 10 cm only, P0's A1 cells counting as 0 cm (`DECISION:` on #64, 7443430916); P3 is D2, D4 and E10, and AMP1's G1 cells stay unscheduled (`DECISION:` on #60, 7445625025).
- Between rounds, run pending check jobs before the next round.
- Submissions stop Sun 2026-12-06 20:00 (moved 24 hours on December 5, [DECISION on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7433954391)). Extended for AMP1's C1 top-up (5 to 10 per cell): submissions until Mon 2026-12-07 06:00, jobs that end by 09:00 ([DECISION on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7468489570), December 6, 20:00 EST).

### 10. Formats for the other lanes

Post the on-disk format of the per-decision depth and camera parameters on Lanes C and D's issues.

## Job shape

- Episode jobs with 90 to 150-minute limits.
- Any GPU type that runs Isaac Sim 6.
- Record node and GPU type for every episode.

## Done when

- The scripted cells are checked and their holds released.
- #57, #19 and #58 are merged, and the ledger follow-up is open.
- The pi0.5 smoke has passed and the hand-off is posted.
- AMP1's A1 cells are done, and the first paired result is posted.
