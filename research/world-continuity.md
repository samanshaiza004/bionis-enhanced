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

## Proposed first experiment

- Target a conservative 1.5–2× **NPC render visibility**, if a render-only
  threshold can be isolated.
- Add distance-based fade as a lower-risk follow-up.
- Keep enemy aggro, quest triggers, schedules and simulation untouched.
- Validate in Colony 9, Gaur Plain, Alcamoth and a populated town.
- Capture matched camera positions before/after; compare NPC counts and
  frame-time cost.

## Status

No draw-distance implementation is included in Bionis Enhanced v0.1.0.
