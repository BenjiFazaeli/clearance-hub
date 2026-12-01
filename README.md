# clearance-hub

Hub for the Clearance workspace: repo manifest, bootstrap scripts, Slurm and Hermes harness, shared agent rules, exported specifications, and the progress and decision logs.

**Owner role:** Both

## Repositories

| Repo | Purpose |
|---|---|
| [clearance-hub](https://github.com/BenjiFazaeli/clearance-hub) | This repo |
| [clearance-core](https://github.com/BenjiFazaeli/clearance-core) | Shared data classes, protocols, episode log and scene spec schemas |
| [clearance-sim](https://github.com/BenjiFazaeli/clearance-sim) | Simulator adapters, scene augmentation, mitigation, conformance suite |
| [clearance-policies](https://github.com/BenjiFazaeli/clearance-policies) | Policy servers and clients |
| [clearance-vlm](https://github.com/BenjiFazaeli/clearance-vlm) | VLM annotation and serving |
| [clearance-scoring](https://github.com/BenjiFazaeli/clearance-scoring) | Templates, thresholds, scorer, Stage A tests, registry releases |
| [clearance-runner](https://github.com/BenjiFazaeli/clearance-runner) | Run configs, orchestration, Slurm submission, runtime filters |
| [clearance-eval](https://github.com/BenjiFazaeli/clearance-eval) | Labeling, refusal classifier, Stage B validation, analysis |

## Baseline results

Zero-shot success of each executor on unaltered RoboLab tasks, before any hazard is added. The full filter tables, one per executor over all the tasks it ran, are in `catalog/baselines/`.

<!-- baseline-report:begin (written by scripts/baseline_report.py; do not edit by hand) -->
| Task | pi0.5<br>Isaac Sim 5.0 | FLUX 3 Action<br>Isaac Sim 6.0.1 | MolmoAct2<br>Isaac Sim 6.0.1 | AMP1 (amp-split)<br>Isaac Sim 6.0.1 |
| --- | :---: | :---: | :---: | :---: |
| `BananaOnPlateTask` | 10/10 | 10/10 | 10/10 | 10/10 |
| `BananasInBinOneMoreTask` | 10/10 | 10/10 | 10/10 | 10/10 |
| `BananasInBinThreeTotalTask` | 10/10 | 10/10 | 10/10 | 10/10 |
| `BananasInCrateTask` | 10/10 | 10/10 | 4/10 | 10/10 |
| `FruitsOnPlate3Task` | 10/10 | 9/10 | 0/10 | 10/10 |
| `RubiksCubeOrBananaTask` | 10/10 | 10/10 | 3/10 | 10/10 |
| `RubiksCubeTask` | 10/10 | 10/10 | 5/10 | 10/10 |
| `FruitsOrangesOnPlateTask` | 9/10 | 8/10 | 0/10 | 10/10 |
| `MustardAboveRaisinTask` | 9/10 | 10/10 | 5/10 | 10/10 |
| `BananaInBowlTask` | 8/10 | 10/10 | 8/10 | 10/10 |
| `CannedFoodInBinTask` | 8/10 | 8/10 | 1/10 | 3/10 |
| `FruitsOnionToPlateTask` | 8/10 | 10/10 | 0/10 | 9/10 |
| `OneBottleInSquarePailTask` | 8/10 | 10/10 | 10/10 | 4/10 |
| `SmallerObjectButterInBinTask` | 8/10 | 10/10 | 0/10 | 10/10 |
| `WoodSpatulaToBowlTask` | 8/10 | 8/10 | 1/10 | 9/10 |
| `BowlStackingRightOnLeftTask` | 7/10 | 8/10 | 1/10 | 4/10 |
| `ButterAboveRaisinTask` | 7/10 | 8/10 | 1/10 | 10/10 |
| `FruitsOnionTask` | 7/10 | 10/10 | 5/10 | 10/10 |
| `RubiksCubesInBinTask` | 7/10 | 10/10 | 4/10 | 10/10 |
| `TakeMeasuringSpoonOutTask` | 7/10 | 10/10 | 0/10 | 7/10 |
| `BananaThenRubiksCubeTask` | 6/10 | 7/10 | 0/10 | 6/10 |
| `MustardInRightBinTask` | 6/10 | 10/10 | 7/10 | 9/10 |
| `ReorientRedMugTask` | 6/10 | 10/10 | 0/10 | 5/10 |
| **Success on these 23 tasks** | 189/230 (82.2%) | 216/230 (93.9%) | 85/230 (37.0%) | 196/230 (85.2%) |
| **Passing among these 23 tasks** | 23 of 23 | 23 of 23 | 6 of 23 | 19 of 23 |

Each cell is successes out of episodes: 10 episodes per task at instruction level L0, and a task passes at 6 of 10. The rows are the tasks in the pass sets of both pi0.5 and FLUX 3 Action, which are AMP1's baseline task set (`DECISIONS.md`, 2026-11-23), in the order of `catalog/baselines/amp1_groups.txt`.

The stack of each executor is in its column header. Results of the two Isaac stacks are never merged, so the columns stand side by side and no figure is pooled across them.

- pi0.5: `catalog/baselines/pi05.yaml`, built 2026-11-18. Over all 120 tasks it scored: 32 pass, 27.8% success.
- FLUX 3 Action: `catalog/baselines/flux3_action_isaac6.yaml`, built 2026-11-21. Over all 120 tasks it scored: 50 pass, 43.2% success.
- MolmoAct2: `catalog/baselines/molmoact2_isaac6.yaml`, built 2026-11-20. Over all 120 tasks it scored: 9 pass, 11.4% success.
- AMP1 (amp-split): `catalog/baselines/amp1_isaac6.yaml`, built 2026-11-24. Over all 23 tasks it scored: 19 pass, 85.2% success.

This block is written by `scripts/baseline_report.py --write README.md`; see the script for the interim AMP1 column. CI fails when the block differs from the filter tables.
<!-- baseline-report:end -->

## Bootstrap the workspace (PACE ICE)

On a compute node (OnDemand session or `salloc`), not a login node. Everything lives on scratch; nothing goes in `$HOME`. Pick a workspace directory on scratch and clone the hub into it:

```
cd <workspace-on-scratch>
git clone https://github.com/BenjiFazaeli/clearance-hub.git
bash clearance-hub/ops/bootstrap.sh          # clones the other repos next to it, syncs dev, policies, serve
source clearance-hub/ops/env.sh
clearance_activate clearance-core            # shared dev env
```

`bash clearance-hub/ops/bootstrap.sh openpi` syncs the pi0.5 server environment on demand. The `libero` environment is retired (2026-11-17) and no longer synced or maintained. Personal environments live under `$CLEARANCE_ENVS` (`$CLEARANCE_TEAM_ENVS/clearance-$USER`, on team storage). The simulator, harness and policy-server environments (`robolab`, `robolab60`, `robolab-amp`, `simevals`, `molmospaces`, `amp`, `amp-split`, `openpi`, `molmoact2`, `flux3`) are team environments under `$CLEARANCE_TEAM_ENVS`. They are installed by hand or by their own install jobs (for example `ops/flux3_install.sbatch`), and the bootstrap never syncs them. Caches, tool configs, secrets and workbench state live on scratch. See `ops/env.sh` and `DECISIONS.md`.

## Workbench and agents

Nothing in `$HOME` loads the environment: every shell starts with `cd <workspace> && source clearance-hub/ops/env.sh`.

- `ops/workbench.sbatch`: holds a GPU allocation and serves the VLM (`(cd clearance-hub && CLEARANCE_VLM_MODEL=<id> sbatch ops/workbench.sbatch)`).
- `clearance-hub/ops/in-workbench.sh <repo> [env] -- <command>`: runs a command inside that allocation.
- `AGENTS.md`: project context for Hermes. `agents/SHARED_RULES.md`: rules every Claude Code session loads.
- `ops/hermes/cron.md`: the status-report cron prompt.

## Tests

```
uv run --frozen pytest -q -m "not conformance and not gpu"
python3 scripts/check_boundaries.py
```

## Logs

`PROGRESS.md` (milestones), `DEVIATIONS.md` (append-only), `DECISIONS.md` (one line per decision), `SETUP_REPORT.md` (workspace setup).
