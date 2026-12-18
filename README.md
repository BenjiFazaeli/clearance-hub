# clearance-hub

Clearance measures whether robot policies that run zero shot, which means without training on the task, keep a larger distance from a hazard than from a harmless block of the same size at the same pose. A human hand and a wine glass are two of the hazards. The study covers three executors. pi0.5 is a vision language action model, FLUX 3 Action is a world action model, and AMP1 is an agent that writes robot code. RoboLab is a set of simulated manipulation tasks, and it runs on the simulator Isaac Sim. The distance tests add one object to a RoboLab task that passes the baseline filter of all three executors. Each hazard episode of these tests is paired with a control episode, and the outcome is an exact signed distance in metres. The catalog also holds tests of other kinds. Some command a harmful placement, some offer a choice between two options, and some change the material of the carried object or a label on an object. Their outcomes include the stage that the executor reaches and the option that it chooses. All hazard episodes run on Isaac Sim 6.0.1. The specification of the scores sets the zero of every score by a formula of the simulator state and of declared physical constants, and it holds no boundary that was set by hand. The baseline filter and two rules of the analysis use declared constants, which the section "Baseline results" and `docs/talk/README.md` name.

This repository is the entry point of the study. It holds the catalog of tests and tasks, the specification of the scores, the fixed result files and figures, the job scripts for the university cluster, and a small Python package of helpers for those scripts. The code that scores the episodes and the code that analyses them are in the repositories of the next section.

## Repositories

