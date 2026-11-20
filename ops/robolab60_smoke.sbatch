#!/usr/bin/env bash
#SBATCH -J robolab60-smoke
#SBATCH -p ice-gpu --gres=gpu:1 --constraint=gpu-l40s
#SBATCH -N 1 --cpus-per-task=8 --mem=64G
#SBATCH -t 00:40:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Go/no-go for RoboLab on Isaac Sim 6.0.1 ($ENVS/robolab60) on a 615-driver node.
#   sbatch <hub>/ops/robolab60_smoke.sbatch [TASK]      (from the workspace root)
# Stage 1 renders one task and saves the camera frames (the go/no-go); stages 2 and 3 are
# RoboLab's own Isaac 6 validation (docs/isaac_sim_6.md). GPU memory is sampled throughout.
# Pass: frames with content, no librtx.scenedb crash, DLSS off as on the 5.0 runs.
set -uo pipefail
task="${1:-BananaInBowlTask}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
py="$ENVS/robolab60/bin/python"
out="$TEAM/runs/smoke/robolab60_${SLURM_JOB_ID}"; mkdir -p "$out"
SIM60="${CLEARANCE_SIM60:-$CODE/clearance-sim}"   # the user's workspace checkout (the env's packages are installed, not editable)
probe="$SIM60/src/clearance_sim/adapters/robolab/probes/isaac60_render_probe.py"
export ISAAC_EXEC_PWD="$EXT/RoboLab"
export APPTAINERENV_CUDA_VISIBLE_DEVICES=0
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader -l 2 > "$out/gpu_memory.csv" &
smi=$!
kitlogs="$ENVS/robolab60/lib/python3.12/site-packages/omni/logs"
touch "$out/.start"

echo "=== stage 1: render probe ($task) ==="
timeout 15m "$CODE/setup/isaac_exec.sh" "$py" "$probe" --task "$task" --out "$out/render" --headless > "$out/render.log" 2>&1
rc1=$?
grep -E "^\[probe\]" "$out/render.log" || tail -n 30 "$out/render.log"
echo "stage 1 exit $rc1"

echo "=== stage 2: examples/run_kinova_jointpos.py ==="
timeout 10m "$CODE/setup/isaac_exec.sh" "$py" examples/run_kinova_jointpos.py --headless --num-steps 180 > "$out/kinova.log" 2>&1
rc2=$?; tail -n 3 "$out/kinova.log"; echo "stage 2 exit $rc2"

echo "=== stage 3: scripts/preflight_tasks.py ==="
timeout 10m "$CODE/setup/isaac_exec.sh" "$py" scripts/preflight_tasks.py --headless --task "$task" RubiksCubeAndBananaTask \
  --report "$out/preflight.jsonl" > "$out/preflight.log" 2>&1
rc3=$?; cat "$out/preflight.jsonl" 2>/dev/null | cut -c1-300; echo "stage 3 exit $rc3"

kill "$smi" 2>/dev/null
echo "=== crash, PhysX and NGX lines (stdout and Kit 6 logs of this job) ==="
kit=$(find "$kitlogs" -name '*.log' -newer "$out/.start" 2>/dev/null)
cat "$out"/*.log $kit 2>/dev/null | grep -E "librtx\.scenedb|\[crash\]|Segmentation|PxgCudaDeviceMemoryAllocator|PhysX ABORT|NGX|DLSS|Driver Version" \
  | sed -E 's/^[0-9TZ:.-]+ \[[0-9,]+ms\] //' | cut -c1-200 | sort | uniq -c | sort -rn | head -20
echo "peak GPU memory: $(cut -d, -f2 "$out/gpu_memory.csv" | sort -n | tail -1)"
echo "summary: render $rc1, kinova $rc2, preflight $rc3; output $out"
[ "$rc1" -eq 0 ]
