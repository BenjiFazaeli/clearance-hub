# Provenance

`check_wire.py`, `check_budget.py`, `stub_model.py` and `check_episode.py` are unchanged copies of
the files of the same names in the owner's `amp-split` repository (`scripts/`, commit
`37bcca96bbf415c9b8e86aee62aa14e77ebe05b0`, 2026-11-23). That repository has no remote and lives
on the owner's scratch, which the partner account cannot read, so the Clearance launcher
(`ops/serve_amp60.sbatch`, `ops/amp60_baseline.sbatch`) runs these copies (DECISIONS 2026-11-23).

They are kept byte for byte so that a later version can be compared with `diff`. Their
docstrings still name amp-split's paths (`ops/episode.sbatch`, `$SPLIT_ENV`); read them as
`ops/amp60_baseline.sbatch` and the harness environment of the profile. Do not edit them here:
change them in amp-split, test there, and copy again with the new commit in this file.

- `check_wire.py`: a served model speaks the wire of its seat (coder or vision).
- `check_budget.py`: the coder's reasoning budget is cut and resumed (needs the harness's `amp` package).
- `stub_model.py`: the scripted stand-in for both seats. Not a model; its episodes are never results.
- `check_episode.py`: the harness's own records and traces of every episode of a run folder.
