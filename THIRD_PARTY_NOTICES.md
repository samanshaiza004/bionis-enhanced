# Third-party notices

Bionis Enhanced is an unofficial community project. It is not affiliated with
or endorsed by Nintendo or Monolith Soft.

## XCDE QoL Patch

- Source: https://github.com/makcimbx/xcde-qol-patch
- Licence: Apache License 2.0
- Copyright 2026 XCDE QoL Patch contributors
- The guarded runtime source in `mods/runtime/src/main.cpp` is derived from this
  project. Preserve `third_party/xcde-qol-patch/LICENSE.md` and
  `NOTICE.md` with redistributed builds.

## exlaunch

- Source: https://github.com/shadowninja108/exlaunch
- Licence: GNU General Public License v2.0 **only** (headers specify version 2,
  without an "or later" grant).
- The runtime build links exlaunch. A combined binary with the Apache-2.0 QoL
  runtime is **not published** until a compatible licensing path is obtained.
- See [docs/distribution.md](docs/distribution.md). The repository does not
  commit compiled runtime binaries.

## Eden Emulator

- Bionis Enhanced targets Eden but does not distribute Eden.
- Eden is a separate project with its own licence and contributors.

## Research references

The following projects are referenced for research only. Their code is not
vendored into Bionis Enhanced.

### Monado Reborn

- Source: https://github.com/Ivanprestef2/Monado-Reborn
- Project code is MIT-style with additional notices; GitHub reports the licence
  as `NOASSERTION`. Its licence explicitly excludes Nintendo/Monolith Soft
  property.
- Monado Reborn is a static-recompilation/HLE project. Its LOD findings are not
  directly portable to Eden runtime emulation.

### XenoMods

- Source: https://github.com/BlockBuilder57/xenomods
- Licence: MIT
- Runtime modding framework for the Xenoblade games on Switch.
- XenoMods occupies `subsdk9`; it cannot run simultaneously with another
  standalone exefs runtime module without integration.

## Game content

No Xenoblade Chronicles: Definitive Edition code, assets, configuration files,
ROMs, updates, tickets, title keys, firmware or dumps are distributed here.
Users must supply their own legally obtained game files.
