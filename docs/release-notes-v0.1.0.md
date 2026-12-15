# v0.1.0 release candidate notes

Status: **compiled release candidate — licensing cleared, validation pending**

## Included

- `bionis-enhanced-v0.1.0.zip`
  - full installer, presets, docs, tests **and the compiled release runtime**
  - runtime `main.npdm`, `subsdk9`, provenance and licence files
- `rendering-core-v0.1.0.zip`
  - independent Clear Rendering core: patch spec, generator, presets, docs
- `runtime-source-v0.1.0.tar.gz`
  - pristine pinned QoL and exlaunch sources via `git archive`
  - guarded adapter, build script and provenance
  - licence files and source manifest
- `SHA256SUMS.txt`

The compiled runtime is distributed under **GPL-2.0-only**. Upstream granted
`Apache-2.0 OR MIT` for the QoL source at
`894c6fd92578b7a91719896c53323b88f39572a7`; Bionis Enhanced elects the MIT
option, which is GPL-2.0-compatible. The complete corresponding runtime source
is the `runtime-source` archive.

## Integrity

The release directory contains `SHA256SUMS.txt`. Hashes must be regenerated
from the final tagged commit; do not copy hashes from an earlier build.

## Archive audit

The packaging script:

- uses an explicit allowlist for the installer and rendering-core archives
- uses `git archive` for pristine upstream sources
- adds the guarded integration source separately
- refuses `main.npdm`, `subsdk9`, `.nso`, `.npdm`, `.elf`, object files and other
  compiled artifacts
- normalizes archive paths to POSIX
- audits the generated source archive

The source archive contains no compiled runtime files.

## Licensing

Resolved. The QoL source is dual-licensed `Apache-2.0 OR MIT`
(`894c6fd92578b7a91719896c53323b88f39572a7`); Bionis Enhanced elects MIT, which
is GPL-2.0-compatible with exlaunch's GPL-2.0-only grant. The combined runtime
is distributed under **GPL-2.0-only** with the complete corresponding source in
the `runtime-source` archive. Upstream QoL documentation remains Apache-2.0.

## Reference validation

- Live migration and `bionis.py verify` passed.
- Update ExeFS, Build ID, per-game settings, runtime config and both hooks
  verified.
- First boot after changing resolution/filter settings compiled 3,187 pipelines.
- Reference gameplay/cutscene/audio/save-load/frame-pacing observations are
  recorded separately from full-campaign validation.

## Cinematic validation (focused stock-vs-enhanced)

The New Game opening cutscene was recorded twice with identical scripted
inputs: once on the release runtime (60 FPS presentation), once with the
runtime and rendering override removed (stock 30 FPS).

- From the narrated opening onward (first narration scene through the
  Sword Valley duel), the two recordings are **beat-for-beat identical in wall
  time**: narration start to duel flash = +22 s in both, with every intermediate
  beat (narration end, dim dip, duel flash) at the same offsets.
- The static Monado-emblem screen ahead of the narration ran ~9 s under the
  enhanced build versus ~13 s under stock. That phase contains no narrated or
  timed content; the difference is consistent with presentation frame rate and
  boot state rather than cutscene timing.
- Limitation: screen capture has no audio stream, so audio synchronization was
  assessed by beat alignment of the narrated scenes rather than by direct
  audio comparison.
- Presentation during the enhanced cutscene is not required to be 30 FPS;
  playback correctness is the acceptance criterion.

## Not included

- No game content, ROMs, keys, firmware, saves or extracted assets
- No NPC / world-continuity enhancements (draw distance, monster and
  vegetation distance remain stock behavior; research-stage only)
- No broader hardware compatibility claims beyond the reference setup
- No full main-campaign or Future Connected validation; this is an early,
  reference-tested release
- No claim of full-campaign compatibility
