#!/usr/bin/env bash
#SBATCH -J molmospaces-baseline
#SBATCH -N 1 --cpus-per-task=8 --mem=80G
#SBATCH -t 01:30:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# pi0.5 success counts on MolmoSpaces benchmark episodes (DECISIONS 2026-11-17: MolmoSpaces is
# pi0.5 only and off the critical path; these episodes carry no clearance logs and are not
# contrast data). One GPU: the clearance pi0.5 server and MuJoCo share it.
#   sbatch -p ice-gpu --gres=gpu:l40s:1 --export=ALL,CLEARANCE_MAX_EPISODES=50 \
#     clearance-hub/ops/molmospaces_baseline.sbatch <benchmark dir> [<benchmark dir>...]
# Submit from the workspace root. A benchmark dir is the folder holding benchmark.json, under
# $TEAM/data/molmospaces/assets/benchmarks/. CLEARANCE_MAX_EPISODES (required) is the number of
# episodes taken from the head of each benchmark. Name an NVIDIA GPU type (never the AMD nodes).
# Output: $CLEARANCE_TEAM/runs/baseline/pi05_molmospaces/<jobid>/<benchmark>/, tallied by
#   python3 clearance-hub/scripts/molmospaces_tally.py <that job folder>
set -uo pipefail
[ $# -gt 0 ] || { echo "usage: molmospaces_baseline.sbatch <benchmark dir> [...]" >&2; exit 64; }
max_episodes="${CLEARANCE_MAX_EPISODES:?set CLEARANCE_MAX_EPISODES}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
port=8080  # MolmoSpaces' PiPolicyConfig default
out="$CLEARANCE_TEAM/runs/baseline/pi05_molmospaces/$SLURM_JOB_ID"
mkdir -p "$out"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

XLA_PYTHON_CLIENT_MEM_FRACTION=0.6 bash clearance-policies/servers/pi05/serve_clearance.sh --port "$port" > "$out/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null' EXIT
for _ in $(seq 1 120); do
  sleep 5
  kill -0 "$server" 2>/dev/null || { echo "server exited"; tail -n 30 "$out/server.log"; exit 1; }
  python3 -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('localhost',$port)))" && break
done

export MUJOCO_GL=egl
unset CUDA_VISIBLE_DEVICES  # EGL on a MIG slice needs this; harmless elsewhere
cd "$EXT/molmospaces"
rc=0
for bench in "$@"; do
  name="$(basename "$(dirname "$bench")")"
  echo "== $name: $bench, first $max_episodes episode(s)"
  "$ENVS/molmospaces/bin/python" molmo_spaces/evaluation/eval_main.py \
    molmo_spaces.evaluation.configs.evaluation_configs:PiPolicyEvalConfig \
    --benchmark_dir "$bench" --max_episodes "$max_episodes" --no_wandb --output_dir "$out/$name" || rc=1
  grep -hE "Success count|Success rate" "$out/$name"/*/*/running_log.log | tail -n 2
done
echo "molmospaces baseline exit $rc (output: $out)"
exit $rc
