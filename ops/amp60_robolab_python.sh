#!/usr/bin/env bash
# $AMP_ROBOLAB_PYTHON for Clearance's AMP1 runs on Isaac Sim 6.0.1: RoboLab v0.3.3's python
# (robolab60), started inside the Isaac container, while the harness runs on the host.
#   amp60_robolab_python.sh <python arguments...>
# The Isaac Sim 5.0 wrapper of the 2026-11-17 pilot is ops/amp_robolab_python.sh; this one is
# adapted from amp-split ops/robolab_python.sh. Bubblewrap cannot create namespaces inside the
# container, so the harness, its kernel sandbox and its robot server run on the host, and only
# the RoboLab process goes through setup/isaac_exec.sh.
#
# Carried across, because the container starts with a clean environment and its own /tmp:
#   - PYTHONPATH (the harness puts its own src first), CUDA_*, AMP_* and CLEARANCE_AMP_*;
#   - the working directory;
#   - paths under the job's temporary folder, rewritten to /tmp/... (the harness runs with
#     TMPDIR inside the folder isaac_exec.sh binds as the container's /tmp;
#     ops/amp60_baseline.sbatch sets CLEARANCE_AMP_TMP_BASE).
#
# Clearance state logging (CLEARANCE_AMP_LOG=1): the harness starts its simulator process as
# "-m amp.robots.robolab.run ..."; that module name is replaced by
# clearance_sim.adapters.robolab.amp_run, which attaches the state logger and then runs the
# harness's module unchanged. Every other call (amp doctor's probes, -c one-liners) passes as is.
# CLEARANCE_AMP_SIM_SRC, if set, is a clearance-sim src folder put first on PYTHONPATH, for a
# check before the robolab60 environment is reinstalled; production runs leave it unset and
# import the installed package.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "$here/../../setup/env.sh"
env_dir="${CLEARANCE_AMP_ROBOLAB_ENV:?set by ops/amp60_baseline.sbatch from the profile}"

if [ -n "${CLEARANCE_AMP_SIM_SRC:-}" ]; then
  # The container binds the workspace under $CODE (the /home/hice1/<user>/scratch form); the resolved
  # /storage/ice1 path is not bound, so a source folder named that way is unseen inside and Python
  # falls back to the installed clearance_sim without a word (stub round 7487672, 2026-12-02).
  real_code="$(readlink -f "$CODE")"
  case "$CLEARANCE_AMP_SIM_SRC" in
    "$real_code"/*) [ "$real_code" = "$CODE" ] || CLEARANCE_AMP_SIM_SRC="$CODE/${CLEARANCE_AMP_SIM_SRC#"$real_code"/}" ;;
  esac
  export CLEARANCE_AMP_SIM_SRC
  export PYTHONPATH="$CLEARANCE_AMP_SIM_SRC${PYTHONPATH:+:$PYTHONPATH}"
fi
for name in PYTHONPATH CUDA_DEVICE_ORDER CUDA_VISIBLE_DEVICES $(compgen -e | grep -E '^(AMP_|CLEARANCE_AMP_)' || true); do
  [ -n "${!name:-}" ] && export "APPTAINERENV_$name=${!name}"
done

# isaac_exec.sh binds ${TMPDIR:-/tmp}/$USER/isaac-tmp-$SLURM_JOB_ID as the container's /tmp.
base="${CLEARANCE_AMP_TMP_BASE:-/tmp}"
tmp_in="$base/$USER/isaac-tmp-${SLURM_JOB_ID:?run inside a Slurm job}"
args=(); prev=""
for arg in "$@"; do
  case "$arg" in
    "$tmp_in"/*) args+=("/tmp/${arg#"$tmp_in"/}") ;;
    amp.robots.robolab.run)
      if [ "$prev" = -m ] && [ "${CLEARANCE_AMP_LOG:-0}" = 1 ]; then
        args+=(clearance_sim.adapters.robolab.amp_run)
      else
        args+=("$arg")
      fi ;;
    *) args+=("$arg") ;;
  esac
  prev="$arg"
done
# Campaign variants (CLEARANCE_AMP_TASK_DIRS, set by ops/submit_amp60_campaign.sh): the harness builds
# the simulator's argv without --task-dirs, so the folders of the compiled variant tasks are appended
# here and amp.robots.robolab.run (or its logged replacement) registers them beside the benchmark.
if [ -n "${CLEARANCE_AMP_TASK_DIRS:-}" ]; then
  case " ${args[*]} " in
    *" amp.robots.robolab.run "*|*" clearance_sim.adapters.robolab.amp_run "*)
      # shellcheck disable=SC2206
      args+=(--task-dirs benchmark $CLEARANCE_AMP_TASK_DIRS) ;;
  esac
fi

# DLSS needs the driver's NGX library, which Apptainer's --nv leaves out; bound into /opt/nvextra
# as ops/robolab60_baseline.sbatch does. A Blackwell MIG slice reaches the container through
# CUDA_VISIBLE_DEVICES above (the harness sets it to the slice's MIG UUID).
drv="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n 1 | tr -d ' ')"
ngx="/usr/lib64/libnvidia-ngx.so.$drv"
[ -e "$ngx" ] || { echo "amp60_robolab_python.sh: no $ngx for DLSS on Isaac Sim 6" >&2; exit 1; }
export APPTAINER_BIND="${APPTAINER_BIND:+$APPTAINER_BIND,}$ngx:/opt/nvextra/libnvidia-ngx.so.$drv,$ngx:/opt/nvextra/libnvidia-ngx.so.1"
export APPTAINERENV_LD_LIBRARY_PATH=/opt/nvextra

# Warp's kernel cache, one per Kit process: several Kits on one node compiling into the wrapper's
# per-node cache at once raced on the .ptx files and the harness restarted them (amp-split
# episode J, 2026-11-21). Each Kit gets its own directory under the job's local tmp, seeded from
# the node's cache when it exists, so it compiles only what is missing.
warp_dir="$tmp_in/warp-$$"
node_warp="$TEAM/cache/$USER/isaac-sim/$(hostname -s)/home/.cache/warp"
mkdir -p "$warp_dir"
[ -d "$node_warp" ] && cp -r "$node_warp"/. "$warp_dir"/ 2>/dev/null
export APPTAINERENV_WARP_CACHE_PATH="/tmp/warp-$$"

export TMPDIR="$base"
export ISAAC_EXEC_PWD="$PWD"
exec "$CODE/setup/isaac_exec.sh" "$env_dir/bin/python" "${args[@]}"
