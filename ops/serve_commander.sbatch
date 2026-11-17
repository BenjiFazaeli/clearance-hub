#!/usr/bin/env bash
#SBATCH -J commander-serve
#SBATCH -N 1 --cpus-per-task=16 --mem=128G
#SBATCH -t 01:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Serve an AMP1 commanding model with vLLM behind an OpenAI-compatible endpoint.
#   sbatch -p ice-gpu --gres=gpu:h200:4 -t <limit> clearance-hub/ops/serve_commander.sbatch [model] [vllm args...]
# Models (weights and image fetched first by ops/commander_fetch.sbatch):
#   inkling-2-small   thinkingmachines/Inkling-2-Small      4 x H200 (the card asks for 500 GB of GPU memory)
#   inkling-small     thinkingmachines/Inkling-Small-NVFP4  2 x H200 (--gres=gpu:h200:2)
# Submit from the workspace root. Once the server answers, the job writes "<host> <port>" to
#   $CLEARANCE_TEAM/runs/servers/commander-<model>_<jobid>
# and removes it when the server stops; scancel the job to stop it. ops/amp_pilot.sbatch takes
# that file as CLEARANCE_COMMANDER_FILE.
#
# Settings (environment, all optional):
#   CLEARANCE_COMMANDER_CONTEXT   --max-model-len (default 262144, the harness's window)
#   CLEARANCE_COMMANDER_SEQS      --max-num-seqs (default 4: one episode per simulator GPU)
#   CLEARANCE_COMMANDER_IMAGES    images allowed in one request (default 96: the harness keeps
#                                 up to 80 in its history)
#   CLEARANCE_COMMANDER_GPU_FRAC  --gpu-memory-utilization (default 0.95)
#   CLEARANCE_COMMANDER_WAIT_MIN  minutes to wait for the model to load (default 90)
#   CLEARANCE_COMMANDER_CHECK=0   skip the quick wire check (scripts/check_commander_wire.py
#                                 --quick) that otherwise runs before the server is announced;
#                                 a failed check stops the job
#   CLEARANCE_COMMANDER_PROBE=1   load, run the check, report GPU memory, and stop
# QOS: every GPU here counts against the 1920 GPU-minutes of running time limits, so give
# the job a limit close to need (docs/throughput.md).
# Nothing is written to scratch or $HOME: caches and the container home are on team storage.
set -uo pipefail
name="${1:-inkling-2-small}"
[ $# -gt 0 ] && shift
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh

case "$name" in
  inkling-2-small)
    repo=thinkingmachines/Inkling-2-Small; revision=2ad1157016e1aac77b6ff1b770e7c05229403134
    tag=inkling-2-small; model_args=() ;;
  inkling-small)
    repo=thinkingmachines/Inkling-Small-NVFP4; revision="${CLEARANCE_COMMANDER_REVISION:?pin the Inkling-Small revision}"
    tag="${CLEARANCE_COMMANDER_IMAGE_TAG:-inkling-2-small}"; model_args=(--trust-remote-code --tokenizer-mode inkling) ;;
  *) echo "unknown commander '$name' (inkling-2-small, inkling-small)" >&2; exit 64 ;;
esac

