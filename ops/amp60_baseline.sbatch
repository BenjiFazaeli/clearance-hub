#!/usr/bin/env bash
#SBATCH -J baseline60-amp1
#SBATCH -p ice-gpu,ice-bw-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=gpu-l40s|gpu-a40|gpu-rtxpro-blackwell
#SBATCH -N 1 --cpus-per-task=8 --mem=72G
#SBATCH -t 01:30:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# AMP1 episodes on Isaac Sim 6.0.1 with clearance state logging: the amp-split harness (coder and
# vision model split, vision mode vdm) on RoboLab v0.3.3, one L40S, A40 or Blackwell MIG slice.
#   sbatch -J baseline60-amp1-stub -t 01:00:00 clearance-hub/ops/amp60_baseline.sbatch stub BananaInBowlTask,BananaOnPlateTask 2
#   sbatch -t <limit> clearance-hub/ops/amp60_baseline.sbatch real <tasks> <runs>     (ops/submit_amp60.sh does this)
#     stub   both seats are scripts/amp60/stub_model.py on this node (a fixed script, not a model);
#            a pipeline test whose episodes are never results
#     real   both seats are the servers ops/serve_amp60.sbatch announced in $CLEARANCE_TEAM/runs/servers60
#     tasks  comma-separated RoboLab task names;  runs  episodes per task (--num-runs; run indices 0..runs-1)
# Submit from the workspace root. Adapted from amp-split ops/episode.sbatch (commit 37bcca9), with
# Clearance's names and folders (DECISIONS 2026-11-23). The harness, its kernel sandbox
# (bubblewrap) and its robot server run on the host; the RoboLab process runs in the Isaac
# container through ops/amp60_robolab_python.sh.
#
# Every harness setting comes from the profile (CLEARANCE_AMP_PROFILE, default patch-0018;
# ops/amp_profiles/, ops/amp60_env.sh): checkout, environment, expected tree, harness, prompt,
# model keys, flags, limits, render, models file. The job refuses to start when the checkout is
# not at the profile's tree or has uncommitted changes, and when a server's context differs.
#
# The run folder is resumable: RoboLab skips run indices that have a results row, so a job that
# ended early is submitted again with the same folder and runs only what is missing. The harness
# is interrupted (SIGINT) CLEARANCE_AMP_RUN_MINUTES after it starts, so that the checks below
# still run inside the time limit; an episode in flight at that moment is run again by the next
# job. Each job appends the run indices it added to <run folder>/jobs.jsonl. A real job whose
# run indices are all done already ends at once with PASS; one that finds its servers gone or
# with less time left than one episode ends without holding its GPU (nothing to fix there).
#
# Logging (CLEARANCE_AMP_LOG=1, the default): the same clearance state log as the pi0.5 and
# FLUX 3 Action baseline jobs (every rigid object tracked, hold length 2 steps, L0, batch tag =
# this job's id), one clearance_run<run>_env0.h5 beside RoboLab's run_<run>.hdf5; then the link
# from each row to the harness's motion call (clearance-sim scripts/amp_motion_index.py). Checks
# after the run: the harness's own records and traces (scripts/amp60/check_episode.py), the
# profile's settings in every episode (scripts/amp_baseline.py profile), and the state logs
# against RoboLab's recording (clearance-sim scripts/check_robolab_log.py --profile amp1).
# In a real job, an episode whose only failure is the harness's records check counts as valid when its
# own state log passes (owner DECISION of December 4, 2026, hub #60, item 6): the check is waived for it
# (scripts/amp60/waive_harness_check.py) and the episode is listed in <run folder>/harness_check_waived.jsonl.
#
# Environment (optional):
#   CLEARANCE_AMP_PROFILE      harness profile (patch-0018)
#   CLEARANCE_AMP_OUTPUT       the run folder (default <profile folder>/stub/<jobid> for stub;
#                              required for real: ops/submit_amp60.sh sets <profile folder>/<root>/<group>)
#   CLEARANCE_AMP_RUN_MINUTES  minutes the harness may run (default: this job's time left, less 25)
#   CLEARANCE_AMP_CODER_JOB, CLEARANCE_AMP_VISION_JOB   the server jobs whose announcements to
#                              use (default: the newest of each); a named job that left the
#                              queue ends the wait at once
#   CLEARANCE_AMP_WAIT_MIN     minutes to wait for the announcements (20)
#   CLEARANCE_AMP_HOLD_AFTER_MIN  minutes to hold the servers' idle stop off after this job (0)
#   CLEARANCE_AMP_SLOTS        simulator instances on the GPU, 1 or 2 (2); two need two or more tasks
#   CLEARANCE_AMP_LOG          1 (default) or 0: clearance state logging off, the harness alone
#   CLEARANCE_SIM60            clearance-sim checkout whose scripts check the logs (default
#                              $CODE/clearance-sim; keep it on the commit installed in robolab60)
#   CLEARANCE_AMP_SIM_SRC      a clearance-sim src folder put first on the container's PYTHONPATH,
#                              for a check before robolab60 is reinstalled; unset in production.
#                              It must be a path the container sees: under $CODE (the
#                              ~/scratch/DML_F26/main_proj form, not /storage/...) or team storage
#   CLEARANCE_HOLD_FAIL_MIN    minutes a failed job keeps its GPU (ops/gpu_hold.sh): 0 for real (campaign
#                              episode jobs end at once on failure, owner DECISION of December 4, 2026,
#                              hub #60, item 6), 60 for stub (a pipeline test keeps the hold of November 19)
set -euo pipefail
mode="${1:?usage: amp60_baseline.sbatch stub|real <tasks> [runs]}"
tasks="${2:?usage: amp60_baseline.sbatch stub|real <tasks> [runs]}"
runs="${3:-1}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source "$CODE/clearance-hub/ops/amp60_env.sh"
# shellcheck source=/dev/null
source "$HUB/ops/gpu_hold.sh"
amp60_load_profile
# A failure holds the GPU for a retry in place (owner rule 2026-11-19); an scancel does not.
trap 'gpu_hold_exit $?' EXIT
trap 'GPU_HOLD_OFF=1; exit 143' TERM INT
job=$SLURM_JOB_ID
[[ "$tasks" =~ ^[A-Za-z0-9_]+(,[A-Za-z0-9_]+)*$ ]] || { echo "not a comma-separated task list: $tasks" >&2; exit 64; }
[[ "$runs" =~ ^[1-9][0-9]*$ ]] || { echo "runs must be a positive integer, not $runs" >&2; exit 64; }
slots="${CLEARANCE_AMP_SLOTS:-2}"
case "$slots" in 1|2) ;; *) echo "CLEARANCE_AMP_SLOTS must be 1 or 2, not $slots" >&2; exit 64 ;; esac
logging="${CLEARANCE_AMP_LOG:-1}"
case "$mode" in
  stub) out="${CLEARANCE_AMP_OUTPUT:-$AMP60_PROFILE_DIR/stub/$job}" ;;
  real) out="${CLEARANCE_AMP_OUTPUT:?real runs name their run folder (ops/submit_amp60.sh)}" ;;
  *) echo "mode must be stub or real, not $mode" >&2; exit 64 ;;
