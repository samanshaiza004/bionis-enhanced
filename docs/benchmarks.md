# Benchmarks and playtest notes

## Reference machine

| Component | Value |
|---|---|
| CPU/GPU | Reference: NVIDIA RTX 2080 SUPER |
| Emulator | Eden Nightly `a792d808f4-master` |
| Backend | Vulkan |
| Game | XCDE 1.1.2, Build ID `92C78B...` |

## Reference settings

Per-game Eden settings are defined in
[presets/reference.toml](../presets/reference.toml): 16× AF, 2× resolution
(`resolution_setup=6`), Area scaling (`scaling_filter=7`), AA off, VSync 2,
docked mode, frame generation disabled. No FSR sharpening override is applied;
FSR sharpening is inactive when the Area filter is selected.

## Observed reference results

| Test | Result |
|---|---|
| Base v0, no update/mods | Title screen, ~31 FPS |
| 1.1.2 update only | Title screen, ~30 FPS |
| Clear Rendering only | Title screen, ~30 FPS |
| QoL runtime on correct Program | Title screen and menu, 60 FPS |
| QoL runtime + 16× AF + Clear Rendering | Title screen, 60 FPS |
| New Game loading transition | 60 FPS |
| Opening cinematic | Observed 60 FPS presentation; playback-speed validation pending |
| Wrong Program + guarded runtime | Hooks refused, ~31 FPS, no crash |
| `bionis.py verify` after live migration | Passed all checks |
| First boot after per-game resolution/filter change | 3,187 pipelines compiled; several minutes before title |

The reference playtest reported satisfactory combat/UI timing, transitions,
audio sync, save/load and frame pacing. Those are **reference-machine
observations**, not a full-campaign compatibility guarantee.

Cinematic presentation FPS is not the acceptance criterion by itself. See
[cutscene-validation.md](cutscene-validation.md) for the duration, simulation
delta, unique-frame and audio-sync protocol.

## Pending measurements

- Frame-time percentiles in combat and heavy foliage
- 30↔60 transition latency and frame pacing
- Cutscene/movie audio sync at 30 FPS
- Long-session memory and thermal behavior
- Performance cost of extended LOD experiments
- Main campaign and Future Connected completion

Do not publish synthetic “before/after” numbers without matching scene, camera,
input route and build.
