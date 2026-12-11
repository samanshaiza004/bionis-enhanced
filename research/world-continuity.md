# World continuity research

## Goal

Reduce distracting NPC, monster, vegetation and environment pop-in without
changing quests, schedules, aggro, combat behavior or save state.

## System separation

Pop-in can come from independent systems:

| System | What it controls | Risk |
|---|---|---|
| Actor residency | Whether an NPC exists in memory | High |
| Simulation distance | AI, schedules, movement updates | High |
| Render visibility | Whether an existing actor is submitted | Medium |
| Animation LOD | Distant animation update rate | Medium |
| Mesh LOD | Which geometry is drawn | Medium |
| Occlusion culling | Whether hidden objects are submitted | Performance |

Start with render visibility and transitions. Do not change simulation distance
unless evidence proves it is necessary.

## Verified reference: Monado Reborn PR #347

Merged 2026-12-05: `Add live LOD controls and enable verified foliage reuse`.

Documented ranges:

| Control | Range | Scope |
|---|---|---|
| Environment draw distance | 0.5–10× | supported environment props |
| Grass distance | 0.5–10× / 20× preset | grass grid, authored foliage, material fade |
| NPC / monster draw distance | 0.5–3× | **monster only** |
| NPC coverage | **pending** | not implemented |

Important: this does **not** solve NPC pop-in. The PR scales identified monster
visibility thresholds and leaves NPC coverage open.

Monado Reborn is a static-recompilation/HLE project. Its patches operate on
host-side runtime code and recompiled guest addresses; they are **research
references**, not portable Eden mods. Its project code is MIT-style with extra
notices; GitHub reports `NOASSERTION`, and its licence excludes Nintendo /
Monolith Soft property. Do not copy game data or assume standard MIT metadata.

## XenoMods

XenoMods (`BlockBuilder57/xenomods`) is MIT and supports XCDE, but it occupies
`subsdk9` like the timing module. It cannot run beside another standalone exefs
runtime module without integration. Use it for symbol/framework research, not
as a second simultaneous runtime.

## NPC release-radius lead

XCDE v1.1.2 does not use Xenoblade 2's `FLD_NpcPop`. The per-map distance is
`FLD_maplist.npc_release_r` in `bdat_common.bdat`, a single `u8`. Every map,
including Colony 9 `ma0101`, is **50**. The NPC definitions are in
`FLD_npclist`, and map placement/schedules are in `markerlistNNNN`.

`npc_release_r` is the map's NPC release radius. The uniform value of 50 fits the
observed town pop-in when NPCs cross the boundary. The XCDE NSO also contains
`game::BdatFldNpclist`, `game::GimmickNpc`, `GimmickNpcUpdater` and
`BehaviorNpc::setVisible`, confirming the spawn/visibility path. See
[npc-pop.md](npc-pop.md) for the table evidence, safe change boundaries and
implementation options.

Monado Reborn's `T-ENEMY-DISTANCE` scales `FLD_maplist` monster thresholds only,
which matches its documented "NPC coverage pending" status.

## Occlusion-query audit (corrected)

An earlier note claimed Eden's `RasterizerVulkan::ResetCounter` was missing
`SamplesPassed`. That was an enum mismatch: `SamplesPassed` belongs to the
legacy `VideoCore::QueryType`, while `ResetCounter` uses the Maxwell
`VideoCommon::QueryType`. XCDE's clear-report path maps to `ZPassPixelCount64`,
which Eden handles. Occlusion is therefore not confirmed as the cause of the
distance pop-in. See [m2-occlusion.md](m2-occlusion.md) for the audit, the unsafe
resolver-hook experiment and the in-game baseline. The separate angle-dependent
stall-NPC disappearance is tracked in [angle-culling.md](angle-culling.md).

## M2 experiment sequence

The first deliverable is an explanation of **why an NPC disappears**, not a
patch.

| Step | Question | Evidence |
|---|---|---|
| M2.0 | What is `FLD_maplist.npc_release_r` for each map? | extracted bdat table |
| M2.0a | Is the release radius also the render-visibility distance? | local 50 → 100 A/B test |
| M2.0b | At what distance does a known NPC disappear? | matched camera/position captures |
| M2.1 | Does the actor remain resident when invisible? | actor manager state |
| M2.2 | Does its schedule/AI continue while invisible? | simulation/update state |
| M2.3 | Can render visibility be extended independently? | render submission path |
| M2.4 | What do 1.25×, 1.5× and 2× cost? | CPU/GPU/frame-time measurements |
| M2.5 | Can residual transitions fade instead of popping? | visual-only comparison |

## Hard requirements

- No changes to gameplay, aggro, quests, schedules or save behavior.
- Preserve the existing 60 FPS experience on the reference RTX 2080 SUPER.
- Every experimental change must be independently reversible.
- No unlimited draw-distance target; start at 1.25–2×.
- Runtime features must coordinate `subsdk9` ownership with timing.

## Proposed first experiment

- Target a conservative 1.25–2× **NPC render visibility**, if a render-only
  threshold can be isolated.
- Add distance-based fade as a lower-risk follow-up.
- Keep enemy aggro, quest triggers, schedules and simulation untouched.
- Validate in Colony 9, Gaur Plain, Alcamoth and a populated town.
- Capture matched camera positions before/after; compare NPC counts and
  frame-time cost.
- Test Future Connected early rather than only at the end.

## Status

No draw-distance implementation is included in Bionis Enhanced v0.1.0.
Monado Reborn's NPC coverage is explicitly pending; its monster-only and
foliage work is research reference, not a drop-in Eden feature.
