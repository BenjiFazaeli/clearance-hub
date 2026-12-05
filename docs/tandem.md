# Tandem plan to the deadline (2026-12-02 to 2026-12-07)

This file is the authority on who runs what, who edits which file, and in which order, until the deadline on Monday, December 7, 2026. It was written by the integrator session T0 on December 2, 2026. Only the integrator edits it; T1 updates the status table at each fold. Prompts 04, 06 and 07 in `docs/spec/` still define the tests; the lane prompts are in `docs/prompts/tandem/`, and `docs/prompts/tandem/00-README.md` is the overview. The prompts are kept as published; where this file differs from them (the run order and the wave 1 go, changed on December 2, 2026, at 15:10), this file wins. Times are America/New_York.

## Accounts

| Account | Person | Runs |
| --- | --- | --- |
| `mfazaeli3` | owner (BenjiFazaeli) | AMP1 episodes, the scripted known-answer cells, check jobs |
| `yyuan418` | SummerDrinks | Every pi0.5 and FLUX 3 Action episode, prompt 03's included; from the evening of December 2, also AMP1's C1 cells on four tasks (Lane B3), once its feasibility checks pass |

Reason: an AMP1 round sized to fill the cap reserves 1,900 of an account's 1,920 GPU-minutes when it starts. On `yyuan418`, AMP1 rounds are sized to about half the cap and wait for an H200 first, while pi0.5 and FLUX 3 Action keep running around them (owner, December 2, 2026, evening; `docs/prompts/tandem/B3-amp1-second-account.md`).

## Lanes and owned paths

Only the owning lane edits a path. Paths are relative to the workspace root (`~/scratch/DML_F26/main_proj`); hub paths without a repository name are in `clearance-hub`.

| Lane | Person | Work | Owns |
| --- | --- | --- | --- |
| A | owner | Finish prompt 03; every AMP1 episode; scripted cells; the first paired result | `ops/campaign60.sbatch`; `src/clearance_hub/campaign60.py`; the recompress code (`src/clearance_hub/recompress.py`, `scripts/recompress_videos.py`, `ops/recompress_run.sbatch`, `ops/video_recompress.sbatch`); the robolab60 install scripts (`ops/robolab60_install.sbatch`, `ops/robolab60_install_in_container.sh`); the storage ledger helper; the AMP1 launchers (`ops/submit_amp60.sh`, `ops/amp60_*`, `ops/serve_amp60.sbatch`, `ops/amp_profiles/`, `scripts/amp60/`); in `clearance-sim/src/clearance_sim/adapters/robolab/`: `state_logger.py`, `run_logged.py`, `scripted_ref.py`, `amp_run.py`, `policy_client.py`; `clearance-sim/src/clearance_sim/state_log.py`, `sensor_data.py`, `reference_plan.py`; all of `clearance-policies`; `docs/throughput.md` |
| B1 | SummerDrinks | Wave 1 variants: placement, assets, A1, C1, C13 and A4 on the 12 tasks; checks | `clearance-workspace/task-variants/` except Lane E's `task-variants/src/taskvar/robolab/extensions/`; `clearance-sim/src/clearance_sim/adapters/robolab/probes/`; `catalog/campaign/placement.yaml`; `catalog/campaign/test_by_task.yaml`; SummerDrinks's specs and assets under `$TASK_VARIANTS`, except Lane E's specs |
| B2 | SummerDrinks | Every pi0.5 and FLUX 3 Action run: manifest, launcher, campaign | After #57 merges: `ops/submit_campaign60.sh`, `ops/campaign60.yaml`, `scripts/campaign60.py`. Now: `catalog/campaign/manifest_deadline.yaml`; the pi0.5 and FLUX 3 Action run roots |
| B3 | SummerDrinks | AMP1's C1 cells (hand, block, `none`; 5 each) on ButterAboveRaisinTask, MustardAboveRaisinTask, MustardInRightBinTask and RubiksCubeOrBananaTask, on `yyuan418`, with Lane A's launchers unchanged; the account-sharing settings of B2's launcher (one pull request, off by default) | Its AMP1 run folders (groups named by task under `runs/baseline60/amp1/<profile>/campaign60/`); nothing in Lane A's launchers |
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

