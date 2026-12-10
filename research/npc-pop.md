# NPC pop-in: per-map release radius

## Summary

XCDE v1.1.2 does **not** use Xenoblade 2's `FLD_NpcPop` table. The per-map
distance is in the common `FLD_maplist` table:

| File | Table | Column | Type | Colony 9 value |
| --- | --- | --- | --- | --- |
| `bdat_common.bdat` | `FLD_maplist` | `npc_release_r` | `u8` | **50** |

All 46 map rows in the retail table use `npc_release_r = 50`, including
`ma0101` (Colony 9). The table also stores the enemy distances separately:
`ene_disp_r` (56-255), `ene_release_r` (3-10) and `ene_release_h` (30-255).

The NPC definitions are in the common `FLD_npclist` table (1196 rows). Map
placement and schedules are in the per-map `markerlistNNNN` tables (148 rows for
Colony 9). `FLD_npclist` also has `range_s` / `range_e` columns, but their values
are small (0-21) and are not the world pop distance.

## What it likely does

`npc_release_r` is the map's NPC release radius. The actor updater keeps NPCs
within that radius and releases them beyond it. The uniform value of 50 is a
strong fit for the observed town pop-in: NPCs at the far side of a district can
cross the 50-unit boundary as the player moves.

Still to prove:

- whether the model disappears exactly at `npc_release_r`, or earlier at a
  separate render-visibility distance;
- whether the actor remains simulated between the render and release distances;
- whether the value is in metres or another world unit.

A local-only LayeredFS override changed `npc_release_r` for Colony 9 from 50 to
100. The save loaded and the Commercial District rendered normally at 60 FPS.
The same-path stock-vs-100 distance comparison is still pending; no claim is made
that the override removes pop-in. The override was removed after the test.

## Sibling Xenoblade 2 table

Xenoblade 2 uses per-NPC `FLD_NpcPop` rows with `Visible_XZ` / `Visible_Y` and
larger `Invisible_XZ` / `Invisible_Y` values (typically 50/50/60/60,
70/70/80/80, 80/80/90/90 or 100/100/150/150). That is the same design idea, but
it is **not** the XCDE schema. Do not use those values as XCDE defaults.

## Safe change boundaries

Only change:

- `FLD_maplist.npc_release_r` (one `u8` per map)

Keep the enemy columns unchanged (`ene_disp_r`, `ene_release_r`,
`ene_release_h`). If a render-only distance is later found, prefer it over the
release radius.

Do **not** change:

- `FLD_npclist` schedules, `range_s` / `range_e`, `move_speed`, `family`,
  `scale`, `size`, `remove`, or relationship columns
- `markerlistNNNN` time-of-day, quest, scenario, relation or popularity columns
- NPC positions, shops, quest IDs, event IDs, flags or save data
- the timing runtime, FPS policy, dynamic resolution or cutscene behavior

The change should only affect how long an NPC is allowed to remain present. It
must not alter dialogue, quests, schedules, aggro, combat, shops, or save state.

## Implementation options

### 1. BDAT delta patch

The value is one `u8` in `FLD_maplist`. A delta patch can store only the changed
numeric cell (for example `{"FLD_maplist": {"2": {"npc_release_r": 100}}}`).
The patch contains no original game data. Applying it needs a small bdat
patcher, either at boot or before the map table is read.

Pros: exact, per-map control; no code reverse-engineering of the consumer.
Cons: a new runtime feature and patch format; keep the edited bdat itself out of
the repository.

### 2. Runtime scale hook

Scale `npc_release_r` when `FLD_maplist` is loaded, or at the consumer that
compares distance to it. This is the cleanest distribution: no game data, one
reversible hook, guarded by the v1.1.2 Build ID and prologue.

Pros: no data patch; fits the single-runtime design.
Cons: the NSO function addresses are not in a conventional symbol table. The
retained C++ names (`GimmickNpcUpdater`, `BdatFldNpclist`, `GimmickNpc`) are
useful for identification but do not directly give addresses.

### 3. Research only

If the release radius also changes simulation, or the performance cost is too
high, do not ship it. Keep the finding and the measurement procedure.

## Validation

1. Load the Chapter One Colony 9 save with the TAS harness.
2. Fix the camera and walk the same path twice: stock `npc_release_r=50`, then
   the local `100` override.
3. Record both runs and compare the frame where the shop NPC disappears.
4. Verify the NPC does not appear through walls or from other floors.
5. Verify schedules, dialogue, quests, shops, aggro and save state are unchanged.
6. Measure frame time and NPC count at 50 / 62 / 75 / 100.
7. Keep the timing runtime and 60 FPS policy untouched.

## Open questions

- Is `npc_release_r` also the render distance, or only the actor release?
- Does `GimmickNpcUpdater::setupSpawnLength` use this value, a separate spawn
  budget, or both?
- Does the updater run NPC simulation while the model is hidden?
- Do all maps legitimately use 50, or do some rely on it as a sentinel?

Until those are answered, do not claim a fix or publish a compiled runtime
change.
