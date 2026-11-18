#!/usr/bin/env bash
#SBATCH -J baseline-table
#SBATCH -p ice-cpu -N 1 --cpus-per-task=1 --mem=2G
#SBATCH -t 00:15:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Build an executor's filter table when its sweep array ends (a CPU job, no GPU):
#   sbatch --dependency=afterany:<array job> --export=ALL,CLEARANCE_TABLE_ARGS="--threshold 0.6 --fallback 0.4 --threshold-source docs/context/05 --published 0.28" \
#     clearance-hub/ops/array_table.sbatch <executor> <policy> <array job id>
# Submit from the workspace root. Writes $CLEARANCE_TEAM/runs/baseline/<policy>/filter_table.yaml and
# sweep_jobs.txt (the array's job ids, which name its output folders). The table is copied into
# clearance-hub/catalog/baselines/ by hand, in a commit; this job does not touch the repository.
set -uo pipefail
executor="${1:?executor}"; policy="${2:?policy}"; array="${3:?array job id}"
: "${CLEARANCE_TABLE_ARGS:?set CLEARANCE_TABLE_ARGS (threshold, fallback and their source have no default)}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
# shellcheck source=/dev/null
source setup/env.sh
out="$CLEARANCE_TEAM/runs/baseline/$policy"
mkdir -p "$out"
sacct -j "$array" -X -n -o JobIDRaw | tr -d ' ' | grep -E '^[0-9]+$' > "$out/sweep_jobs.txt"
sacct -j "$array" -X -n -o JobID%24,State%14,Elapsed | sort -k2 | awk '{print $2}' | sort | uniq -c
# shellcheck disable=SC2086
"$ENVS/clearance-$USER/dev/bin/python" clearance-hub/scripts/baseline_table.py "$executor" "$EXT/RoboLab/output/baseline_$policy" \
  $CLEARANCE_TABLE_ARGS --task-list clearance-hub/catalog/baselines/robolab_tasks.txt --jobs-file "$out/sweep_jobs.txt" \
  --out "$out/filter_table.yaml"
