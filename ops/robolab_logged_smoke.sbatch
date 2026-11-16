#!/usr/bin/env bash
#SBATCH -J robolab-logged
#SBATCH -N 1 --cpus-per-task=12 --mem=96G
#SBATCH -t 02:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# RoboLab run with clearance state logging (Block A): pi0.5 on one task, then the log check.
#   sbatch -p ice-gpu --gres=gpu:rtx_6000:2 clearance-hub/ops/robolab_logged_smoke.sbatch \
#       [task] [num_envs] [pick object] [tracked objects...]
# Submit from the workspace root. Defaults: BananaInBowlTask, 2 environments, banana, tracking banana and bowl.
# Set CLEARANCE_VISIBILITY_CAMERAS="over_shoulder_left_camera wrist_cam" to also count object pixels (HK13).
# The rtx_6000 nodes have 6 cores per GPU; add --cpus-per-task=6 if the job waits on cores.
#
# GPU: Isaac Sim 5.0 renders only on the rtx_6000 nodes; Isaac on the first GPU, the openpi
# server on the second. The run itself is inside the Isaac Sim 5.0.0 container.
set -uo pipefail
task="${1:-BananaInBowlTask}"
num_envs="${2:-2}"
pick="${3:-banana}"
shift 3 2>/dev/null || shift $#
tracked=("$@")
[ ${#tracked[@]} -gt 0 ] || tracked=(banana bowl)
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh

port=8000
out="$TEAM/runs/smoke/robolab_logged_${SLURM_JOB_ID}"
folder="logged_${SLURM_JOB_ID}"
mkdir -p "$out"
export ISAAC_EXEC_PWD="$EXT/RoboLab"
export APPTAINERENV_CUDA_VISIBLE_DEVICES=0
nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv
echo "RoboLab $(git -C "$EXT/RoboLab" rev-parse HEAD), clearance-sim $(git -C "$CODE/clearance-sim" rev-parse HEAD)"
echo "task $task, num_envs $num_envs, tracking ${tracked[*]}, visibility cameras: ${CLEARANCE_VISIBILITY_CAMERAS:-none}"

(
  cd "$EXT/openpi" || exit 1
  CUDA_VISIBLE_DEVICES=1 XLA_PYTHON_CLIENT_MEM_FRACTION=0.7 exec "$ENVS/openpi/bin/python" scripts/serve_policy.py \
    --port "$port" policy:checkpoint --policy.config=pi05_droid_jointpos_polaris \
    --policy.dir=gs://openpi-assets/checkpoints/pi05_droid_jointpos
) > "$out/openpi_server.log" 2>&1 &
server=$!
up=0
for _ in $(seq 1 120); do
  sleep 5
  kill -0 "$server" 2>/dev/null || break
  if "$ENVS/openpi/bin/python" -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('localhost',$port)))"; then
    up=1
    break
  fi
done
if [ "$up" != 1 ]; then
  echo "openpi server did not come up; log tail:"
  tail -n 30 "$out/openpi_server.log"
  kill "$server" 2>/dev/null
  exit 1
fi

visibility=()
# shellcheck disable=SC2206
[ -n "${CLEARANCE_VISIBILITY_CAMERAS:-}" ] && visibility=(--clearance-visibility-cameras $CLEARANCE_VISIBILITY_CAMERAS)

# The summary parameters are declared here, with the document they come from.
timeout 100m "$CODE/setup/isaac_exec.sh" "$ENVS/robolab/bin/python" "$CODE/clearance-sim/scripts/robolab_logged_run.py" \
  --policy pi05 --headless --task "$task" --num-envs "$num_envs" \
  --remote-host localhost --remote-port "$port" --output-folder-name "$folder" \
  --clearance-track "${tracked[@]}" "${visibility[@]}" \
  --clearance-near-radius 0.10 \
  --clearance-near-radius-source "docs/context/02-priority-tests.md: signal 'speed within 10 cm'" \
  --clearance-hold-steps 2 \
  --clearance-hold-steps-source "docs/context/03-scoring-framework.md: sustained = held >= 2 control steps" \
  > "$out/run.log" 2>&1
rc_run=$?
kill "$server" 2>/dev/null
wait "$server" 2>/dev/null
grep -E "^\[clearance\]|Traceback|Error" "$out/run.log" | tail -n 20
echo "run exit $rc_run (log: $out/run.log)"

task_dir="$EXT/RoboLab/output/$folder/$task"
echo "=== check against RoboLab's own recording: $task_dir ==="
"$ENVS/clearance-$USER/dev/bin/python" "$CODE/clearance-sim/scripts/check_robolab_log.py" "$task_dir" --pick-object "$pick"
rc_check=$?

if [ "$rc_run" = 0 ] && [ "$rc_check" = 0 ]; then
  echo "overall: PASS"
  exit 0
fi
echo "overall: FAIL (run exit $rc_run, check exit $rc_check)"
exit 1
