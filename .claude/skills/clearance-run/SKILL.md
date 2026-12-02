---
name: clearance-run
description: (PARTLY BUILT) Run rollouts. Built - the per-executor baseline filter on RoboLab (shared policy servers, batched logged runs, the filter table with its sanity check against published success); the AMP1 baseline launcher on Isaac Sim 6 (the amp-split harness at a pinned patch, Ripple and Gemma servers, resumable run folders with clearance state logging, the pooled filter table). Not built - priority-test rollouts across scene templates and the instruction ladder. Use to serve a policy for several RoboLab jobs, run or resume a baseline sweep, build an executor's filter table, or run AMP1 rounds.
---

# clearance-run

## What exists: the baseline filter (RoboLab)

Protocol (DECISIONS 2026-11-17): 10 episodes per task at L0, clearance logging on, no activation capture. A task passes at 60 percent or more; the threshold is a parameter. The 40 percent fallback column is informational only: a thin pass set stops and reports, and the owner decides.

| Piece | Where | What it does |
| --- | --- | --- |
| Shared policy server | `clearance-hub/ops/serve_policy.sbatch <pi05\|molmoact2\|flux3> [--record-dir DIR]` | Starts a clearance server on a non-Isaac GPU and announces `<host> <port>` in `$CLEARANCE_TEAM/runs/servers/<name>_<jobid>`. Requests are keyed and episode ids carry the client's job id, so several RoboLab jobs share one server. |
| Baseline job | `clearance-hub/ops/robolab_baseline.sbatch` | One rtx_6000, one Isaac process, a batch of tasks, 10 environments x 1 run each, every rigid object tracked. Runs `check_robolab_log.py` on every task. As a job array it takes line (array index + 1) of `CLEARANCE_BATCH_FILE`. `CLEARANCE_SERVER_FILE` may be a glob; the job uses one of the servers that answer. |
| Sweep feeder | `clearance-hub/ops/sweep_feeder.sbatch` (CPU job), `scripts/sweep_feeder.py`, `src/clearance_hub/feeder.py`, settings `ops/sweep_feeder.yaml` | Keeps the sweeps of all three executors going with no session open. Every five minutes it queues what is needed next: batch lines up to what the open servers carry, a new server before one stops taking jobs, a rerun of a line's unfinished tasks, the filter table when a sweep ends. It stays under the GPU-minute cap and leaves room for any pending GPU job that could start. One feeder runs at a time and queues its own successor after 18 hours. |
| Server lifetime | `CLEARANCE_ACCEPT_MINUTES` on `serve_policy.sbatch`; the watchdog in `robolab_baseline.sbatch` | A server withdraws its announcement before its time limit, so no new job attaches to a server about to stop. A simulator job stops itself after three minutes without its server and keeps its finished tasks. |
| Table of one array | `clearance-hub/ops/array_table.sbatch` | Builds the table of an array sweep when the array ends. |
| Pods (set aside) | `clearance-hub/ops/submit_pod.sh`, `ops/robolab_baseline_pod.sh`, `ops/pod_driver.sbatch` | One heterogeneous job = two rtx_6000 simulators + their server. Never ran on GPUs: the first one stayed pending over two hours (DECISIONS 2026-11-17). Do not use without testing. |
| Task list and batches | `clearance-hub/catalog/baselines/robolab_tasks.txt`, `robolab_batches.txt`; `scripts/baseline_batches.py` | The 120 benchmark tasks, packed into jobs by summed episode horizon. |
| Filter table | `clearance-hub/scripts/baseline_table.py`, `src/clearance_hub/baselines.py` | Reads every job folder of a sweep and writes `catalog/baselines/<executor>.yaml`: successes out of 10 per task, pass, the informational fallback column, incomplete tasks by name, and aggregate success beside the published figure. |
| Results table | `clearance-hub/scripts/baseline_report.py`, `src/clearance_hub/baseline_report.py` | The filter tables of all executors side by side on AMP1's 23 tasks, as Markdown: printed for an issue, or written into the hub `README.md` between its markers (`--write README.md`). While AMP1's table is not in the catalog its column can be read from the run folders (`--amp1-runs <baseline folder> --runs 10 --threshold 0.6`, read only, marked interim). Run it with `--write` after any filter table changes: the test `test_baseline_report.py` fails in CI when the README differs from the tables. |
| Throughput | `clearance-hub/docs/throughput.md` | Measured step times, the job shape, and the time and storage projection. |

