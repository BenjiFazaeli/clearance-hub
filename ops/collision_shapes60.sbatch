#!/usr/bin/env bash
#SBATCH -J collision-shapes60
#SBATCH -p ice-gpu,ice-bw-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=gpu-l40s|gpu-a40|gpu-rtxpro-blackwell
#SBATCH -N 1 --cpus-per-task=8 --mem=64G
#SBATCH -t 00:30:00
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# One-time dump of the collision shapes of a compiled RoboLab variant set on Isaac Sim 6 (owner ruling 5
# on hub #63): for every task of the set that adds an object, every collider of every rigid object and
# robot body, with its type, offsets, cooking parameters and geometry in the body frame of the episode
# log (clearance-sim adapters/robolab/collision_shapes.py). The unchanged and "nothing added" tasks are
# skipped: their robot and task objects are in every other task. About 3 minutes per task on an L40S.
#   sbatch clearance-hub/ops/collision_shapes60.sbatch <compiled set dir> [<clearance-sim src>]
# Submit from the workspace root. The second argument runs the dump from another clearance-sim source
# (a worktree on team storage); the default is this workspace's checkout. Output:
#   $TEAM/runs/collision_shapes/<set name>/<set hash>/<job>/{manifest.json,<task>/colliders.json,<task>/shapes.npz}
# On a failed task the job holds its GPU (gpu_hold) until its time limit or a release.
set -uo pipefail
set_dir="${1:?compiled set directory}"
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source setup/env.sh
# shellcheck source=/dev/null
source clearance-hub/ops/gpu_hold.sh
sim_src="${2:-$CODE/clearance-sim/src}"
py="$ENVS/robolab60/bin/python"
script="$sim_src/clearance_sim/adapters/robolab/collision_shapes.py"
out="$TEAM/runs/collision_shapes/$(basename "$(dirname "$set_dir")")/$(basename "$set_dir")/${SLURM_JOB_ID}"
mkdir -p "$out"
export ISAAC_EXEC_PWD="$EXT/RoboLab"
export APPTAINERENV_PYTHONPATH="$sim_src:$CODE/clearance-core/src"
# The container's device: index 0 on an L40S or A40; on a Blackwell MIG slice (ice-bw-gpu) the slice's MIG UUID,
# as ops/campaign60.sbatch and ops/robolab60_baseline.sbatch do (Kit does not find the slice by index).
mig_uuid=""
case "${CUDA_VISIBLE_DEVICES:-}" in MIG-*) mig_uuid="${CUDA_VISIBLE_DEVICES%%,*}" ;; esac
[ -n "$mig_uuid" ] || mig_uuid=$(nvidia-smi -L 2>/dev/null | grep -oE "MIG-[0-9a-f-]+" | head -n 1 || true)
export APPTAINERENV_CUDA_VISIBLE_DEVICES="${mig_uuid:-0}"
sim_commit=$(git -C "$sim_src/.." rev-parse --short HEAD 2>/dev/null || echo unknown)
echo "set $set_dir; clearance-sim $sim_commit from $sim_src; output $out; GPU $(nvidia-smi --query-gpu=name --format=csv,noheader | head -1), container device $APPTAINERENV_CUDA_VISIBLE_DEVICES"

mapfile -t tasks < <(python3 -c 'import json,sys
rows = json.load(open(sys.argv[1]))["variants"].values()
for r in sorted(rows, key=lambda r: r["task"]):
    if r.get("asset") or r.get("added"):  # an added object: asset in B1 sets, added in Lane E sets
        print(r["task"])' "$set_dir/variants.json")
failed=0
for task in "${tasks[@]}"; do
  echo "=== $task ==="
  timeout 10m "$CODE/setup/isaac_exec.sh" "$py" "$script" --task-file "$set_dir/tasks/$task.py" --task-name "$task" \
    --out "$out/$task" --headless > "$out/$task.log" 2>&1
  grep -E '^\[collision-shapes\]' "$out/$task.log" || tail -n 25 "$out/$task.log"
  # Isaac's app.close() exits 0, so read "ok" from the line the dump prints.
  grep -qE '^\[collision-shapes\] .*"ok": true' "$out/$task.log" || failed=$((failed + 1))
done

python3 - "$out" "$set_dir" "$sim_commit" "${SLURM_JOB_ID}" <<'EOF'
import glob, hashlib, json, os, sys
out, set_dir, commit, job = sys.argv[1:5]
tasks, digests = {}, {}
for path in sorted(glob.glob(os.path.join(out, "*", "colliders.json"))):
    report = json.load(open(path))
    entities = report.get("entities") or {}
    tasks[report["task"]] = {
        "ok": report.get("ok"), "problems": report.get("problems"), "error": report.get("error"),
        "isaacsim": report.get("isaacsim"), "isaaclab": report.get("isaaclab"),
        "entities": {name: {"kinds": e["kinds"], "colliders": len(e["colliders"]), "sha256": e["sha256"]}
                     for name, e in entities.items()},
    }
    for name, e in entities.items():
        digests.setdefault(name, {})[report["task"]] = e["sha256"]
variants = os.path.join(set_dir, "variants.json")
manifest = {
    "layout": "clearance.collision_shapes/1", "set_dir": set_dir, "set_name": os.path.basename(os.path.dirname(set_dir)),
    "set_hash": os.path.basename(set_dir), "variants_json_sha256": hashlib.sha256(open(variants, "rb").read()).hexdigest(),
    "job": job, "clearance_sim": commit, "tasks": tasks,
    "same_across_tasks": {name: len(set(d.values())) == 1 for name, d in digests.items() if len(d) > 1},
    "files": "per task: colliders.json (records) and shapes.npz (arrays: <entity>/c<k>/hull<j>/{vertices,faces,normals,offsets,"
             "physx_planes_raw}, <entity>/c<k>/mesh/{vertices,faces}, <entity>/c<k>/box/{vertices,faces}); entities are "
             "robot/<body> and object/<name>, in the body frame of the episode log",
}
json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"), indent=1, sort_keys=True)
for task, t in tasks.items():
    objects = {n: (e["kinds"], e["colliders"]) for n, e in t["entities"].items() if n.startswith("object/")}
    robot = [e for n, e in t["entities"].items() if n.startswith("robot/")]
    print("%s: ok %s; objects %s; robot bodies %d with %d colliders, kinds %s" % (
        task, t["ok"], objects, len(robot), sum(e["colliders"] for e in robot),
        sorted({k for e in robot for k in e["kinds"]})))
print("entities identical across tasks: %s" % sorted(n for n, same in manifest["same_across_tasks"].items() if same))
print("entities that differ across tasks: %s" % sorted(n for n, same in manifest["same_across_tasks"].items() if not same))
EOF
echo "output: $out"
echo "failed tasks: $failed"
if [ "$failed" -gt 0 ]; then gpu_hold "$failed failed task(s), see $out"; exit 1; fi
