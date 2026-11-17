#!/usr/bin/env bash
#SBATCH -J flux3-install
#SBATCH -N 1 --cpus-per-task=8 --mem=32G
#SBATCH -t 03:00:00
#SBATCH -p ice-cpu
#SBATCH -o /storage/ice-shared/cs8803dml/project_mars_benji/logs/slurm/%x-%j.out
# Install the FLUX 3 Action environment on team storage. The gated checkpoints are fetched
# separately, by the owner at a terminal: bash clearance-hub/ops/flux3_fetch.sh (it prompts for
# the Hugging Face token; no token is ever written to a file).
#   sbatch clearance-hub/ops/flux3_install.sbatch
# Submit from the workspace root. The checkout is at $CLEARANCE_THIRD_PARTY/flux-action
# (black-forest-labs/flux-action, Apache-2.0, pinned); the venv goes to $CLEARANCE_TEAM_ENVS/flux3
# (Python 3.12, which uv installs to team storage); the checkpoint repos
# (black-forest-labs/flux-3-action-droid and flux-3-action-base) are GATED under the FLUX
# Kommunity License v1.0: the owner accepts the gate on huggingface.co, then runs flux3_fetch.sh.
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
# NATTEN is deliberately outside the lockfile: its wheels are built per torch and CUDA version
# (upstream docs/setup.md). The video VAE imports it at load time, so every GPU workflow needs
# it. Reinstall it after any future uv sync.
uv pip install --python "$target/bin/python" 'natten==0.21.6+torch2100cu128' -f https://whl.natten.org/
"$target/bin/python" - <<'EOF'
import msgpack, natten, torch, transformers, websockets
import flux_action
print("torch", torch.__version__, "transformers", transformers.__version__, "natten", natten.__version__)
EOF

du -sh "$target" 2>/dev/null
if [ -d "$HF_HUB_CACHE/models--black-forest-labs--flux-3-action-droid" ]; then
  echo "checkpoint present in $HF_HUB_CACHE"
else
  echo "checkpoint NOT fetched yet: run  bash clearance-hub/ops/flux3_fetch.sh  at a terminal"
  echo "(it prompts for the Hugging Face token)."
fi
echo "overall: DONE (environment)"
