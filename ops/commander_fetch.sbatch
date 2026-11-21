#!/usr/bin/env bash
#SBATCH -J commander-fetch
#SBATCH -p ice-cpu
#SBATCH -N 1 --cpus-per-task=8 --mem=96G
#SBATCH -t 08:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Fetch what a self-hosted AMP1 commander needs: the vLLM image and the model weights.
#   sbatch clearance-hub/ops/commander_fetch.sbatch [repo] [revision] [image tag]
# Defaults: thinkingmachines/Inkling-2-Small at its pinned revision (393.5 GB, Apache-2.0,
# not gated: no token), image docker://vllm/vllm-openai:inkling-2-small.
# CLEARANCE_FETCH_PARTS chooses what to fetch: "image weights" (default), "image" or "weights";
# the two parts are independent, so two jobs can fetch them side by side.
# Submit from the workspace root. CPU only. Everything kept lands on team storage:
#   $CLEARANCE_TEAM/images/vllm-openai_<tag>.sif     the server image
#   $HF_HUB_CACHE/models--<org>--<name>              the weights
#   $CLEARANCE_TEAM_CACHE/{apptainer,hf-xet,vllm-*}  layer and download caches
# The image is assembled in the node's local /tmp (removed at the end): on team storage the
# build took over half an hour, and mksquashfs needs tens of GB of memory (job 7142357 was
# killed at 32 GB), hence --mem=96G.
# Nothing is written to scratch or $HOME; the job checks that before it starts.
# Safe to re-run: an existing image is kept and the download resumes.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh

repo="${1:-thinkingmachines/Inkling-2-Small}"
revision="${2:-2ad1157016e1aac77b6ff1b770e7c05229403134}"
tag="${3:-inkling-2-small}"
need_gb="${CLEARANCE_FETCH_NEED_GB:-450}"     # free space required before the download
parts="${CLEARANCE_FETCH_PARTS:-image weights}"
# Any environment with huggingface_hub downloads the weights; this one has it with hf_xet.
hf_python="${CLEARANCE_FETCH_PYTHON:-$CLEARANCE_TEAM_ENVS/flux3/bin/python}"

sif="$CLEARANCE_TEAM/images/vllm-openai_${tag}.sif"
export APPTAINER_CACHEDIR="$CLEARANCE_TEAM_CACHE/apptainer"
export APPTAINER_TMPDIR="/tmp/$USER/apptainer-$SLURM_JOB_ID"   # node-local, removed at exit
trap 'rm -rf "$APPTAINER_TMPDIR"' EXIT
xet="$CLEARANCE_TEAM_CACHE/hf-xet"
hf_home="$CLEARANCE_TEAM_CACHE/vllm-hf-home"
xdg="$CLEARANCE_TEAM_CACHE/vllm-xdg"
home="$CLEARANCE_TEAM_CACHE/vllm-home"

# Every path this job writes to must be on team storage.
for p in "$sif" "$HF_HUB_CACHE" "$APPTAINER_CACHEDIR" "$xet" "$hf_home" "$xdg" "$home"; do
  r="$(readlink -m "$p")"
  printf '%-70s -> %s\n' "$p" "$r"
  case "$r" in
    "$(readlink -m "$CLEARANCE_TEAM")"/*) ;;
    *) echo "commander-fetch: $p is not on team storage" >&2; exit 1 ;;
  esac
done
mkdir -p "$(dirname "$sif")" "$APPTAINER_CACHEDIR" "$APPTAINER_TMPDIR" "$xet" "$hf_home" "$xdg" "$home"

usage() { pace-quota 2>/dev/null | grep -E '^(Home|Scratch):' || true; df -h "$CLEARANCE_TEAM" | tail -n 1; }
echo "== storage before"; usage
free_gb="$(df --output=avail -BG "$CLEARANCE_TEAM" | tail -n 1 | tr -dc '0-9')"
[ "$free_gb" -ge "$need_gb" ] || { echo "only ${free_gb} GB free on team storage, need ${need_gb}" >&2; exit 1; }

case " $parts " in *" image "*)
  echo "== image docker://vllm/vllm-openai:${tag} -> $sif"
  [ -f "$sif" ] || apptainer pull "$sif" "docker://vllm/vllm-openai:${tag}"
  ls -lh "$sif"
  apptainer exec --cleanenv --home "$home" -B "$CLEARANCE_TEAM" --env XDG_CACHE_HOME="$xdg" "$sif" \
    python3 -c "import vllm, torch, transformers; print('vllm', vllm.__version__, 'torch', torch.__version__, 'transformers', transformers.__version__)"
  ;;
esac

case " $parts " in *" weights "*)
  echo "== weights $repo@$revision -> $HF_HUB_CACHE"
  HF_HOME="$hf_home" HF_XET_CACHE="$xet" XDG_CACHE_HOME="$xdg" HOME="$home" \
    "$hf_python" - "$repo" "$revision" <<'EOF'
import sys
import huggingface_hub
from huggingface_hub import snapshot_download

print("huggingface_hub", huggingface_hub.__version__)
path = snapshot_download(repo_id=sys.argv[1], revision=sys.argv[2], max_workers=8)
print("snapshot at", path)
EOF
  # The chunk cache is only a download aid; the files are complete in $HF_HUB_CACHE.
  du -sh "$xet" 2>/dev/null || true
  rm -rf "$xet"
  du -sh "$HF_HUB_CACHE/models--${repo//\//--}"
  # huggingface_hub writes some cache files (trees/*.json) mode 600, which blocks the other
  # team account from loading the checkpoint offline (FLUX smoke, 2026-11-20).
  find "$HF_HUB_CACHE" -type f ! -perm -g=r -exec chmod g+r {} +
  ;;
esac
echo "== storage after"; usage
echo "overall: DONE"
