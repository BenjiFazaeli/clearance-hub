#!/usr/bin/env bash
# Hold-on-failure for GPU test and debug jobs (project rule: a GPU job that fails keeps its GPU
# so the fix can be tried in the same allocation, instead of queueing again for a scarce GPU).
#
# Source it from a job script, after `source setup/env.sh`:
#   source "$HUB/ops/gpu_hold.sh"
#   ... run the test; on failure:
#   gpu_hold "why it failed"            # blocks while the hold file exists
#
# While held, debug attempts run inside the allocation as job steps (no new queue wait):
#   srun --jobid=<job> --overlap -n1 -c<cpus> --mem=<mem> --gres=gpu:1 -t <minutes> <command>
# Detach long attempts with `nohup setsid srun ... &` so they survive a lost login session.
# Release the GPU by removing the hold file (printed below). The job's time limit bounds the hold;
# every held minute counts against the per-user GPU-minute cap (1920 on coc-ice).
# Production sweeps do not hold indefinitely: robolab60_baseline.sbatch has its own bounded
# retry window (CLEARANCE_RETRY_WAIT_MINUTES).

gpu_hold_file() {
  echo "${CLEARANCE_TEAM:-${TEAM:?source setup/env.sh first}}/runs/gpu_hold/${SLURM_JOB_ID:?not inside a Slurm job}"
}

gpu_hold() {  # gpu_hold "<reason>"
  local file; file="$(gpu_hold_file)"
  mkdir -p "$(dirname "$file")"
  printf '%s\n' "${1:-failed}" > "$file"
  echo "GPU-HOLD job $SLURM_JOB_ID on $(hostname -s) ($(date +%H:%M)): ${1:-failed}"
  echo "GPU-HOLD debug: srun --jobid=$SLURM_JOB_ID --overlap -n1 --gres=gpu:1 <command>"
  echo "GPU-HOLD release: rm $file"
  while [ -e "$file" ]; do sleep 20; done
  echo "GPU-HOLD released at $(date +%H:%M)"
}

# Bounded form for production jobs (AMP1 servers and episode jobs, ops/serve_amp60.sbatch and
# ops/amp60_baseline.sbatch): an H200 or a simulator GPU held without limit would use up the cap.
# In the job's EXIT trap:
#   trap 'rc=$?; <cleanup>; gpu_hold_exit $rc' EXIT
#   trap 'GPU_HOLD_OFF=1; exit 143' TERM INT      # an scancel is not a failure: no hold
# On a non-zero exit the job blocks up to CLEARANCE_HOLD_FAIL_MIN minutes (60; 0 = off) while the
# hold file exists; its mtime is the deadline (extend: touch -d "+N minutes" <file>). A retry step
# run inside the held job (srun --jobid) does not hold again. Adapted from amp-split ops/gpu_hold.sh.
gpu_hold_exit() {   # gpu_hold_exit <exit status>
  local rc=${1:-0} minutes="${CLEARANCE_HOLD_FAIL_MIN:-60}" file
  [ "$rc" -ne 0 ] || return 0
  [ -z "${GPU_HOLD_OFF:-}" ] || return 0
  [ "$minutes" -gt 0 ] || return 0
  [ -n "${SLURM_JOB_ID:-}" ] || return 0
  if [[ "${SLURM_STEP_ID:-}" =~ ^[0-9]+$ ]] && [ "$SLURM_STEP_ID" -lt 4294967294 ]; then
    return 0
  fi
  file="$(gpu_hold_file)"
  mkdir -p "$(dirname "$file")"
  touch -d "+$minutes minutes" "$file"
  echo "GPU-HOLD job $SLURM_JOB_ID on $(hostname -s) ($(date +%H:%M)): exit $rc; holding up to $minutes min (until $(date -d "+$minutes minutes" +%H:%M))"
  echo "GPU-HOLD debug: srun --jobid=$SLURM_JOB_ID --overlap -n1 --gres=gpu:1 -t <min> /bin/bash <script> <args>"
  echo "GPU-HOLD release: rm $file        extend: touch -d '+N minutes' $file"
  while [ -e "$file" ] && [ "$(stat -c %Y "$file")" -gt "$(date +%s)" ]; do sleep 20; done
  rm -f "$file"
  echo "GPU-HOLD released at $(date +%H:%M)"
}
