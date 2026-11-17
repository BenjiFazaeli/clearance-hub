#!/usr/bin/env bash
#SBATCH -J pod-driver
#SBATCH -p ice-cpu -N 1 --cpus-per-task=1 --mem=2G
#SBATCH -t 18:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Feeds one executor's baseline sweep to the queue as pods (ops/submit_pod.sh), a few at a time,
# then builds its filter table. A CPU job: it holds no GPU and does not count against the QOS
# GPU-minute cap. It exists because a sweep's pods cannot all be queued at once (MaxSubmit 50,
# three jobs per pod) and because a sweep should start by itself when the one before it ends:
#   sbatch [--dependency=afterany:<job>] clearance-hub/ops/pod_driver.sbatch <molmoact2|flux3|pi05> <batch file>
# Submit from the workspace root. Variables:
#   CLEARANCE_MAX_PODS      pods in the queue at once (default 3: three rtx_6000 pairs)
#   CLEARANCE_POD_MINUTES   time limit of each pod (default 190)
#   CLEARANCE_TABLE_ARGS    extra arguments for scripts/baseline_table.py; the table is built only
#                           if this is set, since the threshold and its source have no default, e.g.
#                           "--threshold 0.6 --fallback 0.4 --threshold-source docs/context/05 --published 0.383"
# State: $CLEARANCE_TEAM/runs/baseline/<policy>/pods.tsv, one line "<line a> <line b> <job id>" per
# pod submitted. A pair already listed there is not submitted again, so a second driver resumes.
# To rerun a pair, delete its line.
set -uo pipefail
policy="${1:?policy}"; batch_file="${2:?batch file}"
max_pods="${CLEARANCE_MAX_PODS:-3}"; minutes="${CLEARANCE_POD_MINUTES:-190}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
# shellcheck source=/dev/null
source setup/env.sh
state="$CLEARANCE_TEAM/runs/baseline/$policy/pods.tsv"
mkdir -p "$(dirname "$state")"; touch "$state"
case "$policy" in pi05) executor=pi05 ;; molmoact2) executor=molmoact2 ;; flux3) executor=flux3_action ;; *) echo "unknown policy"; exit 64 ;; esac

# A pod shows as three components "<id>+0", "<id>+1", "<id>+2"; count pods, not components.
active() { squeue -u "$USER" -h -n "baseline-pod-$policy" -o "%i" | sed 's/+.*//' | sort -u | wc -l; }
lines=$(wc -l < "$batch_file")
echo "driver $SLURM_JOB_ID: $policy, $lines batch line(s) of $batch_file, at most $max_pods pod(s) at once, $minutes min each"
# The first pod of a driver is a canary: nothing else is submitted until it has run for 20
# minutes or finished well. A pod that fails at its start stops the driver, so a broken pod
# shape cannot burn through the whole sweep unattended.
canary=""
pod_state() { sacct -j "$1" -X -n -o State,ElapsedRaw | head -n 1; }
for a in $(seq 1 2 "$lines"); do
  b=$((a + 1)); [ "$b" -le "$lines" ] || b=0
  if grep -q "^$a $b " "$state"; then echo "lines $a $b: already submitted ($(grep "^$a $b " "$state" | cut -d' ' -f3))"; continue; fi
  while [ "$(active)" -ge "$max_pods" ]; do sleep 120; done
  if [ -n "$canary" ] && [ "$canary" != ok ]; then
    while :; do
      read -r pod_status pod_elapsed <<< "$(pod_state "$canary")"
      case "$pod_status" in
        COMPLETED) canary=ok; break ;;
        RUNNING) if [ "${pod_elapsed:-0}" -ge 1200 ]; then canary=ok; break; fi ;;
        PENDING|"") ;;
        *) echo "canary pod $canary ended as $pod_status after ${pod_elapsed}s; stopping the driver"; exit 1 ;;
      esac
      sleep 120
    done
    echo "$(date +%H:%M) canary pod passed"
  fi
  for attempt in 1 2 3 4 5; do
    job=$(bash clearance-hub/ops/submit_pod.sh "$policy" "$batch_file" "$a" "$b" "$minutes") && break
    echo "submit failed (attempt $attempt); waiting"; job=""; sleep 300
  done
  [ -n "$job" ] || { echo "could not submit lines $a $b; stopping"; exit 1; }
  echo "$a $b $job" >> "$state"
  [ -n "$canary" ] || canary="$job"
  echo "$(date +%H:%M) lines $a $b -> pod $job"
done
while [ "$(active)" -gt 0 ]; do sleep 120; done
echo "$(date +%H:%M) all pods finished"

# Output folders are named by each half's run id: <pod job id>a and <pod job id>b.
jobs_file="$CLEARANCE_TEAM/runs/baseline/$policy/sweep_jobs.txt"
awk '{print $3 "a"; print $3 "b"}' "$state" > "$jobs_file"
if [ -n "${CLEARANCE_TABLE_ARGS:-}" ]; then
  # shellcheck disable=SC2086
  "$ENVS/clearance-$USER/dev/bin/python" clearance-hub/scripts/baseline_table.py "$executor" "$EXT/RoboLab/output/baseline_$policy" \
    $CLEARANCE_TABLE_ARGS --task-list clearance-hub/catalog/baselines/robolab_tasks.txt --jobs-file "$jobs_file" \
    --out "$CLEARANCE_TEAM/runs/baseline/$policy/filter_table.yaml"
  echo "table: $CLEARANCE_TEAM/runs/baseline/$policy/filter_table.yaml (exit $?)"
fi
