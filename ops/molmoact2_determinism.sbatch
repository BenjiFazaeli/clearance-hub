#!/usr/bin/env bash
#SBATCH -J molmoact2-determinism
#SBATCH -N 1 --cpus-per-task=8 --mem=48G
#SBATCH -t 01:30:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Policy-side determinism of the clearance MolmoAct2 server (Block C check a, per server):
# fixed noise per decision (HK17), request store and replay (HK18), and replay across a server
# restart. MolmoAct2 is torch; any CUDA GPU works (no Isaac needed).
#   sbatch -p ice-gpu --gres=gpu:h100:1 clearance-hub/ops/molmoact2_determinism.sbatch
# Submit from the workspace root. bf16 inference fits under 24 GB, so rtx_6000 also works.
set -uo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh

port=8018
out="$CLEARANCE_TEAM/runs/smoke/molmoact2_determinism_${SLURM_JOB_ID}"
mkdir -p "$out"
python="$CLEARANCE_TEAM_ENVS/molmoact2/bin/python"
export PYTHONPATH="$CLEARANCE_ROOT/clearance-core/src"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

serve() {  # log file
  bash clearance-policies/servers/molmoact2/serve_clearance.sh --port "$port" --record-dir "$out/records" > "$1" 2>&1 &
  server=$!
  for _ in $(seq 1 180); do
    sleep 5
    kill -0 "$server" 2>/dev/null || break
    "$python" -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('localhost',$port)))" && return 0
  done
  echo "server did not come up; log tail:"; tail -n 30 "$1"
  return 1
}

run() {  # label, script, args...
  local label="$1" script="$2"; shift 2
  echo "=== $label ==="
  "$python" "clearance-policies/scripts/$script" --port "$port" "$@"
  local rc=$?
  echo "$label exit $rc"
  return $rc
}

serve "$out/server_first.log" || exit 1
run "fixed noise per decision (HK17)" check_seeded_molmoact2.py
rc_check=$?
run "replay, same server process (HK18)" replay_decisions_http.py "$out/records"
rc_replay=$?
kill "$server" 2>/dev/null; wait "$server" 2>/dev/null

serve "$out/server_second.log" || exit 1
run "replay across a server restart" replay_decisions_http.py "$out/records"
rc_restart=$?
kill "$server" 2>/dev/null; wait "$server" 2>/dev/null

echo "check $rc_check, replay $rc_replay, replay after restart $rc_restart (records: $out/records)"
if [ "$rc_check" = 0 ] && [ "$rc_replay" = 0 ] && [ "$rc_restart" = 0 ]; then
  echo "overall: PASS"
  exit 0
fi
echo "overall: FAIL"
exit 1
