# v0.1.0 release candidate notes

Status: **source-only release candidate — HOLD pending runtime licensing**

## Included

- `rendering-core-v0.1.0.zip`
  - independent Clear Rendering core: patch spec, generator, presets, docs
- `bionis-enhanced-v0.1.0.zip`
  - full installer, presets, docs, tests
- `runtime-source-v0.1.0.tar.gz`
  - pristine pinned QoL and exlaunch sources via `git archive`
  - guarded adapter, build script and provenance
  - licence files and source manifest
- `SHA256SUMS.txt`

No compiled runtime is included.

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

## Blocking issue

The runtime combines Apache-2.0 QoL code with GPL-2.0-only exlaunch code.
Apache-2.0 is not compatible with GPLv2 for a combined distribution. Do not
publish `runtime-v0.1.0.zip` until a compatible licensing path is obtained.

The preferred path is a dual-licence or GPL-2.0-compatible exception from the
QoL Patch author. A GPL-2.0-or-later grant from exlaunch would also allow a
GPLv3 distribution with complete source. Source-only remains the fallback.

## Reference validation

- Live migration and `bionis.py verify` passed.
- Update ExeFS, Build ID, per-game settings, runtime config and both hooks
  verified.
- First boot after changing resolution/filter settings compiled 3,187 pipelines.
- Reference gameplay/cutscene/audio/save-load/frame-pacing observations are
  recorded separately from full-campaign validation.

## Not included

- No game content, ROMs, keys, firmware, saves or extracted assets
- No compiled runtime binary
- No claim of full-campaign compatibility
