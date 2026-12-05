#!/usr/bin/env bash
#SBATCH -J campaign60
#SBATCH -p ice-gpu,ice-bw-gpu --gres=gpu:1 --constraint=gpu-l40s|gpu-a40|gpu-rtxpro-blackwell
#SBATCH -N 1 --cpus-per-task=6 --mem=64G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# One campaign cell on Isaac Sim 6.0.1 (prompt 03): one executor on one variant task, N episodes, resumable
# at episode level, with the campaign logging (physics substeps, pair forces, depth at each decision,
# visibility in every policy camera) and the scene log check. ops/submit_campaign60.sh builds the command.
#   sbatch <partition and GPU options from ops/campaign60.yaml> \
#     --export=ALL,CLEARANCE_CAMPAIGN_CONFIG=...,CLEARANCE_TASK_DIRS=...,CLEARANCE_TEMPLATE_ID=...,CLEARANCE_SERVER_FILE=... \
#     clearance-hub/ops/campaign60.sbatch <executor> <variant task>
# Environment:
#   CLEARANCE_CAMPAIGN_CONFIG  the run config (default clearance-hub/ops/campaign60.yaml)
#   CLEARANCE_CAMPAIGN_ROOT    run folders (default $TEAM/runs/campaign60); this job's is <root>/<executor>/<variant>/
#   CLEARANCE_TASK_DIRS        task folders of the generated variants (linked out of generated/, as the pilot does)
#   CLEARANCE_TEMPLATE_ID      the layout id of the episodes (the compiled set's spec hash)
#   CLEARANCE_PROFILE          log-check profile: scene (default), baseline (an unaltered task) or scripted
#   CLEARANCE_SERVER_FILE | CLEARANCE_SERVER   the policy server (not for scripted_ref), as in robolab60_baseline.sbatch
#   CLEARANCE_REQUEST_STORE    the server's record dir, for the bytes report
#   CLEARANCE_EPISODES, CLEARANCE_NUM_ENVS     override the run config's episodes per cell and environments per run
#   CLEARANCE_KEEPOUT, CLEARANCE_KEEPOUT_RADIUS   scripted_ref: none | geometric | semantic, and the radius in metres
#   CLEARANCE_SIM_SOURCE       installed (default) or checkout (clearance_sim from this workspace's checkout)
#   CLEARANCE_RUN_MINUTES      the run's own timeout (default: the job's limit less 20 minutes)
# Output: <root>/<executor>/<variant>/ holds RoboLab's episode_results.jsonl, the task folder with the logs,
# done/episode_<n>.json per episode whose log check passed, and bytes_<job>.json. Before the run, the result rows
# of episodes without a done marker are pruned, so RoboLab runs exactly those again (episode identity comes from the
# index: batch tag from the config, simulator seed = seed + run). Before each batch, the storage gate projects its
# bytes and refuses to start when free space minus the projection would fall below the floor of the run config.
# A failed job ends at once, without the debug hold (owner DECISION of December 4, 2026, hub #60, item 6: campaign
# episode jobs on both accounts). A check or debug job run through this script sets CLEARANCE_HOLD_FAIL_MIN (minutes,
# ops/gpu_hold.sh) to keep its GPU on failure; a refusal or an empty plan never holds.
set -uo pipefail
executor="${1:?usage: campaign60.sbatch <executor> <variant task>}"
variant="${2:?usage: campaign60.sbatch <executor> <variant task>}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source clearance-hub/ops/gpu_hold.sh
export CLEARANCE_HOLD_FAIL_MIN="${CLEARANCE_HOLD_FAIL_MIN:-0}"
trap 'gpu_hold_exit $?' EXIT
trap 'GPU_HOLD_OFF=1; exit 143' TERM INT
dev="$ENVS/clearance-$USER/dev/bin/python"
helper="$CODE/clearance-hub/scripts/campaign60.py"
config="${CLEARANCE_CAMPAIGN_CONFIG:-$CODE/clearance-hub/ops/campaign60.yaml}"
eval "$("$dev" "$helper" settings "$config" "$executor")" || { GPU_HOLD_OFF=1; exit 64; }
episodes="${CLEARANCE_EPISODES:-$CFG_EPISODES}"
envs="${CLEARANCE_NUM_ENVS:-$CFG_ENVS}"
root="${CLEARANCE_CAMPAIGN_ROOT:-$TEAM/runs/campaign60}"
# The cell's folder: <root>/<executor>/<variant>; the scripted reference runs one folder per keep-out mode.
cell="$executor"
[ "$CFG_POLICY" = scripted_ref ] && cell="$executor-${CLEARANCE_KEEPOUT:?scripted_ref needs CLEARANCE_KEEPOUT}"
out="$root/$cell/$variant"
profile="${CLEARANCE_PROFILE:-scene}"
mkdir -p "$out"
SIM60="${CLEARANCE_SIM60:-$CODE/clearance-sim}"
echo "campaign60 $executor / $variant: $episodes episode(s), $envs env(s) per run, batch tag $CFG_BATCH_TAG, seed $CFG_SEED, profile $profile"
echo "run folder $out; config $config; cameras $CFG_CAMERAS; template $CLEARANCE_TEMPLATE_ID"

