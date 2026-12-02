#!/usr/bin/env bash
#SBATCH -J recompress-run
#SBATCH -p ice-cpu -N 1 --cpus-per-task=4 --mem=8G
#SBATCH -t 02:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Decision 28 for campaign run folders: re-encode the videos of finished episodes (done marker, job
# gone from the queue) at libx264 preset slow, CRF 23; replace each original by rename only after it
# decodes cleanly, keeps its frame count and reaches SSIM >= 0.97; write the folder's manifest.
#   sbatch clearance-hub/ops/recompress_run.sbatch <run folder> [<run folder> ...]
# Run folders: <root>/<executor>/<variant> (the scripted reference: <root>/scripted_ref-<mode>/<variant>).
# Environment variables: RECOMPRESS_ENVS (environments per run, default 1), VIDEO_CRF, VIDEO_MIN_SSIM.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh   # CLEARANCE_TEAM, for the team environment's ffmpeg (job 7487524 found none without it)
dev="$ENVS/clearance-$USER/dev/bin/python"
[ -x "$dev" ] || dev=python3
[ $# -gt 0 ] || { echo "name at least one run folder" >&2; exit 64; }
exec "$dev" "$CODE/clearance-hub/scripts/recompress_videos.py" "$@" --envs "${RECOMPRESS_ENVS:-1}" \
  --crf "${VIDEO_CRF:-23}" --min-ssim "${VIDEO_MIN_SSIM:-0.97}" --json "$1/recompress_report_${SLURM_JOB_ID}.json"
