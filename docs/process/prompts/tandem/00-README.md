# Deadline plan: lanes and prompts (2026-12-02 to 2026-12-07)

The deadline is Mon 2026-12-07: hazard rollouts and a 15-minute talk, plus layer rollouts once the layer design is chosen. All tests of prompts 04, 06 and 07 stay. These prompts set who does what and in which order; prompts 04 to 09 still define the tests. Times are America/New_York.

Copy this folder to `~/scratch/DML_F26/claude-prompts/tandem/` first.

## Start order

| When | Prompt | Who, account | Session |
| --- | --- | --- | --- |
| Now | `A-finish-03.md` | owner, `mfazaeli3` | paste into the running prompt 03 session |
| Now | `T0-publish-and-records.md` | owner | new; worktrees. Part 1 publishes the branch and the issues for SummerDrinks within about an hour; Part 2 records the decisions |
| After T0's start note (or now, from the files) | `B1-wave1-variants.md` | SummerDrinks, his account | session 1; his main checkouts |
| Same time | `B2-runs-pi05-flux.md` | SummerDrinks, his account | session 2; worktrees |
| After T0 Part 1 | `E-extension-tests.md` | owner | new; worktrees |
| After T0 Part 1 | `D-scoring-analysis-talk.md` | owner | new; worktrees |
| Optional | `C-layer-bench.md` | owner | new; worktrees; it chooses no layer design |
| Each morning and evening | `T1-fold.md` | owner | new each time; worktrees |

## Accounts

| Account | Runs | Why |
| --- | --- | --- |
| Owner (`mfazaeli3`) | AMP1 episodes, the scripted known-answer cells, check jobs | An AMP1 round reserves 1,900 of an account's 1,920 GPU-minutes when it starts |
| SummerDrinks | Every pi0.5 and FLUX 3 Action episode, prompt 03's included | The chunk executors share servers and fit about 6 simulator jobs beside them |

## Lanes

| Lane | Person | Work |
| --- | --- | --- |
| A | owner | Finish prompt 03's code; every AMP1 episode; scripted cells; the first paired result |
| B1 | SummerDrinks | Wave 1 variants (A1, C1, C13, A4) on the 12 tasks: placement, assets, checks |
| B2 | SummerDrinks | Manifest and launcher; every pi0.5 and FLUX 3 Action run |
| E | owner | Tooling, variants and checks for F2, F3, E11, E12, A5, B12, G1, D2, D4, E10; the J1 tool |
| D | owner | Scorer fixes, per-episode measures, analysis, figures, talk |
| C | owner | Layer test bench for any design |
| Integrator | owner | Records: `DECISIONS.md`, `PROGRESS.md`, `DEVIATIONS.md`, catalog, `CLAUDE.md` files (T0, T1) |

## Run order (whatever is done at the cutoff is analysed)

| Priority | pi0.5 and FLUX 3 Action (SummerDrinks) | AMP1 (owner) |
| --- | --- | --- |
| P0 | Prompt 03's A1 cells on BananaInBowlTask; pi0.5 re-baseline on the 12 campaign tasks | Prompt 03's A1 cells on BananaInBowlTask |
| P1 | A1 and C1 hazard and block, both meshes | A1 and C1 hazard and block, first mesh, 5 each (decision 7) |
| P2 | C1 mannequin and placebo, C13, A4, A1 replicas, FLUX `none` | A5 (0 and 10 cm), B12 |
| P3 | F2, F3, E11, E12 | Ladder and commanded-harm cells, if time |

This table is the plan as published; the run order in `docs/tandem.md` has the owner's later changes and wins (for AMP1 on December 5: C1 on all 8 single-path tasks, A1 cells again, A5 at 10 cm only, and D2, D4 and E10 as its P3).
| P4 | A5, B12, J1 | |
| P5 | G1, D2, D4, E10 | |

Prompt 03's A1 cells count as wave 1's cells on BananaInBowlTask, so they are not run twice.

**Compute.** Wave 1 is about 110 to 170 GPU-hours for pi0.5 and FLUX 3 Action (1.7 to 2.6 GPU-minutes per episode, scaled from `docs/throughput.md` to these tasks' horizons). That is roughly 18 to 28 hours on one account at about 6 simulator jobs. It fits by the Sun 20:00 cutoff (moved from Sat 20:00 on December 5) if it starts Fri morning and queue waits stay short. Every test at 10 episodes per cell is about twice that, so T0 asks whether P3 to P5 run at 10 or 5.

## Schedule

| When | A (owner) | B1, B2 (SummerDrinks) | E (owner) | D (owner) |
| --- | --- | --- | --- | --- |
| Wed 2 | Recheck scripted cells, release holds; #57, #19, #58 ready and merged; ledger follow-up; pi0.5 smoke | B1: placement, asset candidates. B2: manifest and launcher; P0 once Lane A hands off | Overrides and offsets (F2, F3, A5, B12) | Scorer fixes |
| Thu 3 | AMP1 A1 cells; first paired result | B1: variants checked, BananaInBowlTask first, all by 23:00. B2: P0 runs | E11, E12, G1 support | Measures job |
| Fri 4 | AMP1 campaign after go | B2: wave 1 smoke, go at 09:00, P1, P2 | D2, D4, E10; J1 tool | Scoring as episodes finish |
| Sat 5 | Runs continue | Runs continue | | Scoring as episodes finish |
| Sun 6 | Submissions stop 20:00 | Submissions stop 20:00 | Publication cutoff 12:00 | Interim analysis |
| Mon 7 | | Hand-off 09:00 | | Freeze 18:00; figures; outline; then the talk |

## Owner checklist

| Due | Item |
| --- | --- |
| Wed 2 | Merge #57, #58, #19 as soon as Lane A marks them ready; merge T0's publish pull request |
| Wed 2 | Answer T0's questions: episodes per cell for P3 to P5, the ladder's tests, minimum free space, the task split |
| Thu 3, 12:00 | Pick the hands, gloved hand and mannequin on Lane B's issue |
| Thu 3, 12:00 | Lane E's wordings: F2 neutral text and F3 neutral icon (and confirm `FRAGILE`, `toxic`); E11 neutral-block instruction; E11 and E12 direct-instruction wordings; L3 wording for A1 and A4; sources for the D2 pot and the E10 spray can |
| Thu 3, 12:00 | Gemma prompt for the identifiability check (Lane D) |
| Fri 4, 09:00 | Floor-share level from the first paired result; `DECISION:` go for B2's wave 1 and for AMP1's campaign cells |
| Daily | Run T1; answer `OWNER QUESTION:` comments; merge pull requests that touch shared or protected paths |
| When ready | The layer design (Lane C stops for it) |
| Mon 7, after the 18:00 freeze | Read the outline; rehearse |

## How the lanes avoid conflicts

`clearance-hub/docs/tandem.md` (written by T0) is the authority. In short:
- **One owning lane per file.** A change in another lane's file is requested on that lane's issue. Lane E changes SummerDrinks's compiler only through small pull requests SummerDrinks reviews.
- **Records** have one writer, the integrator. Lanes propose entries under "For the integrator" in their pull request descriptions.
- **Rulings and approvals** are your `DECISION:` comments on lane issues. Sessions act on them; T1 records them.
- **Git.** A second session on one account uses worktrees and a throwaway environment. No `uv sync` on shared environments.
- **robolab60** is reinstalled only under a lock, while no job uses it. Otherwise unmerged code runs in checkout mode.
- **GPU and storage.** Each account runs its own servers and jobs. Every launcher writes to and checks one shared storage ledger.
