# Runtime timing module

The runtime is a **guarded build of the XCDE QoL Patch** for XCDE v1.1.2.

It provides:

- dynamic 30–60 FPS timing
- engine VSync interval 1
- 30 FPS policy for movie/event-viewer paths
- prologue verification before hook installation
- safe refusal when the loaded Program does not match v1.1.2

## Pinned revisions

| Component | Revision |
|---|---|
| XCDE QoL Patch upstream | `894c6fd92578b7a91719896c53323b88f39572a7` (dual-licensed `Apache-2.0 OR MIT`) |
| Guard change | Bionis Enhanced `mods/runtime/src/main.cpp` |
| exlaunch | `f698816d6e198afb0029ad5c07d55e7017a620fe` |
| devkitA64 GCC | `16.1.0-1` |
| libnx | `4.12.0-1` |

The guarded source is a drop-in replacement for
`<qol>/src/exlaunch/main.cpp` after running the upstream
`tools/sync-exlaunch-project.ps1` script.

## Required build flags

```text
Mode: Dynamic30_60
VSyncPolicy: Interval1
NvnPresentPolicy: Disabled
DrsPolicy: Disabled
```

Expected output:

```text
deploy/main.npdm
deploy/subsdk9
```

## Build

See [BUILD.md](BUILD.md). The build requires MSYS2 with devkitPro Switch
packages, or an equivalent devkitA64 toolchain.

## Install

Release users do not build the runtime: the installer archive bundles the
compiled runtime, and installation needs only Python plus the user's own
original `lib_nx.ini`:

```powershell
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini"
```

`--runtime-dir` is only needed when replacing the bundled runtime with a locally
built one:

```powershell
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini" `
  --runtime-dir "C:\path\to\qol\deploy"
```

## Licensing status

The QoL source is dual-licensed `Apache-2.0 OR MIT`
(`894c6fd92578b7a91719896c53323b88f39572a7`); Bionis Enhanced elects the MIT
option, which is GPL-2.0-compatible with exlaunch's GPL-2.0-only grant. The
combined compiled runtime is distributed under **GPL-2.0-only** with the
complete corresponding source in the release's `runtime-source` archive.
Upstream QoL documentation remains Apache-2.0. See
[docs/distribution.md](../../docs/distribution.md).

## Important

- Do not commit compiled `main.npdm` or `subsdk9` here.
- Do not enable a static 60 FPS `.pchtxt` at the same time.
- Do not run Xenomods or another `subsdk9` module simultaneously; both replace
  the same file. Use one coordinated runtime module.
- The guards only verify the two core timing prologues. Optional DRS/NVN hooks
  are disabled in the reference build and are separately prologue-guarded.
