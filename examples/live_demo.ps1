# Blood AI Room v1.0.0 live demo — run while ai_room owns the room database for a local Git repository.
param(
    [string]$BinaryPath,
    [string]$Url,
    [switch]$Fast
)
$ErrorActionPreference = 'Stop'
Write-Host 'Blood AI Room v1.0.0 demo (simulated agents and usage)'
if (-not $BinaryPath) { $BinaryPath = if ($env:AI_ROOM_BIN) { $env:AI_ROOM_BIN } else { '.\ai_room.exe' } }
if (-not $Url) { $Url = if ($env:AI_ROOM_URL) { $env:AI_ROOM_URL } else { 'http://127.0.0.1:8300/mcp' } }
if (-not (Test-Path -LiteralPath $BinaryPath -PathType Leaf) -and -not (Get-Command $BinaryPath -ErrorAction SilentlyContinue)) {
    throw "Cannot run $BinaryPath; build ai_room first or pass its executable path (AI_ROOM_BIN)."
}
# Windows PowerShell 5.1 otherwise encodes piped native input as ASCII.
$OutputEncoding = New-Object System.Text.UTF8Encoding($false)

function Invoke-Room([string]$Tool, [object]$Arguments) {
    $payload = ConvertTo-Json -InputObject $Arguments -Depth 12 -Compress
    $response = $payload | & $BinaryPath --call $Url $Tool -
    if ($LASTEXITCODE -ne 0) { throw "Room tool $Tool failed (exit $LASTEXITCODE): $response" }
    return ($response | Out-String | ConvertFrom-Json)
}
function Step([string]$Label, [string]$Tool, [object]$Arguments) {
    $null = Invoke-Room $Tool $Arguments
    Write-Host $Label
    if (-not $Fast) { Start-Sleep -Milliseconds 500 }
}

$files = (Invoke-Room evidence_list @{}).files
$occupied = @((Invoke-Room room_status @{}).active_leases | ForEach-Object { $_.path })
$path = $null
$line = $null
foreach ($candidate in $files) {
    # The hub rejects these paths in solve scopes, even if Git tracks them.
    if ($candidate -match '[\\*?:]' -or $candidate -match '[\x00-\x1f]' -or $occupied -ccontains $candidate) { continue }
    try {
        $read = Invoke-Room evidence_read @{ path = $candidate; start_line = 1; end_line = 1 }
        if ($read.total_lines -gt 0) { $path = $candidate; $line = $read.content; break }
    } catch { continue } # Binary, invalid UTF-8 or unreadable; try another tracked file.
}
if (-not $path) { throw 'No unleased nonempty HEAD-tracked UTF-8 text file with a valid scope path; try again when a lease expires.' }
# A plain first-line word produces a verbatim HEAD citation; otherwise omit citations (empty quotes are forbidden).
$quote = ''
if ($line -match '^\s*1 \| ([A-Za-z0-9_]+)') { $quote = $Matches[1] }
[object[]]$citations = @()
if ($quote) { $citations = @(@{ path = $path; start_line = 1; end_line = 1; quote = $quote }) }
$id = '{0}-{1}' -f [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds(), $PID
$fix = "demo-fix-$id"
$blind = "demo-blind-$id"
Step 'Room connected' room_status @{}
Step 'Working tree diff inspected' evidence_working_diff @{}
Step 'Kickoff posted' room_post @{ author = 'orchestrator'; body = '@claude @cursor Demo kickoff: inspect HEAD evidence and review the handoff.' }
Step 'Review card opened' solve_create @{ card_id = $fix; goal = 'Demonstrate verified HEAD evidence and independent review'; mode = 'normal'; scope = @($path) }
Step 'Claude acquired file lease' lease_acquire @{ card_id = $fix; path = $path; agent = 'claude'; ttl_ms = 120000 }
Step 'Verified revision submitted (budget charged)' solve_submit @{
    card_id = $fix; author = 'claude'; summary = 'Read the tracked source at HEAD and documented its first line for review; no repository files were changed.'
    citations = $citations
    model = 'demo-claude'; input_tokens = 1200; output_tokens = 350; cost_micro_usd = 4200
}
Step 'Handoff posted' room_post @{ author = 'claude'; to_agent = 'cursor'; kind = 'handoff'; card_id = $fix; body = '@cursor Please independently review the HEAD-verified citation.' }
Step 'Cursor accepted revision' solve_review @{ card_id = $fix; reviewer = 'cursor'; accept = $true; edge_cases_checked = $true }
Step 'Handoff summary generated' solve_handoff_summary @{ card_id = $fix }
Step 'Claude released file lease' lease_release @{ path = $path; agent = 'claude' }
Step 'Blind card opened' solve_create @{ card_id = $blind; goal = 'Compare independent approaches to the tracked file'; mode = 'blind'; scope = @($path) }
Step 'Claude proposed a blind plan' solve_plan @{
    card_id = $blind; agent = 'claude'; hash = "claude-$id"
    plan_text = "1. Validate HEAD line bounds before reading.`n2. Verify non-empty verbatim quotes against the tracked blob.`n3. Add regression tests for empty and single-line files."
    edge_cases = 'Empty and short files; validate HEAD line bounds'
}
Step 'Codex proposed an independent blind plan' solve_plan @{
    card_id = $blind; agent = 'codex'; hash = "codex-$id"
    plan_text = "1. Reject binary and non-UTF-8 blobs up front.`n2. Anchor diff review cleanly when citations are omitted.`n3. Guard unusual paths against traversal and NUL bytes."
    edge_cases = 'Unusual filenames and binary blobs; avoid unverified citations'
}
Step 'Cursor holds a live 120-second lease' lease_acquire @{ card_id = $blind; path = $path; agent = 'cursor'; ttl_ms = 120000 }
Step 'Chaos simulation passed' room_simulate @{ seed = 42; steps = 60 }
Write-Host "Demo ready: open http://127.0.0.1:8300/ (or your server port) and click Approve Plan on $blind."
