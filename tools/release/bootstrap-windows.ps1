# Ephemeral CI builder; the downloaded executable does not require the compiler.
$ErrorActionPreference = 'Stop'
if (-not $env:GITHUB_PATH -or -not $env:GITHUB_ENV) { throw 'CI-only bootstrap' }
$llvmDir = Join-Path $env:ProgramFiles 'LLVM\bin'
if (Test-Path $llvmDir) { $env:PATH = "$llvmDir;$env:PATH" }
foreach ($name in @('clang.exe','lld-link.exe')) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "Missing LLVM tool: $name" }
}
$clang = (Get-Command clang.exe).Source
$clangVersion = & $clang --version
if ($LASTEXITCODE -ne 0 -or -not ($clangVersion[0] -match 'clang version (\d+)') -or [int]$Matches[1] -lt 16) {
    throw 'Blood requires Clang 16 or newer'
}
(Split-Path $clang -Parent) | Out-File -Append -Encoding utf8 $env:GITHUB_PATH
"BLOOD_CC=$clang" | Out-File -Append -Encoding utf8 $env:GITHUB_ENV
$rev = '427981f4d5a53da52eaa1f70b75170bd23c2de46'
$tmp = Join-Path $env:RUNNER_TEMP 'ai-room-blood-bootstrap.ps1'
Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/anomalyco/blood/$rev/tools/install/install.ps1" -OutFile $tmp
$expected = 'd9d321a1b85fa34f6dd2ba8ebcf2ab4229d657381c043e84cebd7d6b281574df'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $tmp).Hash -ine $expected) { throw 'Blood installer digest mismatch' }
& pwsh -NoProfile -File $tmp -Version '0.0.25' -NoPathUpdate
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$bin = Join-Path $env:LOCALAPPDATA 'Programs\Blood\bin'
$bin | Out-File -Append -Encoding utf8 $env:GITHUB_PATH
& (Join-Path $bin 'blood.exe') --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
