# Deterministic readiness checks. No service launches, termination, or network calls.
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'Services.ps1')
function Assert($value, $message) { if (-not $value) { throw "FAIL: $message" } }

# Simulate the exact CIM absence reported by the failed lifecycle test.
function Get-NetTCPConnection {
    [CmdletBinding()] param($State,$LocalPort)
    $exception=[InvalidOperationException]::new('No matching listener')
    $errorRecord=[Management.Automation.ErrorRecord]::new($exception,'CmdletizationQuery_NotFound',[Management.Automation.ErrorCategory]::ObjectNotFound,$LocalPort)
    $PSCmdlet.ThrowTerminatingError($errorRecord)
}
Assert (@(Get-CsatListenerOwners 5180).Count -eq 0) 'Missing listener must return an empty not-ready state'

function Get-NetTCPConnection {
    [CmdletBinding()] param($State,$LocalPort)
    throw [UnauthorizedAccessException]::new('Fixture access denied')
}
$denied=$false
try { Get-CsatListenerOwners 5180 } catch { $denied=$_.Exception.Message -match 'Fixture access denied' }
Assert $denied 'Unrelated access errors must propagate'

$script:backend=[pscustomobject]@{ProcessId=101;CreationDate=[datetime]'2026-10-16T12:00:00Z';CommandLine='backend fixture'}
$script:frontend=[pscustomobject]@{ProcessId=202;CreationDate=[datetime]'2026-10-16T12:00:00Z';CommandLine='frontend fixture'}
$script:mode='delayed'; $script:polls=0; $script:httpCalls=0
function Get-CsatServices {
    $script:polls++
    [pscustomobject]@{Role='backend';Port=8010;Process=$script:backend}
    if ($script:mode -ne 'exited') { [pscustomobject]@{Role='frontend';Port=5180;Process=$script:frontend} }
}
function Get-CsatListenerOwners($Port) {
    if ($script:mode -eq 'missing' -or $script:polls -lt 2) { return @() }
    if ($Port -eq 8010) { return 101 }
    if ($script:mode -eq 'foreign') { return 999 }
    return 202
}
function Invoke-RestMethod([string]$Uri) { $script:httpCalls++; if ($Uri -like '*/healthz') { [pscustomobject]@{status='ok'} } else { [pscustomobject]@{authRequired=$false;role='researcher'} } }
function Invoke-WebRequest { $script:httpCalls++; [pscustomobject]@{StatusCode=200} }
$options=@{BackendPort=8010;FrontendPort=5180;BackendProcess=$script:backend;FrontendProcess=$script:frontend;TimeoutSeconds=1;PollMilliseconds=10}
Wait-CsatReady @options
Assert ($script:polls -ge 2 -and $script:httpCalls -eq 3) 'Delayed listener should wait and then check HTTP'

foreach ($mode in @('missing','foreign','exited')) {
    $script:mode=$mode; $script:polls=0; $script:httpCalls=0; $failure=''
    try { Wait-CsatReady @options } catch { $failure=$_.Exception.Message }
    Assert ($failure -match 'http://127.0.0.1:5180') "$mode must report the actual frontend URL"
    Assert ($script:httpCalls -eq 0) "$mode must not probe unowned or absent listeners"
    if ($mode -eq 'exited') { Assert ($script:polls -eq 1 -and $failure -match 'exited') 'Early exit must fail immediately' }
    else { Assert ($failure -match 'Timed out') "$mode must time out without declaring readiness" }
}
Write-Output 'PASS: missing listener, access error, delayed listener, timeout, foreign listener, and early exit. No live service operations.'
