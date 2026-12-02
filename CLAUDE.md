@../clearance-hub/agents/SHARED_RULES.md

# clearance-hub

Hub for the Clearance workspace: repo manifest, bootstrap scripts, Slurm and Hermes harness, shared agent rules, exported specifications, and the progress and decision logs.

Project specs live in `docs/context/`. This tracked copy is the one that wins; the workspace's `docs/context/` is a plain copy of it. Read `01-project-state.md` at session start; 02 = test definitions, 03 = scoring and calibration, 04 = hooks/interfaces/assets, 05 = sprint order and acceptance checks.

The test catalog is `catalog/tests.yaml`; read and change it through the `clearance-catalog` skill. Skills are tracked in `.claude/skills/`; run `ops/sync-skills.sh` after changing one.

## Rules for this repo

- Fast tests: `uv run --frozen pytest -q -m "not conformance and not gpu"` (also run by the PostToolUse hook).
- Protected paths (hook blocks edits, CI rejects diffs): `.claude/settings.json`, `.claude/hooks/`, `.github/workflows/`, `scripts/check_boundaries.py`, `docs/spec/`, `agents/SHARED_RULES.md`, `AGENTS.md`
- `docs/spec/` copies are read-only and unchanged from the exports.
- `DEVIATIONS.md` is append-only.
- `PROGRESS.md` is updated in the same commit as each passing milestone. **Suspended until the deadline (Monday 2026-12-07; `DECISIONS.md`, 2026-12-02, records rule):** only the integrator sessions (T0, T1) edit `DECISIONS.md`, `PROGRESS.md`, `DEVIATIONS.md`, `catalog/tests.yaml`, `catalog/campaign/tasks.yaml`, `docs/context/`, `docs/tandem.md`, `docs/prompts/`, every `CLAUDE.md` and the skills. Every other session proposes entries under "For the integrator" in its pull request description. Lanes, owned paths and rules: `docs/tandem.md`.
