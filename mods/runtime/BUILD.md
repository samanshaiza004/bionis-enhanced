# Reproducible runtime build

This is a source-only build. Bionis Enhanced does not commit compiled runtime
binaries.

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
git -C qol checkout de93c4bd67e3906f61f86cc72ed0d6a637dbbe91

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

The published upstream v0.1.0 release binary is not byte-identical to a rebuild
with the current pinned toolchain (62,560 bytes released vs 62,097 bytes for an
unmodified rebuild at `f698816`). Record the toolchain and source revisions used
for any distributed build. Prefer source builds over opaque binaries.
