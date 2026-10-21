$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'Services.ps1')
$lock=Enter-CsatLock $projectRoot
try {
    $services=@(Get-CsatServices $projectRoot)
    # Stop child workers before their venv wrappers. Ports are never kill criteria.
    $parentIds=@($services.Process.ParentProcessId)
    $ordered=@($services | Sort-Object @{Expression={if ($_.Process.ProcessId -in $parentIds) {1} else {0}}})
    foreach ($service in $ordered) {
        Stop-CsatProcess $service.Process $projectRoot
        Write-Host "Stopped verified CSAT $($service.Role) process $($service.Process.ProcessId)."
    }
    if (@(Get-CsatServices $projectRoot).Count) { throw 'A project service remains running. Try Stop CSAT again.' }
    Write-Host 'CSAT services are stopped. Other projects and browser windows were left alone.'
} finally { $lock.Dispose() }