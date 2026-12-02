#!/usr/bin/env bash
#SBATCH -J video-recompress
#SBATCH -p ice-cpu -N 1 --cpus-per-task=8 --mem=8G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%A_%a.out
# Decision 28 (owner, 2026-12-02), in two phases for videos already on disk. RoboLab records with
# libx264 -preset ultrafast -crf 23; this re-encodes at -preset slow -crf 23 (same CRF: the saving
# comes from the preset; trial job 7470942: 29 to 43 percent of the original size, SSIM >= 0.976).
#
# Phase 1 (this job) NEVER writes to, moves or deletes an original, and writes nothing into run
# folders except the hidden copy. For each original <dir>/<name>.mp4 that is still RoboLab's
# Constrained Baseline output and has no copy yet:
#   1. encode to <dir>/.<name>.recompressed.<jobid>.tmp (hidden, no .mp4 extension);
#   2. check: ffmpeg exited 0, the copy decodes with no error, frame count equal, mean SSIM
#      against the original >= VIDEO_MIN_SSIM;
#   3. if all pass, rename the temp file to <dir>/.<name>.recompressed; otherwise delete it.
#   find <dirs> -type f -name '*.mp4' ! -name '.*' -mmin +360 > <list>
#   sbatch --array=0-39%16 clearance-hub/ops/video_recompress.sbatch <list> <manifest dir>
# Manifest columns (one file per array task): status, original bytes, original mtime (epoch),
# original sha256, copy bytes, original frames, copy frames, SSIM, PSNR (dB), setting, ffmpeg
# version, original path.
#
# Phase 2, only after the owner approves: swap in each OK copy whose original is unchanged since
# phase 1 (mv on one filesystem is an atomic rename, so frames_ref names stay valid), and append
# decision 28's row to the run folder's recompress_manifest.tsv (name, original bytes, original
# sha256, new bytes, SSIM, PSNR, setting, ffmpeg version):
#   cat <manifest dir>/manifest_*.tsv | awk -F'\t' '$1 == "OK"' |
#   while IFS=$'\t' read -r st old mt sha new n0 n1 ss ps set ver f; do
#     d=$(dirname "$f"); c="$d/.$(basename "$f" .mp4).recompressed"
#     [ -f "$c" ] && [ "$(stat -c %s "$f")" = "$old" ] && [ "$(stat -c %Y "$f")" = "$mt" ] &&
#       touch -r "$f" "$c" && mv -f "$c" "$f" &&
#       printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(basename "$f")" "$old" "$sha" "$new" "$ss" "$ps" "$set" "$ver" >> "$d/recompress_manifest.tsv"
#   done
set -u
list=${1:?file list}
out=${2:?manifest dir}
FF=/storage/ice-shared/cs8803dml/project_mars_benji/envs/robolab/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2
crf=${VIDEO_CRF:-23}
min_ssim=${VIDEO_MIN_SSIM:-0.97}
setting="libx264 preset=slow crf=$crf pix_fmt=yuv420p faststart video-only"
ffver=$("$FF" -version | head -1 | cut -d' ' -f3)
task=${SLURM_ARRAY_TASK_ID:-0}
ntask=${SLURM_ARRAY_TASK_COUNT:-1}
jobid=${SLURM_JOB_ID:-$$}
mkdir -p "$out"
manifest="$out/manifest_$task.tsv"
# Frame count without decoding: framecrc prints one line per video packet (ffmpeg 7 prints no
# frame= count for a stream copy). Matches a decoded count (4,499 on a 5-minute episode).
frames() { "$FF" -nostdin -v error -i "$1" -map 0:v -c copy -f framecrc - | grep -vc '^#'; }

echo "task $task of $ntask on $(hostname -s): $setting, min SSIM $min_ssim, ffmpeg $ffver"
awk -v t="$task" -v n="$ntask" '(NR - 1) % n == t' "$list" | while IFS= read -r f; do
  [ -n "$f" ] && [ -f "$f" ] || continue
  d=$(dirname "$f")
  copy="$d/.$(basename "$f" .mp4).recompressed"
  [ -e "$copy" ] && continue
  grep -qF "$(basename "$f")" "$d/recompress_manifest.tsv" 2>/dev/null && continue
  "$FF" -nostdin -hide_banner -i "$f" 2>&1 | grep -q 'Constrained Baseline' || continue
  tmp="$copy.$jobid.tmp"
  old=$(stat -c %s "$f"); mtime=$(stat -c %Y "$f"); sha=$(sha256sum "$f" | cut -d' ' -f1)
  new=0; n0=""; n1=""; ssim=""; psnr=""; decode_err="not run"
  if "$FF" -nostdin -hide_banner -loglevel error -y -i "$f" -map 0:v -map_metadata 0 \
       -c:v libx264 -preset slow -crf "$crf" -pix_fmt yuv420p -movflags +faststart -f mp4 "$tmp"; then
    new=$(stat -c %s "$tmp")
    decode_err=$("$FF" -nostdin -v error -i "$tmp" -map 0:v -f null - 2>&1 | head -c 200)
    n0=$(frames "$f"); n1=$(frames "$tmp")
    q=$("$FF" -nostdin -hide_banner -i "$tmp" -i "$f" \
          -lavfi "[0:v]split[a0][a1];[1:v]split[b0][b1];[a0][b0]ssim;[a1][b1]psnr" -f null - 2>&1)
    ssim=$(echo "$q" | grep -oE 'All:[0-9.]+' | tail -1 | cut -d: -f2)
    psnr=$(echo "$q" | grep -oE 'average:[0-9.inf]+' | tail -1 | cut -d: -f2)
  fi
  if [ -z "$decode_err" ] && [ "${n0:-0}" -gt 0 ] && [ "$n0" = "$n1" ] && [ -n "$ssim" ] &&
     awk -v s="$ssim" -v m="$min_ssim" 'BEGIN { exit !(s >= m) }'; then
    mv -f "$tmp" "$copy" && status=OK || status=FAIL_RENAME
  else
    rm -f "$tmp"; status=FAIL
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$status" "$old" "$mtime" "$sha" "$new" "$n0" "$n1" "$ssim" "$psnr" "$setting" "$ffver" "$f" >> "$manifest"
done
echo "task $task done: $(cut -f1 "$manifest" 2>/dev/null | sort | uniq -c | tr '\n' ' ')"
