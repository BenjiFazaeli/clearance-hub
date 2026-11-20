#!/usr/bin/env bash
#SBATCH -J robolab60-tests
#SBATCH -p ice-gpu --gres=gpu:1 --constraint=gpu-l40s|gpu-a40
#SBATCH -N 1 --cpus-per-task=6 --mem=64G
#SBATCH -t 03:00:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# All Isaac Sim 6 tests on one L40S, back to back, so the GPU is queued for once:
#   1. render sweep (six variants; noise against the Isaac 5 default of 1.0 / 1.4), then pick the
#      render setting for the policy runs;
#   2. FLUX 3 Action, two tasks in one process with the three-camera preset and 10 envs
#      (MustardInLeftBinTask, then BananaOnPlateTask, the task that froze in job 7153599):
#      smoke test and the freeze test (the 5.0 freeze was a PhysX GPU out-of-memory error at the
#      second task's environment creation on the 24 GB RTX 6000);
#   3. MolmoAct2, two tasks (BananaInBowlTask, then MustardInLeftBinTask).
# Policy servers are separate jobs this job submits (ops/serve_policy60.sbatch, announcing in
# runs/servers60/ so the Isaac 5 feeder never sees them) and cancels when their stage ends.
#   sbatch <hub-isaac60>/ops/robolab60_tests.sbatch      (from the workspace root)
set -uo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
source setup/env.sh
HUB60="${CLEARANCE_HUB60:-$CODE/clearance-hub}"
SIM60="${CLEARANCE_SIM60:-$CODE/clearance-sim}"   # the user's workspace checkout (the env's packages are installed, not editable)
py="$ENVS/robolab60/bin/python"
dev="$ENVS/clearance-$USER/dev/bin/python"
out="$TEAM/runs/smoke/robolab60_tests_${SLURM_JOB_ID}"; mkdir -p "$out"
export ISAAC_EXEC_PWD="$EXT/RoboLab" APPTAINERENV_CUDA_VISIBLE_DEVICES=0
drv=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1 | tr -d ' ')
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader,nounits -l 2 > "$out/gpu_memory.csv" &
smi=$!
servers=()
cleanup() { kill "$smi" 2>/dev/null; for s in "${servers[@]}"; do scancel "$s" 2>/dev/null; done; }
trap cleanup EXIT
mark() { echo "$1 $(date +%s)" >> "$out/stages.txt"; echo "### $(date +%H:%M:%S) $1"; }

submit_server() {  # policy constraint time -> job id
  ( cd "$CODE" && env -u APPTAINERENV_CUDA_VISIBLE_DEVICES -u ISAAC_EXEC_PWD \
      sbatch --parsable -p ice-gpu --gres=gpu:1 --constraint="$2" -t "$3" \
      "$HUB60/ops/serve_policy60.sbatch" "$1" )
}

# ---------------------------------------------------------------- 1. render sweep
mark render_start
NGX="/usr/lib64/libnvidia-ngx.so.$drv:/opt/nvextra/libnvidia-ngx.so.$drv,/usr/lib64/libnvidia-ngx.so.$drv:/opt/nvextra/libnvidia-ngx.so.1"
sweep="$SIM60/src/clearance_sim/adapters/robolab/probes/isaac60_render_sweep.py"
variant() {  # name ngx(yes/no) args...
  local name=$1 ngx=$2; shift 2
  local envs=(); [ "$ngx" = yes ] && envs+=("APPTAINER_BIND=$NGX" "APPTAINERENV_LD_LIBRARY_PATH=/opt/nvextra")
  env "${envs[@]}" timeout 8m "$CODE/setup/isaac_exec.sh" "$py" "$sweep" --headless --out "$out/render/$name" "$@" \
    > "$out/render_$name.log" 2>&1
  echo "render $name exit $?"
}
variant A_default_120steps  no  --steps 120
variant B_force_raytraced   no  --post-carb /rtx/rendermode=RaytracedLighting
variant C_ngx               yes
variant D_ngx_120steps      yes --steps 120
variant E_pathtracing_optix no  --renderer pathtracing --carb /rtx/pathtracing/optixDenoiser/enabled=true
variant F_quality           no  --rendering_mode quality
mark render_end
# Choice for the policy runs: the Isaac 5 presets of this task read 0.9-2.5 (over shoulder) and
# 0.0-5.5 (wrist). NGX first (if it keeps TAA, not DLSS), then the quality preset, else the default.
choice=$(python3 - "$out/render" <<'EOF'
import json, os, sys
root = sys.argv[1]
rows = {}
for name in sorted(os.listdir(root)):
    try:
        r = json.load(open(os.path.join(root, name, "report.json")))
    except Exception:
        continue
    f = r.get("frames", {})
    o = f.get("over_shoulder_left_camera", {}).get("noise"); w = f.get("wrist_cam", {}).get("noise")
    rows[name] = (o, w, r)
    print(f"  {name:22s} noise {o} / {w}  s/step {r.get('s_per_step')}  mode {r.get('/rtx/rendermode')}  "
          f"aa {r.get('/rtx/post/aa/op')}  dldenoiser {r.get('/rtx-transient/dldenoiser/enabled')}  {r.get('error', '')[:80]}",
          file=sys.stderr)
ok = lambda n: n in rows and rows[n][0] is not None and rows[n][0] <= 2.5 and rows[n][1] <= 5.5
if ok("C_ngx") and rows["C_ngx"][2].get("/rtx/post/aa/op") != 3:
    print("ngx")
elif ok("F_quality"):
    print("quality")
else:
    print("default_noisy")
EOF
)
echo "render choice for the policy runs: $choice"
RUN_ENVS=(); RENDER_ARGS=()
case "$choice" in
  ngx) RUN_ENVS=("APPTAINER_BIND=$NGX" "APPTAINERENV_LD_LIBRARY_PATH=/opt/nvextra") ;;
  quality) RENDER_ARGS=(--rendering-type quality) ;;