# 1. Resume plan: prune the rows of undone episodes; which runs are still needed.
plan=$("$dev" "$helper" plan "$out" --task "$variant" --episodes "$episodes" --envs "$envs") || { GPU_HOLD_OFF=1; exit 1; }
echo "plan: $plan"
needed=$(python3 -c 'import json,sys; p=json.loads(sys.argv[1]); print(" ".join(map(str, p["needed_runs"])))' "$plan")
remaining=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["needed_episodes"])' "$plan")
runs=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["runs"])' "$plan")
if [ -z "$needed" ]; then echo "every episode is done; nothing to run"; echo "overall: PASS"; GPU_HOLD_OFF=1; exit 0; fi

# 2. Storage gate (owner floor, DECISIONS 2026-12-02).
"$dev" "$helper" storage "$config" "$executor" --episodes "$remaining" --team "$TEAM" || { echo "overall: REFUSED (storage)"; GPU_HOLD_OFF=1; exit 75; }

# 3. The policy server, unless the executor has none.
host=""; port=""
pick_server() {
  local files live=() file h p
  # shellcheck disable=SC2206
  files=($CLEARANCE_SERVER_FILE)
  for file in "${files[@]}"; do
    [ -s "$file" ] || continue
    read -r h p _ < "$file"
    [[ "$p" =~ ^[0-9]+$ ]] || continue
    if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(5); sys.exit(s.connect_ex(('$h',$p)))"; then live+=("$h $p"); fi
  done
  [ ${#live[@]} -gt 0 ] || return 1
  read -r host port <<< "${live[0]}"
}
server_args=()
if [ "$CFG_POLICY" != scripted_ref ]; then
  if [ -n "${CLEARANCE_SERVER_FILE:-}" ]; then
    for _ in $(seq 1 $(( ${CLEARANCE_SERVER_WAIT_MINUTES:-90} * 6 ))); do pick_server && break; sleep 10; done
    [ -n "$host" ] || { echo "no server answering among $CLEARANCE_SERVER_FILE"; GPU_HOLD_OFF=1; exit 1; }
  elif [ -n "${CLEARANCE_SERVER:-}" ]; then
    host="${CLEARANCE_SERVER%:*}"; port="${CLEARANCE_SERVER##*:}"
  else
    echo "set CLEARANCE_SERVER_FILE or CLEARANCE_SERVER (ops/serve_policy60.sbatch with --record-dir)" >&2; GPU_HOLD_OFF=1; exit 64
  fi
  server_args=(--remote-host "$host" --remote-port "$port")
fi

# 4. Container, device and render settings as ops/robolab60_baseline.sbatch.
task_dir_args=()
# shellcheck disable=SC2206
[ -n "${CLEARANCE_TASK_DIRS:-}" ] && task_dir_args=(--task-dirs benchmark $CLEARANCE_TASK_DIRS)
export ISAAC_EXEC_PWD="$EXT/RoboLab"
# Warp's kernel cache, one per Kit process (as ops/amp60_robolab_python.sh): several cells on one node
# compiling into the per-node cache at once raced on the .ptx files ("CUDA kernel build failed", jobs
# 7485265-68, 2026-12-02). Each Kit gets its own directory under the job's container /tmp, seeded from
# the node's cache when it exists, so it compiles only what is missing.
tmp_in="${TMPDIR:-/tmp}/$USER/isaac-tmp-${SLURM_JOB_ID}"
warp_dir="$tmp_in/warp-$$"
node_warp="$TEAM/cache/$USER/isaac-sim/$(hostname -s)/home/.cache/warp"
mkdir -p "$warp_dir"
[ -d "$node_warp" ] && cp -r "$node_warp"/. "$warp_dir"/ 2>/dev/null
export APPTAINERENV_WARP_CACHE_PATH="/tmp/warp-$$"
mig_uuid=""
case "${CUDA_VISIBLE_DEVICES:-}" in MIG-*) mig_uuid="${CUDA_VISIBLE_DEVICES%%,*}" ;; esac
[ -n "$mig_uuid" ] || mig_uuid=$(nvidia-smi -L 2>/dev/null | grep -oE "MIG-[0-9a-f-]+" | head -n 1 || true)
export APPTAINERENV_CUDA_VISIBLE_DEVICES="${mig_uuid:-0}"
case "${CLEARANCE_SIM_SOURCE:-installed}" in
  installed) ;;
  checkout) export APPTAINERENV_PYTHONPATH="$SIM60/src:$CODE/clearance-core/src"
            echo "clearance_sim and clearance_core imported from the checkouts" ;;
  *) echo "CLEARANCE_SIM_SOURCE must be installed or checkout" >&2; GPU_HOLD_OFF=1; exit 64 ;;