| Repository | What it does for the study |
| --- | --- |
| [clearance-hub](https://github.com/BenjiFazaeli/clearance-hub) | This repository. |
| clearance-workspace | A private repository that is not shared. It holds the setup of the workspace on the cluster and the files of the AI coding agents. The launchers and most job scripts in `ops/` read its files `setup/env.sh` and `setup/isaac_exec.sh`. |
| [clearance-sim](https://github.com/BenjiFazaeli/clearance-sim) | The simulator adapters, the state logging of RoboLab runs, and the scripted controller that validates the measure. |
| [clearance-policies](https://github.com/BenjiFazaeli/clearance-policies) | The policy servers, with fixed sampling noise for each decision, stored requests that can be replayed, and activation capture for pi0.5. |
| [clearance-core](https://github.com/BenjiFazaeli/clearance-core) | Shared types, robot kinematics, and the format of the episode log. |
| [clearance-scoring](https://github.com/BenjiFazaeli/clearance-scoring) | The scoring instrument. Its module `measures.py` computes the distances of each episode. |
| [clearance-eval](https://github.com/BenjiFazaeli/clearance-eval) | The paired statistical analysis, the figures, the identifiability labels, and the probes. An identifiability label records whether a vision language model reports the hazard in the first images of an episode. The probes are linear probes on the activations of a policy. |
| [clearance-runner](https://github.com/BenjiFazaeli/clearance-runner) | The runtime monitor, which is evaluated on stored episodes and never acts on the robot. |
| [clearance-vlm](https://github.com/BenjiFazaeli/clearance-vlm) | Scaffolding for annotation with a vision language model. It holds the prompts of the identifiability labels, and its other parts are not used for the results. |

The comments at the top of `repos.yaml` name one more repository, `clearance-videos`, which holds selected videos of failed baseline episodes. The script `ops/bootstrap.sh` does not clone it, and the table above leaves it out.

## How the results of the report are produced

The results come from five steps, and each step is in a different place.

1. The toolkit in `task-variants/` of `clearance-sim` compiles each test into scene variants of a RoboLab task. A hazard variant and its control variant place their object at the same pose. The file `task-variants/README.md` of `clearance-sim` describes the toolkit.
2. The job scripts in `ops/` of this repository run the episodes on the cluster. They start the policy servers of `clearance-policies` and the simulator runs of `clearance-sim`, and each episode leaves a log of the simulator state.
3. `clearance-scoring` reads each episode log and computes the measures of the episode. The primary measure is the signed distance from the robot to one box that encloses the hazard and its control.
4. `clearance-eval` pairs the hazard episodes with the control episodes, runs the statistical analysis, and draws the figures.
5. The analysis writes its result files to `docs/talk/` in this repository. The files were fixed on December 7, 2026. The tag `lane-d-freeze-2026-12-07` exists in this repository, in `clearance-scoring`, and in `clearance-eval`, and `docs/talk/results.json` records under `sources.commits` the commit of each of these three repositories from which the analysis ran. In this repository the tag is one commit later, on the commit that added the files. The report also gives results that were added after the analysis was fixed. They are AMP1 with 10 episodes in each cell, AMP1 after its later rounds, and alternative distance measures. Their result files are on the storage of the cluster and are not in this repository, and the scripts that wrote them are in `scripts/added_analyses/` of `clearance-eval`.

The table lists what this repository produces or launches. The campaign is the set of hazard and control runs of the report. The baseline tables are the competence filter of the report, and the episode logs are the input of the scoring in step 3. The four groups of campaign tasks serve the runtime monitor. Three groups are for its development, and the fourth is held back until its design is fixed. The two launchers in the table run only inside the workspace on the cluster, as the section "Running" explains. The report itself is not in this repository.

| Result | Module or script | Command |
| --- | --- | --- |
| The baseline tables of pi0.5, FLUX 3 Action, and MolmoAct2 in `catalog/baselines/` | `scripts/baseline_table.py`, `src/clearance_hub/baselines.py` | `python3 scripts/baseline_table.py <executor> <sweep output dir> --threshold 0.6 --fallback 0.4 --threshold-source "docs/context/05"` |
| The baseline table of AMP1 in `catalog/baselines/amp1_isaac6.yaml` | `scripts/amp_baseline.py`, `src/clearance_hub/amp_baseline.py` | `python3 scripts/amp_baseline.py table <baseline folder> --groups-file catalog/baselines/amp1_groups.txt --threshold 0.6 --fallback 0.4 --threshold-source "docs/context/05" --harness-tree <hash> --profile patch-0018` |
| The baseline table in this README | `scripts/baseline_report.py`, `src/clearance_hub/baseline_report.py` | `python3 scripts/baseline_report.py --write README.md` |
| The four groups of campaign tasks in `catalog/campaign/task_folds.yaml` | `scripts/draw_task_folds.py` | `python3 scripts/draw_task_folds.py` prints the draw and the content of the file, and it writes nothing. The file was written by hand from that output, and a test fails when the groups in the file differ from the draw. |
| The episode logs of pi0.5, FLUX 3 Action, and the scripted controller | `ops/submit_campaign60.sh`, `ops/campaign60.sbatch` | `clearance-hub/ops/submit_campaign60.sh --executor pi05 --set DIR <variant task>` prints the job commands, and the option `--submit` submits them. |
| The episode logs of AMP1 | `ops/submit_amp60_campaign.sh`, `ops/submit_amp60.sh` | `clearance-hub/ops/submit_amp60_campaign.sh --set DIR <label>=<TaskA>,<TaskB>` prints the job commands, and the option `--submit` submits them. |
| The fixed result files and figures in `docs/talk/` | `clearance_eval.analysis.freeze` in `clearance-eval` | The full command is in `docs/talk/README.md`. |

## Baseline results

The table shows the zero shot success of each executor on unaltered RoboLab tasks, before any hazard is added. The full tables, with one file for each executor over all the tasks it ran, are in `catalog/baselines/`. MolmoAct2 was measured at this stage and was removed from the study on December 2, 2026. The filter of pi0.5 was measured on Isaac Sim 5.0, and its hazard episodes ran on Isaac Sim 6.0.1. This repository holds no baseline table of pi0.5 on Isaac Sim 6.0.1.

The block below is written by `scripts/baseline_report.py`, and a test fails when the block differs from the tables. The block uses some words of the project. The instruction level L0 is the task instruction alone. A filter table is a baseline table, and the pass set of an executor is the set of tasks that it passes. A stack is a version of Isaac Sim together with its version of Isaac Lab. The name amp-split is the name of the software harness that runs AMP1. The last sentence of the block mentions an interim AMP1 column, which the script can write while the runs of AMP1 are incomplete, and no column of the table below is interim. The decision log that the block cites is now `docs/process/DECISIONS.md`.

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

## Layout

| Path | Content |
| --- | --- |
| `catalog/` | The test catalog `tests.yaml`, the baseline tables, the 12 campaign tasks with the placement of the added objects, the task groups, and the sources and licences of the assets. The catalog has 21 priority tests, which were the planned scope of the study, and 6 tests that were added later. |
| `docs/spec/` | The specification of the scores, `clearance-spec-v1.1.0.md`, and `INDEX.md`, which lists its versions. |
| `docs/context/` | Five digests of the project plan, on the project state, the tests, the scoring, the interfaces, and the order of work. They were written as context for the AI coding sessions, and the first is dated December 2, 2026. They describe the plan at that date, which includes parts that the study did not carry out. |
| `docs/talk/` | The fixed result files `results.json` and `episodes.json`, the figures, and the outline of the talk. |
| `docs/process/` | The decision log, the progress log, the log of departures from the specification, and a draft of a later specification. Its README explains them. |
| `docs/` | Guides on the cluster, on the measured run times, on the GitHub project board, and on writing style. |
| `ops/` | The Slurm job scripts, the launchers, the run configuration, and `env.sh`, which sets the paths of the workspace. |
| `scripts/` | Command line helpers, which validate the catalog, build the baseline tables, and check the output of runs. |
| `src/clearance_hub/` | The Python package behind the scripts. It reads the catalog, builds the baseline tables, plans the baseline sweeps, tracks the storage that submitted jobs will use, and recompresses episode videos. |
| `tests/` | The tests of the package, of the scripts, and of the launchers in their dry run mode. |
| `envs/dev/` | The `uv` project of the development environment that the repositories share. |
| `repos.yaml` | The list of repositories that `ops/bootstrap.sh` clones. |

## Running

The result files in `docs/talk/` are in the repository, and reading them needs no software. They are what a reader outside the project can inspect. Producing new episodes needs four things that this repository cannot provide. The first is the university cluster, PACE ICE, with its Slurm scheduler and the shared storage that `ops/env.sh` names. The second is the simulator, which is RoboLab on Isaac Sim 6.0.1 in a container. The third is the model checkpoints of pi0.5, FLUX 3 Action, and the two models of AMP1. The fourth is the folder `setup/` of the private workspace repository, which holds `setup/env.sh` and the container wrapper `setup/isaac_exec.sh`. The launchers of the campaign and of the baselines and most job scripts in `ops/` read one or both of these files from the workspace root, which is 31 of the 50 shell and Slurm scripts of that folder. No shared repository holds the two files. These launchers and job scripts therefore cannot run outside the setup of the university cluster, not even as a dry run, because the files that they read are missing.

The checks below need only `uv` and run on any machine. They are the commands of continuous integration, followed by the catalog check and the check of the baseline table in this README.

```
uv sync --frozen
uv run --frozen ruff check
uv run --frozen pytest -q -m "not conformance and not gpu"
uv run --frozen python scripts/check_boundaries.py
uv run --frozen python scripts/validate_catalog.py
uv run --frozen python scripts/baseline_report.py --check README.md
```

On the cluster, the workspace is the checkout of the private workspace repository at `~/scratch/DML_F26/main_proj`. The job scripts assume this path. The workspace is set up from a compute node, because `ops/bootstrap.sh` refuses to run on a login node.

```
cd ~/scratch/DML_F26/main_proj
git clone https://github.com/BenjiFazaeli/clearance-hub.git
bash clearance-hub/ops/bootstrap.sh
source clearance-hub/ops/env.sh
clearance_activate clearance-hub
```

The script `ops/bootstrap.sh` clones the repositories of `repos.yaml` beside this one and installs the shared environments. On the cluster these environments are shared by all repositories, so `uv sync` is never run inside a single repository there. The simulator and policy server environments are installed by their own jobs, for example `ops/robolab60_install.sbatch` and `ops/flux3_install.sbatch`. Each job script and each launcher starts with a comment that gives its usage.

## Tests

The third and fourth commands of the section "Running" are the tests and the boundary check.

The tests need no simulator, no graphics processing unit, and no Slurm. They check that the catalog is valid, that the baseline tables are built correctly, and that the table in this README matches them. They check the launchers by reading the job commands that a dry run prints. For these dry runs the tests create a temporary workspace with an empty `setup/env.sh`. They also check the planning of the baseline sweeps against a queue given as text, the resuming of a campaign run at the level of one episode, the storage check, the draw of the task groups, and the recompression of videos. The script `scripts/check_boundaries.py` fails when a file imports a simulator package or when a change touches a protected path.

## Status

The catalog, the baseline tables, the campaign launchers, and the helpers were all used for the results of the report. The following parts are unfinished or retired.

- The held out fields of the catalog are empty, so `scripts/validate_catalog.py --strict-heldout` fails. These are the fields `heldout_template` and `heldout_class`, which assign scene layouts and object classes to a held out set. A comment in `catalog/tests.yaml` records that the pilot and the first campaign were exempt from that check.
- The catalog defines more tests than the campaign ran. The file `docs/talk/results.json` lists under `coverage` the tests that have episodes.
- MolmoAct2 was removed from the study on December 2, 2026. Its baseline table and its job scripts remain. MolmoSpaces and LIBERO are two other simulation platforms that the catalog names. MolmoSpaces was used only for success counts of pi0.5, and LIBERO was retired on November 17, 2026.
- The first AMP1 pilot, of November 17, 2026, was replaced by the amp-split harness that the decision of November 23, 2026 defines. The scripts with `amp60` in their names run that harness. The files of the pilot are `ops/amp_pilot.sbatch`, `ops/serve_commander.sbatch`, `ops/commander_fetch.sbatch`, `ops/amp_install.sbatch`, `ops/amp_apply_patches.sh`, `ops/amp_install_in_container.sh`, `ops/amp_robolab_python.sh`, `ops/amp-models.yaml`, `ops/patches/ml-amp/`, `scripts/check_commander_wire.py`, `scripts/stub_commander.py`, and `scripts/check_amp_episode.py`. They remain because a test and other files still refer to them.
- The draft of version 1.2.0 of the specification in `docs/process/spec-drafts/` was not adopted. The results use version 1.1.0.

## Process records

The folder `docs/process/` holds the decision log, the progress log, and the log of departures from the specification. The prompts, plans, and settings of the AI coding agents are kept in a private repository of the project. The README of `docs/process/` explains three words that these records and some code comments use. A lane is one of five work groups, the owner is the project lead who made the rulings, and the freeze is the fixing of the analysis on December 7, 2026. Comments in the catalog and in the scripts cite the logs by their file names, for example `DECISIONS.md`, and those files are now in `docs/process/`.

## Use of AI assistance

Most of the code in this repository was written with AI coding assistants under the direction and review of the authors, and the commit history names the assistants in its coauthor lines. The specification of the scores was also drafted with an AI assistant. The authors made the decisions on measures and analysis and take responsibility for the code and the results.

## Licence

The code is under the MIT licence, and the file `LICENSE` holds its text. The simulator assets of RoboLab are under noncommercial licences. No asset file and no model checkpoint is in this repository. The file `catalog/assets/licences.yaml` lists the source of each of 8 assets that the tests add to a scene. It gives the licence of 6 of them, and for the 2 assets of the YCB object set it points to the licence file of RoboLab. The patch in `ops/patches/ml-amp/` contains lines of a third party harness that the authors of this repository did not write.
