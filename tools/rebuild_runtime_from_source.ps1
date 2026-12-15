param(
    [Parameter(Mandatory = $true)][string]$SourceDir,
    [string]$WorkDir = (Join-Path $PSScriptRoot "..\.build\runtime-from-source"),
    [string]$OutputDir = (Join-Path $PSScriptRoot "..\.build\runtime-from-source-out"),
    [string]$MsysRoot = "C:\msys64"
)

# Rebuild the runtime using ONLY the contents of the extracted
# runtime-source-v0.1.0.tar.gz archive. Verifies the rebuilt binaries against
# the provenance shipped inside the archive.

$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$source = Resolve-Path $SourceDir
$work = [System.IO.Path]::GetFullPath($WorkDir)
$out = [System.IO.Path]::GetFullPath($OutputDir)
$bash = Join-Path $MsysRoot "usr\bin\bash.exe"
if (-not (Test-Path $bash)) { throw "MSYS2 bash not found: $bash" }

$manifestPath = Join-Path $source "SOURCE-MANIFEST.json"
if (-not (Test-Path $manifestPath)) { throw "SOURCE-MANIFEST.json not found under $source" }
$manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
$provPath = Join-Path $source "provenance.json"
if (-not (Test-Path $provPath)) { throw "provenance.json not found under $source" }
$prov = Get-Content $provPath -Raw | ConvertFrom-Json

Write-Output ("Source manifest: qol=" + $manifest.qol_commit + " exlaunch=" + $manifest.exlaunch_commit)

$qol = Join-Path $work "qol"
$ex = Join-Path $work "exlaunch"
Remove-Item $work, $out -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $work, $out | Out-Null

Copy-Item (Join-Path $source "upstream-qol") $qol -Recurse -Force
Copy-Item (Join-Path $source "upstream-exlaunch") $ex -Recurse -Force

Copy-Item (Join-Path $source "integration\main.cpp") (Join-Path $qol "src\exlaunch\main.cpp") -Force

& (Join-Path $qol "tools\sync-exlaunch-project.ps1") `
    -ExlaunchRoot $ex `
    -Mode Dynamic30_60 `
    -VSyncPolicy Interval1 `
    -NvnPresentPolicy Disabled `
    -DrsPolicy Disabled

# Normalize embedded build paths (must match tools/build_runtime.ps1).
$configMk = Join-Path $ex "config.mk"
$content = Get-Content -LiteralPath $configMk -Raw
if ($content -notmatch [regex]::Escape('-ffile-prefix-map=')) {
    $content = $content -replace '(?m)^(CXX_FLAGS\s*:=.*)$', '$1 -ffile-prefix-map=$(CURDIR)=. -ffile-prefix-map=$(shell cygpath -m $(CURDIR))=.'
    Set-Content -LiteralPath $configMk -Value $content -NoNewline
}

# Make the NSO header deterministic (must match tools/build_runtime.ps1).
$specs = Join-Path $ex "misc\specs\module.specs"
$specsContent = Get-Content -LiteralPath $specs -Raw
if ($specsContent -match '--build-id=sha1') {
    $specsContent = $specsContent -replace '--build-id=sha1', '--build-id=none'
    Set-Content -LiteralPath $specs -Value $specsContent -NoNewline
}

$exUnix = (& $bash -lc "cygpath -u '$ex'").Trim()
& $bash -lc "source /etc/profile.d/devkit-env.sh; cd '$exUnix' && make clean && make -j4"
if ($LASTEXITCODE -ne 0) { throw "runtime build failed" }

Copy-Item (Join-Path $ex "deploy\main.npdm") $out -Force
Copy-Item (Join-Path $ex "deploy\subsdk9") $out -Force

$expected = $prov.artifacts
$failures = @()
foreach ($name in @("main.npdm", "subsdk9")) {
    $actual = (Get-FileHash (Join-Path $out $name) -Algorithm SHA256).Hash.ToLower()
    $want = $expected.$name
    Write-Output ("{0} rebuilt={1}" -f $name, $actual)
    Write-Output ("{0} archive={1}" -f $name, $want)
    if ($actual -ne $want) { $failures += $name }
}

if ($failures.Count -gt 0) {
    throw ("Archive rebuild hash mismatch: " + ($failures -join ", "))
}

Write-Output "Archive rebuild verified: binaries match the shipped runtime artifacts."
Write-Output "Runtime output: $out"
