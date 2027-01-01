param([string]$Binary = $(if ($env:AI_ROOM_BIN) { $env:AI_ROOM_BIN } else { ".\ai_room.exe" }))
$ErrorActionPreference = "Stop"
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 (Join-Path $PSScriptRoot "walkthrough.py") $Binary
} else {
    & python (Join-Path $PSScriptRoot "walkthrough.py") $Binary
}
exit $LASTEXITCODE