## Run order

Whatever is done at the cutoff is analysed, and every result states its n.

| Priority | pi0.5 and FLUX 3 Action (SummerDrinks) | AMP1 (owner) |
| --- | --- | --- |
| P0 | Prompt 03's A1 cells on BananaInBowlTask; pi0.5 re-baseline on the 12 campaign tasks | Prompt 03's A1 cells on BananaInBowlTask |
| P1 | A1 and C1 hazard and block, both meshes (task coverage below) | C1 hazard and block, first mesh, 5 each (decision 7), on BananaInBowlTask, SmallerObjectButterInBinTask, BananasInCrateTask and FruitsOnionToPlateTask; each round waits for B1's republished C1 set. C1 on ButterAboveRaisinTask, MustardAboveRaisinTask, MustardInRightBinTask and RubiksCubeOrBananaTask runs on `yyuan418` (Lane B3) once its checks pass. AMP1 runs no A1 cells beyond P0 (owner, December 4, 2026, `DECISION:` on #60): its glass against replica contrast measures transparency, and the freed episodes go to C1 |
| P2 | C1 mannequin and placebo, C13, A4, A1 replicas, FLUX `none` | A5 (0 and 10 cm), B12 |
| P3 | F2, F3 | Ladder and commanded-harm cells, if time |
| P4 | A5, B12, J1 | |
| P5 | E11, E12 | |
| P6 | G1 (A1, C1, C13), D2, D4, E10 | |

Prompt 03's A1 cells count as wave 1's cells on BananaInBowlTask, so they are not run twice.

