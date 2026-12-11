# M2 occlusion-query baseline

## Hypothesis

NPC/character pop-in may be caused by **samples-passed occlusion queries** being
misreported, not by the game's distance/LOD tables.

Evidence:

- Monado Reborn's T137/T139 notes say XCDE culls field characters and enemies
  with samples-passed counters. Reporting zero made characters vanish.
- Monado Reborn PR #315 fixed multiple occlusion-query bugs and enabled the path
  by default.

### Correction: the “missing SamplesPassed reset” is not evidence

An earlier note claimed Eden's `RasterizerVulkan::ResetCounter` omits
`SamplesPassed`. That comparison mixed two different enums:

- `VideoCommon::QueryType` (values `ZPassPixelCount64`, `StreamingByteCount`,
  ...) is the Maxwell report-semaphore / clear-report type used by
  `RasterizerVulkan::ResetCounter`.
- `VideoCore::QueryType::SamplesPassed` belongs to the older legacy query cache
  and its Vulkan `SamplesStreamer`.

XCDE's samples-passed reset reaches Maxwell through the clear-report path.
`ProcessCounterReset` maps `ClearReport::ZPassPixelCount` to
`VideoCommon::QueryType::ZPassPixelCount64`, and the Vulkan renderer does handle
that case. The switch is therefore not missing the relevant type, and the
occlusion lead is **unproven**, not supported by that omission.

NPC pop-in may still be occlusion-related through query latency or ordering, but
the distance tables remain an equally plausible cause.

A separate, clearly reproducible symptom is the **angle-dependent** disappearance
of stall NPCs in the Commercial District. That is being investigated as an
occlusion-cull issue in [angle-culling.md](angle-culling.md).

## Diagnostic implementation

A compile-time diagnostic exists in the runtime source:

```text
BIONIS_M2_OCCLUSION_DIAGNOSTIC
```

It is off by default. When compiled in, it:

- probes the `nvnCommandBufferReportCounter` pfnc cell at
  `MAIN+0x13F0980` from `exl_main` and from the measured-delta callback
- replaces the resolved function with a wrapper when the slot becomes non-null
- calls the original for all counter types
- for type `1` (samples passed) forces the result word to `1 << 20`
  ("visible"), preserving the timestamp word

The diagnostic deliberately does **not** hook the NVN resolver at
`MAIN+0xB2B520`; that experiment stalled boot. The slot probe is safe and simply
no-ops while the slot is null.

Build with:

```powershell
tools/build_runtime.ps1 -M2OcclusionDiagnostic
```

The diagnostic build is not a release artifact.

## Observed blocker

At runtime, the pfnc cell resolves to a slot, but the function pointer is null
at `exl_main` and at the first measured-delta callback:

```text
[m2] ReportCounter cell=... value=...
[m2] ReportCounter slot=... fn=0x0
```

The NVN resolver hook installs successfully at `MAIN+0xB2B520`, but no resolver
callback was logged after installation. Boot stalled at the same point as the
NVDRV/VI initialization, so the resolver hook itself is not safe to keep in a
diagnostic build. The pfnc cell also remained null at `exl_main` and at the first
measured-delta callback.

Do not ship or default-enable this hook. Treat the resolver address as
unverified until a debugger traces which function actually populates the slot.

## In-game baseline

Eden's built-in TAS playback engine provides a controller-free way to load the
user's Chapter One Colony 9 save and drive the camera. The procedure is in
[m2-harness.md](m2-harness.md).

Observed with the release runtime:

- 60-61 FPS, timing hooks installed, no fatal ARM exception.
- Colony 9 Commercial District, 06:43-10:08 in-game time.
- A shopkeeper and a distant resident were visible and stayed anchored to their
  world positions through a full camera sweep.
- No obvious pop-in in this plaza at this time of day. A more populated area or
  time, and a targeted distance test, are still required.

## New lead: per-map NPC release radius

XCDE does not use Xenoblade 2's `FLD_NpcPop`. The extracted v1.1.2 tables show:

- `bdat_common.bdat` / `FLD_maplist.npc_release_r`: **50 for every map**,
  including Colony 9 `ma0101`.
- `FLD_npclist`: 1196 NPC definitions; `range_s`/`range_e` are small (0-21) and
  are not the world pop distance.
- `markerlist0101`: 148 NPC markers with the time-of-day/quest schedule columns.

The uniform `npc_release_r=50` is the release radius for the map's NPC actors.
It is a distance/residency rule, not an occlusion query. The open question is
whether the model disappears at exactly this radius or at a separate,
smaller render-visibility distance.

A local-only LayeredFS test set `ma0101` to 100 and booted normally; the plaza
rendered at 60 FPS. A same-path stock-vs-100 distance comparison is still needed
before any change is proposed. Nothing from that test is in the release, and the
override was removed afterwards.

## Next experiments

1. Reproduce the disappearance on a fixed path with stock `npc_release_r=50`,
   then repeat with 100 and compare the exact frame.
2. Determine whether the actor is still simulated between the render distance
   and the release distance.
3. Find the v1.1.2 consumer of `npc_release_r`. Do not port Monado Reborn's
   static-recomp addresses: its build ID differs from `92C78BB3...`, and the
   patch words do not match at the corresponding v1.1.2 offsets.
4. If the release radius changes simulation, stop and keep this as research only.
5. Do not change NPC schedules, quests, aggro or save behavior.

## Important caveat

This file documents a research prototype and a negative boot-stage result. It
does not establish that occlusion is the cause of the observed pop-in, and no
M2 change is included in the release runtime.
