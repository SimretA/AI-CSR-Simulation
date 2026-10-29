# Deterministic readiness checks. No service launches, termination, or network calls.
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'Services.ps1')
function Assert($value, $message) { if (-not $value) { throw "FAIL: $message" } }

# Simulate the exact CIM absence reported by the failed lifecycle test.
function Get-NetTCPConnection {
    [CmdletBinding()] param($State,$LocalPort,$LocalAddress)
    $exception=[InvalidOperationException]::new('No matching listener')
    $errorRecord=[Management.Automation.ErrorRecord]::new($exception,'CmdletizationQuery_NotFound',[Management.Automation.ErrorCategory]::ObjectNotFound,$LocalPort)
    $PSCmdlet.ThrowTerminatingError($errorRecord)
}
Assert (@(Get-CsatListenerOwners 5180).Count -eq 0) 'Missing listener must return an empty not-ready state'

function Get-NetTCPConnection {
    [CmdletBinding()] param($State,$LocalPort,$LocalAddress)
    throw [UnauthorizedAccessException]::new('Fixture access denied')
}
$denied=$false
try { Get-CsatListenerOwners 5180 } catch { $denied=$_.Exception.Message -match 'Fixture access denied' }
Assert $denied 'Unrelated access errors must propagate'

# Windows can expose a foreign wildcard listener beside our exact loopback bind.
# Readiness targets 127.0.0.1, and launchers require that exact binding.
$script:listeners=@(
    [pscustomobject]@{LocalAddress='127.0.0.1';OwningProcess=101},
    [pscustomobject]@{LocalAddress='0.0.0.0';OwningProcess=999},
    [pscustomobject]@{LocalAddress='::';OwningProcess=998},
    [pscustomobject]@{LocalAddress='127.0.0.2';OwningProcess=997}
)
function Get-NetTCPConnection {
    [CmdletBinding()] param($State,$LocalPort,$LocalAddress)
    if ($LocalAddress) { $script:listeners | Where-Object LocalAddress -eq $LocalAddress }
    else { $script:listeners }
}
$owners=@(Get-CsatListenerOwners 8010)
Assert ($owners.Count -eq 1 -and $owners[0] -eq 101) 'Only the exact readiness address may supply listener owners; a foreign wildcard must not block it'
$script:listeners=@([pscustomobject]@{LocalAddress='0.0.0.0';OwningProcess=999})
Assert (@(Get-CsatListenerOwners 8010).Count -eq 0) 'A wildcard alone must not substitute for the required loopback bind'
$script:listeners=@([pscustomobject]@{LocalAddress='127.0.0.1';OwningProcess=999})
Assert (@(Get-CsatListenerOwners 8010)[0] -eq 999) 'A foreign exact-address owner must remain visible to the ownership gate'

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
function Invoke-RestMethod { $script:httpCalls++; [pscustomobject]@{status='ok'} }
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
Write-Output 'PASS: exact-address listener ownership, wildcard isolation, missing listener, access error, delayed listener, timeout, foreign listener, and early exit. No live service operations.'
