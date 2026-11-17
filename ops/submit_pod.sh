#!/usr/bin/env bash
# Submit one baseline pod (ops/robolab_baseline_pod.sh) as a three-component heterogeneous job.
#   clearance-hub/ops/submit_pod.sh <molmoact2|flux3|pi05> <batch file> <line a> <line b> [minutes]
# Run from the workspace root. [minutes] is the time limit of every component (default 190); the
# simulators stop 15 minutes earlier so their log checks still run. Prints the job id.
# The server component takes an L40S, H100, H200, A100 or A40: all have more than the 24 GB that
# FLUX 3 Action needs, and naming NVIDIA types keeps it off the AMD nodes. Isaac runs only on the
# rtx_6000 nodes.
set -euo pipefail
policy="${1:?policy}"; batch_file="${2:?batch file}"; line_a="${3:?line a}"; line_b="${4:?line b (0 for none)}"
minutes="${5:-190}"
log="${CLEARANCE_TEAM:?source clearance-hub/ops/env.sh first}/logs/slurm/%x-%j.out"
sim=(-p ice-gpu -N 1 --cpus-per-task=6 --mem=64G --gres=gpu:rtx_6000:1 -t "$minutes")
# CLEARANCE_POD_SBATCH_ARGS: extra sbatch options for the pod, e.g. "--dependency=afterany:<job>".
# shellcheck disable=SC2086
sbatch --parsable ${CLEARANCE_POD_SBATCH_ARGS:-} -J "baseline-pod-$policy" -o "$log" \
  --export="ALL,CLEARANCE_RUN_MINUTES=$((minutes - 15))" "${sim[@]}" : \
  "${sim[@]}" : \
  -p ice-gpu -N 1 --cpus-per-task=8 --mem=48G --gres=gpu:1 --constraint="gpu-l40s|gpu-h100|gpu-h200|gpu-a100|gpu-a40" -t "$minutes" \
  clearance-hub/ops/robolab_baseline_pod.sh "$policy" "$batch_file" "$line_a" "$line_b"