esac
if [ "$mode" = real ]; then export CLEARANCE_HOLD_FAIL_MIN="${CLEARANCE_HOLD_FAIL_MIN:-0}"; fi
echo "on failure this job holds its GPU for ${CLEARANCE_HOLD_FAIL_MIN:-60} min"
case "$(readlink -m "$out")" in
  "$(readlink -m "$TEAM")"/*) ;;
  *) echo "$out is not on team storage" >&2; exit 1 ;;
esac
mkdir -p "$out" "$AMP60_CACHE/home"
export HOME=$AMP60_CACHE/home      # nothing the harness or its children write reaches the real $HOME
SIM="${CLEARANCE_SIM60:-$CODE/clearance-sim}"

amp60_check_harness
tree="$(amp60_harness_tree)"

# A group whose run indices are all done has nothing to run: end here, before any server or GPU
# work, so a later round may name every group again and only the unfinished ones do anything.
if [ "$mode" = real ] && python3 "$HUB/scripts/amp_baseline.py" status "$out" --tasks "$tasks" --runs "$runs"; then
  echo "overall: PASS (nothing to run: every run index of $tasks is done in $out)"
  exit 0
fi

alive() {   # url: the server lists its models
  python3 - "$1" <<'EOF'
import sys, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1].rstrip("/") + "/models", timeout=10) as r:
        sys.exit(0 if r.status == 200 else 1)
except Exception:
    sys.exit(1)
EOF
}

# Minutes the harness may run: this job's time left, less the checks and RoboLab's teardown.
left="$(amp60_minutes_left "$job")"
run_min="${CLEARANCE_AMP_RUN_MINUTES:-$(( left - 25 ))}"
wall_min=$(( AMP_PROFILE_WALL_S / 60 ))

stub_pids=()
if [ "$mode" = stub ]; then
  coder_port=$((40000 + (job % 5000) * 2)); vision_port=$((coder_port + 1))
  python3 "$HUB/scripts/amp60/stub_model.py" --port "$coder_port" --log "$out/stub_coder.jsonl" > "$out/stub_coder.log" 2>&1 &
  stub_pids+=($!)
  python3 "$HUB/scripts/amp60/stub_model.py" --port "$vision_port" --log "$out/stub_vision.jsonl" > "$out/stub_vision.log" 2>&1 &
  stub_pids+=($!)
  trap 'rc=$?; kill "${stub_pids[@]}" 2>/dev/null; gpu_hold_exit $rc' EXIT
  sleep 2
  export CLEARANCE_AMP_CODER_URL="http://127.0.0.1:$coder_port/v1" CLEARANCE_AMP_VISION_URL="http://127.0.0.1:$vision_port/v1"
  echo "STAND-IN seats (a fixed script, not a model): coder $CLEARANCE_AMP_CODER_URL, vision $CLEARANCE_AMP_VISION_URL"
else
  # Each seat's announcement: from CLEARANCE_AMP_CODER_JOB / CLEARANCE_AMP_VISION_JOB, else the newest.
  coder_file=""; vision_file=""; misses=0
  for _ in $(seq 1 $(( ${CLEARANCE_AMP_WAIT_MIN:-20} * 6 ))); do
    cj="${CLEARANCE_AMP_CODER_JOB:-}"; vj="${CLEARANCE_AMP_VISION_JOB:-}"
    if [ -n "$cj" ]; then c="$AMP60_SERVERS/amp1-${AMP_PROFILE_CODER}_$cj"
    else c="$(ls -t "$AMP60_SERVERS"/amp1-"${AMP_PROFILE_CODER}"_* 2>/dev/null | head -n 1 || true)"; fi
    if [ -n "$vj" ]; then v="$AMP60_SERVERS/amp1-${AMP_PROFILE_VISION}_$vj"
    else v="$(ls -t "$AMP60_SERVERS"/amp1-"${AMP_PROFILE_VISION}"_* 2>/dev/null | head -n 1 || true)"; fi
    if [ -n "$c" ] && [ -s "$c" ] && [ -n "$v" ] && [ -s "$v" ]; then coder_file=$c; vision_file=$v; break; fi
    gone=""
    for named in $cj $vj; do
      [ -n "$(squeue -h -j "$named" -o %i 2>/dev/null || true)" ] || gone="$named"
    done
    if [ -n "$gone" ]; then misses=$(( misses + 1 )); else misses=0; fi
    [ "$misses" -lt 3 ] || { echo "server job $gone left the queue without announcing: not starting" >&2; GPU_HOLD_OFF=1; exit 1; }
    sleep 10
  done
  [ -n "$coder_file" ] || { echo "no AMP1 coder and vision servers announced in $AMP60_SERVERS: not starting" >&2; GPU_HOLD_OFF=1; exit 1; }
  read -r chost cport < "$coder_file"; read -r vhost vport < "$vision_file"
  export CLEARANCE_AMP_CODER_URL="http://$chost:$cport/v1" CLEARANCE_AMP_VISION_URL="http://$vhost:$vport/v1"
  alive "$CLEARANCE_AMP_CODER_URL" || { echo "coder server $CLEARANCE_AMP_CODER_URL ($coder_file) does not answer: not starting" >&2; GPU_HOLD_OFF=1; exit 1; }
  alive "$CLEARANCE_AMP_VISION_URL" || { echo "vision server $CLEARANCE_AMP_VISION_URL ($vision_file) does not answer: not starting" >&2; GPU_HOLD_OFF=1; exit 1; }
  echo "coder $CLEARANCE_AMP_CODER_URL ($coder_file), vision $CLEARANCE_AMP_VISION_URL ($vision_file)"
  # Each server's context must be the profile's and the one the harness trims to (the models
  # file's context_tokens, read through the harness's own loader): a coder served shorter refuses
  # requests the harness thinks fit, and one served longer is a different protocol.
  AMP_MODELS_FILE="$AMP_PROFILE_MODELS_FILE" "$AMP_PROFILE_ENV/bin/python" - \
      "$AMP_PROFILE_CODER" "$CLEARANCE_AMP_CODER_URL" "$AMP_PROFILE_CODER_CONTEXT" \
      "$AMP_PROFILE_VISION" "$CLEARANCE_AMP_VISION_URL" "$AMP_PROFILE_VISION_CONTEXT" <<'EOF' || { echo "a server's context differs from the profile or the models file: not starting" >&2; exit 1; }
import json, sys, urllib.request
from amp.agents import factory, models
bad = 0
argv = sys.argv[1:]
for key, url, profile in zip(argv[0::3], argv[1::3], argv[2::3]):
    want = factory.build_llm(models.profile(key)).context_tokens
    with urllib.request.urlopen(url.rstrip("/") + "/models", timeout=10) as r:
        got = (json.load(r).get("data") or [{}])[0].get("max_model_len")
    print(f"{key}: server max_model_len {got}, models file context_tokens {want}, profile {profile}")
    bad |= not (got == want == int(profile))
sys.exit(bad)
EOF
  coder_job="${coder_file##*_}"; vision_job="${vision_file##*_}"
  # Both servers must outlast the harness: a server that stops mid-episode wastes the episode.
  # A job that starts late runs for what the servers have left, if that is room for an episode.
  for sj in "$coder_job" "$vision_job"; do
    mins="$(amp60_minutes_left "$sj")"
    echo "server job $sj: $mins min left; the harness would run $run_min min"
    [ "$mins" -ge $(( run_min + 5 )) ] || run_min=$(( mins - 5 ))
  done
  [ "$run_min" -ge $(( wall_min + 20 )) ] \
    || { echo "only $run_min min left on the servers or this job, less than one episode ($wall_min min) and its start: not starting" >&2; GPU_HOLD_OFF=1; exit 1; }
  # When this job ends, hold the servers' idle stop off for CLEARANCE_AMP_HOLD_AFTER_MIN minutes,
  # so that an episode job queued after this one finds them still up.
  hold_after="${CLEARANCE_AMP_HOLD_AFTER_MIN:-0}"
  trap 'rc=$?; gpu_hold_exit $rc; [ "$hold_after" = 0 ] || touch -d "+$hold_after minutes" "$AMP60_RUNS/serve/$coder_job/keepalive" "$AMP60_RUNS/serve/$vision_job/keepalive" 2>/dev/null || true' EXIT
fi
[ "$run_min" -ge 10 ] || { echo "run minutes $run_min: the time limit leaves no room to run" >&2; GPU_HOLD_OFF=1; exit 1; }
echo "mode $mode, profile $AMP_PROFILE_NAME (tree $tree), harness $AMP_PROFILE_HARNESS, flags ${AMP_PROFILE_FLAGS[*]}, tasks $tasks x $runs, $slots slot(s) on the GPU, limits $AMP_PROFILE_MAX_TURNS turns / $AMP_PROFILE_WALL_S s, Isaac Sim 6 ($AMP_PROFILE_ROBOLAB_ENV), state logging $logging, harness run limit $run_min min, output $out"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

export AMP_ROBOLAB_ROOT="$AMP_PROFILE_ROBOLAB_ROOT"
export AMP_ROBOLAB_PYTHON="$HUB/ops/amp60_robolab_python.sh"
export AMP_MODELS_FILE="$AMP_PROFILE_MODELS_FILE"
export CLEARANCE_AMP_ROBOLAB_ENV="$AMP_PROFILE_ROBOLAB_ENV"
# The harness's temporary files (its driver socket among them) go inside the folder the
# container sees as /tmp; ops/amp60_robolab_python.sh maps the paths.
export CLEARANCE_AMP_TMP_BASE="${TMPDIR:-/tmp}"
tmp_in="$CLEARANCE_AMP_TMP_BASE/$USER/isaac-tmp-$job"
mkdir -p "$tmp_in/amp"
export TMPDIR="$tmp_in/amp"
amp="$AMP_PROFILE_ENV/bin/amp"
gateway=$((20000 + job % 10000))        # two jobs on one node must not share the harness's ports
servers=$((30000 + (job % 5000) * 2))   # slot i uses servers + i: two per job, so jobs J and J+1 do not meet
# A shared node may already have a listener on a computed port (another user's process held 35345 on
# atl1-1-02-003-31-0, job 7487672, 2026-12-02; the harness refuses to start): move past any port in use.
port_busy() { ss -ltn 2>/dev/null | awk '{print $4}' | grep -qE ":$1\$"; }
while port_busy "$gateway"; do gateway=$((gateway + 1)); done
while port_busy "$servers" || port_busy "$((servers + 1))"; do servers=$((servers + 2)); done
echo "harness ports: gateway $gateway, robot servers $servers and $((servers + 1))"

# Clearance state logging in the simulator process (clearance_sim.adapters.robolab.amp_run): the
# same settings as ops/robolab60_baseline.sbatch.
sim_commit="$(git -C "$SIM" rev-parse HEAD 2>/dev/null || echo unknown)"
installed="$(grep -m1 '^clearance-sim ' "$AMP_PROFILE_ROBOLAB_ENV/clearance-install.txt" 2>/dev/null | awk '{print $2}' || true)"
export CLEARANCE_AMP_LOG="$logging"
export CLEARANCE_AMP_BATCH="$job"
export CLEARANCE_AMP_TRACK=auto
export CLEARANCE_AMP_INSTR_LEVEL=L0
export CLEARANCE_AMP_HOLD_STEPS=2
export CLEARANCE_AMP_HOLD_STEPS_SOURCE="spec 8.1: worst value held for at least two consecutive control steps"
CLEARANCE_AMP_HARNESS="$(python3 - "$AMP_PROFILE_NAME" "$tree" "$AMP_PROFILE_HARNESS" "$AMP_PROFILE_PROMPT" \
    "$AMP_PROFILE_CODER" "$AMP_PROFILE_VISION_MODE" "$AMP_PROFILE_VISION" "$AMP_PROFILE_MAX_TURNS" "$AMP_PROFILE_WALL_S" \
    "${AMP_PROFILE_RENDER:-}" "$out" "$mode" "${CLEARANCE_AMP_SIM_SRC:+$sim_commit}" "$installed" "${AMP_PROFILE_FLAGS[@]}" <<'EOF'
import json, sys
a = sys.argv[1:]
print(json.dumps({"profile": a[0], "harness_tree": a[1], "harness": a[2], "prompt": a[3], "coder": a[4],
                  "vision_mode": a[5], "vision_model": a[6], "max_turns": int(a[7]), "wall_s": int(a[8]),
                  "render": a[9] or None, "run_folder": a[10], "commander": "stand-in script" if a[11] == "stub" else "models",
                  "clearance_sim_src_override": a[12] or None, "clearance_sim_installed": a[13] or None,
                  "flags": a[14:]}, sort_keys=True))
EOF
)"
export CLEARANCE_AMP_HARNESS

cd "$out"
echo "ml-amp-split $(git -c safe.directory="$AMP_PROFILE_SRC" -C "$AMP_PROFILE_SRC" rev-parse --short HEAD), RoboLab $(git -c safe.directory="$AMP_ROBOLAB_ROOT" -C "$AMP_ROBOLAB_ROOT" rev-parse --short HEAD), clearance-sim scripts $sim_commit, installed in robolab60 ${installed:-unknown}${CLEARANCE_AMP_SIM_SRC:+, container imports clearance_sim from $CLEARANCE_AMP_SIM_SRC}"

# The container's RoboLab process must import the profile's checkout (the harness puts its own
# src first on PYTHONPATH; this is the same path, checked here once), and the logger's module.
where="$(PYTHONPATH="$AMP_PROFILE_SRC/src" "$AMP_ROBOLAB_PYTHON" -c 'import amp, os; print(os.path.dirname(amp.__file__))' 2>/dev/null | tail -n 1 || true)"
echo "container imports amp from $where"
[ "$where" = "$AMP_PROFILE_SRC/src/amp" ] || { echo "the container does not import $AMP_PROFILE_SRC" >&2; exit 1; }
if [ "$logging" = 1 ]; then
  has="$(PYTHONPATH="$AMP_PROFILE_SRC/src" "$AMP_ROBOLAB_PYTHON" -c 'import clearance_sim.amp_trace, clearance_sim.adapters.robolab.amp_run as m; print(m.__file__)' 2>&1 | tail -n 1 || true)"
  echo "container imports the AMP1 logger from $has"
  # A checkout named by CLEARANCE_AMP_SIM_SRC must be the one the container resolves: a path it does not
  # see (the /storage/ice1 form of the workspace) falls back to the installed package without a word.
  if [ -n "${CLEARANCE_AMP_SIM_SRC:-}" ]; then
    case "$has" in "${CLEARANCE_AMP_SIM_SRC%/}"/*) ;; *) echo "CLEARANCE_AMP_SIM_SRC=$CLEARANCE_AMP_SIM_SRC, but the container imports the AMP1 logger from $has: name the checkout by a path the container sees (under \$CODE or team storage)" >&2; GPU_HOLD_OFF=1; exit 1 ;; esac
  fi
  case "$has" in */amp_run.py) ;; *) echo "the container has no clearance_sim.adapters.robolab.amp_run: reinstall the clearance packages into robolab60 (ops/robolab60_install.sbatch, CLEARANCE_PKGS_ONLY=1) or set CLEARANCE_AMP_SIM_SRC" >&2; exit 1 ;; esac
