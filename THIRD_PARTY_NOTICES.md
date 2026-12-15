# Third-party notices

Bionis Enhanced is an unofficial community project. It is not affiliated with
or endorsed by Nintendo or Monolith Soft.

## XCDE QoL Patch

- Source: https://github.com/makcimbx/xcde-qol-patch
- Licence: `Apache-2.0 OR MIT`. The maintainer dual-licensed the original QoL
  **source code** at
  `894c6fd92578b7a91719896c53323b88f39572a7`, explicitly in response to this
  project's request
  (https://github.com/makcimbx/xcde-qol-patch/issues/2#issuecomment-7638953529).
- Bionis Enhanced elects the **MIT** option for the QoL-derived guarded adapter
  and its own modifications.
- Upstream QoL **documentation** remains Apache-2.0 only. Third-party code,
  including exlaunch, keeps its own licence.
- Preserve `third_party/xcde-qol-patch/LICENSE.md` and `NOTICE.md` with
  redistributed builds.

## exlaunch

- Source: https://github.com/shadowninja108/exlaunch
- Licence: GNU General Public License v2.0 **only** (headers specify version 2,
  without an "or later" grant).
- The compiled runtime links exlaunch and is distributed under
  **GPL-2.0-only**, with the complete corresponding runtime source in
  `runtime-source-v0.1.0.tar.gz`.
- The QoL-derived adapter's MIT election (above) is GPL-2.0-compatible, so a
  combined `subsdk9` may be published. See [docs/distribution.md](docs/distribution.md).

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
