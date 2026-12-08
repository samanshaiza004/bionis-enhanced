# Distribution policy

## Release status

`v0.1.0` is still a release candidate. Do not tag it until the M1 acceptance
criteria and a reference playthrough are complete.

## Runtime artifact

The runtime is a combined work:

- Bionis Enhanced guarded adapter code
- XCDE QoL Patch runtime (Apache-2.0)
- exlaunch (GPL-2.0)

The compiled runtime is therefore distributed under **GPL-2.0** and must be
accompanied by the complete corresponding source or a valid written source
offer. Keep the pinned source commits and build scripts available for the same
period as the binary.

The artifact should contain:

```text
main.npdm
subsdk9
provenance.json
THIRD_PARTY_NOTICES.md
licenses/
source/ or SOURCE_OFFER.md
```

`tools/build_runtime.ps1` writes provenance and licence files. A release
pipeline should also archive the exact QoL and exlaunch checkouts used for the
binary.

## What must never be distributed

- Game ROMs, NSP/XCI/NCA files or updates
- Tickets, title keys, prod keys or firmware
- Extracted game configuration or assets
- Save files

The Clear Rendering INI is generated locally from the user's own original file.

## Provenance requirements

Every runtime artifact must record:

- QoL source commit
- exlaunch commit
- compiler and library versions
- effective mode and policy flags
- SHA-256 of each runtime file
- build date

## Acceptance before tagging

- CI green on Windows and Linux for Python 3.11–3.13
- installer, rollback, migration and uninstall tests pass
- live migration verified
- runtime config and hook logs verified
- reference gameplay, cutscene, audio, save/load and frame-pacing notes recorded
- no unresolved conflicting mods
