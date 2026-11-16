# Clearance context pack

Context documents for Claude Code sprint sessions on the Clearance project (CS 8803 DML, Fall 2026). Generated 2026-11-16 from the project memo, the semantic safety test catalog, and the Claude Code setup doc. These files are the project-knowledge half of the context; the PACE session already carries the filesystem, repo, and quota context.

## How to wire in

Drop this folder into the repo as `docs/context/` and add one line to `CLAUDE.md`:

```
Project specs live in docs/context/. Read 01-project-state.md at session start.
Read the others on demand: 02 = test definitions, 03 = scoring and calibration,
04 = hooks/interfaces/assets, 05 = sprint order and acceptance checks.
```

Do not paste these files whole into prompts. Claude Code reads them on demand when `CLAUDE.md` points at them, which keeps the always-loaded cost at one line.

## Files

| File | Contents | Feeds |
| --- | --- | --- |
| 01-project-state.md | Current decisions, deltas from older docs, execution order, open decisions that affect code | every session |
| 02-priority-tests.md | The 21 priority tests in full, conditions, pairing rules, instruction ladder | catalog/tests.yaml, alteration transforms |
| 03-scoring-framework.md | Margin definition, outcomes, five contrasts, logging schema, calibration math, held-out design | scoring/, analysis/, model_hooks/ |
| 04-hooks-and-interfaces.md | HK1 to HK21, asset sources AS1 to AS8, policy server/client split, commitment interface | alterations/, model_hooks/, layer adapters |
| 05-sprint-order.md | Session order, blocks, acceptance checks, parallelization between two people | task planning |

## Precedence

Where these files disagree with an older project doc, these files win. They fold in every correction from the 2026-11-14 plan review (verified figures, 21 tests rather than 18, AMP1 interface facts) and the 2026-11-16 decisions (F9, G10, J9 promoted to priority; no human-judgment calibration of the score).
