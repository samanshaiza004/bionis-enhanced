param(
    [string]$WorkDir = (Join-Path $PSScriptRoot "..\.build\runtime"),
    [string]$OutputDir = (Join-Path $PSScriptRoot "..\.build\runtime-out"),
    [string]$MsysRoot = "C:\msys64",
    [string]$QolRepo = "https://github.com/makcimbx/xcde-qol-patch.git",
    [string]$QolCommit = "894c6fd92578b7a91719896c53323b88f39572a7",
    [string]$ExlaunchRepo = "https://github.com/shadowninja108/exlaunch.git",
    [string]$ExlaunchCommit = "f698816d6e198afb0029ad5c07d55e7017a620fe",
    [switch]$M2OcclusionDiagnostic
)

$ErrorActionPreference = "Stop"

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$work = [System.IO.Path]::GetFullPath($WorkDir)
$out = [System.IO.Path]::GetFullPath($OutputDir)
$qol = Join-Path $work "qol"
$ex = Join-Path $work "exlaunch"
$bash = Join-Path $MsysRoot "usr\bin\bash.exe"
if (-not (Test-Path $bash)) { throw "MSYS2 bash not found: $bash" }

New-Item -ItemType Directory -Force -Path $work, $out | Out-Null

if (-not (Test-Path (Join-Path $qol ".git"))) {
    git clone $QolRepo $qol
}
git -C $qol fetch --all --tags
git -C $qol reset --hard
git -C $qol clean -fdx
git -C $qol checkout -f $QolCommit

if (-not (Test-Path (Join-Path $ex ".git"))) {
    git clone $ExlaunchRepo $ex
}
git -C $ex fetch --all
git -C $ex reset --hard
git -C $ex clean -fdx
git -C $ex checkout -f $ExlaunchCommit

Copy-Item (Join-Path $root "mods\runtime\src\main.cpp") (Join-Path $qol "src\exlaunch\main.cpp") -Force
& (Join-Path $qol "tools\sync-exlaunch-project.ps1") `
    -ExlaunchRoot $ex `
    -Mode Dynamic30_60 `
    -VSyncPolicy Interval1 `
    -NvnPresentPolicy Disabled `
    -DrsPolicy Disabled

# Normalize embedded build paths so the binary does not depend on the build
# directory (exlaunch assert macros embed __FILE__ with absolute paths).
$configMk = Join-Path $ex "config.mk"
$content = Get-Content -LiteralPath $configMk -Raw
if ($content -notmatch [regex]::Escape('-ffile-prefix-map=')) {
    $content = $content -replace '(?m)^(CXX_FLAGS\s*:=.*)$', '$1 -ffile-prefix-map=$(CURDIR)=. -ffile-prefix-map=$(shell cygpath -m $(CURDIR))=.'
    Set-Content -LiteralPath $configMk -Value $content -NoNewline
}

# Make the NSO header deterministic: the linker build-id hashes the whole ELF,
# including non-allocated debug sections, which otherwise leaks build-path
# differences into the NSO hash.
$specs = Join-Path $ex "misc\specs\module.specs"
$specsContent = Get-Content -LiteralPath $specs -Raw
if ($specsContent -match '--build-id=sha1') {
    $specsContent = $specsContent -replace '--build-id=sha1', '--build-id=none'
    Set-Content -LiteralPath $specs -Value $specsContent -NoNewline
}

if ($M2OcclusionDiagnostic) {
    $configMk = Join-Path $ex "config.mk"
    $content = Get-Content -LiteralPath $configMk -Raw
    $content = $content -replace '(?m)^(CXX_FLAGS\s*:=.*)$', '$1 -DBIONIS_M2_OCCLUSION_DIAGNOSTIC'
    Set-Content -LiteralPath $configMk -Value $content -NoNewline
}

$exUnix = (& $bash -lc "cygpath -u '$ex'").Trim()
& $bash -lc "source /etc/profile.d/devkit-env.sh; cd '$exUnix' && make clean && make -j4"
if ($LASTEXITCODE -ne 0) { throw "runtime build failed" }

Copy-Item (Join-Path $ex "deploy\main.npdm") $out -Force
Copy-Item (Join-Path $ex "deploy\subsdk9") $out -Force
Copy-Item (Join-Path $root "third_party") (Join-Path $out "licenses") -Recurse -Force
Copy-Item (Join-Path $root "THIRD_PARTY_NOTICES.md") $out -Force

$toolchain = (& $bash -lc "source /etc/profile.d/devkit-env.sh; pacman -Q devkita64-gcc devkita64-binutils devkita64-newlib libnx switch-tools 2>/dev/null").Trim() -split "`n"
$bionisCommit = (& git -C $root rev-parse HEAD).Trim()
$bionisStatus = @(& git -C $root status --porcelain)
$bionisDirty = $bionisStatus.Count -gt 0
$provenance = [ordered]@{
    project = "Bionis Enhanced"
    artifact = "runtime-source-build"
    version = "0.1.0"
    built_at = (Get-Date).ToUniversalTime().ToString("o")
    bionis_commit = $bionisCommit
    bionis_dirty = $bionisDirty
    qol_commit = (& git -C $qol rev-parse HEAD).Trim()
    exlaunch_commit = (& git -C $ex rev-parse HEAD).Trim()
    mode = "Dynamic30_60"
    vsync_policy = "Interval1"
    nvn_present_policy = "Disabled"
    drs_policy = "Disabled"
    m2_occlusion_diagnostic = [bool]$M2OcclusionDiagnostic
    toolchain = $toolchain
    cxx_flags = (Select-String -Path (Join-Path $ex "config.mk") -Pattern "^CXX_FLAGS").Line
    artifacts = [ordered]@{
        "main.npdm" = (Get-FileHash (Join-Path $out "main.npdm") -Algorithm SHA256).Hash.ToLower()
        "subsdk9" = (Get-FileHash (Join-Path $out "subsdk9") -Algorithm SHA256).Hash.ToLower()
    }
}
$provenanceJson = $provenance | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText((Join-Path $out "provenance.json"), $provenanceJson, [System.Text.UTF8Encoding]::new($false))
Get-ChildItem $out -File | ForEach-Object {
    $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash
    Write-Output ("{0}  {1}" -f $hash.ToLower(), $_.Name)
}
Write-Output "Runtime output: $out"
