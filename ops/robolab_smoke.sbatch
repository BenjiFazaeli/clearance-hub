#!/usr/bin/env bash
#SBATCH -J robolab-smoke
#SBATCH -N 1 --cpus-per-task=12 --mem=96G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# RoboLab smoke test: install verification, then pi0.5 on one task.
#   sbatch -p ice-gpu --gres=gpu:rtx_6000:2 clearance-hub/ops/robolab_smoke.sbatch [task] [num_envs]
# Submit from the workspace root. Defaults: BananaInBowlTask, 10 environments.
# The rtx_6000 nodes have 6 cores per GPU; add --cpus-per-task=6 if the job waits on cores.
#
# GPU: Isaac Sim 5.0 renders only on the rtx_6000 nodes (driver 580.178.04). It segfaults on
# the 615.71.09 nodes (l40s, a40) and hangs on Blackwell MIG slices. Two GPUs: Isaac on the
# first, the openpi server on the second, so the two do not compete for one card's 24 GB.
#
# Stage 1  pytest tests/                       RoboLab's own install verification
# Stage 2  policies/pi0_family/run.py          pi0.5 DROID joint-position policy on the task
# Both run inside the Isaac Sim 5.0.0 container (see robolab_install_in_container.sh);
# the openpi server runs on the host from the team openpi environment.
set -uo pipefail
task="${1:-BananaInBowlTask}"
num_envs="${2:-10}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh

port=8000
out="$TEAM/runs/smoke/robolab_${SLURM_JOB_ID}"
mkdir -p "$out"
py="$ENVS/robolab/bin/python"
export ISAAC_EXEC_PWD="$EXT/RoboLab"
export APPTAINERENV_CUDA_VISIBLE_DEVICES=0      # torch and PhysX on the first GPU
nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv
echo "RoboLab $(git -C "$EXT/RoboLab" rev-parse HEAD), task $task, num_envs $num_envs, output $out"

echo "=== stage 1: pytest tests/ ==="
timeout 60m "$CODE/setup/isaac_exec.sh" "$py" -m pytest tests/ -q -p no:cacheprovider > "$out/pytest.log" 2>&1
rc_tests=$?
grep -E "passed|failed|error" "$out/pytest.log" | tail -n 5
echo "stage 1 exit $rc_tests (log: $out/pytest.log)"

echo "=== stage 2: openpi server (pi05_droid_jointpos) on the second GPU ==="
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
  echo "overall: FAIL (tests exit $rc_tests, policy server down)"
  exit 1
fi

echo "=== stage 2: pi05 on $task, $num_envs environments ==="
timeout 120m "$CODE/setup/isaac_exec.sh" "$py" policies/pi0_family/run.py --policy pi05 --headless \
  --task "$task" --num-envs "$num_envs" --remote-host localhost --remote-port "$port" \
  --output-folder-name "smoke_${SLURM_JOB_ID}" > "$out/run.log" 2>&1
rc_run=$?
kill "$server" 2>/dev/null
wait "$server" 2>/dev/null
tail -n 25 "$out/run.log"
echo "stage 2 exit $rc_run (log: $out/run.log, episodes: $EXT/RoboLab/output/smoke_${SLURM_JOB_ID})"

if [ "$rc_tests" = 0 ] && [ "$rc_run" = 0 ]; then
  echo "overall: PASS"
  exit 0
fi
echo "overall: FAIL (tests exit $rc_tests, run exit $rc_run)"
exit 1
