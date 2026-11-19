#!/usr/bin/env bash
#SBATCH -J serve60
#SBATCH -N 1 --cpus-per-task=8 --mem=48G
#SBATCH -t 16:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# A clearance policy server for Isaac Sim 6 test and sweep jobs. Same as serve_policy.sbatch, but it
# announces in runs/servers60/, which the Isaac 5 sweep feeder never reads (it takes any
# runs/servers/<policy>_* file), so Isaac 5 jobs cannot attach to it.
#   sbatch -p ice-gpu --gres=gpu:l40s:1 clearance-hub/ops/serve_policy.sbatch <pi05|molmoact2|flux3> [server args...]
# Submit from the workspace root. Once the server listens, the job writes "<host> <port>" to
#   $CLEARANCE_TEAM/runs/servers/<name>_<jobid>
# RoboLab jobs take that file as CLEARANCE_SERVER_FILE (ops/robolab_baseline.sbatch) and wait
# for it. The file is removed when the server stops; scancel the job to stop it. Set
# CLEARANCE_ACCEPT_MINUTES to the time limit minus the longest client job, so the server stops
# taking new jobs while it can still finish the ones it has.
#
# Sharing is safe because requests are keyed: the sampling of each decision is fixed by
# (seed, episode, decision), whatever order requests arrive in, and episode ids carry the
# client's batch tag (its Slurm job id), so two jobs never share a key or a stored record.
# GPUs: pi05 on l40s, h100, h200 or a100; molmoact2 on any CUDA GPU with 24 GB; flux3 needs
# more than 24 GB (l40s, h100, h200). Never the AMD nodes: ask for an NVIDIA type by name.
set -uo pipefail
name="${1:?usage: serve_policy.sbatch <pi05|molmoact2|flux3> [server args...]}"
shift
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh

case "$name" in
  pi05) launcher=clearance-policies/servers/pi05/serve_clearance.sh ;;
  molmoact2) launcher=clearance-policies/servers/molmoact2/serve_clearance.sh ;;
  flux3) launcher=clearance-policies/servers/flux3/serve_clearance.sh ;;
  *) echo "unknown server '$name' (pi05, molmoact2, flux3)" >&2; exit 64 ;;
esac

port=$((8000 + SLURM_JOB_ID % 1000))
dir="$CLEARANCE_TEAM/runs/servers60"
file="$dir/${name}_${SLURM_JOB_ID}"
mkdir -p "$dir"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

bash "$launcher" --port "$port" "$@" &
server=$!
trap 'rm -f "$file"; kill "$server" 2>/dev/null' EXIT TERM INT
for _ in $(seq 1 240); do
  sleep 5
  kill -0 "$server" 2>/dev/null || { echo "server exited before listening"; exit 1; }
  if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('localhost',$port)))"; then
    echo "$(hostname -f) $port" > "$file.tmp" && mv "$file.tmp" "$file"
    echo "serving $name at $(cat "$file") (announced in $file)"
    # CLEARANCE_ACCEPT_MINUTES: withdraw the announcement after this long, so no new job attaches
    # to a server that will stop under it; jobs already attached are served until the end.
    if [ -n "${CLEARANCE_ACCEPT_MINUTES:-}" ]; then
      ( sleep $((CLEARANCE_ACCEPT_MINUTES * 60)); rm -f "$file"; echo "$(date +%H:%M) announcement withdrawn; serving attached jobs only" ) &
    fi
    break
  fi
done
[ -f "$file" ] || { echo "server did not listen in time"; exit 1; }
wait "$server"
