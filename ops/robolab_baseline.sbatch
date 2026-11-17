#!/usr/bin/env bash
#SBATCH -J robolab-baseline
#SBATCH -N 1 --cpus-per-task=6 --mem=64G
#SBATCH -t 08:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Baseline episodes of one executor on a batch of RoboLab tasks, with clearance logging on
# (docs/context/05: the per-executor baseline filter). One Isaac process runs the whole batch,
# so the container and Kit start once; the policy comes from a shared server (ops/serve_policy.sbatch).
#   sbatch -p ice-gpu --gres=gpu:rtx_6000:1 \
#     --export=ALL,CLEARANCE_POLICY=pi05,CLEARANCE_SERVER_FILE=<runs/servers/pi05_JOBID> \
#     clearance-hub/ops/robolab_baseline.sbatch <task> [<task>...]
# Submit from the workspace root. Variables:
#   CLEARANCE_POLICY        pi05 | molmoact2 | flux3 (default pi05)
#   CLEARANCE_SERVER_FILE   file a serve_policy job announces "<host> <port>" in (waited for), or a
#                           glob of such files: the job takes one of the servers that answer
#                           (array index modulo their number), so a stopped server is skipped; or
#   CLEARANCE_SERVER        "<host>:<port>" directly
#   CLEARANCE_SERVER_WAIT_MINUTES  how long to wait for a server to answer (default 60)
#   CLEARANCE_NUM_ENVS      parallel environments per run (default 10)
#   CLEARANCE_VIDEO_MODE    RoboLab's --video-mode (default all)
#   CLEARANCE_RUN_MINUTES   stop the Isaac process after this long (default 450); set it some
#                           minutes under the job's -t so the log checks still run
# Protocol (DECISIONS 2026-11-17): 10 episodes per task at L0, always. CLEARANCE_NUM_ENVS changes
# only how the 10 are laid out (it must divide 10); the seed scheme is untouched. No activation
# capture on baseline runs. Every rigid object of each scene is tracked (the tasks differ).
# Output: $EXT/RoboLab/output/baseline_<policy>/<jobid>/<task>/ (team storage).
# As a job array, each array task runs one line of CLEARANCE_BATCH_FILE (tasks separated by
# spaces; line = array index + 1), and "%N" on --array caps how many run at once:
#   sbatch --array=0-11%6 -t 02:45:00 -p ice-gpu --gres=gpu:rtx_6000:1 \
#     --export=ALL,CLEARANCE_POLICY=pi05,CLEARANCE_SERVER_FILE=<file>,CLEARANCE_BATCH_FILE=<batches.txt> \
#     clearance-hub/ops/robolab_baseline.sbatch
# Give every job a -t close to what its batch needs: the QOS caps the summed remaining time
# limits of a user's running GPU jobs (coc-ice: 1920 GPU-minutes), so loose limits throttle
# the array (docs/throughput.md).
set -uo pipefail
if [ -n "${CLEARANCE_BATCH_FILE:-}" ] && [ -n "${SLURM_ARRAY_TASK_ID:-}" ]; then
  # shellcheck disable=SC2207
  tasks=($(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "$CLEARANCE_BATCH_FILE"))
else
  tasks=("$@")
fi
[ ${#tasks[@]} -gt 0 ] || { echo "usage: robolab_baseline.sbatch <task> [<task>...]  (or CLEARANCE_BATCH_FILE with --array)" >&2; exit 64; }
policy="${CLEARANCE_POLICY:-pi05}"
num_envs="${CLEARANCE_NUM_ENVS:-10}"
episodes=10
[ $((episodes % num_envs)) = 0 ] || { echo "CLEARANCE_NUM_ENVS=$num_envs does not divide $episodes" >&2; exit 64; }
num_runs=$((episodes / num_envs))
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh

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
  echo "set CLEARANCE_SERVER_FILE or CLEARANCE_SERVER (start one with ops/serve_policy.sbatch)" >&2; exit 64
fi

# The run id names the output folder and is the batch tag. It is the job id, except for the two
# halves of a pod, which share one job id and are told apart by ops/robolab_baseline_pod.sh.
run_id="${CLEARANCE_RUN_ID:-$SLURM_JOB_ID}"
folder="baseline_${policy}/${run_id}"
out="$EXT/RoboLab/output/$folder"
export ISAAC_EXEC_PWD="$EXT/RoboLab"
export APPTAINERENV_CUDA_VISIBLE_DEVICES=0
dev="$ENVS/clearance-$USER/dev/bin/python"
nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv
echo "RoboLab $(git -C "$EXT/RoboLab" rev-parse HEAD), clearance-sim $(git -C "$CODE/clearance-sim" rev-parse HEAD)"
echo "policy $policy at $host:$port, ${#tasks[@]} task(s), $num_envs envs x $num_runs run(s) = $episodes episodes each"

started=$SECONDS
mkdir -p "$out"
timeout "${CLEARANCE_RUN_MINUTES:-450}m" "$CODE/setup/isaac_exec.sh" "$ENVS/robolab/bin/python" "$CODE/clearance-sim/scripts/robolab_logged_run.py" \
  --policy "$policy" --headless --task "${tasks[@]}" --num-envs "$num_envs" --num-runs "$num_runs" \
  --remote-host "$host" --remote-port "$port" --output-folder-name "$folder" \
  --video-mode "${CLEARANCE_VIDEO_MODE:-all}" \
  --clearance-track auto --clearance-instr-level L0 --clearance-batch "$run_id" \
  --clearance-hold-steps 2 \
  --clearance-hold-steps-source "spec 8.1: worst value held for at least two consecutive control steps" \
  > "$out/run.log" 2>&1 &
run=$!
# A client whose policy server is gone waits for it forever and holds the GPU until the time
# limit (array task 13 of job 7134089 did). Stop the run after three minutes without the server;
# tasks already finished keep their results.
(
  misses=0
  while kill -0 "$run" 2>/dev/null; do
    sleep 60
    if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(10); sys.exit(s.connect_ex(('$host',$port)))"; then misses=0; else misses=$((misses + 1)); fi
    if [ "$misses" -ge 3 ]; then
      echo "policy server $host:$port unreachable for 3 minutes; stopping the run"
      kill "$run" 2>/dev/null; sleep 120; pkill -KILL -P "$run" 2>/dev/null
      break
    fi
  done
) &
watchdog=$!
wait "$run"
rc_run=$?
kill "$watchdog" 2>/dev/null
elapsed=$((SECONDS - started))
grep -E "^\[clearance\]|Traceback|Error" "$out/run.log" | tail -n 20
echo "run exit $rc_run in ${elapsed}s (log: $out/run.log)"

failed=0
for task in "${tasks[@]}"; do
  if [ ! -d "$out/$task" ]; then echo "MISSING $task: no output directory"; failed=$((failed + 1)); continue; fi
  for run in $(seq 0 $((num_runs - 1))); do
    "$dev" "$CODE/clearance-sim/scripts/check_robolab_log.py" "$out/$task" --run "$run" --batch "$run_id" | tail -n 1
    [ "${PIPESTATUS[0]}" = 0 ] || failed=$((failed + 1))
  done
  echo "storage $task: $(du -sm "$out/$task" | cut -f1) MB"
done
echo "batch: ${#tasks[@]} task(s), ${elapsed}s, $(du -sm "$out" | cut -f1) MB, run exit $rc_run, $failed failed check group(s)"
if [ "$rc_run" = 0 ] && [ "$failed" = 0 ]; then echo "overall: PASS"; exit 0; fi
echo "overall: FAIL"
exit 1
