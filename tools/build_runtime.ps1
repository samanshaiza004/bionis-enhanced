param(
    [string]$WorkDir = (Join-Path $PSScriptRoot "..\.build\runtime"),
    [string]$OutputDir = (Join-Path $PSScriptRoot "..\.build\runtime-out"),
    [string]$MsysRoot = "C:\msys64",
    [string]$QolRepo = "https://github.com/makcimbx/xcde-qol-patch.git",
    [string]$QolCommit = "de93c4bd67e3906f61f86cc72ed0d6a637dbbe91",
    [string]$ExlaunchRepo = "https://github.com/shadowninja108/exlaunch.git",
    [string]$ExlaunchCommit = "f698816d6e198afb0029ad5c07d55e7017a620fe"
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
git -C $qol checkout -f $QolCommit

if (-not (Test-Path (Join-Path $ex ".git"))) {
    git clone $ExlaunchRepo $ex
}
git -C $ex fetch --all
git -C $ex checkout -f $ExlaunchCommit

Copy-Item (Join-Path $root "mods\runtime\src\main.cpp") (Join-Path $qol "src\exlaunch\main.cpp") -Force
& (Join-Path $qol "tools\sync-exlaunch-project.ps1") `
    -ExlaunchRoot $ex `
    -Mode Dynamic30_60 `
    -VSyncPolicy Interval1 `
    -NvnPresentPolicy Disabled `
    -DrsPolicy Disabled

$exUnix = (& $bash -lc "cygpath -u '$ex'").Trim()
& $bash -lc "source /etc/profile.d/devkit-env.sh; cd '$exUnix' && make clean && make -j4"
if ($LASTEXITCODE -ne 0) { throw "runtime build failed" }

Copy-Item (Join-Path $ex "deploy\main.npdm") $out -Force
Copy-Item (Join-Path $ex "deploy\subsdk9") $out -Force
Get-ChildItem $out | ForEach-Object {
    $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash
    Write-Output ("{0}  {1}" -f $hash.ToLower(), $_.Name)
}
Write-Output "Runtime output: $out"
