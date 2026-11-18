#!/usr/bin/env bash
#SBATCH -J sweep-feeder
#SBATCH -p ice-cpu -N 1 --cpus-per-task=1 --mem=2G
#SBATCH -t 18:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Keeps the baseline sweeps going with no session open: every five minutes it queues the policy
# servers and simulator jobs the sweeps need next (scripts/sweep_feeder.py; the rules are in
# src/clearance_hub/feeder.py, the numbers in ops/sweep_feeder.yaml). A CPU job: it holds no GPU
# and does not count against the QOS GPU-minute cap. It exists because a sweep cannot be queued
# whole (50 submitted jobs per user), a server lasts 8 hours and a sweep longer, and a job that
# starts with no server wastes its GPU.
#   sbatch clearance-hub/ops/sweep_feeder.sbatch [--only <policy> ...] [--config <file>]
# Submit from the workspace root. One feeder runs at a time; a second one leaves. The partition
# allows 18 hours, so a feeder with work left queues its successor (at most
# CLEARANCE_FEEDER_MAX_GENERATIONS in a row, default 6).
# The settings file is read again on every pass, but the CODE (scripts/sweep_feeder.py,
# src/clearance_hub/feeder.py) is loaded once at job start: after a code change, scancel the
# running feeder and sbatch a new one, or the change silently does not apply.
# Watch:  cat $CLEARANCE_TEAM/runs/baseline/feeder_status.txt
# Pause:  touch $CLEARANCE_TEAM/runs/baseline/feeder.hold   (nothing new is queued; remove to go on)
# Stop:   touch $CLEARANCE_TEAM/runs/baseline/feeder.stop   (or scancel this job; queued jobs stay)
# Trial:  python3 clearance-hub/scripts/sweep_feeder.py --once --dry-run   (prints, submits nothing)
set -uo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
# shellcheck source=/dev/null
source setup/env.sh

others=""
for _ in $(seq 1 10); do
  others=$(squeue -u "$USER" -h -n sweep-feeder -t RUNNING -o %i | grep -vx "$SLURM_JOB_ID" | tr '\n' ' ')
  [ -z "$others" ] && break
  sleep 30
done
[ -z "$others" ] || { echo "another feeder is running ($others); leaving"; exit 0; }

generation="${CLEARANCE_FEEDER_GENERATION:-1}"
echo "feeder $SLURM_JOB_ID on $(hostname -s), generation $generation, arguments: $*"
"$ENVS/clearance-$USER/dev/bin/python" clearance-hub/scripts/sweep_feeder.py --hours 17.5 "$@"
rc=$?
echo "feeder exit $rc"
if [ "$rc" = 75 ]; then
  if [ "$generation" -ge "${CLEARANCE_FEEDER_MAX_GENERATIONS:-6}" ]; then
    echo "generation limit reached; no successor queued"; exit 1
  fi
  # The successor must not inherit this job's Slurm variables.
  unset_args=()
  while IFS= read -r name; do unset_args+=(-u "$name"); done < <(env | grep -oE '^(SLURM|SBATCH|SRUN)_[A-Za-z0-9_]*')
  env "${unset_args[@]}" sbatch --export="ALL,CLEARANCE_FEEDER_GENERATION=$((generation + 1))" \
    clearance-hub/ops/sweep_feeder.sbatch "$@"
  exit 0
fi
exit "$rc"