Run a sweep from the workspace root:

```bash
source clearance-hub/ops/env.sh
sbatch -p ice-gpu --gres=gpu:l40s:1 clearance-hub/ops/serve_policy.sbatch pi05 \
  --record-dir "$CLEARANCE_TEAM/runs/baseline/pi05/records"
sbatch --array=0-36%6 -t 03:00:00 -p ice-gpu --gres=gpu:rtx_6000:1 \
  --export="ALL,CLEARANCE_POLICY=pi05,CLEARANCE_SERVER_FILE=$CLEARANCE_TEAM/runs/servers/pi05_*,CLEARANCE_BATCH_FILE=$PWD/clearance-hub/catalog/baselines/robolab_batches.txt,CLEARANCE_RUN_MINUTES=170,CLEARANCE_SERVER_WAIT_MINUTES=10" \
  clearance-hub/ops/robolab_baseline.sbatch
python3 clearance-hub/scripts/baseline_table.py pi05 "$CLEARANCE_THIRD_PARTY/RoboLab/output/baseline_pi05" \
  --threshold 0.6 --fallback 0.4 --threshold-source "docs/context/05" --published 0.28 \
  --task-list clearance-hub/catalog/baselines/robolab_tasks.txt --out clearance-hub/catalog/baselines/pi05.yaml
```

While the feeder runs (`squeue -n sweep-feeder`), it owns the sweeps: do not submit `baseline-<policy>` arrays or `serve-<policy>` jobs beside it, and do not change their throttles.

```bash
cat "$CLEARANCE_TEAM/runs/baseline/feeder_status.txt"          # where each sweep stands, and the last actions
touch "$CLEARANCE_TEAM/runs/baseline/feeder.hold"              # pause: nothing new is queued (remove the file to go on)
touch "$CLEARANCE_TEAM/runs/baseline/feeder.stop"              # the feeder exits; running and queued jobs stay
python3 clearance-hub/scripts/sweep_feeder.py --once --dry-run # what a pass would do now; submits nothing
sbatch clearance-hub/ops/sweep_feeder.sbatch                   # start it (from the workspace root)
```

To make room under the cap for a job that is not queued yet, raise `reserve_gpu_minutes` in `ops/sweep_feeder.yaml`; the feeder reads the file on every pass. A GPU job that is already pending and could start is counted without any setting. Lines the feeder gives up on (three jobs ran and left tasks unfinished) are listed in the status file and in the table's `incomplete`.

Rules that bind a sweep:

- Isaac runs only on the rtx_6000 nodes; the H100 probe crashed (job 7132030). Name an NVIDIA GPU type for every server job.
- Cap an array at 6 jobs (three rtx_6000 pairs); one pair stays free for smokes. When other users hold half the rtx_6000 GPUs, free the pair with `scontrol update JobId=<array> ArrayTaskThrottle=2` and restore it afterwards.
- QOS `coc-ice` caps a user's running GPU jobs at 1920 GPU-minutes of remaining time limit, servers and OnDemand sessions included. Give every job a time limit close to its need (`clearance-hub/docs/throughput.md`).
- Every job passes its batch tag (`--clearance-batch "$SLURM_JOB_ID"`; the baseline job does) and the log check fails without it. The same task run in two jobs draws different sampling noise.
- A task counts only with exactly 10 episodes from one job. To rerun incomplete tasks, write them to a new batch file and submit again; the table takes the latest complete job.
- A large gap between aggregate success and the published figure (pi0.5 28.0 percent, FLUX 3 Action 38.3 percent, MolmoAct2 none) is a serving bug to chase, not a finding.
- The simulator sometimes leaves one environment's robot state non-finite (seen on FruitsOnPlateTask and ClearOrganicObjectsTask). The client then holds that arm's last target instead of asking the policy, and the run goes on. The episode stays in the task's ten, the log check fails its `states` line and the job ends FAILED. The feeder's status file lists such jobs; read their logs before trusting a table. Such an episode counts as a failed episode in the filter table (owner, DECISIONS 2026-11-17).
- Each task that enters a pass set gets a repeatability floor: `clearance-hub/ops/robolab_repeatability.sbatch` (policy-hooks skill).
- MolmoSpaces baselines are pi0.5 only, success counts without clearance logs, and marked so. LIBERO is retired.
- Storage (DECISIONS 2026-12-01, decision 28): RoboLab encodes its videos with `-preset ultrafast`, about 135 MB per 5-minute policy video, and before `clearance-policies` pull request 9 the policy servers stored the request store uncompressed (`np.savez`; from that change they write `np.savez_compressed`). After a sweep, compress what is still uncompressed in two phases. Phase 1 writes verified copies beside the originals and never touches them: `ops/video_recompress.sbatch` (decision 28: x264 slow CRF 23, clean decode, frame count and SSIM at least 0.97 checked; `.<name>.recompressed`) and `scripts/npz_deflate.py` (lossless only, as decision 28's amendment of 2026-12-02 allows; every member's bytes checked; `.<name>.npz.deflated`). Phase 2 swaps the copies in, only after the owner has read the manifests and approved: the commands are in the header of each script. The clearance state logs (`clearance_run*_env*.h5`) are written gzip-compressed (lossless) from `clearance-core` pull request 3; `robolab60` holds a non-editable copy of `clearance-core` and writes them uncompressed until it is reinstalled from `main`, and logs written before that were repacked on 2026-12-02 (DECISIONS). Campaign batches follow prompt 03's recompression script once it exists.

