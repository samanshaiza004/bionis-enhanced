# BIONIS ENHANCED

[![tests](https://github.com/samanshaiza004/bionis-enhanced/actions/workflows/ci.yml/badge.svg)](https://github.com/samanshaiza004/bionis-enhanced/actions/workflows/ci.yml)

A faithful PC enhancement for **Xenoblade Chronicles: Definitive Edition**.

Experience clearer motion, higher rendering fidelity and real 60 FPS gameplay
while preserving the original game's artistic direction.

Bionis Enhanced removes hardware-imposed rendering compromises through
carefully tested configuration changes and runtime enhancements. Every
modification is designed to be measurable, reversible and respectful of the
original game.

**Unofficial · Open source · Switch 1 · v1.1.2**

> Bionis Enhanced is not affiliated with or endorsed by Nintendo or Monolith
> Soft. It contains no game code, ROMs, keys, firmware or extracted game assets.
> You must supply your own legally obtained game and update.

## Philosophy

- **Fidelity over artificial sharpness.** Improve real rendering quality instead
  of compensating with post-process sharpening.
- **Performance with purpose.** Every extra cost must produce a meaningful
  visual or pacing benefit.
- **Temporal clarity.** Genuine rendered frames, correct simulation timing and
  minimal unnecessary temporal smearing.
- **Artistic preservation.** Respect the original lighting, materials, colors
  and atmosphere.
- **Evidence over assumptions.** Every enhancement should be reproducible,
  measurable, reversible, and documented with its known regressions.

## Status

This repository is the **M0/M1 scaffold**: a working reference configuration
plus safe packaging. World-continuity work is research-stage.

| Area | Status |
|---|---|
| Clear Rendering INI patch | Working |
| Dynamic 30–60 FPS runtime timing | Working on reference setup |
| 16× anisotropic filtering | Working |
| Verify Build ID / fail-safe hooks | Working |
| Installer / rollback / uninstall | Working on reference setup |
| Live migration / verification | Verified on reference setup |
| Public runtime artifacts | **Unblocked:** dual-licence grant; compiled v0.1.0 candidate |
| NPC draw distance / pop-in | **Research only — not solved** |
| Vegetation / environment LOD | Research only |
| Full main-campaign + Future Connected validation | Not complete |

The current reference target is:

- Game: `0100FF500E34A000`
- Version: `1.1.2` (`196608`)
- Program Build ID: `92C78BB3DCBBC3F7A3CAF601D7B85F7A36C20907`
- Eden Nightly: `a792d808f4-master` (2026-12-07)

See [docs/compatibility.md](docs/compatibility.md) for exact revisions and
known limitations.

## What it changes

### Clear Rendering

A generated `lib_nx.ini` patch that:

- removes TMAA, built-in AA and temporal upscaling blur
- disables dynamic resolution
- disables colour/transparency/shadow reduction paths
- disables the second motion-blur pass
- keeps lighting, bloom, god rays, SSR, AO, LUT and color grading intact

The full original INI is **not distributed**. The installer applies a
replacement table to the user's own extracted `lib_nx.ini`.

### Runtime timing

A guarded build of the XCDE QoL Patch runtime (MIT option of
`Apache-2.0 OR MIT`):

- dynamic 30–60 FPS timing
- engine VSync interval 1
- target 30 FPS for cutscene/movie paths
- prologue checks before hooking
- refuses to hook if the loaded Program is not the supported v1.1.2 image

The runtime binary is not committed to the repository. The **release** bundles
the compiled runtime under `mods/runtime/exefs/`, so `tools/bionis.py install`
uses it automatically without `--runtime-dir`. The runtime logs its effective
mode, FPS range, movie-30 policy, VSync policy, DRS and NVN settings at startup.
See [mods/runtime/README.md](mods/runtime/README.md) for pinned revisions and
reproducible build instructions, and [docs/installation.md](docs/installation.md)
for runtime artifact provenance and hashes.

### Eden per-game settings

The reference preset uses per-game overrides under
`config/custom/0100FF500E34A000.ini`, not global emulator settings. The current
reference values are in [presets/reference.toml](presets/reference.toml).

## Install

### Requirements

- Legally owned Xenoblade Chronicles: Definitive Edition + 1.1.2 update
- Eden with LayeredExeFS support
- Python 3.11+ for the installer
- A local copy of the original `lib_nx.ini` extracted from your own game
- The release archive `bionis-enhanced-v0.1.0.zip` (the compiled runtime is
  bundled — no devkitPro, MSYS2 or compiler required)

### Steps

1. Download and extract `bionis-enhanced-v0.1.0.zip`.
2. Extract your own original `romfs/monolib/shader/lib_nx.ini`.
3. Dry-run the installer:

```powershell
cd bionis-enhanced
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini" `
  --dry-run
```

4. Install (the bundled compiled runtime is used automatically):

```powershell
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini"
```

5. Launch Eden, then verify:

```powershell
python tools/bionis.py verify
```

Uninstall:

```powershell
python tools/bionis.py uninstall
```

Developers who want to replace the bundled runtime can build per
[mods/runtime/BUILD.md](mods/runtime/BUILD.md) and pass `--runtime-dir`.

The installer refuses to run while Eden is open, stages and validates changes
before committing them, rolls back on failure, backs up the per-game config
before first install, writes a manifest, refuses conflicting runtime or
rendering mods, and does not touch saves.

If you are migrating from the earlier standalone `Clear Rendering` and
`XCDE QoL Patch` folders, use the migration command instead of deleting them
manually:

```powershell
python tools/bionis.py migrate --dry-run
python tools/bionis.py migrate
```

Migration moves the legacy folders to `eden/backups/bionis-enhanced/` outside
the active load directory, installs Bionis Enhanced, and restores the legacy
folders on uninstall.

## Repository layout

```text
mods/clear-rendering/   INI replacement specification
mods/runtime/           pinned runtime source/build instructions
presets/                per-game Eden settings
tools/                  install, uninstall, verify, generate, build
tests/                  offline regression tests
docs/                   compatibility, rendering, benchmarks
research/               world-continuity and timing notes
third_party/            licences and notices
```

## What this is not

- Not a ROM, key or firmware distribution
- Not a gameplay cheat or balancing mod
- Not an AI texture upscaler
- Not frame generation
- Not a promise of full compatibility until campaign validation is complete
- Not a replacement for the official Switch 2 Edition

## Roadmap

- **M1.1** audit and release the independent rendering core
- **M1.2** resolve runtime licensing and simplify distribution
- **M1.3** cinematic timing and diagnostic improvements
- **M2** NPC and monster visibility research
- **M2.5** vegetation continuity
- **M3** Linux/AMD and Steam Deck compatibility
- **M4** ultrawide, HUD anchoring, FOV
- **M5** shadow stability and rendering refinement
- **M6** full campaign and Future Connected acceptance

## Licence

Original Bionis Enhanced code and documentation: MIT. See [LICENSE](LICENSE)
and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Runtime distribution and
GPL-2.0 source obligations are documented in
[docs/distribution.md](docs/distribution.md).
