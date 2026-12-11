# Research notes

- [Timing](timing.md) — update-ExeFS selection, v1.1.2 hook guards, fail-safe
- [World continuity](world-continuity.md) — NPC/vegetation/LOD research, Monado
  Reborn PR findings and licensing boundaries
- [M2 occlusion baseline](m2-occlusion.md) — samples-passed query lead, Eden
  reset-path audit and diagnostic prototype
- [M2 in-game test harness](m2-harness.md) — TAS input, capture, contact sheets
  and the safe baseline procedure
- [NPC pop-in](npc-pop.md) — per-map `FLD_maplist.npc_release_r` radius, local
  A/B status, safe change boundaries and implementation options
- [Angle-dependent NPC culling](angle-culling.md) — stall NPCs vanishing with
  camera height/angle, occlusion-cull diagnosis and repro requirements

Research notes are not implementation promises. Any runtime patch must pass the
same Build ID, prologue guard, conflict and gameplay validation requirements as
the timing module.