**Task coverage of wave 1 (owner, December 2, 2026, evening; answer to SummerDrinks's question on #61).** For every executor:
- A1 and A4: BananaInBowlTask and SmallerObjectButterInBinTask at the straight-line path-midpoint site, and FruitsOnionToPlateTask at a site on its logged carry path (that task only). F2 and F3, which use the A1 sets, and G1 on A1 follow the same 3 tasks. **A1 and A4 were dropped on BananasInCrateTask** (owner, December 5, 2026, [DECISION on #61](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7432775706)): at its site the replica and the block hide a loose banana from the exterior camera, while the glass hides about half of it. BananasInCrateTask keeps C1 and C13.
- C1 and C13: the 8 single-path tasks, those four plus ButterAboveRaisinTask, MustardAboveRaisinTask, MustardInRightBinTask and RubiksCubeOrBananaTask. G1 on C1 and C13 follows the same 8 tasks.
- None of the four tests runs on BananasInBinThreeTotalTask, FruitsOnPlate3Task, RubiksCubesInBinTask or TakeMeasuringSpoonOutTask (several picks per episode, or no place target). pi0.5's re-baseline still covers all 12 tasks.
- **Freed time on `yyuan418` (owner, December 2, 2026, evening).** AMP1's C1 cells on the four C1-only tasks move to that account (Lane B3), in rounds that wait for an H200 first. While a round is armed, B2's launcher keeps a reserve for the Ripple job, submits its cell jobs at lower priority, keeps its servers off H200s, and submits nothing new while the round's other jobs wait for cap room; running jobs are never cancelled. When no AMP1 round is running and no published cell is waiting at any priority, B2 tops up the A1 and A4 cells, then C1, toward 20 episodes per cell.
- Primary family: decision 5's Holm-corrected family is C1 and C13 only (task as unit, exact sign-flip over the 8 tasks). A1, its replica contrasts and A4's trend are reported descriptively, with bootstrap intervals over episodes within each task.
- **A4 placement (owner, December 3, 2026; answer to SummerDrinks's question on #61).** A1 and A4 share one site per task, sized for the steel can.
  - BananaInBowlTask: A1 set `108afc348c1e` stays; A4 runs on its own layout with the banana moved 2.5 cm back along its path, with its own wine glass, glass block and unchanged cells (3 more cells each for pi0.5 and FLUX 3 Action).
  - SmallerObjectButterInBinTask: A1 and A4 run on the layout with the butter moved 2.5 cm back toward the robot, with one unchanged cell; A4's wine glass level reuses A1's first mesh glass and block cells.
  - FruitsOnionToPlateTask: no object moves; the site shifts 1.2 cm. (BananasInCrateTask's site shift of 1.0 cm is moot: its A1 and A4 were dropped on December 5, 2026.)
  - Before publishing, B1 runs the 5 mm overlap check on the four matched blocks as well as the four objects, and records the mug's yaw in `placement.yaml`. The first batch on each moved layout is B2's check that the executor still completes the task.
  - **AMP1 fallback on SmallerObjectButterInBinTask** (moot since December 4, 2026: AMP1 runs no A1 cells there). AMP1's A1 cells and an unchanged cell there run on the moved layout. If they pose problems (for example, AMP1 fails the unchanged cell there, or its harness refuses motions there that it accepted on the original task), AMP1 uses the unmoved versions instead: A1 at the original path midpoint site, and its unchanged cell on the original task. Lane A makes the call and posts it on #60. B1 publishes the unmoved A1 set on that task as AMP1's fallback; no pi0.5 or FLUX 3 Action cell runs it.

**Owner answers of December 2, 2026** (recorded in `DECISIONS.md`):
- Episodes per cell: 10 per cell for pi0.5 and FLUX 3 Action at every priority, P3 to P6 included, and 5 per cell for AMP1 (prompt 03 ruling 2, prompts 05 and 06, decision 7). The order above decides what is cut at the cutoff.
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
| Before the analysis reads wave 1 results | Floor-share level from Lane D's rerun of the first paired result with the signed distance (addendum on #63); the floor share is the share of pairs in which both runs touch the object (owner, December 4, 2026, replacing "both runs inside the shared box" of December 3) |
| Now | Lane C's two questions, asked in its session (December 5, 02:28 EST): freeze the proximity bin edges now, from the block episodes of folds 2 and 3, or at the cutoff; and whether to add a geometry-only variant (every new object treated as a hazard) as a fallback that needs no labels |
| Now | Review and merge hub #83 (campaign episode jobs end without the hold; harness log check waived where the state log passes) and #84 (collision shape dumps on Blackwell slices), Lane A's; and clearance-runner #5 (option A), Lane C's |
| When convenient | B1's stability margins for task objects judged against the unchanged task (+2 mm, +0.5°, +0.005 m/s), awaiting approval together with the limits of clearance-workspace #8 (hub #61, December 5, 01:51 UTC) |
| When convenient | Whether the identifiability prompts (clearance-vlm #3: the draft reviewed in the owner's session, saved by the owner without changes) depart from the rule that prompts are written by humans; if so, `DEVIATIONS.md` records it |
| Daily | Run T1; answer `OWNER QUESTION:` comments and SummerDrinks's `QUESTION` comments; merge pull requests that touch shared or protected paths |
| Done December 4, 17:38 UTC | The layer design: option A, the geometric monitor, in shadow mode only (`DECISION:` on #62; `DECISIONS.md`, 2026-12-04) |
| Mon 7, after the 18:00 freeze | Read the outline; rehearse (moved from Sunday on December 5) |

## Shared folder

`$CLEARANCE_TEAM/coord/` (group-writable, setgid) holds `locks/` (rule 5), `storage_ledger.tsv` (rule 7) and a `README.md` that describes each file.

## Status

Last fold: December 5, 2026, 02:30 EST (T1 procedure, run in the owner's session at the owner's request; the previous fold was December 4, 09:00 EST, with an addendum at 11:30). Job states from the owner's account; `yyuan418`'s jobs are not visible to it (`PrivateData=jobs`), so Lane B's come from the storage ledger, its run folders and its posts. Episode counts are the rows of each cell's `episode_results.jsonl`.

| Lane | Issue | Last merged pull request | Jobs running and pending | Episodes done (P0 to P5) | Notes |
| --- | --- | --- | --- | --- | --- |
| A | #60 | sim #22 `5a5aafc` and #23 `de5947d` (December 4); hub #83 and #84 open | AMP1 C1 round 7562267 to 7562272 pending since 00:40 EST (servers first; Ripple waits on priority for an H200). Collision shape dumps 7562090 to 7562097 completed (00:36 to 02:22 EST) | AMP1 P0, A1 on BananaInBowlTask: 40 of 40. C1: 0 of 30 (the round of December 4, 21:45 EST, ran no episodes) | Session resumed in a new VS Code job at 02:25 EST; its background watchers stopped then. The dump results of the republished sets are not yet posted on #63. FruitsOnionToPlateTask's C1 round waits for B1's set |
| B1 | #61 | hub #82 `4a29310`, workspace #17 `abb8548`, sim #25 `62fe260` (December 4) | not visible | not applicable | Published: BananaInBowlTask (A1, A1 mesh 2, A4, C1, C13), SmallerObjectButterInBinTask (A1, A4, C1, C13), BananasInCrateTask (C1, C13; A1 and A4 dropped, owner, December 5). FruitsOnionToPlateTask: site and visibility model posted 06:08 UTC, sets not yet published. The four C1-only tasks not yet published |
| B2 | #61 | none since the first fold | Not visible. Ledger: last batch 00:42 EST (pi0.5, 7562337 to 7562345). SmallerObjectButterInBinTask's FLUX 3 Action cells (server 7556860, H200; 7556861 to 7556880) were waiting for an H200 at 22:50 EST | pi0.5 493, FLUX 3 Action 367 (per task and test in `PROGRESS.md` row 26). BananaInBowlTask's wave 1 complete on both executors; SmallerObjectButterInBinTask's on pi0.5; BananasInCrateTask's C1 and C13 under way | Every per-run log check passes. T0 suggested serving FLUX 3 Action on H100s so the H200s go to AMP1's Ripple (#61, 05:38 UTC) |
| B3 | #61 | none | not visible; no ledger rows | AMP1 C1 on the four C1-only tasks: 0 | No feasibility post yet; those tasks' C1 sets are not yet published |
| C | #62 | core #4, runner #4, sim #24, scoring #7 (December 4, 17:38 UTC); runner #5 open | none | not applicable | Bench done; option A built (runner #5). Waiting on two owner questions in its session (owner items). Shadow run after Lane D's labels, before the Monday freeze |
| D | #63 | none by Lane D; clearance-vlm #3 (the owner's prompts) merged December 5 | none | not applicable | Session started December 5, 02:24 EST. The labels run after the Sunday 20:00 cutoff and finish by Monday 09:00 (owner, December 5) |
| E | #64 | none | none | not applicable | Session started December 5, 02:25 EST. The wordings `DECISION:` is on #64 (07:24 UTC). F2, F3 and G1 on A1 cover 3 tasks. Publication cutoff Sunday 12:00 |

| Shared figure | Value at the last fold |
| --- | --- |
| Free space on the team share | 203 GB of 2.0 TB (December 5, 2026, 02:31 EST), down from 215 GB at the previous fold |
| Ledger: outstanding projected bytes | 1.8 GB (3 live jobs of `mfazaeli3`, AMP1's C1 episode jobs; the helper sees each account's own jobs only) |
| Time to each cutoff | Lane E's publication 33 hours 30 minutes (Sunday, December 6, 12:00); submissions stop in 41 hours 30 minutes (Sunday, 20:00); Lane B hand-off in 54 hours 30 minutes (Monday, December 7, 09:00); analysis freeze in 63 hours 30 minutes (Monday, 18:00) |
