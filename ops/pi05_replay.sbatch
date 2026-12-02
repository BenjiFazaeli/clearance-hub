#!/usr/bin/env bash
#SBATCH -J pi05-replay
#SBATCH -N 1 --cpus-per-task=8 --mem=64G
#SBATCH -t 01:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Replay a pi0.5 request store against a fresh clearance pi0.5 server (HK18): every stored request is
# sent again with its keys and the chunk must come back bit-identical, across the server restart that
# a new job is. A check job of the campaign (prompt 03, step 4; Lane A step 5), not a rollout.
#   sbatch -p ice-gpu --gres=gpu:1 --constraint="gpu-l40s|gpu-h100|gpu-h200|A100-80GB" \
#       clearance-hub/ops/pi05_replay.sbatch <record dir> [<record dir> ...]
# <record dir> is a server's --record-dir (one folder per episode, decision_<n>.npz each), e.g.
# $CLEARANCE_TEAM/runs/campaign60_smoke/request_store/pi05. Submit from the workspace root.
set -uo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
[ $# -gt 0 ] || { echo "name at least one record dir" >&2; exit 64; }
port=$((8100 + SLURM_JOB_ID % 800))
python="$CLEARANCE_TEAM_ENVS/openpi/bin/python"
export PYTHONPATH="$CLEARANCE_ROOT/clearance-core/src${PYTHONPATH:+:$PYTHONPATH}"
log="$CLEARANCE_TEAM/runs/smoke/pi05_replay_${SLURM_JOB_ID}.server.log"; mkdir -p "$(dirname "$log")"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
bash clearance-policies/servers/pi05/serve_clearance.sh --port "$port" > "$log" 2>&1 &
server=$!
up=0
for _ in $(seq 1 240); do
  sleep 5
  kill -0 "$server" 2>/dev/null || break
  if "$python" -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('localhost',$port)))"; then up=1; break; fi
done
[ "$up" = 1 ] || { echo "server did not come up; log tail:"; tail -n 30 "$log"; exit 1; }
rc=0
for records in "$@"; do
  echo "=== replay $records ==="
  "$python" clearance-policies/scripts/replay_decisions.py "$records" --port "$port" || rc=1
done
kill "$server" 2>/dev/null; wait "$server" 2>/dev/null
if [ "$rc" = 0 ]; then echo "overall: PASS (every stored chunk came back bit-identical)"; exit 0; fi
echo "overall: FAIL"; exit 1
