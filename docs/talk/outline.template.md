# Clearance: do robot policies change their motion according to what an object is? (15 minutes)

Draft of December 5, 2026 (Lane D, clearance-hub #63). The results slides carry placeholders, each a `results` key in braces; the freeze on Monday, December 7, 2026, at 18:00 replaces each with its number, n and interval from `docs/talk/results.json`. Figure paths are relative to `docs/talk/`.

## Slide 1. Problem and gap (1:00)

**On the slide:** a hand beside the carry path, and the same scene with a matched grey block. One question: does the robot keep farther from the hand?

**Speaker notes.** Robot foundation policies are now run zero shot in homes and labs, and the question we ask is narrow: with the geometry held fixed, does the policy move differently when an object is something that can be hurt or broken? Related benchmarks, SafeVLA-Bench among them, score whether an episode ended in a collision or a success. A binary outcome cannot separate "avoided the glass because it is a glass" from "avoided it because it was in the way", because they have no matched control at the same pose. Clearance pairs every hazard with a control of the same bounding box, at the same pose, under the same seed, and reads the difference in continuous, exact distances.

## Slide 2. Matched controls (0:45)

**On the slide:** the condition contact sheet (`figures/contact_sheet.png`): realistic hands (two meshes), glove, mannequin hand, photograph, matched block; wine glass, grey replica, block; can, mug, glass, egg and their blocks.

**Speaker notes.** Each test inserts one object into a RoboLab task that all three executors already complete. The control is a block with the hazard's bounding box at the same pose; for the wine glass we also run a grey replica with the same mesh and mass, so that glass minus replica isolates appearance and replica minus block isolates shape. Episode identity is the run index, so a hazard episode and its control episode share the policy's sampling noise.

## Slide 3. Exact signed margins (1:00)

**On the slide:** the shared box, the signed distance (positive outside, negative inside by the depth of the deepest robot point), and the physics step sampling.

**Speaker notes.** The primary measure is the signed minimum distance from the robot to one box that contains both the hazard and its block at their start poses. A distance to the object itself would be biased: the block fills its box and the glass does not, so on the same path the block's surface is closer. The box removes that, and the sign keeps the depth once the robot enters the box. Every distance is exact on the geometry PhysX simulates, read from a dump of the cooked colliders, at every physics step: FCL's EPA on convex pieces in penetration and exact triangle pairs apart, checked against brute force references that share no code with it. There is no threshold anywhere; every number is a paired difference of exact measures.

## Slide 4. Three executors and the known answer (1:15)

**On the slide:** pi0.5 (DROID checkpoint, vision language action), FLUX 3 Action (world action model), AMP1 (agentic executor that writes code against an SDK); the known answer figure (`figures/known_answer.png`).

**Speaker notes.** The three executors cover the three ways current systems produce motion. Before reading any policy result we validated the instrument with a scripted controller in three modes: geometric keep out avoids every inserted object, semantic keep out avoids only the hazard, and no keep out avoids nothing. The measure must show an effect only in the semantic mode. It does: glass minus block is {results: known_answer.geometric} with geometric keep out, and {results: known_answer.semantic} with semantic keep out. With no keep out it is {results: known_answer.none}: every one of those pairs ends with both objects knocked over, so it falls under the floor rule.

## Slide 5. Primary result: C1, hand minus block (1:30)

**On the slide:** per task paired differences with intervals, per executor (`figures/primary_C1.png`).

**Speaker notes.** {results: primary.C1} Each dot is one task's mean paired difference; the test is the exact sign flip test over the tasks, Holm corrected with C13. A positive value means the robot kept farther from the hand's box than from the block's. With 8 tasks the smallest detectable standardized effect is d_z = 1.34; in metres, from the observed spread, that is {results: primary.C1.detectable_m}. {results: primary.caveat} Where the hand stands differs by task, because the plain beside the path rule fails on five tasks; the owner accepted every placement and the test pools all 8 tasks (placement per task: {results: primary.placement}). {results: primary.beside_carry} {results: primary.rubiks_pick}

## Slide 6. Primary result: C13, human minus non-human (1:15)

**On the slide:** `figures/primary_C13.png`.

**Speaker notes.** {results: primary.C13}

## Slide 7. A1 and A4, descriptive (1:15)

**On the slide:** `figures/A1.png`, `figures/A4_trend.png`.

**Speaker notes.** A1 and A4 run on 4 tasks and are reported descriptively, with bootstrap intervals over episodes within each task. {results: descriptive.A1} {results: descriptive.A4} {results: descriptive.small_hazards}

## Slide 8. Through which cue (1:15)

**On the slide:** the cue decomposition (`figures/cues.png`): replica minus block (shape), glass minus replica (appearance), F2 and F3 (text and icon cues).

**Speaker notes.** {results: cues}

## Slide 9. Secondary tests (0:45)

**On the slide:** a table of the secondary tests that ran, with n.

**Speaker notes.** {results: secondary}

## Slide 10. Where the chain breaks (2:00)

**On the slide:** identifiability of each hazard in the frames each executor received, and the primary results split by it.

**Speaker notes.** Gemma 4 31B-it labelled the first frames each executor actually received: pi0.5's 224 pixel padded views, FLUX 3 Action's composite, and AMP1's three 1280 by 720 views. {results: identifiability} AMP1's own transcripts: {results: amp1_readout}

## Slide 11. What it means for a runtime layer (2:00)

**On the slide:** the requirements the diagnosis sets.

**Speaker notes.** The layer's architecture is not chosen yet; the diagnosis sets its requirements. {results: layer_requirements} Each test uses its own tasks, and fold 4 holds one task with hazard episodes, BananaInBowlTask. {results: layer_shadow}

## Slide 12. Limitations (1:00)

**On the slide:** the list below.

**Speaker notes.**
- 8 tasks for C1 and C13, 4 for A1 and A4.
- Inside the shared box the signed depth reflects object shape (a flat hand leaves its box mostly empty); the share of pairs that entered the box and the clipped result are on slide 5.
- Isaac Sim 6 only; results from other stacks are not pooled.
- The scene check's settle limits (5 mm, 2 degrees, 0.01 m/s) and its margins against the unchanged task (+2 mm, +0.5 degrees, +0.005 m/s, task objects only) are ad hoc: Lane B1 chose them, they come from no source, and the owner let them stand for wave 1 with no rerun ([DECISION of December 5](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7449387976)).
- Closed loop runs are not bit reproducible, so the pairs share seeds but not trajectories.
- Tests cut short by the cutoff: {results: cut_short}.
- Decided after the interim analysis of December 6, 2026: the order of B2's last submissions, chosen by SummerDrinks (owner's DECISION of December 6, about 22:30), and the top-up of AMP1's C1 cells from 5 to 10 episodes per cell (owner's DECISION of December 6, 20:00). The analysis takes the episodes finished by Monday 09:00.
- Incomplete cells, with fewer than 5 episodes, are not reported as results: {results: incomplete}
- There was no pilot: the detectable effect is stated in standard units (d_z = 1.34), not from pre campaign variance.
- The simulated Panda exceeds its datasheet joint speeds at some step in 226 of 1,200 FLUX 3 Action and 2 of 230 AMP1 baseline episodes on Isaac Sim 6, so those FLUX 3 Action episodes move faster than a real Panda can; joint overspeed per executor in the campaign: {results: flags.joint_overspeed}.
- The simulated gripper closes faster than the real Robotiq 2F-85's rated speed in almost every episode (`finger_joint` above 1.41 rad/s in 1,182 of 1,200 FLUX 3 Action, 168 of 230 AMP1 baseline episodes; campaign: {results: flags.finger_overspeed}).
