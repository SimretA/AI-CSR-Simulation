# One local lifecycle check; stops immediately on errors and never calls /api/chat.
param([switch]$OpenBrowser)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'Services.ps1')
function Assert($Value,[string]$Message) { if (-not $Value) { throw "FAIL: $Message" } }
$existing=@(Get-CsatServices $root)
& (Join-Path $PSScriptRoot 'Start.ps1') -OpenBrowser:$OpenBrowser
$first=@(Get-CsatServices $root)
foreach ($service in $existing) { Assert ($service.Process.ProcessId -in $first.Process.ProcessId) 'Existing project service was not reused' }
& (Join-Path $PSScriptRoot 'Start.ps1')
$second=@(Get-CsatServices $root)
Assert (-not (Compare-Object @($first.Process.ProcessId) @($second.Process.ProcessId))) 'Repeated Start created duplicates'
$victim=$first[0].Process
$stale=[pscustomobject]@{ProcessId=$victim.ProcessId;CreationDate=$victim.CreationDate.AddSeconds(-1);CommandLine=$victim.CommandLine}
$refused=$false
try { Stop-CsatProcess $stale $root } catch { $refused=$true }
Assert $refused 'Stale process identity was not rejected'
Assert ([bool](Get-Process -Id $victim.ProcessId -ErrorAction SilentlyContinue)) 'Stale identity check killed a live process'
Stop-CsatProcess $null $root
& (Join-Path $PSScriptRoot 'Stop.ps1')
Assert (@(Get-CsatServices $root).Count -eq 0) 'Stop left project services running'
& (Join-Path $PSScriptRoot 'Stop.ps1')
Assert (@(Get-CsatServices $root).Count -eq 0) 'Repeated Stop left project services running'
Write-Output 'PASS: Start, repeated Start without duplicates, stale identity refusal, Stop, repeated Stop. No model requests. Services left stopped.'
