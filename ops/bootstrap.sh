#!/usr/bin/env bash
# Bootstrap the Clearance workspace. Idempotent.
#   ops/bootstrap.sh                 clone missing repos, sync dev, libero and serve
#   ops/bootstrap.sh dev libero      clone missing repos, sync only the named envs
#   ops/bootstrap.sh openpi          the openpi env (large; synced on demand)
# Envs: dev (clearance-hub/envs/dev), libero (clearance-sim/envs/libero),
#       serve (clearance-vlm/serve), openpi (clearance-policies/envs/openpi).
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

declare -A owner=([dev]=clearance-hub [libero]=clearance-sim [serve]=clearance-vlm [openpi]=clearance-policies)
envs=("$@")
[ ${#envs[@]} -gt 0 ] || envs=(dev libero serve)

status=0
for env in "${envs[@]}"; do
  repo="${owner[$env]:-}"
  if [ -z "$repo" ]; then echo "unknown env '$env' (dev, libero, serve, openpi)" >&2; exit 64; fi
  project="$(clearance_project_dir "$repo" "$env")"
  target="$(clearance_env_path "$repo" "$env")"
  echo "== sync $env: $project -> $target"
  start=$SECONDS
  if (cd "$project" && GIT_LFS_SKIP_SMUDGE=1 UV_PROJECT_ENVIRONMENT="$target" uv sync --frozen); then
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
