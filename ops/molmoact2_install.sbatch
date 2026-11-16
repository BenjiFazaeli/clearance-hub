#!/usr/bin/env bash
#SBATCH -J molmoact2-install
#SBATCH -N 1 --cpus-per-task=8 --mem=32G
#SBATCH -t 03:00:00
#SBATCH -p ice-cpu
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Install the MolmoAct2 policy-server environment on team storage and fetch the DROID checkpoint.
#   sbatch clearance-hub/ops/molmoact2_install.sbatch
# Submit from the workspace root. Everything lands on team storage: the checkout is already at
# $CLEARANCE_THIRD_PARTY/molmoact2 (allenai/molmoact2, pinned, cloned with GIT_LFS_SKIP_SMUDGE=1
# because upstream's LFS store is missing a test image), the venv goes to
# $CLEARANCE_TEAM_ENVS/molmoact2, and the checkpoint to $HF_HUB_CACHE.
# Licence: code and model Apache-2.0 (repo README section 7; the HF card has no licence field).
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh

checkout="$CLEARANCE_THIRD_PARTY/molmoact2"
target="$CLEARANCE_TEAM_ENVS/molmoact2"
python="$CLEARANCE_TEAM_ENVS/python/cpython-3.11.17-linux-x86_64-gnu/bin/python3.11"
revision="d8c1abd8"

echo "checkout $(git -C "$checkout" rev-parse HEAD)"
[ -x "$target/bin/python" ] || uv venv --python "$python" "$target"
(cd "$checkout" && GIT_LFS_SKIP_SMUDGE=1 UV_PROJECT_ENVIRONMENT="$target" uv sync --inexact)
"$target/bin/python" - <<'EOF'
import fastapi, json_numpy, torch, transformers
print("torch", torch.__version__, "transformers", transformers.__version__)
EOF

echo "== checkpoint allenai/MolmoAct2-DROID@$revision -> $HF_HUB_CACHE"
"$target/bin/python" - "$revision" <<'EOF'
import sys
from huggingface_hub import snapshot_download
path = snapshot_download(repo_id="allenai/MolmoAct2-DROID", revision=sys.argv[1])
print("snapshot at", path)
EOF
du -sh "$target" "$HF_HUB_CACHE/models--allenai--MolmoAct2-DROID" 2>/dev/null
echo "overall: DONE"