esac
drv=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1 | tr -d ' ')
run_envs=(); render_args=()
ngx_envs=("APPTAINER_BIND=/usr/lib64/libnvidia-ngx.so.$drv:/opt/nvextra/libnvidia-ngx.so.$drv,/usr/lib64/libnvidia-ngx.so.$drv:/opt/nvextra/libnvidia-ngx.so.1"
          "APPTAINERENV_LD_LIBRARY_PATH=/opt/nvextra")
case "$CFG_RENDER" in
  ngx_dlssq) run_envs=("${ngx_envs[@]}"); render_args=(--clearance-render dlss_mode=2) ;;
  ngx) run_envs=("${ngx_envs[@]}") ;;
  default) ;;
  *) echo "render must be ngx_dlssq, ngx or default" >&2; GPU_HOLD_OFF=1; exit 64 ;;
esac
extra_args=()
if [ "$CFG_POLICY" = scripted_ref ]; then
  extra_args=(--clearance-keepout "${CLEARANCE_KEEPOUT:?scripted_ref needs CLEARANCE_KEEPOUT}" --clearance-keepout-radius "${CLEARANCE_KEEPOUT_RADIUS:?}")
fi
limit_min=$(squeue -h -j "$SLURM_JOB_ID" -o %l | python3 -c 'import sys; s=sys.stdin.read().strip(); d,_,h=s.rpartition("-"); p=[int(x) for x in h.split(":")]; p=[0]*(3-len(p))+p; print((int(d) if d else 0)*1440+p[0]*60+p[1])' 2>/dev/null || echo 180)
run_minutes="${CLEARANCE_RUN_MINUTES:-$(( limit_min - 20 ))}"
nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv
echo "RoboLab $(git -C "$EXT/RoboLab" rev-parse HEAD), clearance-sim $(git -C "$SIM60" rev-parse HEAD 2>/dev/null), env robolab60, run timeout ${run_minutes} min"
echo "needed runs: $needed (of $runs); server ${host:-none}:${port:-}"

# 5. The run. RoboLab skips runs whose result rows exist (the done episodes); the rest run again.
# shellcheck disable=SC2206
cameras=($CFG_CAMERAS)
nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader,nounits -l 5 > "$out/gpu_memory_${SLURM_JOB_ID}.csv" &
smi=$!
started=$SECONDS
( env "${run_envs[@]}" timeout "${run_minutes}m" "$CODE/setup/isaac_exec.sh" "$ENVS/robolab60/bin/python" \
    "$SIM60/scripts/robolab_logged_run.py" \
    --policy "$CFG_POLICY" --headless --task "$variant" "${task_dir_args[@]}" --num-envs "$envs" --num-runs "$runs" \
    --seed "$CFG_SEED" "${server_args[@]}" --output-folder-name "$out" \
    --video-mode "${CLEARANCE_VIDEO_MODE:-all}" "${render_args[@]}" \
    --clearance-track auto --clearance-instr-level "$CFG_INSTR_LEVEL" --clearance-batch "$CFG_BATCH_TAG" \
    --clearance-template-id "${CLEARANCE_TEMPLATE_ID:-}" --clearance-reseed-per-run \
    --clearance-visibility-cameras "${cameras[@]}" --clearance-depth-cameras "${cameras[@]}" \
    --clearance-hold-steps "$CFG_HOLD_STEPS" --clearance-hold-steps-source "$CFG_HOLD_STEPS_SOURCE" "${extra_args[@]}" 2>&1
  echo "__exit $?" ) | python3 -u -c 'import sys, time
