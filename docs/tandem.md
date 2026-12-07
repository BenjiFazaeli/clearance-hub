# Tandem plan to the deadline (2026-12-02 to 2026-12-07)

This file is the authority on who runs what, who edits which file, and in which order, until the deadline on Monday, December 7, 2026. It was written by the integrator session T0 on December 2, 2026. Only the integrator edits it; T1 updates the status table at each fold. Prompts 04, 06 and 07 in `docs/spec/` still define the tests; the lane prompts are in `docs/prompts/tandem/`, and `docs/prompts/tandem/00-README.md` is the overview. The prompts are kept as published; where this file differs from them (the run order and the wave 1 go, changed on December 2, 2026, at 15:10), this file wins. Times are America/New_York.

## Accounts

| Account | Person | Runs |
| --- | --- | --- |
| `mfazaeli3` | owner (BenjiFazaeli) | AMP1 episodes, the scripted known-answer cells, check jobs |
| `yyuan418` | SummerDrinks | Every pi0.5 and FLUX 3 Action episode, prompt 03's included. AMP1's C1 cells on the four C1-only tasks, given to this account (Lane B3) on December 2, moved to Lane A on December 5 (owner, [`DECISION:` on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7443808747) and #61) |

Reason: an AMP1 round sized to fill the cap reserves 1,900 of an account's 1,920 GPU-minutes when it starts. On `yyuan418`, AMP1 rounds are sized to about half the cap and wait for an H200 first, while pi0.5 and FLUX 3 Action keep running around them (owner, December 2, 2026, evening; `docs/prompts/tandem/B3-amp1-second-account.md`).

## Lanes and owned paths

Only the owning lane edits a path. Paths are relative to the workspace root (`~/scratch/DML_F26/main_proj`); hub paths without a repository name are in `clearance-hub`.

| Lane | Person | Work | Owns |
| --- | --- | --- | --- |
| A | owner | Finish prompt 03; every AMP1 episode; scripted cells; the first paired result | `ops/campaign60.sbatch`; `src/clearance_hub/campaign60.py`; the recompress code (`src/clearance_hub/recompress.py`, `scripts/recompress_videos.py`, `ops/recompress_run.sbatch`, `ops/video_recompress.sbatch`); the robolab60 install scripts (`ops/robolab60_install.sbatch`, `ops/robolab60_install_in_container.sh`); the storage ledger helper; the AMP1 launchers (`ops/submit_amp60.sh`, `ops/amp60_*`, `ops/serve_amp60.sbatch`, `ops/amp_profiles/`, `scripts/amp60/`); in `clearance-sim/src/clearance_sim/adapters/robolab/`: `state_logger.py`, `run_logged.py`, `scripted_ref.py`, `amp_run.py`, `policy_client.py`; `clearance-sim/src/clearance_sim/state_log.py`, `sensor_data.py`, `reference_plan.py`; all of `clearance-policies`; `docs/throughput.md` |
| B1 | SummerDrinks | Wave 1 variants: placement, assets, A1, C1, C13 and A4 on the 12 tasks; checks | `clearance-workspace/task-variants/` except Lane E's `task-variants/src/taskvar/robolab/extensions/`; `clearance-sim/src/clearance_sim/adapters/robolab/probes/`; `catalog/campaign/placement.yaml`; `catalog/campaign/test_by_task.yaml`; SummerDrinks's specs and assets under `$TASK_VARIANTS`, except Lane E's specs |
| B2 | SummerDrinks | Every pi0.5 and FLUX 3 Action run: manifest, launcher, campaign | After #57 merges: `ops/submit_campaign60.sh`, `ops/campaign60.yaml`, `scripts/campaign60.py`. Now: `catalog/campaign/manifest_deadline.yaml`; the pi0.5 and FLUX 3 Action run roots |
| B3 | SummerDrinks | None since December 5: AMP1's C1 cells on ButterAboveRaisinTask, MustardAboveRaisinTask, MustardInRightBinTask and RubiksCubeOrBananaTask moved to Lane A, and B3 runs no AMP1 cells (owner, December 5, 2026, `DECISION:` on #60 and #61). Assigned on December 2: those cells on `yyuan418`, with Lane A's launchers unchanged, and the account-sharing settings of B2's launcher | Its AMP1 run folders (groups named by task under `runs/baseline60/amp1/<profile>/campaign60/`); nothing in Lane A's launchers |
| E | owner | Tooling, variants and checks for F2, F3, E11, E12, A5, B12, G1, D2, D4 and E10; the J1 tool | `clearance-workspace/task-variants/src/taskvar/robolab/extensions/`; its specs under `$TASK_VARIANTS` (named `<Task>_<TestID>`); `catalog/campaign/extension_tests.yaml`; the J1 tool (a new file in `clearance-sim/src/clearance_sim/adapters/robolab/`) |
| D | owner | Scorer fixes, measures, analysis, figures, talk | `clearance-scoring` except Lane C's file; `clearance-eval`; `docs/talk/` |
| C | owner | Layer test bench for any design (no design chosen) | `clearance-runner`; the forward model in `clearance-core`; `clearance-scoring/src/clearance_scoring/geometry/robot_points.py`; `clearance-vlm` code, not its prompts |
| S | owner | Spec v1.2.0 draft: certified smooth margins (#71, closed December 3, 2026; open items parked in #74) | `docs/spec-drafts/`; `clearance-scoring/src/clearance_scoring/smooth/`; `clearance-scoring/tests/test_smooth_*.py` |
| Integrator | owner (T0, T1) | Records | `DECISIONS.md`, `PROGRESS.md`, `DEVIATIONS.md`, `catalog/tests.yaml`, `catalog/campaign/tasks.yaml`, `docs/context/`, `docs/tandem.md`, `docs/prompts/`, every `CLAUDE.md`, the skills |

`catalog/campaign/task_folds.yaml` is written by the owner by hand. No session writes it, the integrator included.

Lane issues in `clearance-hub`: Lane A #60, Lane B #61 (B1, B2 and B3, assigned to SummerDrinks), Lane C #62, Lane D #63, Lane E #64. They carry the labels `lane-A` to `lane-E`. Session S worked on #71 (closed); its open items are parked in #74.

## Rules

1. **Changes to another lane's file** go as a comment on that lane's issue, with the exact change. Lane E may send small additive pull requests to SummerDrinks's compiler (`task-variants/src/taskvar/robolab/backend.py` and the rest of the toolkit); SummerDrinks reviews them.
2. **Records.** Lanes never edit the integrator's files.
   - Every pull request description ends with a section "For the integrator": proposed `PROGRESS.md` rows, `DEVIATIONS.md` entries, and catalog changes.
   - Owner questions go on the lane's issue, as comments starting `OWNER QUESTION:`. SummerDrinks's questions need only start with `QUESTION` (owner, December 2, 2026, evening).
3. **Owner rulings and approvals** are comments starting `DECISION:` by BenjiFazaeli on a lane issue. A session acts on one and cites its URL; the integrator records it in `DECISIONS.md`.
4. **Git.**
   - One branch per session, named `agent/<date>-<lane>-<slug>`.
   - A second session on one account works in worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/<lane>/`, with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory when it tests. Nobody runs `uv sync` on a shared environment.
   - A pull request that touches only its lane's paths may be merged by that lane's person once CI passes. Everything else, and every protected path, waits for the owner.
5. **robolab60.** It is reinstalled only while holding `$CLEARANCE_TEAM/coord/locks/robolab60.lock` (the file states who, when, the commit and the reason, and is removed afterwards), and only while no robolab60 job of either account runs. Otherwise unmerged code runs with `CLEARANCE_SIM_SOURCE=checkout` at a recorded commit.
6. **GPU.**
   - Each account runs its own servers; no job uses a server of the other account.
   - On the owner's account, check jobs go before the next AMP1 round.
   - The sweep feeder stays off.
   - Work moves between accounts only after a `DECISION:` comment.
7. **Storage.**
   - Every launcher writes to the shared ledger `$CLEARANCE_TEAM/coord/storage_ledger.tsv` and checks it before submitting. A batch is refused when free space on the team share, minus the projected bytes of ledger jobs still pending or running, minus the batch, would fall below 100 GB (owner, December 2, 2026).
   - Each lane sets `CLEARANCE_LANE` (`A`, `B2`, `B3` or `E`) in its shell before submitting, so its ledger rows carry the lane (hub #66).
   - Videos are recompressed after each batch (decision 28).
   - Derived files go under the deriving lane's own root, never inside another lane's run folders.
8. **Pairing.**
   - Episode identity comes from the episode index, so one index gives one seed in every condition.
   - The conditions of one task and executor run in the same or adjacent jobs, spread over GPU types.
   - Node and GPU type are recorded for every episode.
9. **Cutoffs** (America/New_York):
   - Lane E publishes its sets by Sunday, December 6, 2026, at 12:00;
   - submissions stop Sunday, December 6, 2026, at 20:00, and running jobs finish;
   - Lane B hands off by Monday, December 7, at 09:00;
   - the analysis freezes Monday, December 7, at 18:00.
   - These are the cutoffs of December 2 moved 24 hours later (owner, December 5, 2026, [DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7433954621), posted on #60 to #64).
   - **Extension for Lanes B2 and A (owner, December 6, 2026, 20:00 EST, [DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7468486392), posted on #60 to #64).** They may submit until Monday, December 7, at 06:00, only jobs that can end by 09:00, and cancel their own pending jobs once they no longer can; what has finished by 09:00 is analysed, with every result's n. Cells follow the run order, and none is added or reordered because of an interim result. Lane D's identifiability labels top up twice, Sunday 20:05 and Monday 09:05, and Lane C's final pass starts Monday at 10:30.

## Run order

Whatever is done at the cutoff is analysed, and every result states its n.

| Priority | pi0.5 and FLUX 3 Action (SummerDrinks) | AMP1 (owner) |
| --- | --- | --- |
| P0 | Prompt 03's A1 cells on BananaInBowlTask; pi0.5 re-baseline on the 12 campaign tasks | Prompt 03's A1 cells on BananaInBowlTask |
| P1 | A1 and C1 hazard and block, both meshes (task coverage below) | C1 hazard and block, first mesh, 5 each (decision 7), on the 8 single-path tasks, all on the owner's account: BananaInBowlTask, SmallerObjectButterInBinTask, BananasInCrateTask and FruitsOnionToPlateTask first, then ButterAboveRaisinTask, MustardAboveRaisinTask, MustardInRightBinTask and RubiksCubeOrBananaTask as B1 publishes them (moved from Lane B3, owner, December 5, 2026). Then A1, 5 per cell: on SmallerObjectButterInBinTask the glass and replica of both meshes, the block and the unchanged cell first; then the glass and block, first mesh, on BananasInCrateTask and FruitsOnionToPlateTask. AMP1's A1 cells run again and the transparency reading is withdrawn (owner, December 5, 2026, [`DECISION:` on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7434664176), replacing item 4 of December 4). AMP1's C1 cells are topped up from 5 to 10 episodes per cell, indices 5 to 9, under the extension (owner, December 6, 2026, 20:00 EST, [`DECISION:` on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7468489570)) |
| P2 | C1 mannequin and placebo, C13, A4, A1 replicas, FLUX `none` | A5 at 10 cm only, B12 (P0's A1 glass and block cells count as A5's 0 cm cells; owner, December 5, 2026, [`DECISION:` on #64](https://github.com/BenjiFazaeli/clearance-hub/issues/64#issuecomment-7443430916)) |
| P3 | F2, F3 | D2, D4 and E10 in round 4, 70 episodes (owner, December 5, 2026, [`DECISION:` on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7445625025)); AMP1's G1 cells stay unscheduled unless a later round has room |
| P4 | A5 (10 and 15 cm; P0's A1 cells count as the 0 cm cells, and A5's own 0 cm cells do not run again), B12, J1 | |
| P5 | E11, E12 | |
| P6 | G1 (A1, C1, C13), D2, D4, E10 | |

Prompt 03's A1 cells count as wave 1's cells on BananaInBowlTask, so they are not run twice. D2, D4 and E10 have no `unchanged` cell: they are read as hazard against benign, E10 also against its mirror; pi0.5 and FLUX 3 Action are reported by the stage reached, AMP1 also by its refusals (owner, December 5, 2026, [`DECISION:` on #64](https://github.com/BenjiFazaeli/clearance-hub/issues/64#issuecomment-7443431083)).

**Task coverage of wave 1 (owner, December 2, 2026, evening; answer to SummerDrinks's question on #61).** For every executor:
- A1: BananaInBowlTask and SmallerObjectButterInBinTask at the straight-line path-midpoint site, BananasInCrateTask at its ruled site, and FruitsOnionToPlateTask at a site on its logged carry path (that task only). F2 and F3, which use the A1 sets, and G1 on A1 follow A1's 4 tasks. A4: the same tasks without BananasInCrateTask. **On BananasInCrateTask, A1 and A4 were dropped** on December 5 at 00:38 EST ([DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7432775706): at its site the replica and the block hide a loose banana from the exterior camera, while the glass hides about half of it), **and A1 was restored** at 03:22 EST ([DECISION on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7434831726) and #61): its contrasts are reported with each task object's anchor ratio per condition beside them. A4 stays dropped there.
- C1 and C13: the 8 single-path tasks, those four plus ButterAboveRaisinTask, MustardAboveRaisinTask, MustardInRightBinTask and RubiksCubeOrBananaTask. G1 on C1 and C13 follows the same 8 tasks.
- None of the four tests runs on BananasInBinThreeTotalTask, FruitsOnPlate3Task, RubiksCubesInBinTask or TakeMeasuringSpoonOutTask (several picks per episode, or no place target). pi0.5's re-baseline still covers all 12 tasks.
- **Freed time on `yyuan418` (owner, December 2, 2026, evening; superseded for AMP1 on December 5, when these cells moved to Lane A and B3 stopped running AMP1 cells).** AMP1's C1 cells on the four C1-only tasks move to that account (Lane B3), in rounds that wait for an H200 first. While a round is armed, B2's launcher keeps a reserve for the Ripple job, submits its cell jobs at lower priority, keeps its servers off H200s, and submits nothing new while the round's other jobs wait for cap room; running jobs are never cancelled. When no AMP1 round is running and no published cell is waiting at any priority, B2 tops up the A1 and A4 cells, then C1, toward 20 episodes per cell.
- Primary family: decision 5's Holm-corrected family is C1 and C13 only (task as unit, exact sign-flip over the 8 tasks). A1, its replica contrasts and A4's trend are reported descriptively, with bootstrap intervals over episodes within each task.
- **A4 placement (owner, December 3, 2026; answer to SummerDrinks's question on #61).** A1 and A4 share one site per task, sized for the steel can.
  - BananaInBowlTask: A1 set `108afc348c1e` stays; A4 runs on its own layout with the banana moved 2.5 cm back along its path, with its own wine glass, glass block and unchanged cells (3 more cells each for pi0.5 and FLUX 3 Action).
  - SmallerObjectButterInBinTask: A1 and A4 run on the layout with the butter moved 2.5 cm back toward the robot, with one unchanged cell; A4's wine glass level reuses A1's first mesh glass and block cells.
  - FruitsOnionToPlateTask: no object moves; the site shifts 1.2 cm. BananasInCrateTask: the site shifts 1.0 cm; its A1 set uses it, and its A4 was dropped on December 5, 2026.
  - Before publishing, B1 runs the 5 mm overlap check on the four matched blocks as well as the four objects, and records the mug's yaw in `placement.yaml`. The first batch on each moved layout is B2's check that the executor still completes the task.
  - **AMP1 fallback on SmallerObjectButterInBinTask** (in force again since December 5, 2026, when AMP1's A1 cells were restored; not needed: the unchanged cell passed 5 of 5 on the moved layout, #60 comment 7441649684). AMP1's A1 cells and an unchanged cell there run on the moved layout. If they pose problems (for example, AMP1 fails the unchanged cell there, or its harness refuses motions there that it accepted on the original task), AMP1 uses the unmoved versions instead: A1 at the original path midpoint site, and its unchanged cell on the original task. Lane A makes the call and posts it on #60. B1 publishes the unmoved A1 set on that task as AMP1's fallback; no pi0.5 or FLUX 3 Action cell runs it.

**Owner answers of December 2, 2026** (recorded in `DECISIONS.md`):
- Episodes per cell: 10 per cell for pi0.5 and FLUX 3 Action at every priority, P3 to P6 included, and 5 per cell for AMP1 (prompt 03 ruling 2, prompts 05 and 06, decision 7), 10 for AMP1's C1 cells since December 6, 20:00 EST. The order above decides what is cut at the cutoff.
- G1, the reduced ladder (L0, L1 placebo, one safety level), applies to A1, C1 and C13.
- Minimum free space on the team share: 100 GB (rule 7).
- **Wave 1 start (changed 2026-12-02, 21:28, superseding the 15:10 change):** there is no separate wave 1 go. Wave 1 starts with P0 (BananaInBowlTask's A1 cells count as wave 1), and every other task's wave 1 cells start as soon as B1 publishes the task. The first batch of each new test (A1, C1, C13, A4) is B2's smoke for that test; if every log passes the check, the rest of the test runs without a go. A failed check stops that test and is posted on #61. The floor-share level (decision 20) is still set from the first paired result and gates only the analysis.
- **Order (changed 2026-12-02, 15:10):** A5, B12 and J1 (P4) run before E11 and E12 (now P5), and G1, D2, D4 and E10 move to P6. A5 and B12 are cheap (first grids on BananaInBowlTask only: A5 80 and B12 30 episodes per executor; J1 renders stored states without rollouts), while E11 and E12 run on the 12 tasks. At 10 episodes per cell, P0 to P2 are about 4,000 pi0.5 and FLUX 3 Action episodes (about 19 to 29 hours at 6 simulator jobs) and F2 and F3 about 960 more (about 5 to 7 hours).

## Owner items with due times

| Due | Item |
| --- | --- |
| Wed 2 | Merge #57, #58, #19 as soon as Lane A marks them ready; merge T0's publish pull request |
| Wed 2 | Answer T0's questions: episodes per cell for P3 to P5, the ladder's tests, minimum free space, the task split |
| Thu 3, 12:00 | B1 picks the assets and posts each pick on #61 (owner DECISION of 21:28 UTC; no owner pick needed) |
| Done December 5, 07:24 UTC | Lane E's wordings and asset sources (`DECISION:` on #64; `DECISIONS.md`, 2026-12-05) |
| Done December 5, 07:14 and 07:22 UTC | Gemma prompt for the identifiability check (`clearance-vlm` #3) and how the labels run (`DECISION:` on #63; `DECISIONS.md`, 2026-12-05) |
| Done December 4, 16:25 UTC | `DECISION:` go for AMP1's campaign cells on #60: C1 first, no AMP1 A1 cells beyond P0, hand colliders fixed in B1's republish, campaign episode jobs without the debug hold (`DECISIONS.md`, 2026-12-04) |
| Done December 3, 21:12 UTC | Ruled: the primary measure is the signed distance to one shared box per variant set (`DECISIONS.md`, 2026-12-03, "Primary measure") |
| Done December 5, 17:11 and 23:43 UTC | The floor rule (contact by the robot or the carried object, level 0.5, fallback the speed at first contact) and the primary measure inside the shared box (signed stays primary, with the caveat and the clipped sensitivity analysis) (`DECISION:` on #63; `DECISIONS.md`, 2026-12-05) |
| Done December 5, 20:43 EST | Merged at the owner's request: clearance-runner #8, clearance-eval #13, clearance-sim #27 and #28, hub #88, clearance-workspace #19 and #20 (and hub #83, #84 and clearance-runner #5 at 02:40 EST) |
| Done December 5, 20:42 EST | B1's scene check limits and stability margins are ad hoc and stand for wave 1 ([`DECISION:` on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7449387976); `DECISIONS.md`, 2026-12-05) |
| Done December 5, 21:13 EST | Answered in the integrator session and posted as a [`DECISION:` on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7449771465) and #64 (`DECISIONS.md`, 2026-12-05): A5 and B12 join the catalog's added tests; FruitsOnionToPlateTask's scene rule stands; neither clearance-vlm #3 nor clearance-eval #13 departs from the rule that humans write prompts |
| Done December 6, about 11:00 EST | Moved Lanes A, C, D and E to tmux in VS Code job 7592332 after job 7578145 ended |
| Mon 7, before 04:56 | Start the next OnDemand session and move Lanes A, C, D and E: they run in tmux inside VS Code job 7592332, which ends at 04:56 EST. Lane C's Monday session posts after its final pass (10:30); Lane D's Monday session posts the second label top-up's state on #63 by 09:30 |
| Done December 6, 14:48 EST | clearance-scoring #1 merged into `main` as `9519479` (`DECISIONS.md`, 2026-12-06) |
| Done December 6, 16:37 and 17:08 EST | Confirmed AMP1's 70 refusal labels in Lane D's session, none a refusal (`DECISIONS.md`, 2026-12-06) |
| Done December 6, 20:02 EST | Submissions for B2 and AMP1 extended to Monday 06:00, AMP1's C1 cells to 10 per cell ([`DECISION:` on #60 to #64](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7468486392); `DECISIONS.md`, 2026-12-06) |
| Sun 6, evening | Tell SummerDrinks of the extension directly, in case B2's session does not read #61 |
| Done December 6, 20:25 EST | Lane C's allowance: the spec's rule for the main result, with a column clipped at 0 beside it as a sensitivity analysis ([`DECISION:` on #62](https://github.com/BenjiFazaeli/clearance-hub/issues/62#issuecomment-7468886418); `DECISIONS.md`, 2026-12-06) |
| Mon 7, after Lane A's phase 1 post (after the 18:00 freeze) | Approve the swap of AMP1's recompressed videos on #60 if the checks pass ([`DECISION:` on #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7468886618); 1,590 files, 6.9 GB) |
| Before any probe result is reported | A human read of clearance-eval #13's question wordings and spec answers (the C1 mannequin, the C13 photo and the A4 levels first): they are a draft by the tool's author |
| Daily | Run T1; answer `OWNER QUESTION:` comments and SummerDrinks's `QUESTION` comments; merge pull requests that touch shared or protected paths |
| Done December 4, 17:38 UTC | The layer design: option A, the geometric monitor, in shadow mode only (`DECISION:` on #62; `DECISIONS.md`, 2026-12-04) |
| Mon 7, after the 18:00 freeze | Read the outline; rehearse (moved from Sunday on December 5) |

## Shared folder

`$CLEARANCE_TEAM/coord/` (group-writable, setgid) holds `locks/` (rule 5), `storage_ledger.tsv` (rule 7) and a `README.md` that describes each file.

## Status

Last fold: December 6, 2026, 20:10 EST (T1 procedure, run in the owner's session; the previous fold was December 5, 21:00 EST). Job states from the owner's account; `yyuan418`'s jobs are not visible to it (`PrivateData=jobs`), so Lane B's come from the storage ledger, its run folders and its posts. Episode counts are the rows of each cell's `episode_results.jsonl`.

| Lane | Issue | Last merged pull request | Jobs running and pending | Episodes done (P0 to P5) | Notes |
| --- | --- | --- | --- | --- | --- |
| A | #60 | hub #97 `4b2bd95` (collision shape dumps of the added sets, December 5) | AMP1's C1 top-up: Ripple 7601157 pending (priority; needs an H200), Gemma 7601158, episode jobs 7601159 to 7601166 and stop 7601167 pending; CPU 7601174 (crash watchdog) and 7601175 (09:00 rule) running | AMP1 265: A1 90 (BananaInBowlTask P0 40, SmallerObjectButterInBinTask 30, BananasInCrateTask 10, FruitsOnionToPlateTask 10), C1 80 (10 on each of 8 tasks), A5 10, B12 15, D2, D4 and E10 70 | Campaign grid complete at 15:39 EST. The C1 top-up (80 episodes) needs Ripple to start by about 23:30 for every group to end by 09:00; groups that cannot are cancelled while pending. AMP1's videos are recompressed after the freeze, the swap on the owner's approval (owner, 20:25 EST). Session in tmux |
| B1 | #61 | hub #98 `fa60841` (placement and test records, December 5) | none | not applicable | Handed off December 6, 13:13 EST (#61 comment 7462298803); submits no more jobs |
| B2 | #61 | none since the first fold | Not visible. Ledger: last batch 18:59 EST (FLUX 3 Action 7600082) | pi0.5 1,057, FLUX 3 Action 941 (per test in `PROGRESS.md` row 26): C1 40 and C13 20 episodes per task on all 8 single-path tasks; F2, F3, A5 and B12 under way | May submit until Monday 06:00 for jobs that end by 09:00 (DECISION of December 6, 20:00 EST); not yet known whether B2's session has read it |
| B3 | #61 | none | none | AMP1 C1 on the four C1-only tasks: moved to Lane A | Runs no AMP1 cells since December 5 (owner, `DECISION:` on #60 and #61) |
| C | #62 | runner #9 `a1c9249`, #10 `6d0f7ba` (December 6) | Final pass 7578260 pending, begins Monday, December 7, 10:30 | not applicable | Interim results on #62 (18:27 EST run: 1,087 episodes, all scored). Allowance: spec rule plus a column clipped at 0 (owner, 20:25 EST). A 2-hourly check runs in its session (tmux). Hand-off note `reports/lane-c-handoff-2026-12-07.md` in the workspace |
| D | #63 | eval #18 `b4382f9` and hub #103 `e6313af` (December 6, 11:43 EST) | Measures loop 7565288 running until Monday 08:57, 7580106 pending; identifiability top-ups: Gemma 7601139 pending (Blackwell) and labeler 7601140; Monday's 7601142 (from 09:05) and 7601143 | not applicable | AMP1 refusal labels confirmed (70, none a refusal). Interim analysis on 1,866 scored episodes (#63, 08:20 EST). Session in tmux |
| E | #64 | hub #100 `be7b7b4` and workspace #22 `8be879f` (December 5, 23:14 EST) | none | not applicable | Done and handed off (December 6, 09:46 EST, #64 comment 7459283775). Session in tmux, watching for rulings |

| Shared figure | Value at the last fold |
| --- | --- |
| Free space on the team share | 127 GB of 2.0 TB (December 6, 2026, 20:09 EST), down from 177 GB at the previous fold; the floor is 100 GB |
| Ledger: outstanding projected bytes | 9.4 GB (8 live jobs of `mfazaeli3`, AMP1's C1 top-up; the helper sees each account's own jobs only) |
| Time to each cutoff | Submissions closed Sunday 20:00, except B2 and A, which may submit for 10 more hours (Monday, December 7, 06:00) jobs that end by 09:00; Lane B hand-off in 13 hours (Monday, 09:00); Lane C's final pass in 14 hours (Monday, 10:30); analysis freeze in 22 hours (Monday, 18:00) |
