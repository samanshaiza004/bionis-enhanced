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
python tools/bionis.py install `
  --source-ini "C:\path\to\original\lib_nx.ini" `
  --runtime-dir "C:\path\to\guarded\exefs" `
  --dry-run
```

## Install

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

## Uninstall

```powershell
python tools/bionis.py uninstall
```

The uninstaller removes only the managed mod folder and restores the original
per-game config **if the config has not been edited since installation**. If it
has changed, it leaves the file in place and prints manual instructions.

## Conflicts

The installer refuses to run if it detects another mod with
`exefs/subsdk9` or a static `*.pchtxt` under the title's load directory. Use
`--force` only after removing the conflicting mod.

## Idempotency

Re-running the installer:

- does not create duplicate config entries
- does not overwrite the first config backup
- updates only files owned by Bionis Enhanced
- refreshes the manifest
