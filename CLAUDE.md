@../clearance-hub/agents/SHARED_RULES.md

# clearance-hub

Hub for the Clearance workspace: repo manifest, bootstrap scripts, Slurm and Hermes harness, shared agent rules, exported specifications, and the progress and decision logs.

## Rules for this repo

- Fast tests: `uv run --frozen pytest -q -m "not conformance and not gpu"` (also run by the PostToolUse hook).
- Protected paths (hook blocks edits, CI rejects diffs): `.claude/settings.json`, `.claude/hooks/`, `.github/workflows/`, `scripts/check_boundaries.py`, `docs/spec/`, `agents/SHARED_RULES.md`, `AGENTS.md`
- `docs/spec/` copies are read-only and unchanged from the exports.
- `DEVIATIONS.md` is append-only.
- `PROGRESS.md` is updated in the same commit as each passing milestone.
