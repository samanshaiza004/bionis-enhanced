param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Arguments
)

$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "bionis.py"
& python $script install @Arguments
exit $LASTEXITCODE
