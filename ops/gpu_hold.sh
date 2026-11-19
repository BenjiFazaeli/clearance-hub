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
