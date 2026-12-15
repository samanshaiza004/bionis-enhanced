# Reproducible runtime build

This document is for **developers** rebuilding the runtime from source. Release
users do not need it: the v0.1.0 installer archive bundles the compiled runtime
under `bionis-enhanced/runtime/`, and ordinary installation does not require
MSYS2, devkitPro or a compiler.

## 1. Toolchain

Install MSYS2 and devkitPro Switch packages. The XCDE QoL Patch repository
provides a helper:

```powershell
powershell -File tools/setup-devkitpro-msys2.ps1 -MsysRoot C:\msys64
```

Then verify the pinned versions:

```bash
source /etc/profile.d/devkit-env.sh
pacman -Q devkita64-gcc libnx devkita64-binutils devkita64-newlib
```

Expected reference versions:

```text
devkita64-gcc 16.1.0-1
libnx 4.12.0-1
devkita64-binutils 2.46.0-1
devkita64-newlib 4.6.0.20260123-4
```

## 2. Fetch pinned sources

```powershell
git clone https://github.com/makcimbx/xcde-qol-patch.git qol
git -C qol checkout 894c6fd92578b7a91719896c53323b88f39572a7

git clone https://github.com/shadowninja108/exlaunch.git exlaunch
git -C exlaunch checkout f698816d6e198afb0029ad5c07d55e7017a620fe
```

## 3. Apply the guarded source

Replace the upstream adapter with the guarded adapter from this repository:

```powershell
Copy-Item mods/runtime/src/main.cpp qol/src/exlaunch/main.cpp -Force
```

## 4. Sync and build

```powershell
powershell -File qol/tools/sync-exlaunch-project.ps1 `
  -ExlaunchRoot .\exlaunch `
  -Mode Dynamic30_60 `
  -VSyncPolicy Interval1 `
  -NvnPresentPolicy Disabled `
  -DrsPolicy Disabled
```

From MSYS2:

```bash
source /etc/profile.d/devkit-env.sh
cd /c/path/to/exlaunch
make clean
make -j4
```

Outputs:

```text
exlaunch/deploy/main.npdm
exlaunch/deploy/subsdk9
```

Pass that directory to the installer as `--runtime-dir`.

## Reproducibility note

Clean rebuilds from the pinned sources are **byte-deterministic** on the
reference toolchain and independent of the build directory:

- `-ffile-prefix-map` normalizes embedded `__FILE__` paths, so the binary does
  not contain the absolute build directory.
- The linker `--build-id=sha1` is replaced with `--build-id=none`; GNU ld hashes
  the whole ELF for the build id, which otherwise leaks debug-section
  differences (path strings) into the NSO header even though debug sections are
  not part of the loaded image.

Changing even comment lines in `mods/runtime/src/main.cpp` still changes the
`subsdk9` hash, because embedded `__LINE__` strings shift. When comparing
builds, treat embedded line-number strings as expected variation and compare
against a rebuild of the same source, not against a different commit.
