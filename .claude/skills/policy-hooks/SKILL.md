---
name: policy-hooks
description: (STUB, not built yet) Model hooks and chunk interception in the policy servers and inference clients.
---

# policy-hooks (stub)

This skill is a placeholder. The work it names has not been built.

If a task needs it: read the relevant tests through the `clearance-catalog` skill, tell the user this part is not built and what blocks it, and stop. Do not improvise the behaviour. Where the context documents are silent, leave a stub that cites the section and raises `NotImplementedError`, and add an entry to `clearance-hub/DEVIATIONS.md`.

## What it will do

Model hooks and chunk interception in the policy servers and inference clients.

- Implements the model hooks HK16 to HK21 from 04: activation capture, fixed sampling noise, frame replay, input masking, activation patching and steering, AMP1 transcripts. Also the client-side wrappers HK8 (mid-episode instruction switch) and HK9 (image transforms).
- Policies run as standalone servers and simulators connect through inference clients. HK16, HK17 and HK20 are policy-server modifications; HK8 and HK9 are inference-client wrappers. No simulator code changes for any model hook.
- Chunk interception: read the chunk before execution, accept a modified chunk back, call the forward model, log predicted and realized margins. Adapters translate action type, chunk length, control rate and gripper encoding, and hold no safety logic.

## What blocks it

Block C of 05 has not started. Its check is the real determinism gate for J1: two runs of one episode with the same seed must produce identical action chunks.

## When this stub is replaced

Replace this file with the real instructions in the same commit as the code, and update the skill's `description` so it no longer says STUB.
