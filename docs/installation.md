# Installation

## What the installer manages

- `load/0100FF500E34A000/Bionis Enhanced/`
  - `romfs/monolib/shader/lib_nx.ini`
  - `exefs/main.npdm` and `exefs/subsdk9` when a runtime is provided
  - `.bionis-install.json`
- `config/custom/0100FF500E34A000.ini` per-game overrides
- A one-time config backup and a local manifest

It does not touch saves, keys, firmware, ROMs or unrelated games.

## Dry run

```powershell
cd bionis-enhanced
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini" `
  --dry-run
```

## Install

The release archive bundles the compiled runtime under `mods/runtime/exefs/`,
which the installer uses automatically:

```powershell
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini"
```

To install a different runtime build, pass it explicitly:

```powershell
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini" `
  --runtime-dir "C:\path\to\guarded\exefs"
```

If you only want the rendering/config portion:

```powershell
python tools/bionis.py install --source-ini "..." --skip-runtime
```

## Verify

```powershell
python tools/bionis.py verify
```

This checks the manifest, installed files, per-game settings and the Eden log.
The log must show the update ExeFS and the v1.1.2 Build ID.

## Runtime artifact and provenance

`tools/build_runtime.ps1` writes a **local** runtime plus a `provenance.json`
containing the Bionis Enhanced commit, upstream QoL commit, exlaunch commit,
compiler/toolchain versions, effective mode and policy flags, and SHA-256 hashes.

The v0.1.0 release is compiled: the runtime is distributed under GPL-2.0-only
after the QoL dual-license grant (`Apache-2.0 OR MIT`, MIT option selected).
See [distribution.md](distribution.md) for the upstream permission and the
artifact layout.

Do not distribute game content or keys.

## Migration from the legacy folders

If `Clear Rendering` and `XCDE QoL Patch` already exist under the title's load
directory:

```powershell
python tools/bionis.py migrate --dry-run
python tools/bionis.py migrate
```

Migration stages the new installation, moves the legacy folders to
`eden/backups/bionis-enhanced/`, installs Bionis Enhanced, and records the
legacy locations so uninstall can restore them. It refuses non-legacy
conflicts.

## Uninstall

```powershell
python tools/bionis.py uninstall
```

The uninstaller removes only files listed in the manifest. If the per-game
config has been edited since installation, it leaves it in place and prints the
backup path. It can restore a previous mod folder and migrated legacy folders.

## Conflicts

The installer refuses to run if Eden is open or if it detects another mod with
`exefs/subsdk9`, another `lib_nx.ini` mod, or a static `*.pchtxt`. There is no
unsafe conflict bypass; resolve the conflict or use `migrate` for the known
legacy folders.

## Per-game config format

Eden uses both a `use_global` flag and a `default` flag for switchable
settings. A per-game override must write all three entries:

```ini
max_anisotropy\use_global=false
max_anisotropy\default=false
max_anisotropy=5
```

If `default` is omitted, Eden treats the setting as default-backed and resets
it on the next launch. Eden may rewrite `default=true` when the chosen value
equals its own default; the verifier therefore checks the effective value and
`use_global=false`.

## First boot and shader loading

The first launch after a shader/cache change can spend minutes on
`Loading Shaders ...`. That is Eden compiling pipelines, not a Bionis Enhanced
hang. Wait for the title screen before judging runtime hooks. The verifier
requires a recent `Booting game` and ExeFS patch entry and rejects stale logs.

## Transactional install

All files are staged first. The installer then commits the mod directory and
per-game config, and restores the previous state if any commit step fails. A
failed reinstall does not revert to the original pre-install backup; it restores
the state immediately before the failed transaction.

## Idempotency

Re-running the installer:

- does not create duplicate config entries
- does not overwrite the first config backup
- replaces only files owned by Bionis Enhanced
- removes a previously installed runtime when `--skip-runtime` is used
- refreshes the manifest
