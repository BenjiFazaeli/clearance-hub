#!/usr/bin/env bash
# Fetch the gated FLUX 3 Action checkpoints (black-forest-labs/flux-3-action-droid, pinned, and
# flux-3-action-base) into $HF_HUB_CACHE. Run it yourself, in your own terminal, from the
# workspace root, after clearance-hub/ops/flux3_install.sbatch has built the environment:
#   bash clearance-hub/ops/flux3_fetch.sh
# Do not run it through an agent: the prompt must be answered at a real terminal.
#
# Token handling: the Hugging Face token is read with a hidden prompt (getpass) inside an
# interactive Slurm step on ice-cpu and passed straight to snapshot_download. It is never put
# in a file, an environment variable, a command line, shell history, or the HF token store
# (no login() call), and it is gone when the step exits. Accept the gate for both repos on
# huggingface.co first; a read-only token is enough.
set -euo pipefail

if [ -z "${SLURM_JOB_ID:-}" ]; then
  [ -t 0 ] && [ -t 1 ] || { echo "needs an interactive terminal (it prompts for the token)" >&2; exit 64; }
  cd "$(dirname "${BASH_SOURCE[0]}")/../.."
  # Interactive step: stdin is forwarded so the hidden prompt works on the compute node.
  exec srun -J flux3-fetch -p ice-cpu -N 1 --cpus-per-task=4 --mem=16G -t 02:00:00 --pty \
    bash clearance-hub/ops/flux3_fetch.sh
fi

# shellcheck source=/dev/null
source clearance-hub/ops/env.sh
python="$CLEARANCE_TEAM_ENVS/flux3/bin/python"
[ -x "$python" ] || { echo "no flux3 environment; run clearance-hub/ops/flux3_install.sbatch first" >&2; exit 69; }
revision="d84c80adc0721780245aabb75e45d4164ead7b97"
# The base-repo revision is NOT chosen here: the droid checkpoint's config.json pins its text
# encoder and video VAE as flux-3-action-base:<path>@<revision>, and the fetch follows that pin.

# A token left in the environment would be used silently; refuse rather than guess.
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN
echo "== checkpoints (gated) -> $HF_HUB_CACHE"
"$python" - "$revision" <<'EOF'
import getpass, json, os, sys
from huggingface_hub import snapshot_download

token = getpass.getpass("Hugging Face token (input hidden): ").strip()
if not token:
    sys.exit("no token entered; nothing fetched")
try:
    droid = snapshot_download(
        repo_id="black-forest-labs/flux-3-action-droid", revision=sys.argv[1], token=token,
        allow_patterns=["*.json", "*.md", "*.txt", "model.safetensors", "LICENSE*"],
    )
    print("droid snapshot at", droid)
    config = json.load(open(os.path.join(droid, "config.json")))
    # "black-forest-labs/flux-3-action-base:<path>@<revision>" -> the pinned base revision and paths.
    revisions, patterns = set(), []
    for key in ("video_vae_id", "text_encoder_id"):
        spec = config[key]
        repo, rest = spec.split(":", 1)
        path, pinned = rest.split("@", 1)
        assert repo == "black-forest-labs/flux-3-action-base", spec
        revisions.add(pinned)
        patterns.append(path if path.endswith(".safetensors") else path.rstrip("/") + "/*")
    assert len(revisions) == 1, "encoder pins disagree: {}".format(sorted(revisions))
    base = snapshot_download(
        repo_id="black-forest-labs/flux-3-action-base", revision=revisions.pop(), token=token,
        allow_patterns=patterns + ["*.json", "*.md", "LICENSE*"],
    )
    print("base snapshot at", base)
finally:
    del token
EOF
# huggingface_hub writes some cache files (trees/*.json) mode 600, which blocks the other
# team account from loading the checkpoint offline (FLUX smoke, 2026-11-20).
find "$HF_HUB_CACHE" -type f ! -perm -g=r -exec chmod g+r {} +
du -sh "$HF_HUB_CACHE"/models--black-forest-labs--* 2>/dev/null
echo "overall: DONE"
