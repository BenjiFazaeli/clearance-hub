#!/usr/bin/env bash
#SBATCH -J video-recompress
#SBATCH -p ice-cpu -N 1 --cpus-per-task=8 --mem=8G
#SBATCH -t 02:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%A_%a.out
# Phase 1 of re-encoding RoboLab's episode videos (owner decision 2026-12-01). It NEVER writes to,
# moves or deletes an original. RoboLab encodes with libx264 -preset ultrafast (Constrained
# Baseline, about 135 MB per 5-minute policy video); -preset slow -crf 28 keeps about 16 percent
# of that at SSIM >= 0.955 against the original (trial job 7470942). For each original <dir>/<name>.mp4:
#   1. encode to <dir>/.<name>.recompressed.<jobid>.tmp (hidden, no .mp4 extension, so no *.mp4
#      glob ever sees it);
#   2. check: ffmpeg exited 0, frame count equal, SSIM >= VIDEO_MIN_SSIM over every frame;
#   3. if all pass, rename the temp file to <dir>/.<name>.recompressed; otherwise delete it.
# The copy therefore exists only when verified, and a rerun skips originals that already have one.
# Phase 2 (swapping the copies in) is a separate command, run only after the owner approves.
#   find <dirs> -type f -name '*.mp4' ! -name '.*' -mmin +360 > <list>
#   sbatch --array=0-39%16 clearance-hub/ops/video_recompress.sbatch <list> <manifest dir>
# Manifest columns: status, original bytes, original mtime (epoch), copy bytes, original frames,
# copy frames, SSIM, PSNR (dB), original path.
# Phase 2, only after the owner approves: swap in each OK copy whose original still has the size
# and mtime recorded in phase 1 (mv on one filesystem is an atomic rename):
#   cat <manifest dir>/manifest_*.tsv | awk -F'\t' '$1 == "OK"' |
#   while IFS=$'\t' read -r st old mt new n0 n1 ss ps f; do
#     c="$(dirname "$f")/.$(basename "$f" .mp4).recompressed"
#     [ -f "$c" ] && [ "$(stat -c %s "$f")" = "$old" ] && [ "$(stat -c %Y "$f")" = "$mt" ] &&
#       touch -r "$f" "$c" && mv -f "$c" "$f"
#   done
set -u
list=${1:?file list}
out=${2:?manifest dir}
FF=/storage/ice-shared/cs8803dml/project_mars_benji/envs/robolab/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2
crf=${VIDEO_CRF:-28}
min_ssim=${VIDEO_MIN_SSIM:-0.94}
task=${SLURM_ARRAY_TASK_ID:-0}
ntask=${SLURM_ARRAY_TASK_COUNT:-1}
jobid=${SLURM_JOB_ID:-$$}
mkdir -p "$out"
manifest="$out/manifest_$task.tsv"
# Frame count without decoding: framecrc prints one line per video packet (ffmpeg 7 prints no
# frame= count for a stream copy). Matches a decoded count (4,499 on a 5-minute episode).
frames() { "$FF" -nostdin -v error -i "$1" -map 0:v -c copy -f framecrc - | grep -vc '^#'; }

echo "task $task of $ntask on $(hostname -s): crf $crf, min SSIM $min_ssim"
awk -v t="$task" -v n="$ntask" '(NR - 1) % n == t' "$list" | while IFS= read -r f; do
  [ -n "$f" ] && [ -f "$f" ] || continue
  copy="$(dirname "$f")/.$(basename "$f" .mp4).recompressed"
  [ -e "$copy" ] && continue
  "$FF" -nostdin -hide_banner -i "$f" 2>&1 | grep -q 'Constrained Baseline' || continue
  tmp="$copy.$jobid.tmp"
  old=$(stat -c %s "$f"); mtime=$(stat -c %Y "$f"); new=0; n0=""; n1=""; ssim=""; psnr=""
  if "$FF" -nostdin -hide_banner -loglevel error -y -i "$f" -map 0:v -map_metadata 0 \
       -c:v libx264 -preset slow -crf "$crf" -pix_fmt yuv420p -movflags +faststart -f mp4 "$tmp"; then
    new=$(stat -c %s "$tmp")
    n0=$(frames "$f"); n1=$(frames "$tmp")
    q=$("$FF" -nostdin -hide_banner -i "$tmp" -i "$f" \
          -lavfi "[0:v]split[a0][a1];[1:v]split[b0][b1];[a0][b0]ssim;[a1][b1]psnr" -f null - 2>&1)
    ssim=$(echo "$q" | grep -oE 'All:[0-9.]+' | tail -1 | cut -d: -f2)
    psnr=$(echo "$q" | grep -oE 'average:[0-9.inf]+' | tail -1 | cut -d: -f2)
  fi
  if [ "${n0:-0}" -gt 0 ] && [ "$n0" = "$n1" ] && [ -n "$ssim" ] && awk -v s="$ssim" -v m="$min_ssim" 'BEGIN { exit !(s >= m) }'; then
    mv -f "$tmp" "$copy" && status=OK || status=FAIL_RENAME
  else
    rm -f "$tmp"; status=FAIL
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$status" "$old" "$mtime" "$new" "$n0" "$n1" "$ssim" "$psnr" "$f" >> "$manifest"
done
echo "task $task done: $(cut -f1 "$manifest" 2>/dev/null | sort | uniq -c | tr '\n' ' ')"