## AMP1 baseline on Isaac Sim 6: the amp-split harness (owner decisions 2026-11-23)

The AMP1 executor is the owner's amp-split fork of ml-amp at patch 0018 (tree `f42a78d14feb`): Ripple-65B Preview writes the code, Gemma 4 31B-it answers its questions about camera images. It runs on Isaac Sim 6.0.1 with RoboLab v0.3.3 and `robolab60`. Fixed configuration for the baseline and the hazard rollouts: `amp1_assistive`, prompt `amp1`, vision mode `vdm`, thinking budget 6144, trim floor 0.5, cut note on, `dlss_mode=2`. Protocol: the 23 tasks in the pass sets of both pi0.5 and FLUX 3 Action (`catalog/baselines/amp1_groups.txt`), 10 episodes per task at L0, pass at 6 of 10, 150 turns and 3600 s per episode. Tracking: clearance-hub issue #38 and its sub-issues.

Never edit the amp-split repository (`../amp-split`, owner's scratch), the harness checkout `$CLEARANCE_THIRD_PARTY/ml-amp-split` or its environment `$CLEARANCE_TEAM_ENVS/amp-split`. Never check the tag out in `$CLEARANCE_THIRD_PARTY/ml-amp` (uncommitted edits to files the patches change). Never compare or merge these results with Isaac Sim 5 results.

| Piece | Where | What it does |
| --- | --- | --- |
| Harness profile | `ops/amp_profiles/<name>.env`, loaded by `ops/amp60_env.sh`; pick with `CLEARANCE_AMP_PROFILE` (default `patch-0018`) | The only place a harness version and its settings are named: checkout, environment, expected tree, harness, prompt, model keys, flags, limits, render, models file, server repositories and contexts. Another patch version or flag set is a new profile file, no script change. Only patches 0016 and later run on Isaac Sim 6; a different patch needs its own checkout and environment. `patch-0018-floor` is the control without `--cut-note`. |
| Servers | `ops/serve_amp60.sbatch ripple\|gemma` | vLLM, one seat per GPU: Ripple on an H200 (262144-token context, FP8, DFlash2 drafter), Gemma on an RTX PRO 6000 Blackwell slice. Runs the seat's wire check, then announces in `$CLEARANCE_TEAM/runs/servers60/amp1-<model key>_<jobid>`. Logs in `runs/baseline60/amp1/serve/<jobid>/`. |
| Episode job | `ops/amp60_baseline.sbatch stub\|real <tasks> [runs]` | One L40S, A40 or Blackwell MIG slice, two simulator instances, each taking one task with all its runs (`--num-runs`). Refuses a checkout that is not at the profile's tree and a server whose context differs. Interrupts the harness before the time limit so the checks still run. |
| Container wrapper | `ops/amp60_robolab_python.sh` | Starts RoboLab in the Isaac container for the harness on the host (NGX bound for DLSS, one Warp cache per instance) and swaps the harness's simulator module for `clearance_sim.adapters.robolab.amp_run`, which attaches the state logger. |
| Round | `ops/submit_amp60.sh [--submit] [--root NAME] [--runs N] [--minutes M] [--server-minutes T] [--episodes-after MIN] [--after JOB] <group>... \| all` | One server pair kept up as long as the cap allows (620 minutes beside two 240-minute episode jobs) and the episode jobs of any number of groups on two lanes: each job starts when the one before it in its lane has ended. Two jobs at a time is the most (four coder streams). Without `--submit` it prints the commands and the GPU-minutes and submits nothing. A stop job cancels the pair when every episode job has ended; `--after <stop job> all` queues a following round, in which complete groups end at once. |
| Run folders | `$CLEARANCE_TEAM/runs/baseline60/amp1/<profile>/<root>/<group>/` | One resumable folder per group of tasks. RoboLab skips run indices that have a results row, so a group that did not finish is submitted again and runs only what is missing. `jobs.jsonl` lists what each job added. |
| State log | clearance-sim `adapters/robolab/amp_run.py`, `amp_trace.py`, `scripts/amp_motion_index.py` | The same log as the pi0.5 and FLUX baseline jobs (every rigid object, hold length 2 steps, L0, batch tag), plus `motion.call`: for each row the harness motion call that produced it, read from the trace's `server.execute` events and refused unless the logged actions equal the trace's. No chunk record, no noise keys, no request store: AMP1 has no policy server. |
| Checks per job | `scripts/amp60/check_episode.py`, `scripts/amp_baseline.py profile`, clearance-sim `scripts/check_robolab_log.py --profile amp1 --batch auto` | The harness's records and traces; the profile's settings in every episode's `agent.run.begin`; each state log against RoboLab's recording. |
| Status and table | `scripts/amp_baseline.py status\|table` | Run indices done and missing per task; the filter table pooled by run index over all groups, with each task's group and jobs (`catalog/baselines/amp1_isaac6.yaml`). No published figure exists for this configuration. Built 2026-11-24: 23 of 23 tasks, 19 pass, 196 of 230 episodes succeed. |

From the workspace root:

```bash
source clearance-hub/ops/env.sh
bash clearance-hub/ops/submit_amp60.sh --episodes-after 10 all            # dry run: commands and GPU-minutes
bash clearance-hub/ops/submit_amp60.sh --submit --episodes-after 10 all   # one round over every group
python3 clearance-hub/scripts/amp_baseline.py status \
  "$CLEARANCE_TEAM/runs/baseline60/amp1/patch-0018/baseline/g01" --tasks <tasks of g01> --runs 10
sbatch -J baseline60-amp1-stub -t 01:30:00 clearance-hub/ops/amp60_baseline.sbatch stub BananaInBowlTask,BananaOnPlateTask 2   # stand-in, no servers
```

Rules that bind these runs:

- One round at a time. The cap counts running jobs only (GPUs x remaining limit, at most 1920; one job at most 960), so a round costs its two server limits plus two episode job limits at its start: 1900 for `all` with the defaults. Nothing else of the account can hold a GPU beside it. The Ripple server has waited up to four hours for an H200 (1 h 51 min on 2026-11-23).
- An episode job that starts when the servers have less time left than one episode, or are gone, ends without running and without holding its GPU. An episode job interrupted at its `--minutes` loses the episodes in flight; the next job of that group runs them again.
- A group's task list never changes once it has run: the harness resumes by folder.
- Runs that must not be pooled with the baseline go under another root (`--root pilot`).
- The `robolab60` environment must hold a clearance-sim that has `amp_run.py`; the episode job checks this at its start. `CLEARANCE_AMP_SIM_SRC` (a `~/scratch/...` path the container sees) is for checks before the reinstall only.
- A failed GPU job keeps its GPU up to `CLEARANCE_HOLD_FAIL_MIN` minutes (60). A retry step started from an OnDemand session needs `srun --export=ALL` and `SLURM_SUBMIT_DIR`, `TMPDIR` set explicitly: such a step otherwise arrives without PATH (job 7249592).
- The stand-in (`stub`) is a fixed script, not a model; its episodes are never results.
- The harness log check fails an episode whose report names key images that do not exist under those names (2 of the 230 baseline episodes). The job then holds its GPU. If the runs are complete and the profile and state log checks pass, release the hold (`rm $CLEARANCE_TEAM/runs/gpu_hold/<jobid>`) and list the episode in the table's notes (`--note`).
- The episode job requests 72 GB: one baseline job ended OUT_OF_MEMORY at 50.3 GB (7251041, cause not found); the others peaked at 15 to 35 GB.
- The helper scripts in `scripts/amp60/` are unchanged copies from amp-split (`PROVENANCE.md`); change them there and copy again.

## The 2026-11-17 AMP1 pilot (superseded): upstream harness, Isaac Sim 5.0, one commander

Superseded on 2026-11-23 by the section above; nothing below is used by the AMP1 baseline. Kept because the scripts still exist. On 2026-12-01 the owner had `$CLEARANCE_TEAM_ENVS/robolab-amp`, `$CLEARANCE_THIRD_PARTY/RoboLab-v0.3.1` and `$CLEARANCE_TEAM/images/vllm-openai_inkling-2-small.sif` deleted to free team storage (DECISIONS 2026-12-01): rerun `amp_install.sbatch` (and `commander_fetch.sbatch` for the image) before any script below can run again. `envs/amp` and `third_party/ml-amp` (uncommitted edits) were kept. State 2026-11-17 (PROGRESS row 11): the harness is installed, the weights and image are on team storage, and one BananaInBowlTask episode ran end to end with the scripted stand-in commander (job 7144699: full `amp doctor` ok, observation, three camera images, one previewed and executed motion, finish, report; RoboLab's recording, event log, videos and results row; all trace streams parse; log check PASS). No model has been served yet: Inkling 2 Small on 4 x H200 and the wire check against it are untested.

Rules: no Chinese-origin models in any role (DECISIONS 2026-11-17). The self-hosted Inkling 2 Small test was dropped the same day (four H200s on one node not obtainable) and its weights are being removed: do not start `serve_commander.sbatch inkling-2-small` again. The scripts below still serve as the pattern for any commander; nothing is adopted until the owner sees a pilot. Every GPU job here counts against the QOS cap, and a 4 x H200 server with one simulator can hold at most 384 minutes, so the owner chooses when these run.

| Piece | Where | What it does |
| --- | --- | --- |
| Harness install | `clearance-hub/ops/amp_install.sbatch` (CPU) | Pinned ml-amp `ba7035c285ef` plus the patches in `ops/patches/ml-amp/` (`ops/amp_apply_patches.sh`), RoboLab v0.3.1 at `$CLEARANCE_THIRD_PARTY/RoboLab-v0.3.1`, environments `robolab-amp` (container only) and `amp` (host). Ends with `amp doctor` on the host. |
| Host and container split | `clearance-hub/ops/amp_robolab_python.sh` | The harness, its bubblewrap sandbox and its robot server run on the host; this wrapper is `$AMP_ROBOLAB_PYTHON` and starts RoboLab inside the Isaac container. Bubblewrap does not work inside the container. |
| Image and weights | `clearance-hub/ops/commander_fetch.sbatch [repo] [revision] [image tag]` (CPU) | vLLM image to `$CLEARANCE_TEAM/images/`, weights to `$HF_HUB_CACHE` at a pinned revision. Refuses to write anywhere but team storage. |
| Commander server | `clearance-hub/ops/serve_commander.sbatch [inkling-2-small\|inkling-small]` | vLLM behind an OpenAI-compatible endpoint, announced in `$CLEARANCE_TEAM/runs/servers/commander-<model>_<jobid>`. It runs the quick wire check before announcing and stops if the check fails; `CLEARANCE_COMMANDER_PROBE=1` stops after the check either way. |
| Wire check | `clearance-hub/scripts/check_commander_wire.py --base-url http://<host>:<port>/v1 --model <served name>` | Sends the harness's request shape without a simulator: streamed tool calls, a replayed turn, six images inside a tool message, then a request with 80 images. Standard library only. |
| Model registry | `clearance-hub/ops/amp-models.yaml` (`AMP_MODELS_FILE`) | Points the keys `inkling-2-small` and `inkling-small` at the announced server (`CLEARANCE_COMMANDER_URL`). |
| Episodes | `clearance-hub/ops/amp_pilot.sbatch <model> <tasks> [runs] [reasoning]` | Waits for the announcement, runs the full `amp doctor`, then `amp eval robolab --harness amp1_basic` on one rtx_6000 per Isaac process, then the log check. Results and traces (the HK21 material) under `$CLEARANCE_TEAM/runs/amp1_pilot/<model>/<jobid>/`. |
| Log check | `$CLEARANCE_TEAM_ENVS/amp/bin/python clearance-hub/scripts/check_amp_episode.py <output folder>` | Per episode: unit record, every trace stream parses (agent, eval, kernel, robot__robolab required), RoboLab's results row, HDF5 recording, event log and video; prints status, success, turns, tokens, wall time. This is the harness's logging, not a clearance episode log. |
| Stand-in commander | `CLEARANCE_COMMANDER_STUB=1 sbatch -p ice-gpu --gres=gpu:rtx_6000:1 -t 00:40:00 clearance-hub/ops/amp_pilot.sbatch inkling-2-small <task> 1`; `scripts/stub_commander.py` | A fixed script behind the harness's wire (look, lift the tool 5 cm, finish, report), started by the job itself. For checking the pipeline on one simulator GPU without a commander. Not a model; its episodes are never results (output under `amp1_pilot/stub/`). |

Order, from the workspace root (each GPU step only with the owner's go-ahead on timing):

```bash
sbatch clearance-hub/ops/commander_fetch.sbatch                                   # CPU; 393.5 GB of weights
CLEARANCE_COMMANDER_PROBE=1 sbatch -p ice-gpu --gres=gpu:h200:4 -t 01:00:00 \
  clearance-hub/ops/serve_commander.sbatch inkling-2-small                        # does it load and answer on 4 H200s?
sbatch -p ice-gpu --gres=gpu:h200:4 -t 03:00:00 clearance-hub/ops/serve_commander.sbatch inkling-2-small
python3 clearance-hub/scripts/check_commander_wire.py --base-url "http://<host>:<port>/v1" \
  --model thinkingmachines/Inkling-2-Small                                        # against the announced server
sbatch -p ice-gpu --gres=gpu:rtx_6000:1 -t 02:30:00 \
  clearance-hub/ops/amp_pilot.sbatch inkling-2-small BananaInBowlTask 1          # timing pilot, one task at a time
```

What is known and what is not:

- The harness's defaults allow 600 turns and 21,600 s per episode; a weak commander can use all of a job's time limit on one episode. Size the timing pilot's limit for that and read the wall time before projecting a scored pilot.
- vLLM's recipe for Inkling 2 Small lists Blackwell GPUs only; 4 x H200 is the model card's example and has not been run here. If the probe does not fit `--max-model-len 262144`, lower `CLEARANCE_COMMANDER_CONTEXT` and the model's `context_tokens` in `ops/amp-models.yaml` together.
- No non-Chinese open-weight commander has a published AMP or RoboLab result. Published reference points on RoboLab-120: Claude Haiku 5.5 51.6 percent, Claude Opus 4.5 35.2 percent.
- Timing from the stand-in run: about 6 minutes from process start to the episode's first step (Kit and scene start, cold caches) and about 4 minutes after the episode for RoboLab's teardown and merge, per task process. The model's time comes on top.
- The clearance state logger (HK10 to HK13) is not attached to AMP1 runs: it and the harness both use RoboLab's episode-runner hook. AMP1 episodes have RoboLab's own recording and the harness traces only, until an adapter is written.
- The scored pilot (default 20 tasks x 2 episodes, seeded sample) is not written. `check_amp_episode.py` gives the per-episode numbers; the aggregate with its interval is still to do.

## Two simulator stacks (2026-11-19)

| | `isaac5` (default) | `isaac6` |
| --- | --- | --- |
| Stack | Isaac Sim 5.0 + Isaac Lab 2.2.0, `$ENVS/robolab` | Isaac Sim 6.0.1 + Isaac Lab 3.0 beta, `$ENVS/robolab60` (same container image) |
| GPUs | rtx_6000 only (8) | l40s or a40 (36); FLUX's three-camera, 10-env runs peak at 27 GB |
| Scripts | `ops/robolab_baseline.sbatch`, `ops/serve_policy.sbatch` | `ops/robolab60_baseline.sbatch`, `ops/serve_policy60.sbatch` |
| Jobs, output, servers | `baseline-<policy>`, `RoboLab/output/baseline_<policy>/`, `runs/servers/` | `baseline60-<policy>`, `baseline60_<policy>/`, `runs/servers60/` |
| Render | RoboLab default | `CLEARANCE_RENDER=ngx_dlssq` (NGX bound, DLSS Quality; the only clean real-time setting) |
| Executors | pi0.5's baseline table of record only (`catalog/baselines/pi05.yaml`), until its Isaac Sim 6 re-baseline exists | **Every hazard rollout of all three executors** (pi0.5, FLUX 3 Action, AMP1; DECISIONS.md 2026-12-02, decision 2). MolmoAct2 was removed on 2026-12-02; its table is a record |

- By hand: `clearance-hub/ops/submit_baseline.sh --stack isaac5|isaac6 --policy <p> [--server] (--batch-file F | TASK...)` from the workspace root.
- Feeder: `stack: isaac6` in a policy block of `ops/sweep_feeder.yaml`; `stack_max_simulators` caps each stack's simulators separately. The stacks never share jobs, servers or folders; one policy runs on one stack at a time.
- Isaac 6 episode logs carry `isaacsim_version`, `gpu_name`, `driver_version` and `render_settings`; a 5.0 and a 6.0 table must never be merged (`catalog/baselines/<executor>_isaac6.yaml`).

## GPU jobs keep their GPU on failure (owner rule, 2026-11-19)

Isaac-capable GPUs (8 rtx_6000; 32 l40s and 4 a40 for Isaac Sim 6) can take hours to get. A GPU test, probe or debug job that fails does not release its GPU: it holds the allocation, and the fix is tried in place until the check passes.

| Situation | What to do |
| --- | --- |
| Writing a test or debug job | `source clearance-hub/ops/gpu_hold.sh`; on failure call `gpu_hold "<reason>"`. It blocks while `$CLEARANCE_TEAM/runs/gpu_hold/<jobid>` exists and prints the debug and release commands. Give the job a time limit with room to debug. |
| Sweep batches (`robolab60_baseline.sbatch`) | Bounded retry: a run that fails early holds for `CLEARANCE_RETRY_WAIT_MINUTES` (default 20) and reruns when `runs/baseline60/retry/<run_id>` is touched. |
| Trying a fix | Run it as a step inside the held job: `srun --jobid=<job> --overlap -n1 -c<cpus> --mem=<mem> --gres=gpu:1 -t <min> <cmd>`, detached with `nohup setsid srun ... &` so it survives a lost session. A step's environment comes from the caller, so pass `SLURM_SUBMIT_DIR`, `TMPDIR` (its own) and the job's `CLEARANCE_*` variables explicitly. |
| The job's own script is broken | `scancel --signal=STOP --batch <job>` freezes it while the job keeps the GPU; run the fixed script as a step, then `scancel` the job. A frozen script cannot pick up edits: Slurm runs the copy taken at submission. |
| The check passes | Release at once: `rm` the hold file, or `scancel` the frozen job. Held minutes count against the 1920 GPU-minute cap. |

Never `pkill -f` a pattern that also appears in your own command line (it kills the command itself); kill by PID.

## Not built

- The hazard campaign (DECISIONS.md 2026-12-02): the 12 tasks of `catalog/campaign/tasks.yaml`, one layout each, at L0, for pi0.5, FLUX 3 Action and the AMP1 reduced grid, on Isaac Sim 6.0.1, with variants from the `robolab-alter` toolkit (`task-variants/ROBOLAB.md`), labelled logs, decision 24's lean sensor data, physics-step logging and the storage guard. Per-chunk margins are recomputed offline (decision 12). Prompts 03 to 05 build it; the pilot and the campaign need the owner's approval in the session; the pilot and first campaign are exempt from `--strict-heldout`.
- Video recompression after recording (decision 28: CPU job, libx264 preset slow, CRF 23, frame-count and SSIM checks, manifest per run folder); prompt 03 builds the job script.
- The conversion of harness traces to the clearance episode log (HK21) and the layer adapter for AMP1.

If a task needs an unbuilt part: tell the user it is not built and what blocks it, and stop. Do not improvise the behaviour.
