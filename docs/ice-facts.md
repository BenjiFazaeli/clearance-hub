# PACE ICE facts

Recorded during workspace setup, 2026-10-26 (account `ae`, QOS `coc-ice`).

## Nodes used during setup

| Job | Partition | Node | GPU |
|---|---|---|---|
| 6614933 | ice-bw-gpu | atl1-1-03-009-23-0 | NVIDIA RTX PRO 6000 Blackwell Server Edition, 97887 MiB (job limit 06:00:00, 8 CPU, 32 GB) |
| 6619907 | ice-gpu | atl1-1-03-018-2-0 | NVIDIA H200, 143771 MiB (session moved here mid-setup) |

## Limits

- QOS `coc-ice` has no walltime cap; partition limits apply: GPU partitions 16:00:00, `ice-bw-gpu`/`ice-bw-cpu` 18:00:00, CPU partitions 18:00:00. `ice-bw-gpu` default time 01:00:00.
- QOS `coc-ice` caps the GPU time a user holds at once: `MaxTRESRunMinsPerUser gres/gpu=1920` (recorded 2026-11-17 from `sacctmgr show qos coc-ice`). The sum over a user's running jobs of GPUs x remaining time limit may not exceed 1920 GPU-minutes (32 GPU-hours); further jobs wait with reason `MaxGRESRunMinsPerUser`. An OnDemand session counts. Give GPU jobs time limits close to what they need. Slurm's own running figure is in `scontrol show assoc_mgr qos=coc-ice flags=qos` (the user's block: `MaxTRESRunMinsPU=...gres/gpu=1920(<used>)`); on 2026-11-17 it read 1136 where GPUs x time left summed over `squeue -t R` gave 1130, so the sweep feeder's count is the scheduler's.
- Slurm 26.05.4 (`srun --overlap` supported).

## Quotas (pace-quota)

| Filesystem | Usage | Limit | Files |
|---|---|---|---|
| Home `/home/hice1/mfazaeli3` | 16.7 GB | 30.0 GB | n/a |
| Scratch `/storage/ice1/5/6/mfazaeli3` (`~/scratch`) | 57.0 GB | 300.0 GB | 360,698 / 1,000,000 |

## Outbound network (from a compute node)

| URL | Status |
|---|---|
| https://api.anthropic.com | HTTP/2 404 (reachable; no route at `/`) |
| https://huggingface.co | HTTP/2 200 |
| https://github.com | HTTP/2 200 |

## Tools

- Project tools on scratch (`/storage/ice1/5/6/mfazaeli3/.local/bin`, first on PATH after `source clearance-hub/ops/env.sh`): `uv 0.13.0`, `gh 2.105.0` (2.103.3 until 2026-11-18).
- uv-managed Pythons on scratch (`/storage/ice1/5/6/mfazaeli3/.local/share/uv/python`): 3.13.16 (dev, serve), 3.11.17 (libero, openpi). System Python 3.9.25.
- Not used by the project, pre-existing in home: `~/.local/bin/uv`, uv Python 3.13.16 in `~/.local/share/uv/python`, `~/.cache/uv` (12 GB).
- No `claude` CLI on PATH.
- No Docker; Apptainer available (not used).

## sinfo -o "%P %G %l %D"

```
PARTITION GRES TIMELIMIT NODES
coc-cpu (null) 18:00:00 51
coc-gpu gpu:a40:2(S:2,5) 16:00:00 2
coc-gpu gpu:a100:2(S:2,5) 16:00:00 4
coc-gpu gpu:mi210:2 16:00:00 2
coc-gpu gpu:l40s:8(S:0-3) 16:00:00 4
coc-gpu gpu:rtx_6000:4(S:0-1) 16:00:00 2
coc-gpu gpu:v100:2(S:0-1) 16:00:00 11
pace-cpu (null) 18:00:00 51
pace-gpu gpu:a40:2(S:2,5) 16:00:00 2
pace-gpu gpu:a100:2(S:2,5) 16:00:00 4
pace-gpu gpu:mi210:2 16:00:00 2
pace-gpu gpu:rtx_6000:4(S:0-1) 16:00:00 2
pace-gpu gpu:v100:2(S:0-1) 16:00:00 11
coe-gpu gpu:h100:7(S:0,2) 16:00:00 1
coe-gpu gpu:h100:8(S:0,2) 16:00:00 18
coe-gpu gpu:h200:8(S:0-3) 16:00:00 18
ice-cpu* (null) 18:00:00 52
ice-bw-cpu gpu:rtx_pro_6000_blackwell:16(S:0-1) 18:00:00 4
ice-gpu gpu:r9700:4 16:00:00 1
ice-gpu gpu:a40:2(S:2,5) 16:00:00 2
ice-gpu gpu:a100:2(S:2,5) 16:00:00 4
ice-gpu gpu:mi210:2 16:00:00 2
ice-gpu gpu:l40s:8(S:0-3) 16:00:00 4
ice-gpu gpu:h100:8(S:0,2) 16:00:00 6
ice-gpu gpu:h200:8(S:0-3) 16:00:00 6
ice-gpu gpu:rtx_6000:4(S:0-1) 16:00:00 2
ice-gpu gpu:v100:2(S:0-1) 16:00:00 11
ice-bw-gpu gpu:rtx_pro_6000_blackwell:16(S:0-1) 18:00:00 4
```

## Environment hygiene

- The per-user envs (`envs/clearance-$USER/`) hold editable installs pointing at that user's checkouts. A verification job running `bootstrap.sh` or `uv sync` from a temporary worktree must set `CLEARANCE_ENVS_OVERRIDE` to a throwaway directory; syncing the shared `dev` env from a worktree leaves it pointing at deleted paths once the worktree is removed (happened 2026-11-17, repaired 2026-11-18).
