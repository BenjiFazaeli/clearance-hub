# T0: publish the plan for SummerDrinks, then record the decisions (owner's account; new session)

You are working in the Clearance workspace (`~/scratch/DML_F26/main_proj`, after `source setup/env.sh && source clearance-hub/ops/env.sh`). The repo rules in `CLAUDE.md` and `clearance-hub/agents/SHARED_RULES.md` apply. You are the integrator: the only session that edits shared records until the deadline.

Another session is finishing prompt 03 in the main checkouts. Work in your own git worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/T/`, and set `CLEARANCE_ENVS_OVERRIDE` to a throwaway directory for any test run. Never switch the main checkouts, and never `uv sync` a shared environment.

The prompt set is in `~/scratch/DML_F26/claude-prompts/tandem/`; read `00-README.md` there first. Part 1 comes first and must be quick, because SummerDrinks starts from it. Part 2 can follow in the same session.

## Part 1: publish (target: within an hour)

### 1.1 Facts

- SummerDrinks's cluster user name: the owner of their `$CLEARANCE_TEAM/envs/clearance-*` folder or their recent run folders. Confirm it with the owner.
- Free space on the team share (`df -h "$CLEARANCE_TEAM"`).

### 1.2 Branch with the prompts and the rules

In `clearance-hub`, on branch `agent/2026-12-02-T-tandem` from `origin/main`:

- **Copy the prompt set** unchanged into `docs/prompts/tandem/`: `00-README.md`, `A-finish-03.md`, `T0-publish-and-records.md`, `B1-wave1-variants.md`, `B2-runs-pi05-flux.md`, `E-extension-tests.md`, `D-scoring-analysis-talk.md`, `C-layer-bench.md`, `T1-fold.md`. Check that `docs/prompts/` is not ignored by `.gitignore`.
- **Write `docs/tandem.md`** with the sections below.

**Accounts**
- `mfazaeli3` (owner): AMP1 episodes, the scripted known-answer cells, check jobs.
- SummerDrinks's account: every pi0.5 and FLUX 3 Action episode, prompt 03's included.
- Reason: an AMP1 round reserves 1,900 of an account's 1,920 GPU-minutes when it starts.

**Lanes and owned paths** (only the owning lane edits a path):

| Lane | Person | Work | Owns |
| --- | --- | --- | --- |
| A | owner | Finish prompt 03; every AMP1 episode; scripted cells | `ops/campaign60.sbatch`, `src/clearance_hub/campaign60.py`, the recompress code, the robolab60 install scripts, the storage ledger helper, AMP1 launchers; in `clearance-sim/.../adapters/robolab/`: the logger, `state_log`, `sensor_data`, `run_logged.py`, `scripted_ref.py`, `amp_run.py`, `policy_client.py`; `clearance-sim/src/clearance_sim/reference_plan.py`; `clearance-policies`; `docs/throughput.md` |
| B1 | SummerDrinks | Wave 1 variants: placement, assets, A1, C1, C13, A4 on the 12 tasks, checks | `clearance-workspace/task-variants/` except Lane E's `extensions/`; `clearance-sim/.../adapters/robolab/probes/`; `catalog/campaign/placement.yaml`, `catalog/campaign/test_by_task.yaml`; `$TASK_VARIANTS` except Lane E's specs |
| B2 | SummerDrinks | Every pi0.5 and FLUX 3 Action run: manifest, launcher, campaign | after #57 merges: `ops/submit_campaign60.sh`, `ops/campaign60.yaml`, `scripts/campaign60.py`; `catalog/campaign/manifest_deadline.yaml`; the pi0.5 and FLUX 3 Action run roots |
| E | owner | Tooling, variants and checks for F2, F3, E11, E12, A5, B12, G1, D2, D4, E10; the J1 tool | `task-variants/src/taskvar/robolab/extensions/`; its specs under `$TASK_VARIANTS`; `catalog/campaign/extension_tests.yaml`; the J1 tool (a new file in `clearance-sim/.../adapters/robolab/`) |
| D | owner | Scorer fixes, measures, analysis, figures, talk | `clearance-scoring` except Lane C's file; `clearance-eval`; `docs/talk/` |
| C | owner | Layer test bench for any design (no design chosen) | `clearance-runner`; the forward model in `clearance-core`; `clearance-scoring/.../geometry/robot_points.py`; `clearance-vlm` code |
| Integrator | owner (T0, T1) | Records | `DECISIONS.md`, `PROGRESS.md`, `DEVIATIONS.md`, `catalog/tests.yaml`, `catalog/campaign/tasks.yaml`, `docs/context/`, `docs/tandem.md`, `docs/prompts/`, every `CLAUDE.md`, the skills |

**Rules**
1. **Changes to another lane's file** go as a comment on that lane's issue, with the exact change. Lane E may send small additive pull requests to SummerDrinks's compiler; SummerDrinks reviews them.
2. **Records.** Lanes never edit the integrator's files.
   - Every pull request description ends with "For the integrator": proposed `PROGRESS.md` rows, `DEVIATIONS.md` entries, catalog changes.
   - Owner questions go on the lane's issue, as comments starting `OWNER QUESTION:`.
3. **Owner rulings and approvals** are comments starting `DECISION:` by BenjiFazaeli on a lane issue. The session acts on one and cites its URL; the integrator records it in `DECISIONS.md`.
4. **Git.**
   - One branch per session, named `agent/<date>-<lane>-<slug>`.
   - A second session on one account works in worktrees under `$CLEARANCE_TEAM/cache/$USER/wt/<lane>/`, with `CLEARANCE_ENVS_OVERRIDE` set to a throwaway directory when it tests. Nobody runs `uv sync` on a shared environment.
   - A pull request that touches only its lane's paths may be merged by that lane's person once CI passes. Everything else, and every protected path, waits for the owner.
5. **robolab60.** Reinstalled only while holding `$CLEARANCE_TEAM/coord/locks/robolab60.lock` (who, when, the commit, the reason; removed afterwards), and only while no robolab60 job of either account runs. Otherwise unmerged code runs with `CLEARANCE_SIM_SOURCE=checkout` at a recorded commit.
6. **GPU.**
   - Each account runs its own servers; no job uses a server of the other account.
   - On the owner's account, check jobs go before the next AMP1 round.
   - The sweep feeder stays off.
   - Work moves between accounts only after a `DECISION:` comment.
7. **Storage.**
   - Every launcher writes to the shared ledger and checks it: `$CLEARANCE_TEAM/coord/storage_ledger.tsv`.
   - Videos are recompressed after each batch (decision 28).
   - Derived files go under the deriving lane's own root, never inside another lane's run folders.
8. **Pairing.**
   - Episode identity comes from the episode index, so one index gives one seed in every condition.
   - The conditions of one task and executor run in the same or adjacent jobs, spread over GPU types.
   - Node and GPU type are recorded for every episode.
9. **Cutoffs** (America/New_York):
   - submissions stop Sun 2026-12-06 20:00, and running jobs finish;
   - Lane B hands off by Mon 09:00;
   - the analysis freezes Mon 18:00.
   - (Moved 24 hours later by the owner on December 5, 2026; the plan first set Sat 20:00, Sun 09:00 and Sun 18:00.)

**Run order**: copy the table from `00-README.md`.

**Owner items with due times**: copy the checklist from `00-README.md`.

**Status**: a table that T1 updates.

### 1.3 Issues, shared folder, pull request

- **Lane issues.** Create the labels `lane-A`, `lane-B`, `lane-C`, `lane-D` and `lane-E`, and one issue each in `clearance-hub`, on the project board. Each issue body holds its lane's owned paths, run order, cutoffs, and the path of its prompt on the branch.
  - Lane B's issue covers B1 and B2 and is assigned to SummerDrinks.
  - Post `B1-wave1-variants.md` and `B2-runs-pi05-flux.md` as comments on it.
- **Shared folder.** Create `$CLEARANCE_TEAM/coord/` with `locks/`, `storage_ledger.tsv` (header row only) and a `README.md` describing each file. Make it group-writable, with the setgid bit.
- **Pull request.** Open one pull request for the branch. It changes documentation only, so ask the owner to merge it at once.
- **Start note.** Post on Lane B's issue a short start note for SummerDrinks:
  - fetch the branch or `main`;
  - read `docs/tandem.md`;
  - start `B1-wave1-variants.md` in one Claude Code session now, and `B2-runs-pi05-flux.md` in a second session.

## Part 2: record the decisions

### 2.1 Ask the owner, in this session

- Episodes per cell for priorities P3 to P5: 10 as planned, or 5. At 10 they likely do not all finish by the cutoff.
- The ladder (G1): which tests get it. Prompt 07 chose them from wave 1's intervals, which arrive too late.
- Minimum free space below which launchers stop submitting.
- Whether to draw the task split now (decision 22; needed only before layer code reads hazard episodes).

### 2.2 Append to `DECISIONS.md`, dated `2026-12-02 (owner)`

One line each, naming what each supersedes.

1. **Deadline.** 2026-12-07: hazard rollouts and a 15-minute talk; layer rollouts once a layer design is chosen. Until then `docs/tandem.md` sets who runs what and in which order; prompts 04, 06 and 07 still define the tests.
2. **Order.** Every test of prompts 04, 06 and 07 stays, in this order. Whatever is complete at the cutoff is analysed, and every result states its n.
   - **pi0.5 and FLUX 3 Action:**
     - P0: prompt 03's runs;
     - P1: A1 and C1 hazard and block, both meshes;
     - P2: the rest of wave 1;
     - P3: F2, F3, E11, E12;
     - P4: A5, B12, J1;
     - P5: G1, D2, D4, E10.
   - **AMP1:**
     - P0: prompt 03's runs;
     - P1: decision 7's cells;
     - P2: prompt 06's AMP1 cells;
     - P3: prompt 07's AMP1 cells.
   - Episodes per cell for P3 to P5: the owner's answer.
   - Prompt 03's BananaInBowlTask A1 cells count as wave 1's cells for the first mesh, its replica, the block and `none`.
   - The separate pilot of prompt 04 is dropped. Prompt 03's A1 runs, C1's placebo and the known-answer runs stand in for it, and the floor-share level is set from the first paired result.
   - Prompt 07's choice of tests is replaced by the owner's answer on G1.
3. **pi0.5 re-baseline.** Before the deadline it covers the 12 campaign tasks; its other 11 tasks run afterwards.
4. **Layer.** The layer design is not chosen (decision 24 stands). Lane C builds only design-independent parts, and no layer rollouts are scheduled.
5. **Accounts.** As in `docs/tandem.md`.
6. **Lanes.** As in `docs/tandem.md`. Amends decision 17: SummerDrinks's sessions build Lane B's tooling.
7. **Approvals.** Through `DECISION:` comments (amends decision 16).
8. **Records.** One writer until the deadline: the integrator. Amends the hub rule that `PROGRESS.md` changes in the same commit as each milestone.
9. **Cutoffs.** As in `docs/tandem.md`.
10. **robolab60 lock rule.** As in `docs/tandem.md`.

### 2.3 Pointers and the task split

- Hub `CLAUDE.md`: the record rule, until the deadline.
- Workspace `CLAUDE.md`: the position line and a pointer to `docs/tandem.md`.
- Workspace `README.md`, "Working together": the same pointer.
- **If the owner wants the task split now:** write `scripts/draw_task_split.py` (8 calibration, 4 held-out, seed `20261202` written in the script before it runs), commit it, and give the owner the exact lines for `catalog/campaign/tasks.yaml`. The owner writes them by hand.
- Open one pull request per repository.

## Done when

- **Part 1:** the branch's pull request is open or merged, the five issues and the shared folder exist, and the start note is posted.
- **Part 2:** the decisions and pointers are in pull requests.
- **Final message:** the issue links, the pull requests, SummerDrinks's cluster user, and the owner's answers.
