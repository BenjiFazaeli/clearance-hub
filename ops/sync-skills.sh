#!/usr/bin/env bash
# Copy the hub's skills into the workspace root, where Claude Code sessions start.
#   clearance-hub/ops/sync-skills.sh
# clearance-hub/.claude/skills/ is the tracked source; <workspace>/.claude/skills/<name>/ is a
# generated copy (gitignored by clearance-workspace, the workspace root's own repo). Copies, not symlinks:
# this workspace creates none (DECISIONS.md, 2026-10-26). Run after changing any skill.
# Each hub skill replaces its own directory; other directories there are left alone.
set -euo pipefail
hub="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dest="$hub/../.claude/skills"
mkdir -p "$dest"
for skill in "$hub"/.claude/skills/*/; do
  rsync -a --delete "$skill" "$dest/$(basename "$skill")/"
done
echo "synced $(ls -d "$hub"/.claude/skills/*/ | wc -l) skills to $(cd "$dest" && pwd)"
