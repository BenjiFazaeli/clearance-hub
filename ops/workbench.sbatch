#!/usr/bin/env bash
# Workbench: holds one GPU allocation for agent work and serves the VLM.
# Submit from the workspace:
#   cd <workspace> && source clearance-hub/ops/env.sh
#   (cd clearance-hub && CLEARANCE_VLM_MODEL=<hf-model-id> sbatch ops/workbench.sbatch)
# Then run commands in it with ops/in-workbench.sh; cancel with
#   scancel $(cat "$CLEARANCE_STATE_DIR/workbench_jobid")
#
# GPU choice (Phase 0 sinfo, 2026-10-26; account ae, QOS coc-ice, no QOS walltime cap):
#   chosen: ice-bw-gpu, rtx_pro_6000_blackwell (96 GB), MaxTime 18:00:00, the longest
#           limit among GPU types with >= 40 GB.
#   alternatives, all 16:00:00 on ice-gpu: h200 (141 GB), h100 (80 GB), a100, l40s (48 GB), a40 (48 GB).
#   To switch: --partition=ice-gpu --gres=gpu:h200:1 --time=16:00:00
# MuJoCo EGL rendering can abort when it shares a GPU with sustained CUDA load (reported
# by OpenWAM); request two GPUs (--gres=gpu:<type>:2) if rollouts and serving collide.
#SBATCH --job-name=clearance-workbench
#SBATCH --partition=ice-bw-gpu
#SBATCH --gres=gpu:rtx_pro_6000_blackwell:1
#SBATCH --time=18:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --output=workbench-%j.out
set -euo pipefail

# Nothing in $HOME loads env.sh, and sbatch runs a spool copy of this script, so find the
# workspace explicitly: $CLEARANCE_ROOT (exported by env.sh before submitting; sbatch passes
# the environment through) or the submit directory (clearance-hub). Then cd there and source.
hub="${CLEARANCE_ROOT:+$CLEARANCE_ROOT/clearance-hub}"
hub="${hub:-$SLURM_SUBMIT_DIR}"
[ -f "$hub/ops/env.sh" ] || { echo "cannot find clearance-hub/ops/env.sh; submit from clearance-hub" >&2; exit 64; }
cd "$hub/.."
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
port="${CLEARANCE_VLM_PORT:-8000}"
mkdir -p "$CLEARANCE_STATE_DIR"
echo "$SLURM_JOB_ID" > "$CLEARANCE_STATE_DIR/workbench_jobid"
echo "http://$(hostname -f):${port}/v1" > "$CLEARANCE_STATE_DIR/workbench_endpoint"

cleanup() {
  if [ "$(cat "$CLEARANCE_STATE_DIR/workbench_jobid" 2>/dev/null)" = "$SLURM_JOB_ID" ]; then
    rm -f "$CLEARANCE_STATE_DIR/workbench_jobid" "$CLEARANCE_STATE_DIR/workbench_endpoint"
  fi
  jobs -p | xargs -r kill 2>/dev/null || true
}
trap cleanup EXIT

if [ -n "${CLEARANCE_VLM_MODEL:-}" ]; then
  PORT="$port" bash clearance-vlm/serve/serve_vlm.sh "$CLEARANCE_VLM_MODEL" \
    > "clearance-hub/vlm-$SLURM_JOB_ID.log" 2>&1 &
  echo "VLM server starting: $CLEARANCE_VLM_MODEL on port $port (log clearance-hub/vlm-$SLURM_JOB_ID.log)"
else
  echo "CLEARANCE_VLM_MODEL not set; VLM server not started"
fi

sleep infinity
