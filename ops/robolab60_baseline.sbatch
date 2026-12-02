#!/usr/bin/env bash
#SBATCH -J baseline60
#SBATCH -p ice-gpu,ice-bw-gpu --gres=gpu:1 --constraint=gpu-l40s|gpu-a40|gpu-rtxpro-blackwell
#SBATCH -N 1 --cpus-per-task=6 --mem=64G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Isaac Sim 6.0.1 counterpart of ops/robolab_baseline.sbatch: baseline episodes of one executor on
# a batch of RoboLab tasks in one Isaac process, clearance logging on, against a server from
# ops/serve_policy60.sbatch. Runs on the 48 GB L40S and A40 nodes and on the Blackwell MIG 2g.48gb
# slices of ice-bw-gpu ($ENVS/robolab60, Isaac Lab 3.0 beta; closed-loop MolmoAct2 and FLUX runs
# passed on a slice 2026-11-19, holder job 7180466). On a slice, nvidia-smi's memory figures are
# the physical GPU's, which a neighbouring slice shares.
#   sbatch [--array=0-N%M] -t <limit> --export=ALL,CLEARANCE_POLICY=flux3,\
#     CLEARANCE_SERVER_FILE='<runs/servers60/flux3_*>',CLEARANCE_BATCH_FILE=<batches.txt> \
#     <hub-isaac60>/ops/robolab60_baseline.sbatch [<task>...]
# Variables as in robolab_baseline.sbatch (CLEARANCE_POLICY, CLEARANCE_SERVER_FILE or
# CLEARANCE_SERVER, CLEARANCE_SERVER_WAIT_MINUTES, CLEARANCE_NUM_ENVS, CLEARANCE_VIDEO_MODE,
# CLEARANCE_RUN_MINUTES, CLEARANCE_BATCH_FILE), plus
#   CLEARANCE_RENDER   ngx_dlssq (default) | ngx | default. ngx binds the driver's
#                      libnvidia-ngx (Apptainer --nv leaves it out) so the RTX denoiser can run.
#   CLEARANCE_TASK_DIRS  extra task folders (absolute, space separated) searched besides
#                      RoboLab's benchmark/, e.g. a folder of generated variant tasks. RoboLab skips
#                      any path with a folder named "generated", so link the task files elsewhere.
#   CLEARANCE_OUTPUT_PREFIX  output folder prefix (default baseline60). Use another one for
#                      anything that is not a baseline run, so baseline tables never count it.
#   CLEARANCE_SIM_SOURCE  installed (default): the run imports clearance_sim and clearance_core as
#                      installed in the robolab60 environment (ops/robolab60_install_in_container.sh,
#                      recorded in $ENVS/robolab60/clearance-install.txt). checkout: it imports them
#                      from this workspace's checkouts (APPTAINERENV_PYTHONPATH), to check an unmerged
#                      fix before the environment is reinstalled; never for a baseline table.
# Generated variant tasks (CLEARANCE_TASK_DIRS) label their own episodes: the logger reads each task's
# test id, condition, level and spec hash from its compiled set's variants.json, and the log check
# below verifies the labels (check_robolab_log.py --task-dirs).
# Output: $EXT/RoboLab/output/baseline60_<policy>/<run_id>/ — never baseline_<policy>, so the
# Isaac 5 feeder and table builder do not count these runs. run.log lines carry epoch-second
# stamps for throughput; GPU memory is sampled every 5 s into gpu_memory.csv.
set -uo pipefail
sims="${CLEARANCE_SIMS_PER_GPU:-1}"
case "$sims" in 1|2) ;; *) echo "CLEARANCE_SIMS_PER_GPU must be 1 or 2" >&2; exit 64 ;; esac
tasks_a=(); tasks_b=()
if [ -n "${CLEARANCE_BATCH_FILE:-}" ] && [ -n "${SLURM_ARRAY_TASK_ID:-}" ]; then
  # shellcheck disable=SC2207
  if [ "$sims" = 2 ]; then  # array index i packs batch lines 2i and 2i+1
    tasks_a=($(sed -n "$((2 * SLURM_ARRAY_TASK_ID + 1))p" "$CLEARANCE_BATCH_FILE"))
    tasks_b=($(sed -n "$((2 * SLURM_ARRAY_TASK_ID + 2))p" "$CLEARANCE_BATCH_FILE"))
    tasks=("${tasks_a[@]}" "${tasks_b[@]}")
  else
    tasks=($(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "$CLEARANCE_BATCH_FILE"))
  fi