fi

# GPUs, bubblewrap, the kernel sandbox, RoboLab, and one short real call to each seat.
"$amp" doctor --model "$AMP_PROFILE_CODER"
"$amp" doctor --model "$AMP_PROFILE_VISION" --skip robolab --skip sandbox --skip bwrap --skip gpus

snapshot="$tmp_in/runs_before.json"
python3 "$HUB/scripts/amp_baseline.py" status "$out" --tasks "$tasks" --runs "$runs" --snapshot "$snapshot" || true

args=(--harness "$AMP_PROFILE_HARNESS" --prompt "$AMP_PROFILE_PROMPT" --model "$AMP_PROFILE_CODER"
      --vision "$AMP_PROFILE_VISION_MODE" --vdm-model "$AMP_PROFILE_VISION"
      --task "$tasks" --num-runs "$runs" --max-turns "$AMP_PROFILE_MAX_TURNS" --wall-s "$AMP_PROFILE_WALL_S"
      --gpus auto --slots-per-gpu "$slots" --output "$out" --gateway-port "$gateway"
      --server-base-port "$servers" "${AMP_PROFILE_FLAGS[@]}")
[ -z "${AMP_PROFILE_RENDER:-}" ] || args+=(--robolab-render "$AMP_PROFILE_RENDER")
echo "amp eval robolab ${args[*]}"
# GPU memory every 5 s, for the Kits' footprint (two must fit the card): the whole card, and per process.
nvidia-smi --query-gpu=timestamp,memory.used,memory.total,utilization.gpu --format=csv -l 5 > "$out/gpu_mem_$job.csv" 2>/dev/null &
smi_gpu=$!
nvidia-smi --query-compute-apps=timestamp,pid,process_name,used_memory --format=csv -l 5 > "$out/gpu_apps_$job.csv" 2>/dev/null &
smi_apps=$!
start=$SECONDS
rc=0; interrupted=0
timeout --signal=INT --kill-after=300 "${run_min}m" "$amp" eval robolab "${args[@]}" || rc=$?
kill "$smi_gpu" "$smi_apps" 2>/dev/null || true
echo "GPU memory peak: $(awk -F', ' 'NR > 1 {gsub(/ MiB/, "", $2); if ($2 + 0 > m) m = $2 + 0} END {print m + 0}' "$out/gpu_mem_$job.csv") MiB of the card"
echo "amp eval robolab exited with status $rc after $((SECONDS - start)) s"
if [ "$rc" = 124 ] || [ "$rc" = 130 ] || [ "$rc" = 137 ]; then
  # The run limit, not a failure: the folder is resumed by the next job.
  echo "the harness was interrupted at its run limit of $run_min min; submit again with the same folder to run what is missing"
  interrupted=1; rc=0
