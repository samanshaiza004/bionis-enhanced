# Angle-dependent NPC culling

## Symptom

The same stall NPCs are visible from a low, close camera angle and disappear when
the camera moves to a higher/farther angle. The stalls, canopies, player, and
other open-area NPCs remain visible. Rotating back brings the stall NPCs back.

This is **not** the per-map `npc_release_r` distance:

- the NPCs are well inside the release radius;
- the change is tied to camera angle/height, not player distance;
- the NPCs return when the angle changes, so they are not despawned or
  rescheduled.

## Most likely cause

Hardware occlusion culling. The NPCs behind the market counters/canopies are
occluded from the higher angle, so the game submits an occlusion query, reads the
result back, and culls the whole NPC. From the lower angle the camera sees under
the canopy, so the same NPCs pass the query and render.

This is also consistent with the “some NPCs” pattern:

- NPCs under the stall canopies disappear;
- NPCs in the open (e.g. near the green tent) stay visible.

If the NPC is **fully** hidden by the canopy/counter, the cull is physically
correct. The problem is only a bug if part of the NPC is still visible when the
whole model is culled.

## Three cases to distinguish

| Observation | Interpretation |
| --- | --- |
| No NPC pixels visible from the high angle | Correct occlusion; not a bug |
| A head/arm/shadow remains but the model is gone | Over-aggressive occlusion/cull box |
| NPC disappears with no occluder and returns on rotation | Frustum/cull or query bug |
| NPC disappears and stays gone after rotating back | Actor despawn, not culling |
| Only Eden Vulkan shows it; OpenGL/Ryujinx does not | Emulator query/renderer bug |

## Reproduction requirements

A useful A/B needs a stable save and camera:

1. Load the exact save/location from the screenshots.
2. Do not move the player; change only the camera yaw/pitch/zoom.
3. Capture a low-angle frame with the NPCs visible.
4. Capture the high-angle frame where they disappear.
5. Rotate back and capture again to confirm the NPCs return.
6. Repeat with occlusion forced visible (diagnostic) or with the OpenGL
   renderer.

The Commercial District auto-save moves between landmarks, so a manual save or a
fixed starting position is required. The earlier blind runs from the Ether Light
did not reproduce the same stall layout.

## What we need to reproduce it

- the save slot/location of the screenshots;
- the draw-distance change currently in use (the user reported it is “a lot
  better now”);
- whether any part of the NPC is visible at the moment it disappears;
- whether the NPCs return when rotating back.

## If it is over-aggressive culling

Possible directions, in order of preference:

1. Adjust the NPC cull bounding box so a partially visible head/upper body keeps
   the actor submitted.
2. Disable occlusion culling for field NPCs only, not for the whole scene.
   Trade-off: NPCs may show through canopies/walls.
3. Add a short fade/dither when an NPC becomes occluded, matching the existing
   distance fade. This is a visual change, not a culling fix.
4. Leave it as correct occlusion if the NPC is fully hidden.

Do not change `npc_release_r`, schedules, quests, shops, or aggro for this issue.

## Licensing status

Likely **intentional geometric occlusion** — no modification justified at
present.

The evidence rules out distance and scheduling, but "no NPC pixels visible" does
not by itself prove the actor was fully obstructed: erroneous culling produces
the same observation. Over-aggressive cull volumes and emulator query error
remain unproven alternatives. Disabling occlusion culling would not normally
make opaque NPCs render through walls (the depth buffer still applies), so the
expected harm of a change is submission cost, not see-through rendering.

Table of hypotheses:

| Hypothesis | Status |
|---|---|
| Correct geometric occlusion | Plausible |
| Over-aggressive occlusion bounding volume | Unproven |
| Emulator query error | Unproven |
| NPC release-radius involvement in this symptom | Less likely |
| Need for a release patch | Not demonstrated |

Revisit only if an NPC is observed disappearing in unobstructed space.