else
  tasks=("$@")
  if [ "$sims" = 2 ]; then
    half=$(( (${#tasks[@]} + 1) / 2 ))
    tasks_a=("${tasks[@]:0:half}"); tasks_b=("${tasks[@]:half}")
  fi
fi
[ ${#tasks[@]} -gt 0 ] || { echo "usage: robolab60_baseline.sbatch <task>...  (or CLEARANCE_BATCH_FILE with --array)" >&2; exit 64; }
if [ "$sims" = 2 ] && [ ${#tasks_b[@]} -eq 0 ]; then
  echo "CLEARANCE_SIMS_PER_GPU=2 needs two batch lines (or two or more tasks)" >&2; exit 64
fi
policy="${CLEARANCE_POLICY:-flux3}"
num_envs="${CLEARANCE_NUM_ENVS:-10}"
episodes=10
[ $((episodes % num_envs)) = 0 ] || { echo "CLEARANCE_NUM_ENVS=$num_envs does not divide $episodes" >&2; exit 64; }
num_runs=$((episodes / num_envs))
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
# The submitting user's workspace checkout. The robolab60 env's clearance packages are regular
# installs (ops/robolab60_install_in_container.sh), so the imported code is what was installed,
# recorded in $ENVS/robolab60/clearance-install.txt; keep this checkout on that commit so the
# scripts run here match what the env imports.
SIM60="${CLEARANCE_SIM60:-$CODE/clearance-sim}"

# Two simulators on this one GPU (Isaac 6.0 supports several Isaac Sim instances per machine):
# re-run this script once per half, pinned to half the CPUs, as CLEARANCE_SIMS_PER_GPU=1 with
# run ids <jobid>_a and <jobid>_b, which the feeder's result parser never counts (same pattern
# as the probe tags). Measured policy-free, two sims each run at 1.83x the solo step time and
# fit a 46 GB L40S together (34.7 GiB; docs/throughput.md, Isaac Sim 6 section), so packing
# pays only for a server-dominated executor (MolmoAct2: about 0.9 s inference against 0.3 s
# env step). Ask for twice the CPUs and memory when submitting with 2.
if [ "$sims" = 2 ]; then
  mapfile -t halves < <(python3 - <<'EOF'
cpus = []
with open("/proc/self/status") as f:
    for line in f:
        if line.startswith("Cpus_allowed_list"):
            for part in line.split()[1].split(","):
                a, _, b = part.partition("-")
                cpus += list(range(int(a), int(b or a) + 1))
half = len(cpus) // 2
print(",".join(map(str, cpus[:half])))
print(",".join(map(str, cpus[half:])))
EOF
)
  pack_id="${CLEARANCE_RUN_ID:-$SLURM_JOB_ID}"
  echo "packing 2 simulators: a=[${tasks_a[*]}] cpus ${halves[0]} | b=[${tasks_b[*]}] cpus ${halves[1]}"
  env -u CLEARANCE_BATCH_FILE CLEARANCE_SIMS_PER_GPU=1 CLEARANCE_RUN_ID="${pack_id}_a" \
    taskset -c "${halves[0]}" bash "$0" "${tasks_a[@]}" 2>&1 | sed -u 's/^/[a] /' & pa=$!
  env -u CLEARANCE_BATCH_FILE CLEARANCE_SIMS_PER_GPU=1 CLEARANCE_RUN_ID="${pack_id}_b" \
    taskset -c "${halves[1]}" bash "$0" "${tasks_b[@]}" 2>&1 | sed -u 's/^/[b] /' & pb=$!
  wait "$pa"; ra=$?; wait "$pb"; rb=$?
  echo "packed halves: a exit $ra, b exit $rb"
  if [ "$ra" = 0 ] && [ "$rb" = 0 ]; then echo "overall: PASS (packed)"; exit 0; fi
  echo "overall: FAIL (packed)"; exit 1
fi

pick_server() {
  local files live=() file h p
  # shellcheck disable=SC2206
  files=($CLEARANCE_SERVER_FILE)
  for file in "${files[@]}"; do
    [ -s "$file" ] || continue
    read -r h p _ < "$file"
    [[ "$p" =~ ^[0-9]+$ ]] || continue
    if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(5); sys.exit(s.connect_ex(('$h',$p)))"; then live+=("$h $p"); fi
  done
  [ ${#live[@]} -gt 0 ] || return 1
  read -r host port <<< "${live[$(( ${SLURM_ARRAY_TASK_ID:-0} % ${#live[@]} ))]}"
}
if [ -n "${CLEARANCE_SERVER_FILE:-}" ]; then
  for _ in $(seq 1 $(( ${CLEARANCE_SERVER_WAIT_MINUTES:-60} * 6 ))); do pick_server && break; sleep 10; done
  [ -n "${host:-}" ] || { echo "no server answering among $CLEARANCE_SERVER_FILE"; exit 1; }
elif [ -n "${CLEARANCE_SERVER:-}" ]; then
  host="${CLEARANCE_SERVER%:*}"; port="${CLEARANCE_SERVER##*:}"
else
  echo "set CLEARANCE_SERVER_FILE or CLEARANCE_SERVER (start one with ops/serve_policy60.sbatch)" >&2; exit 64
fi

# The folder is named by the job's own id (JobIDRaw, also for an array element), as in
# robolab_baseline.sbatch: the sweep feeder finds results by that id (feeder.parse_sacct).
run_id="${CLEARANCE_RUN_ID:-$SLURM_JOB_ID}"
folder="${CLEARANCE_OUTPUT_PREFIX:-baseline60}_${policy}/${run_id}"
task_dir_args=()
# shellcheck disable=SC2206
[ -n "${CLEARANCE_TASK_DIRS:-}" ] && task_dir_args=(--task-dirs benchmark $CLEARANCE_TASK_DIRS)
out="$EXT/RoboLab/output/$folder"
export ISAAC_EXEC_PWD="$EXT/RoboLab"
# The container starts with --cleanenv, so the device is named explicitly. On a whole GPU that is
# index 0. On a Blackwell MIG slice (ice-bw-gpu) it must be the slice's MIG UUID: Kit 110 matches
# the CUDA device to its Vulkan device by that UUID (mig60_probe job 7173570), and index 0 is not
# guaranteed to be this job's slice. Slurm puts the UUID in CUDA_VISIBLE_DEVICES; nvidia-smi -L,
# which lists only this job's slice, is the fallback.
mig_uuid=""
case "${CUDA_VISIBLE_DEVICES:-}" in MIG-*) mig_uuid="${CUDA_VISIBLE_DEVICES%%,*}" ;; esac
[ -n "$mig_uuid" ] || mig_uuid=$(nvidia-smi -L 2>/dev/null | grep -oE "MIG-[0-9a-f-]+" | head -n 1 || true)
export APPTAINERENV_CUDA_VISIBLE_DEVICES="${mig_uuid:-0}"
dev="$ENVS/clearance-$USER/dev/bin/python"
case "${CLEARANCE_SIM_SOURCE:-installed}" in
  installed) ;;
  checkout)
    [ "${CLEARANCE_OUTPUT_PREFIX:-baseline60}" != baseline60 ] || { echo "CLEARANCE_SIM_SOURCE=checkout is not for baseline runs" >&2; exit 64; }
    export APPTAINERENV_PYTHONPATH="$SIM60/src:$CODE/clearance-core/src"
    echo "clearance_sim and clearance_core imported from the checkouts ($SIM60/src, $CODE/clearance-core/src)" ;;
  *) echo "CLEARANCE_SIM_SOURCE must be installed or checkout" >&2; exit 64 ;;
esac
drv=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1 | tr -d ' ')
run_envs=(); render_args=()
ngx_envs=("APPTAINER_BIND=/usr/lib64/libnvidia-ngx.so.$drv:/opt/nvextra/libnvidia-ngx.so.$drv,/usr/lib64/libnvidia-ngx.so.$drv:/opt/nvextra/libnvidia-ngx.so.1"
          "APPTAINERENV_LD_LIBRARY_PATH=/opt/nvextra")
case "${CLEARANCE_RENDER:-ngx_dlssq}" in
  # Render sweep 2026-11-19 (job 7166381, BananaInBowlTask, noise over shoulder / wrist; Isaac 5
  # default 1.0 / 1.4): default 8.6 / 23.6; NGX bound 1.09 / 2.86 with DLSS Performance forced
  # on (TAA cannot be pinned once NGX exists); NGX + DLSS Quality 1.02 / 2.79 at 0.18 s/step.
  ngx_dlssq) run_envs=("${ngx_envs[@]}"); render_args=(--clearance-render dlss_mode=2) ;;
  ngx) run_envs=("${ngx_envs[@]}") ;;
  default) ;;
  *) echo "CLEARANCE_RENDER must be ngx_dlssq, ngx or default" >&2; exit 64 ;;
esac
nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv
echo "RoboLab $(git -C "$EXT/RoboLab" rev-parse HEAD), clearance-sim $(git -C "$SIM60" rev-parse HEAD 2>/dev/null), env robolab60"
echo "policy $policy at $host:$port, ${#tasks[@]} task(s): ${tasks[*]}, $num_envs envs x $num_runs run(s), render ${CLEARANCE_RENDER:-ngx_dlssq}"

# Hold-and-retry: a run that fails before finishing its tasks (an Isaac 6 compatibility bug, a missing
# package) keeps this GPU for CLEARANCE_RETRY_WAIT_MINUTES (default 20; 0 = off) waiting for the
# signal file below; touching it reruns on the same GPU with whatever code is on disk by then.
retry_wait="${CLEARANCE_RETRY_WAIT_MINUTES:-20}"
signal="$TEAM/runs/baseline60/retry/${run_id}"
do_run() {
  mkdir -p "$out"
  nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader,nounits -l 5 > "$out/gpu_memory.csv" &
  smi=$!
  started=$SECONDS
  ( env "${run_envs[@]}" timeout "${CLEARANCE_RUN_MINUTES:-170}m" "$CODE/setup/isaac_exec.sh" "$ENVS/robolab60/bin/python" \
      "$SIM60/scripts/robolab_logged_run.py" \
      --policy "$policy" --headless --task "${tasks[@]}" "${task_dir_args[@]}" --num-envs "$num_envs" --num-runs "$num_runs" \
      --remote-host "$host" --remote-port "$port" --output-folder-name "$folder" \
      --video-mode "${CLEARANCE_VIDEO_MODE:-all}" "${render_args[@]}" \
      --clearance-track auto --clearance-instr-level L0 --clearance-batch "$run_id" \
      --clearance-hold-steps 2 \
      --clearance-hold-steps-source "spec 8.1: worst value held for at least two consecutive control steps" 2>&1
    echo "__exit $?" ) | python3 -u -c 'import sys, time
for line in sys.stdin: sys.stdout.write("%d %s" % (time.time(), line))' > "$out/run.log" &
  run=$!
  (
    misses=0
    while kill -0 "$run" 2>/dev/null; do
      sleep 60
      if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(10); sys.exit(s.connect_ex(('$host',$port)))"; then misses=0; else misses=$((misses + 1)); fi
      if [ "$misses" -ge 3 ]; then
        echo "policy server $host:$port unreachable for 3 minutes; stopping the run"
        pkill -TERM -f "output-folder-name $folder" 2>/dev/null; sleep 120; pkill -KILL -f "output-folder-name $folder" 2>/dev/null
        break
      fi
    done
  ) &
  watchdog=$!
  wait "$run"
  kill "$watchdog" "$smi" 2>/dev/null
  rc_run=$(sed -n 's/^[0-9]* __exit \([0-9]*\)$/\1/p' "$out/run.log" | tail -n 1); rc_run=${rc_run:-1}
  elapsed=$((SECONDS - started))
  grep -E "\[clearance\]|Traceback|Running .*Task" "$out/run.log" | cut -c1-200 | tail -n 20
  echo "run exit $rc_run in ${elapsed}s (log: $out/run.log)"
  echo "PhysX memory/abort/corrupt lines: $(grep -c -E 'PxgCudaDeviceMemoryAllocator|PhysX ABORT|Scene state is corrupted' "$out/run.log")"
  echo "peak GPU memory (MiB): $(cut -d, -f2 "$out/gpu_memory.csv" | sort -n | tail -n 1)"
}
attempt=1
while true; do
  do_run
  early=0
  grep -q "terminated with error" "$out/run.log" && early=1
  for task in "${tasks[@]}"; do [ -d "$out/$task" ] || early=1; done
  [ "$early" = 1 ] && [ "$retry_wait" -gt 0 ] && [ "$attempt" -lt 4 ] || break
  mkdir -p "$(dirname "$signal")"; rm -f "$signal"
  echo "RETRY-WAIT attempt $attempt failed early; holding this GPU ${retry_wait} min: touch $signal to rerun"
  waited=0
  while [ ! -e "$signal" ] && [ "$waited" -lt $((retry_wait * 60)) ]; do sleep 15; waited=$((waited + 15)); done
  [ -e "$signal" ] || { echo "RETRY-WAIT no signal in ${retry_wait} min; releasing the GPU"; break; }
  rm -f "$signal"; mv "$out" "${out}_failed${attempt}"; attempt=$((attempt + 1))
  echo "RETRY-RUN attempt $attempt on the same GPU"
done

failed=0
label_args=()
# shellcheck disable=SC2206
[ -n "${CLEARANCE_TASK_DIRS:-}" ] && label_args=(--task-dirs $CLEARANCE_TASK_DIRS)
for task in "${tasks[@]}"; do
  if [ ! -d "$out/$task" ]; then echo "MISSING $task: no output directory"; failed=$((failed + 1)); continue; fi
  for r in $(seq 0 $((num_runs - 1))); do
    "$dev" "$CODE/clearance-sim/scripts/check_robolab_log.py" "$out/$task" --run "$r" --batch "$run_id" "${label_args[@]}" | tail -n 1
    [ "${PIPESTATUS[0]}" = 0 ] || failed=$((failed + 1))
  done
done
python3 - "$out/episode_results.jsonl" <<'EOF'
import json, sys, collections
c = collections.defaultdict(lambda: [0, 0])
try:
    for line in open(sys.argv[1]):
        r = json.loads(line); k = r.get("env_name", "?"); c[k][1] += 1; c[k][0] += bool(r.get("success"))
except FileNotFoundError:
    pass
for k, (s, n) in c.items():
    print(f"success {k}: {s}/{n}")
EOF
echo "batch: ${#tasks[@]} task(s), ${elapsed}s, $(du -sm "$out" | cut -f1) MB, run exit $rc_run, $failed failed check group(s)"
if [ "$rc_run" = 0 ] && [ "$failed" = 0 ]; then echo "overall: PASS"; exit 0; fi
echo "overall: FAIL"
exit 1
