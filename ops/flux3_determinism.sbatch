#!/usr/bin/env bash
#SBATCH -J flux3-determinism
#SBATCH -N 1 --cpus-per-task=8 --mem=64G
#SBATCH -t 02:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Policy-side determinism of the clearance FLUX 3 Action server (Block C check a, per server):
# fixed sampling per decision (HK17), request store and replay (HK18), and replay across a
# server restart. The server runs eagerly (no torch.compile): compiled runs are not
# bit-identical across processes per upstream.
#   sbatch -p ice-gpu --gres=gpu:l40s:1 clearance-hub/ops/flux3_determinism.sbatch
# Submit from the workspace root. BF16 needs well over 24 GB; use l40s (46 GB), h100 or h200.
set -uo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh

if [ ! -d "$HF_HUB_CACHE/models--black-forest-labs--flux-3-action-droid" ]; then
  echo "checkpoint not in $HF_HUB_CACHE: accept the gate on huggingface.co and run"
  echo "bash clearance-hub/ops/flux3_fetch.sh at a terminal first (it prompts for the token)."
  exit 69
fi

port=8019
out="$CLEARANCE_TEAM/runs/smoke/flux3_determinism_${SLURM_JOB_ID}"
mkdir -p "$out"
python="$CLEARANCE_TEAM_ENVS/flux3/bin/python"
export PYTHONPATH="$CLEARANCE_ROOT/clearance-core/src"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

serve() {  # log file
  bash clearance-policies/servers/flux3/serve_clearance.sh --port "$port" --record-dir "$out/records" > "$1" 2>&1 &
  server=$!
  for _ in $(seq 1 240); do
    sleep 5
    kill -0 "$server" 2>/dev/null || break
    "$python" -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('localhost',$port)))" && return 0
  done
  echo "server did not come up; log tail:"; tail -n 30 "$1"
  return 1
}

serve "$out/server_first.log" || exit 1
echo "=== fixed sampling per decision (HK17) ==="
"$python" clearance-policies/scripts/check_seeded_flux3.py --port "$port"
rc_check=$?
echo "=== replay, same server process (HK18) ==="
"$python" clearance-policies/scripts/check_seeded_flux3.py --port "$port" --replay "$out/records"
rc_replay=$?
kill "$server" 2>/dev/null; wait "$server" 2>/dev/null

serve "$out/server_second.log" || exit 1
echo "=== replay across a server restart ==="
"$python" clearance-policies/scripts/check_seeded_flux3.py --port "$port" --replay "$out/records"
rc_restart=$?
kill "$server" 2>/dev/null; wait "$server" 2>/dev/null

echo "check $rc_check, replay $rc_replay, replay after restart $rc_restart (records: $out/records)"
if [ "$rc_check" = 0 ] && [ "$rc_replay" = 0 ] && [ "$rc_restart" = 0 ]; then
  echo "overall: PASS"
  exit 0
fi
echo "overall: FAIL"
exit 1
