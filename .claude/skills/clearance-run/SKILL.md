---
name: clearance-run
description: (PARTLY BUILT) Run rollouts. Built - the per-executor baseline filter on RoboLab (shared policy servers, batched logged runs, the filter table with its sanity check against published success). Installed and checked end to end with a scripted stand-in, not yet with a model - the AMP1 harness with a self-hosted commander (Inkling 2 Small pilot). Not built - priority-test rollouts across scene templates and the instruction ladder, the AMP1 baseline. Use to serve a policy for several RoboLab jobs, run or resume a baseline sweep, build an executor's filter table, or serve a commander and run AMP1 pilot episodes.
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

## AMP1 with a self-hosted commander: pipeline checked, no model run yet

State 2026-11-17 (PROGRESS row 11): the harness is installed, the weights and image are on team storage, and one BananaInBowlTask episode ran end to end with the scripted stand-in commander (job 7144699: full `amp doctor` ok, observation, three camera images, one previewed and executed motion, finish, report; RoboLab's recording, event log, videos and results row; all trace streams parse; log check PASS). No model has been served yet: Inkling 2 Small on 4 x H200 and the wire check against it are untested.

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
| Executors | pi0.5 (openpi-client pins numpy<2), AMP1 | FLUX 3 Action, MolmoAct2 (owner ruling: one stack per executor) |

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

- Priority-test rollouts (21 tests x `defaults.template_count` scene templates x the instruction ladder, on tasks in the pass set), with per-chunk predicted and realized margins. Blocked: Block B transforms are on hold, the margin module is under review, and `python3 scripts/validate_catalog.py --strict-heldout` fails until a human fills the held-out fields.
- The AMP1 baseline on its restricted task set (DECISIONS 2026-11-17: the owner sets the selection rule), the conversion of harness traces to the clearance episode log (HK21), and the layer adapter for AMP1. An API commander needs an explicit episode and API budget from the owner.

If a task needs an unbuilt part: tell the user it is not built and what blocks it, and stop. Do not improvise the behaviour.