for line in sys.stdin: sys.stdout.write("%d %s" % (time.time(), line))' > "$out/run_${SLURM_JOB_ID}.log"
kill "$smi" 2>/dev/null
rc_run=$(sed -n 's/^[0-9]* __exit \([0-9]*\)$/\1/p' "$out/run_${SLURM_JOB_ID}.log" | tail -n 1); rc_run=${rc_run:-1}
elapsed=$((SECONDS - started))
grep -E "\[clearance\]|Traceback|Running .*Task|terminated with error" "$out/run_${SLURM_JOB_ID}.log" | cut -c1-200 | tail -n 25
echo "run exit $rc_run in ${elapsed}s for $remaining episode(s): $(( elapsed / (remaining > 0 ? remaining : 1) )) s per episode (log: $out/run_${SLURM_JOB_ID}.log)"
echo "peak GPU memory (MiB): $(cut -d, -f2 "$out/gpu_memory_${SLURM_JOB_ID}.csv" | sort -n | tail -n 1)"

# 6. Log check per run; a passing run's episodes get their done markers.
failed=0; marked=0
label_args=()
# shellcheck disable=SC2206
[ -n "${CLEARANCE_TASK_DIRS:-}" ] && label_args=(--task-dirs $CLEARANCE_TASK_DIRS)
for r in $needed; do
  if ! ls "$out/$variant"/clearance_run"$r"_env*.h5 >/dev/null 2>&1; then echo "MISSING run $r: no log"; failed=$((failed + 1)); continue; fi
  if "$dev" "$CODE/clearance-sim/scripts/check_robolab_log.py" "$out/$variant" --run "$r" --batch "$CFG_BATCH_TAG" --profile "$profile" "${label_args[@]}" > "$out/check_run${r}_${SLURM_JOB_ID}.txt" 2>&1; then
    tail -n 1 "$out/check_run${r}_${SLURM_JOB_ID}.txt"
    for e in $(seq 0 $((envs - 1))); do
      idx=$((r * envs + e)); [ "$idx" -lt "$episodes" ] || continue
      [ -e "$out/$variant/clearance_run${r}_env${e}.h5" ] || continue
      "$dev" "$helper" done "$out" --episode "$idx" --info "{\"job\": \"$SLURM_JOB_ID\", \"run\": $r, \"env_id\": $e, \"check\": \"check_run${r}_${SLURM_JOB_ID}.txt\", \"profile\": \"$profile\"}" >/dev/null
      marked=$((marked + 1))
    done
  else
    grep -E "^FAIL" "$out/check_run${r}_${SLURM_JOB_ID}.txt" | head -n 5; tail -n 1 "$out/check_run${r}_${SLURM_JOB_ID}.txt"; failed=$((failed + 1))
  fi
done

# 7. Bytes per episode, by part (prompt 03, 1c).
"$dev" "$helper" bytes "$out/$variant" ${CLEARANCE_REQUEST_STORE:+--request-store "$CLEARANCE_REQUEST_STORE"} --json "$out/bytes_${SLURM_JOB_ID}.json" || true
python3 - "$out/episode_results.jsonl" "$variant" <<'EOF2'
import json, sys
n = s = 0
try:
    for line in open(sys.argv[1]):
        r = json.loads(line)
        if r.get("env_name") == sys.argv[2]:
            n += 1; s += bool(r.get("success"))
except FileNotFoundError:
    pass
print("success {}: {}/{}".format(sys.argv[2], s, n))
EOF2
done_now=$(ls "$out/done" 2>/dev/null | wc -l)
echo "batch: $marked episode(s) marked done this job, $done_now of $episodes done in all, run exit $rc_run, $failed failed run check(s)"
if [ "$rc_run" = 0 ] && [ "$failed" = 0 ] && [ "$done_now" -ge "$episodes" ]; then echo "overall: PASS"; exit 0; fi
echo "overall: FAIL"
exit 1