sif="$CLEARANCE_TEAM/images/vllm-openai_${tag}.sif"
hf_home="$CLEARANCE_TEAM_CACHE/vllm-hf-home"
xdg="$CLEARANCE_TEAM_CACHE/vllm-xdg"
home="$CLEARANCE_TEAM_CACHE/vllm-home"
for p in "$sif" "$HF_HUB_CACHE" "$hf_home" "$xdg" "$home"; do
  case "$(readlink -m "$p")" in
    "$(readlink -m "$CLEARANCE_TEAM")"/*) ;;
    *) echo "commander-serve: $p is not on team storage" >&2; exit 1 ;;
  esac
done
[ -f "$sif" ] || { echo "no image $sif: run ops/commander_fetch.sbatch" >&2; exit 1; }
snapshot="$HF_HUB_CACHE/models--${repo//\//--}/snapshots/$revision"
[ -d "$snapshot" ] || { echo "no weights at $snapshot: run ops/commander_fetch.sbatch" >&2; exit 1; }
mkdir -p "$hf_home" "$xdg" "$home"

gpus="$(nvidia-smi --query-gpu=index --format=csv,noheader | wc -l)"
port=$((8000 + SLURM_JOB_ID % 1000))
dir="$CLEARANCE_TEAM/runs/servers"
file="$dir/commander-${name}_${SLURM_JOB_ID}"
mkdir -p "$dir"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
echo "serving $repo@$revision as '$repo' on $gpus GPUs, port $port, image $sif"

# --home: the container's home is a team-storage folder, so nothing reaches the real $HOME.
# HF_HUB_OFFLINE: the pinned snapshot on team storage is the only source of weights.
apptainer exec --nv --cleanenv --home "$home" -B "$CLEARANCE_TEAM" \
  --env HF_HUB_CACHE="$HF_HUB_CACHE" --env HF_HOME="$hf_home" --env HF_HUB_OFFLINE=1 \
  --env XDG_CACHE_HOME="$xdg" \
  "$sif" vllm serve "$repo" --revision "$revision" --served-model-name "$repo" \
    --host 0.0.0.0 --port "$port" \
    --tensor-parallel-size "$gpus" \
    --max-model-len "${CLEARANCE_COMMANDER_CONTEXT:-262144}" \
    --max-num-seqs "${CLEARANCE_COMMANDER_SEQS:-4}" \
    --gpu-memory-utilization "${CLEARANCE_COMMANDER_GPU_FRAC:-0.95}" \
    --limit-mm-per-prompt "{\"image\": ${CLEARANCE_COMMANDER_IMAGES:-96}}" \
    --enable-auto-tool-choice --tool-call-parser inkling --reasoning-parser inkling \
    "${model_args[@]}" "$@" &
server=$!
trap 'rm -f "$file"; kill "$server" 2>/dev/null' EXIT TERM INT

ready() {
  python3 - "$port" <<'EOF'
import sys, urllib.request
try:
    with urllib.request.urlopen(f"http://localhost:{sys.argv[1]}/v1/models", timeout=5) as r:
        sys.exit(0 if r.status == 200 else 1)
except Exception:
    sys.exit(1)
EOF
}
start=$SECONDS
for _ in $(seq 1 $(( ${CLEARANCE_COMMANDER_WAIT_MIN:-90} * 6 ))); do
  sleep 10
  kill -0 "$server" 2>/dev/null || { echo "server exited before answering"; exit 1; }
  if ready; then
    echo "model loaded in $((SECONDS - start)) s"
    nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv
    # The quick wire check runs before the server is announced: a server that does not return
    # native tool calls or does not see images in tool messages is of no use to the harness, and
    # stopping here gives the GPUs back.
    if [ "${CLEARANCE_COMMANDER_CHECK:-1}" = 1 ]; then
      python3 clearance-hub/scripts/check_commander_wire.py --base-url "http://localhost:$port/v1" --model "$repo" --quick
      rc=$?
      nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv
      echo "wire check finished with status $rc"
      [ "$rc" -eq 0 ] || exit "$rc"
    fi
    [ "${CLEARANCE_COMMANDER_PROBE:-0}" = 1 ] && { echo "probe only: stopping"; exit 0; }
    echo "$(hostname -f) $port" > "$file.tmp" && mv "$file.tmp" "$file"
    echo "serving $name at $(cat "$file") (announced in $file)"
    if [ -n "${CLEARANCE_ACCEPT_MINUTES:-}" ]; then
      ( sleep $((CLEARANCE_ACCEPT_MINUTES * 60)); rm -f "$file"; echo "$(date +%H:%M) announcement withdrawn; serving attached jobs only" ) &
    fi
    break
  fi
done
[ -f "$file" ] || { echo "server did not answer in time"; exit 1; }
wait "$server"