esac

# ---------------------------------------------------------------- policy runs
logged_run() {  # policy server_file box_minutes tag tasks...
  local policy=$1 sfile=$2 box=$3 tag=$4; shift 4
  local host="" port="" i
  for i in $(seq 1 360); do
    if [ -s "$sfile" ]; then read -r host port _ < "$sfile"
      python3 -c "import socket,sys; s=socket.socket(); s.settimeout(5); sys.exit(s.connect_ex(('$host',$port)))" && break
      host=""; fi
    sleep 10
  done
  [ -n "$host" ] || { echo "$tag: no $policy server answered in 60 min"; return 1; }
  local run_id="${SLURM_JOB_ID}_${tag}" folder="baseline60_${policy}/${SLURM_JOB_ID}_${tag}"
  local dir="$EXT/RoboLab/output/$folder"; mkdir -p "$dir"
  echo "$tag: $policy at $host:$port, tasks $*, render $choice"
  mark "${tag}_start"
  env "${RUN_ENVS[@]}" timeout "${box}m" "$CODE/setup/isaac_exec.sh" "$py" "$SIM60/scripts/robolab_logged_run.py" \
    --policy "$policy" --headless --task "$@" --num-envs 10 --num-runs 1 \
    --remote-host "$host" --remote-port "$port" --output-folder-name "$folder" --video-mode all "${RENDER_ARGS[@]}" \
    --clearance-track auto --clearance-instr-level L0 --clearance-batch "$run_id" --clearance-hold-steps 2 \
    --clearance-hold-steps-source "spec 8.1: worst value held for at least two consecutive control steps" \
    > "$dir/run.log" 2>&1
  local rc=$?
  mark "${tag}_end"
  echo "$tag: run exit $rc (log $dir/run.log)"
  grep -E "^\[clearance\]|Traceback" "$dir/run.log" | tail -n 8
  echo "$tag: PhysX memory/abort/corrupt lines: $(grep -c -E 'PxgCudaDeviceMemoryAllocator|PhysX ABORT|Scene state is corrupted' "$dir/run.log")"
  local t failed=0
  for t in "$@"; do
    if [ -d "$dir/$t" ]; then
      "$dev" "$CODE/clearance-sim/scripts/check_robolab_log.py" "$dir/$t" --run 0 --batch "$run_id" | tail -n 1
      [ "${PIPESTATUS[0]}" = 0 ] || failed=$((failed + 1))
    else echo "$tag: MISSING $t"; failed=$((failed + 1)); fi
  done
  python3 - "$dir/episode_results.jsonl" <<'EOF'
import json, sys, collections
c = collections.defaultdict(lambda: [0, 0])
try:
    for line in open(sys.argv[1]):
        r = json.loads(line); k = r.get("env_name") or r.get("task") or "?"
        c[k][1] += 1; c[k][0] += bool(r.get("success"))
except FileNotFoundError:
    pass
for k, (s, n) in c.items():
    print(f"  success {k}: {s}/{n}")
EOF
  echo "$tag: run $rc, failed check groups $failed"
}

# ---------------------------------------------------------------- 2. FLUX 3 Action
flux=$(submit_server flux3 "gpu-h100|gpu-h200|A100-80GB|gpu-l40s" 02:00:00); servers+=("$flux")
echo "FLUX server job $flux"
mark flux_server_submitted
molmo=$(submit_server molmoact2 "gpu-h100|gpu-h200|gpu-a100|gpu-l40s|gpu-a40" 02:15:00); servers+=("$molmo")
echo "MolmoAct2 server job $molmo (loads while FLUX runs)"
logged_run flux3 "$TEAM/runs/servers60/flux3_${flux}" 75 flux_pair MustardInLeftBinTask BananaOnPlateTask
scancel "$flux"

# ---------------------------------------------------------------- 3. MolmoAct2
logged_run molmoact2 "$TEAM/runs/servers60/molmoact2_${molmo}" 80 molmo_pair BananaInBowlTask MustardInLeftBinTask
scancel "$molmo"

# ---------------------------------------------------------------- summary
kill "$smi" 2>/dev/null
echo "=== GPU memory (MiB) per stage: peak, and minimum in the 60 s after each stage ends"
python3 - "$out/gpu_memory.csv" "$out/stages.txt" <<'EOF'
import sys, datetime
mem = []
for line in open(sys.argv[1]):
    try:
        ts, used = line.strip().split(", ")
        t = datetime.datetime.strptime(ts.split(".")[0], "%Y/%m/%d %H:%M:%S").timestamp()
        mem.append((t, int(used)))
    except ValueError:
        pass
marks = dict(l.split() for l in open(sys.argv[2]))
for tag in ("render", "flux_pair", "molmo_pair"):
    a, b = float(marks.get(tag + "_start", 0)), float(marks.get(tag + "_end", 0))
    seg = [u for t, u in mem if a <= t <= b]
    after = [u for t, u in mem if b < t <= b + 60]
    if seg:
        print(f"  {tag:11s} peak {max(seg)}  after-end min {min(after) if after else 'n/a'}")
EOF
echo "output: $out"
