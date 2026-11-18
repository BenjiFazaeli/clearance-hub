#!/usr/bin/env bash
# $AMP_ROBOLAB_PYTHON for an AMP1 harness that runs on the host: RoboLab v0.3.1's python,
# started inside the Isaac Sim 5.0.0 container.
#   amp_robolab_python.sh <python arguments...>
# Why the split: the harness runs the agent's code under bubblewrap, and bubblewrap cannot
# create its namespaces inside the Apptainer container (install job 7142282), while Isaac
# Lab's wheels need the container's glibc 2.35. So the harness, its kernel sandbox and its
# robot server run on the host, and only the RoboLab process the harness starts goes through
# this wrapper into the container. They talk over localhost TCP and one Unix socket.
#
# What the wrapper carries across, because setup/isaac_exec.sh starts with a clean environment
# and its own /tmp:
#   - the variables the harness sets for the process (PYTHONPATH, CUDA_*, AMP_*);
#   - the working directory;
#   - paths under the job's temporary folder: the harness is run with TMPDIR inside the folder
#     isaac_exec.sh binds as the container's /tmp ($CLEARANCE_AMP_TMP, set by ops/amp_pilot.sbatch),
#     so its driver socket exists on both sides; arguments naming it are rewritten to /tmp/...
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "$here/../../setup/env.sh"

for name in PYTHONPATH CUDA_DEVICE_ORDER CUDA_VISIBLE_DEVICES $(compgen -e | grep '^AMP_' || true); do
  [ -n "${!name:-}" ] && export "APPTAINERENV_$name=${!name}"
done

# isaac_exec.sh binds ${TMPDIR:-/tmp}/$USER/isaac-tmp-$SLURM_JOB_ID as the container's /tmp.
base="${CLEARANCE_AMP_TMP_BASE:-/tmp}"
tmp_in="$base/$USER/isaac-tmp-${SLURM_JOB_ID:?run inside a Slurm job}"
args=()
for arg in "$@"; do
  case "$arg" in
    "$tmp_in"/*) args+=("/tmp/${arg#"$tmp_in"/}") ;;
    *) args+=("$arg") ;;
  esac
done

export TMPDIR="$base"
export ISAAC_EXEC_PWD="$PWD"
exec "$CODE/setup/isaac_exec.sh" "$ENVS/robolab-amp/bin/python" "${args[@]}"