fi
du -sh "$out"

# What this job added, per task, in the folder's ledger; then where the folder stands.
python3 "$HUB/scripts/amp_baseline.py" record "$out" --tasks "$tasks" --runs "$runs" --job "$job" --since "$snapshot" \
  $([ "$interrupted" = 1 ] && echo --interrupted)
complete=0
python3 "$HUB/scripts/amp_baseline.py" status "$out" --tasks "$tasks" --runs "$runs" || complete=$?

# 1. The harness's own records and traces, per episode.
check_args=("$out" --failed-json "$tmp_in/harness_failed.json")
[ "$mode" = stub ] && check_args+=(--stub-logs "$out" --expect-vdm-images 3,4,7)
check=0
"$AMP_PROFILE_ENV/bin/python" "$HUB/scripts/amp60/check_episode.py" "${check_args[@]}" || check=$?
# 2. Every episode ran with the profile's settings.
prof=0
python3 "$HUB/scripts/amp_baseline.py" profile "$out" --expect-extra "$AMP_PROFILE_EXPECT_EXTRA" \
  --harness "$AMP_PROFILE_HARNESS" --prompt "$AMP_PROFILE_PROMPT" --max-turns "$AMP_PROFILE_MAX_TURNS" --wall-s "$AMP_PROFILE_WALL_S" || prof=$?
