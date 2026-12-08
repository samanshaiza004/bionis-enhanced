# v0.1.0 release candidate notes

Status: **source-only release candidate — HOLD pending runtime licensing**

## Included

- `bionis-enhanced-v0.1.0.zip`
  - installer, presets, docs, tests, Clear Rendering generator
- `runtime-source-v0.1.0.tar.gz`
  - pinned QoL and exlaunch sources
  - guarded runtime adapter and build scripts
  - licence files and provenance
- `SHA256SUMS.txt`

No compiled runtime is included.

## Local artefact hashes

Generated on the reference machine:

```text
7fb23421595b2ee4e98b6cba9c7941d0777b4ecc37a45dc99fa22e635ed240e6  bionis-enhanced-v0.1.0.zip
540676917261bcde46b98ed1c64c456e8fde89785062c9c2fc9bb48d97afb3de  runtime-source-v0.1.0.tar.gz
```

Hashes are informational until the final release build is regenerated from the
tagged commit.

## Blocking issue

The runtime combines Apache-2.0 QoL code with GPL-2.0-only exlaunch code.
Apache-2.0 is not compatible with GPLv2 for a combined distribution. Do not
publish `runtime-v0.1.0.zip` until a compatible licensing path is obtained.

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
