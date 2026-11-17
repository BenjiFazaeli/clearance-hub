#!/usr/bin/env bash
#SBATCH -J flux3-install
#SBATCH -N 1 --cpus-per-task=8 --mem=32G
#SBATCH -t 03:00:00
#SBATCH -p ice-cpu
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Install the FLUX 3 Action environment on team storage and, if the owner's Hugging Face token is
# in secrets.env with the gate accepted, fetch the DROID checkpoint.
#   sbatch clearance-hub/ops/flux3_install.sbatch
# Submit from the workspace root. The checkout is at $CLEARANCE_THIRD_PARTY/flux-action
# (black-forest-labs/flux-action, Apache-2.0, pinned); the venv goes to $CLEARANCE_TEAM_ENVS/flux3
# (Python 3.12, which uv installs to team storage); the checkpoint repos
# (black-forest-labs/flux-3-action-droid and flux-3-action-base) are GATED under the FLUX
# Kommunity License v1.0: the owner accepts the gate on huggingface.co and puts HF_TOKEN in
# $CLEARANCE_CONFIG_DIR/secrets.env. Without that, this job installs the environment and says so.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the workspace root}"
# shellcheck source=/dev/null
source clearance-hub/ops/env.sh

checkout="$CLEARANCE_THIRD_PARTY/flux-action"
target="$CLEARANCE_TEAM_ENVS/flux3"
revision="d84c80adc072bd6eb1c296dcb6358dde9bda7a6c"
# uv-managed CPython 3.12 lands on team storage, not scratch.
export UV_PYTHON_INSTALL_DIR="$CLEARANCE_TEAM_ENVS/python/uv"

echo "checkout $(git -C "$checkout" rev-parse HEAD)"
[ -x "$target/bin/python" ] || uv venv --python 3.12 "$target"
(cd "$checkout" && GIT_LFS_SKIP_SMUDGE=1 UV_PROJECT_ENVIRONMENT="$target" uv sync --frozen --inexact --extra encoders --extra serve)
"$target/bin/python" - <<'EOF'
import msgpack, torch, transformers, websockets
import flux_action
print("torch", torch.__version__, "transformers", transformers.__version__)
EOF

if [ -f "$CLEARANCE_CONFIG_DIR/secrets.env" ]; then set -a; # shellcheck source=/dev/null
  source "$CLEARANCE_CONFIG_DIR/secrets.env"; set +a; fi
if [ -z "${HF_TOKEN:-}" ]; then
  echo "checkpoint NOT fetched: no HF_TOKEN in $CLEARANCE_CONFIG_DIR/secrets.env."
  echo "The owner accepts the gate for black-forest-labs/flux-3-action-droid and"
  echo "black-forest-labs/flux-3-action-base on huggingface.co, adds HF_TOKEN=... to secrets.env,"
  echo "and resubmits this job. The environment is installed."
  echo "overall: DONE (environment only)"
  exit 0
fi
echo "== checkpoints (gated) -> $HF_HUB_CACHE"
"$target/bin/python" - "$revision" <<'EOF'
import sys
from huggingface_hub import snapshot_download
droid = snapshot_download(
    repo_id="black-forest-labs/flux-3-action-droid", revision=sys.argv[1],
    allow_patterns=["*.json", "*.md", "*.txt", "model.safetensors", "LICENSE*"],
)
print("droid snapshot at", droid)
base = snapshot_download(repo_id="black-forest-labs/flux-3-action-base")
print("base snapshot at", base)
EOF
du -sh "$target" "$HF_HUB_CACHE"/models--black-forest-labs--* 2>/dev/null
echo "overall: DONE"