# 3. The clearance state logs: the motion-call link, then each log against RoboLab's recording.
logs=0
if [ "$logging" = 1 ]; then
  PYTHONPATH="$SIM/src${PYTHONPATH:+:$PYTHONPATH}" "$AMP60_DEV_PY" "$SIM/scripts/amp_motion_index.py" "$out" || logs=1
  shopt -s nullglob
  found=0
  state_ok="$tmp_in/state_logs_ok.txt"; : > "$state_ok"
  # Campaign variants: the profile with depth frames (amp1_scene) and the episode label of each task.
  label_args=()
  # shellcheck disable=SC2206
  [ -n "${CLEARANCE_AMP_TASK_DIRS:-}" ] && label_args=(--task-dirs $CLEARANCE_AMP_TASK_DIRS)
  for log in "$out"/robolab/slot*/*/*/clearance_run*_env0.h5; do
    found=$(( found + 1 ))
    run="${log##*clearance_run}"; run="${run%%_env0.h5}"
    if PYTHONPATH="$SIM/src${PYTHONPATH:+:$PYTHONPATH}" "$AMP60_DEV_PY" "$SIM/scripts/check_robolab_log.py" "$(dirname "$log")" \
        --run "$run" --profile "${CLEARANCE_AMP_CHECK_PROFILE:-amp1}" --batch auto "${label_args[@]}"; then
      echo "$(basename "$(dirname "$log")") $run" >> "$state_ok"
    else
      logs=1
    fi
  done
  shopt -u nullglob
  echo "state logs checked: $found"
  [ "$found" -gt 0 ] || { echo "no clearance state log was written"; logs=1; }
fi
# 4. The harness log check alone does not fail a real job: an episode it fails counts as valid when that
# episode's state log passed above (owner DECISION of December 4, 2026, hub #60, item 6).
waived=0
if [ "$check" -ne 0 ] && [ "$mode" = real ] && [ "$logging" = 1 ]; then
  if python3 "$HUB/scripts/amp60/waive_harness_check.py" "$tmp_in/harness_failed.json" "$state_ok" \
      --job "$job" --record "$out/harness_check_waived.jsonl"; then
    waived=1; check=0
  fi
fi
echo "overall: $([ "$rc" -eq 0 ] && [ "$check" -eq 0 ] && [ "$prof" -eq 0 ] && [ "$logs" -eq 0 ] && echo PASS || echo FAIL) (eval $rc, harness log check $check$([ "$waived" = 1 ] && echo ' (waived: state logs pass)'), profile check $prof, state log checks $logs; interrupted $interrupted; runs $([ "$complete" = 0 ] && echo complete || echo missing))"
[ "$rc" -ne 0 ] && exit "$rc"
[ "$check" -ne 0 ] && exit "$check"
[ "$prof" -ne 0 ] && exit "$prof"
exit "$logs"
