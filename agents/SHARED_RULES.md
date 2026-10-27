# Clearance shared rules

Loaded by every repo's `CLAUDE.md`. Humans edit this file outside agent sessions.

- The spec in `../clearance-hub/docs/spec/` defines scoring semantics. Do not change semantics without a spec version bump made by a human.
- No simulator imports (`robosuite`, `mujoco`, `libero`, `isaaclab`, `isaacsim`, `omni`, `pxr`) outside `clearance-sim/src/clearance_sim/adapters/`.
- `clearance-core` stays Python 3.8-compatible.
- SI units everywhere. Quaternion convention: `clearance_core.geometry`.
- No language model writes margin functions, thresholds or simulator code at run time.
- Never edit protected paths. The PreToolUse hook blocks it, and CI rejects it. If a protected path blocks work, record it in `../clearance-hub/DEVIATIONS.md` and move on.
- Fast tests per repo: `uv run --frozen pytest -q -m "not conformance and not gpu"`, run inside the activated environment (`ops/in-workbench.sh` does this; the PostToolUse hook runs it after every edit).
- Do not run `uv sync` inside a repo: the dev environment is shared by all repos and an exact sync from one repo removes the others. After changing dependencies, run `uv lock` in that repo, then `../clearance-hub/ops/bootstrap.sh dev`.
- Do not invent spec content. If the spec does not say, leave a stub that cites the section and raises `NotImplementedError`.
- No secrets in any repo file. Secrets live in `$CLEARANCE_CONFIG_DIR/secrets.env` (on scratch).
- Nothing goes in `$HOME`. Source `../clearance-hub/ops/env.sh` before running tools; it points every cache and config (uv, Hugging Face, gh, LIBERO, matplotlib, triton, wandb) at scratch.
