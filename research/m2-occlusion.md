# M2 occlusion-query baseline

## Hypothesis

NPC/character pop-in may be caused by **samples-passed occlusion queries** being
misreported, not by the game's distance/LOD tables.

Evidence:

- Monado Reborn's T137/T139 notes say XCDE culls field characters and enemies
  with samples-passed counters. Reporting zero made characters vanish.
- Monado Reborn PR #315 fixed multiple occlusion-query bugs and enabled the path
  by default.
- Eden's `RasterizerVulkan::ResetCounter` currently handles
  `ZPassPixelCount64`, `StreamingByteCount`, `StreamingPrimitivesSucceeded` and
  `VtgPrimitivesOut`, but not `VideoCommon::QueryType::SamplesPassed`.
- Eden's query cache does have a `SamplesPassed` stream and Vulkan occlusion
  query support; the reset path is the suspicious omission.

This is a lead, not a proven cause. NPC distance thresholds may still be
independent.

## Diagnostic implementation

A compile-time diagnostic exists in the runtime source:

```text
BIONIS_M2_OCCLUSION_DIAGNOSTIC
```

It is off by default. When compiled in, it:

- resolves the `nvnCommandBufferReportCounter` pfnc cell at
  `MAIN+0x13F0980`
- replaces the resolved function with a wrapper
- calls the original for all counter types
- for type `1` (samples passed) forces the result word to `1 << 20`
  ("visible"), preserving the timestamp word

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

The NVN resolver hook installs successfully at `MAIN+0xB2B520`, but no later
callback has populated the ReportCounter slot by the sampled boot stage. The
diagnostic therefore cannot patch it yet.

## Next experiments

1. Use Eden's GDB stub or an instrumented build to watch
   `MAIN+0x13F0980` and determine when the resolver writes the ReportCounter
   slot.
2. Load a town save and measure the NPC disappearance distance with stock
   Eden.
3. Compare stock, force-visible occlusion, and Eden `SamplesPassed` reset
   fixes.
4. If occlusion is not the cause, move to actor residency/simulation and
   render visibility thresholds.
5. Do not change NPC schedules, quests, aggro or save behavior.

## Important caveat

This file documents a research prototype and a negative boot-stage result. It
does not establish that occlusion is the cause of the observed pop-in, and no
M2 change is included in the release runtime.
