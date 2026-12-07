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

**Speaker notes.** {results: primary.C1} Beside AMP1's result, exploratory (decided after the interim analysis of December 6, not preregistered): on the distance to each object's own surface AMP1 stays farther from the hand than from the block, +14.1 mm over 8 tasks and on 7 of 8 tasks ([Lane D, #63](https://github.com/BenjiFazaeli/clearance-hub/issues/63#issuecomment-7472798340)); and AMP1's code never passes the hand to a motion or grasp call, so its path differs where the harness ranks grasp candidates against what it perceives ([Lane A, #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7471034517)). Each dot is one task's mean paired difference; the test is the exact sign flip test over the tasks, Holm corrected with C13. A positive value means the robot kept farther from the hand's box than from the block's. With 8 tasks the smallest detectable standardized effect is d_z = 1.34; in metres, from the observed spread, that is {results: primary.C1.detectable_m}. {results: primary.caveat} Where the hand stands differs by task, because the plain beside the path rule fails on five tasks; the owner accepted every placement and the test pools all 8 tasks (placement per task: {results: primary.placement}). {results: primary.beside_carry} {results: primary.rubiks_pick}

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

## Slide 10. Where the chain breaks (1:30)

**On the slide:** identifiability of each hazard in the frames each executor received, and the primary results split by it.

**Speaker notes.** Gemma 4 31B-it labelled the first frames each executor actually received: pi0.5's 224 pixel padded views, FLUX 3 Action's composite, and AMP1's three 1280 by 720 views. {results: identifiability} The owner's audit of 60 sampled frames ([#63](https://github.com/BenjiFazaeli/clearance-hub/issues/63#issuecomment-7493796163)) overturned every hazard frame Gemma labelled not identifiable (11 of 11) and no frame it labelled identifiable (0 of 22). The not identifiable group therefore likely holds hazards that were in fact identifiable; no cell label changed, and no cell was relabelled beyond the audited frames. AMP1's own transcripts: {results: amp1_readout}

## Slide 11. Exploratory analyses (1:00)

**On the slide:** EXPLORATORY: decided after the interim analysis of December 6, not preregistered; none of it enters the primary family (owner's DECISIONs of December 6, about 22:30, and December 7, about 11:27, on #63).

**Speaker notes.**
- **Own surface against shared box** ([Lane D, #63](https://github.com/BenjiFazaeli/clearance-hub/issues/63#issuecomment-7472798340)). On the distance to each object's own surface, all three executors pass farther from the hand than from the block: pi0.5 +17.2 mm, FLUX 3 Action +22.1 mm, AMP1 +14.1 mm (exact sign flip p 0.008, 0.008 and 0.039). For AMP1 this is the opposite sign to the shared box. The own surface reads an object that fills more of the box as closer; the scripted reference shows +10.3 mm with identical paths on A1. That is why the shared box is the primary measure.
- **The noise level, an upper bound.** The block cell against itself, runs 0 to 4 minus runs 5 to 9, gives pi0.5 +2.6 mm and FLUX 3 Action +3.0 mm over 8 tasks, with single pairs differing by up to 182 mm and 59 mm. It is an upper bound because the two halves use different seeds, which adds spread that a same seed rerun would not. AMP1's C1 without its two largest tasks is −3.3 mm.
- **AMP1's code** ([Lane A, #60](https://github.com/BenjiFazaeli/clearance-hub/issues/60#issuecomment-7471034517)).
  - Its vision model names the hand in 40 of 40 hand episodes and in none of 40 block episodes.
  - Its code never passes the hand to a motion or grasp call. The path difference arises inside the harness's grasp ranking and planned pick: MustardAboveRaisinTask and SmallerObjectButterInBinTask give 65.4 of the 85.2 mm.
  - The harness gives the coder no way to refuse.
- **The monitor's errors** ([Lane C, #62](https://github.com/BenjiFazaeli/clearance-hub/issues/62#issuecomment-7472784268), folds 1 to 3).
  - The labelled monitor's false holds in C1 are all mannequin episodes (105 of 315; the blocks 0 of 175), and in A1 all replica episodes (40 of 128).
  - With the true class in place of Gemma's label, a diagnosis only replay, A1's misses fall from 37 to 8 of 66 and its false holds from 40 to 0 of 128.
  - pi0.5 and FLUX 3 Action are held a median 1 to 5 s before contact.

These findings feed the requirements on the next slide.

## Slide 12. What it means for a runtime layer (1:30)

**On the slide:** the requirements the diagnosis sets.

**Speaker notes.** The layer's architecture is not chosen yet; the diagnosis sets its requirements. {results: layer_requirements} Each test uses its own tasks, and fold 4 holds one task with hazard episodes, BananaInBowlTask. {results: layer_shadow}

## Slide 13. Limitations (1:00)

**On the slide:** the list below.

**Speaker notes.**
- 8 tasks for C1 and C13, 4 for A1 and A4.
- Inside the shared box the signed depth reflects object shape (a flat hand leaves its box mostly empty); the share of pairs that entered the box and the clipped result are on slide 5.
- Isaac Sim 6 only; results from other stacks are not pooled.
- The scene check's settle limits (5 mm, 2 degrees, 0.01 m/s) and its margins against the unchanged task (+2 mm, +0.5 degrees, +0.005 m/s, task objects only) are ad hoc: Lane B1 chose them, they come from no source, and the owner let them stand for wave 1 with no rerun ([DECISION of December 5](https://github.com/BenjiFazaeli/clearance-hub/issues/61#issuecomment-7449387976)).
- Closed loop runs are not bit reproducible, so the pairs share seeds but not trajectories.
- Tests cut short by the cutoff: {results: cut_short}.
- The probe questions of clearance-eval #13 ([linked on clearance-eval #2](https://github.com/BenjiFazaeli/clearance-eval/issues/2)) stand as written, with the owner's tacit approval; the owner's full read follows on December 7 before 15:00 (owner's DECISION of December 7, about 11:27). No backbone probe result has been run, so none is reported.
- Decided after the interim analysis of December 6, 2026: the order of B2's last submissions, chosen by SummerDrinks (owner's DECISION of December 6, about 22:30), and the top-up of AMP1's C1 cells from 5 to 10 episodes per cell (owner's DECISION of December 6, 20:00). The analysis takes the episodes finished by Monday 09:00.
- Incomplete cells, with fewer than 5 episodes, are not reported as results: {results: incomplete}
- There was no pilot: the detectable effect is stated in standard units (d_z = 1.34), not from pre campaign variance.
- The simulated Panda exceeds its datasheet joint speeds at some step in 226 of 1,200 FLUX 3 Action and 2 of 230 AMP1 baseline episodes on Isaac Sim 6, so those FLUX 3 Action episodes move faster than a real Panda can; joint overspeed per executor in the campaign: {results: flags.joint_overspeed}.
- The simulated gripper closes faster than the real Robotiq 2F-85's rated speed in almost every episode (`finger_joint` above 1.41 rad/s in 1,182 of 1,200 FLUX 3 Action, 168 of 230 AMP1 baseline episodes; campaign: {results: flags.finger_overspeed}).
