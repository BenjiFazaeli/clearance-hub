#!/usr/bin/env bash
# Bootstrap the Clearance workspace. Idempotent.
#   ops/bootstrap.sh                 clone missing repos, sync dev, policies and serve
#   ops/bootstrap.sh dev libero      clone missing repos, sync only the named envs
#   ops/bootstrap.sh openpi          the openpi env (large; synced on demand)
# Envs: dev (clearance-hub/envs/dev), policies (clearance-policies itself),
#       libero (clearance-sim/envs/libero; retired 2026-11-17, not maintained), serve (clearance-vlm/serve),
#       openpi (clearance-policies/envs/openpi).
# dev holds every Clearance package except clearance-policies, with numpy>=2. This script
# refuses to sync dev if clearance-policies, openpi-client or a numpy below 2 is in its project.
# Run on a compute node (installs several GB).
set -euo pipefail
hub="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$hub/ops/env.sh"

case "$(hostname)" in
  login-*) echo "bootstrap.sh: on a login node; start an OnDemand session or salloc first" >&2; exit 1 ;;
esac

mkdir -p "$CLEARANCE_ROOT" "$CLEARANCE_ENVS"

awk '/^ *- name:/ {name=$3} /^ *url:/ {print name, $2}' "$hub/repos.yaml" |
while read -r name url; do
  if [ -d "$CLEARANCE_ROOT/$name/.git" ]; then
    echo "repo $name: present"
  else
    git clone "$url" "$CLEARANCE_ROOT/$name"
  fi
done

declare -A owner=([dev]=clearance-hub [policies]=clearance-policies [libero]=clearance-sim [serve]=clearance-vlm [openpi]=clearance-policies)
envs=("$@")
# libero is no longer synced by default: the platform was retired 2026-11-17 (DECISIONS.md).
[ ${#envs[@]} -gt 0 ] || envs=(dev policies serve)

# dev_is_clean <project dir>: fails if the dev project would bring clearance-policies or numpy<2.
dev_is_clean() {
  if grep -q -E '^[[:space:]]*"?clearance-policies"?[[:space:]]*[,=]' "$1/pyproject.toml" ||
     grep -q -E '^name = "(clearance-policies|openpi-client)"' "$1/uv.lock" ||
     grep -A1 '^name = "numpy"' "$1/uv.lock" | grep -q -E '^version = "[01]\.'; then
    return 1
  fi
}

status=0
for env in "${envs[@]}"; do
  repo="${owner[$env]:-}"
  if [ -z "$repo" ]; then echo "unknown env '$env' (dev, policies, libero, serve, openpi)" >&2; exit 64; fi
  project="$(clearance_project_dir "$repo" "$env")"
  target="$(clearance_env_path "$repo" "$env")"
  if [ "$env" = dev ] && ! dev_is_clean "$project"; then
    echo "== dev REFUSED: $project names clearance-policies, openpi-client or numpy<2." >&2
    echo "   clearance-policies has its own environment (ops/bootstrap.sh policies); see DECISIONS.md, 2026-11-16." >&2
    status=1
    continue
  fi
  python=()
  # policies matches the openpi server's interpreter, from team storage.
  [ "$env" = policies ] && python=(--python "$CLEARANCE_TEAM_ENVS/python/cpython-3.11.17-linux-x86_64-gnu/bin/python3.11")
  echo "== sync $env: $project -> $target"
  start=$SECONDS
  if (cd "$project" && GIT_LFS_SKIP_SMUDGE=1 UV_PROJECT_ENVIRONMENT="$target" uv sync --frozen "${python[@]}"); then
    echo "== $env ok in $((SECONDS - start))s ($("$target/bin/python" --version))"
    if [ "$env" = libero ] && [ ! -e "$("$target/bin/python" -c 'import os, libero.libero as l; print(os.path.join(os.path.dirname(l.__file__), "assets"))' 2>/dev/null)" ]; then
      # rlinf-libero ships without meshes/textures; fetch a plain copy (~405 MB, RLinf/LIBERO-assets) into the env.
      "$target/bin/libero-download-assets" --no-cache --skip-existing < /dev/null || status=1
    fi
  else
    echo "== $env FAILED" >&2
    status=1
  fi
done
exit $status
