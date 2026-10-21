param(
    [ValidateRange(1024, 65400)][int]$BackendPort = 8000,
    [ValidateRange(1024, 65400)][int]$FrontendPort = 5173,
    [switch]$OpenBrowser
)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'Services.ps1')
$lock=Enter-CsatLock $projectRoot
$priorTarget=$env:CSAT_API_TARGET
try {
    $pythonPath=Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
    $vitePath=Join-Path $projectRoot 'frontend\node_modules\vite\bin\vite.js'
    if (-not (Test-Path -LiteralPath $pythonPath) -or -not (Test-Path -LiteralPath $vitePath)) {
        throw 'Dependencies are missing. Run scripts/Setup.ps1 first.'
    }
    $nodePath=(Get-Command node.exe -ErrorAction Stop).Source
    $logRoot=Join-Path $projectRoot '.run\launchers'
    $recordPath=Join-Path $logRoot 'current-services.json'
    $legacyRecordPath=Join-Path $projectRoot '.run\current-services.json'
    $record=$null
    if (Test-Path -LiteralPath $recordPath) { $record=Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json }
    elseif (Test-Path -LiteralPath $legacyRecordPath) { $record=Get-Content -LiteralPath $legacyRecordPath -Raw | ConvertFrom-Json }
    $services=@(Get-CsatServices $projectRoot)
    $backends=@($services | Where-Object Role -eq 'backend')
    $frontends=@($services | Where-Object Role -eq 'frontend')
    $backendPorts=@($backends.Port | Sort-Object -Unique)
    if ($backendPorts.Count -gt 1 -or $frontends.Count -gt 1) { throw 'Multiple project service instances exist. Use Stop CSAT, then Start CSAT.' }
    $apiPort=if ($backends.Count) { $backends[0].Port } elseif ($record.backendPort -and -not $PSBoundParameters.ContainsKey('BackendPort')) { [int]$record.backendPort } else { $BackendPort }
    $uiPort=if ($frontends.Count) { $frontends[0].Port } elseif ($record.frontendPort -and -not $PSBoundParameters.ContainsKey('FrontendPort')) { [int]$record.frontendPort } else { $FrontendPort }
    if ($frontends.Count) {
        $frontend=$frontends[0].Process
        if (-not $record -or $record.frontendPid -ne $frontend.ProcessId -or $record.frontendPort -ne $uiPort -or
            ($record.frontendCreatedUtc -and $record.frontendCreatedUtc -ne $frontend.CreationDate.ToUniversalTime().ToString('o'))) {
            throw 'The project frontend is running but its backend target is unknown. Use Stop CSAT, then Start CSAT.'
        }
        if ($backends.Count -and $record.backendPort -ne $apiPort) { throw 'The running project services have different backend targets. Use Stop CSAT, then Start CSAT.' }
        $apiPort=[int]$record.backendPort
    }
    $runId=[Guid]::NewGuid().ToString('N')
    $backendLogs=@($record.backendLogs)
    $frontendLogs=@($record.frontendLogs)
    if (-not $backends.Count) {
        $free=Find-FreePort $apiPort $uiPort
        if ($frontends.Count -and $free -ne $apiPort) { throw 'The existing frontend backend port is occupied by another service. No process was stopped.' }
        $apiPort=$free
        $backendLogs=@((Join-Path $logRoot "$runId-backend.err.log"),(Join-Path $logRoot "$runId-backend.out.log"))
        $child=Start-Process -FilePath $pythonPath -ArgumentList @('-m','uvicorn','csat_backend.app:app','--host','127.0.0.1','--port',"$apiPort",'--no-access-log') -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden -PassThru -RedirectStandardOutput $backendLogs[1] -RedirectStandardError $backendLogs[0]
        $backend=Get-CimInstance Win32_Process -Filter "ProcessId=$($child.Id)"
        if (-not $backend) { throw "Backend exited during launch: http://127.0.0.1:$apiPort, PID $($child.Id).`n$(Get-CsatFailureDetails $backendLogs)" }
    } else {
        $backend=($backends | Where-Object { $_.Process.ParentProcessId -notin $backends.Process.ProcessId } | Select-Object -First 1).Process
    }
    if (-not $frontends.Count) {
        $uiPort=Find-FreePort $uiPort $apiPort
        $env:CSAT_API_TARGET="http://127.0.0.1:$apiPort"
        $frontendLogs=@((Join-Path $logRoot "$runId-frontend.err.log"),(Join-Path $logRoot "$runId-frontend.out.log"))
        $child=Start-Process -FilePath $nodePath -ArgumentList @("`"$vitePath`"",'--host','127.0.0.1','--port',"$uiPort",'--strictPort') -WorkingDirectory (Join-Path $projectRoot 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput $frontendLogs[1] -RedirectStandardError $frontendLogs[0]
        $frontend=Get-CimInstance Win32_Process -Filter "ProcessId=$($child.Id)"
        if (-not $frontend) { throw "Frontend exited during launch: http://127.0.0.1:$uiPort, PID $($child.Id).`n$(Get-CsatFailureDetails $frontendLogs)" }
    }
    [ordered]@{
        backendWrapperPid=$backend.ProcessId
        frontendPid=$frontend.ProcessId
        frontendCreatedUtc=$frontend.CreationDate.ToUniversalTime().ToString('o')
        backendPort=$apiPort; frontendPort=$uiPort
        backendLogs=$backendLogs; frontendLogs=$frontendLogs
    } | ConvertTo-Json | Set-Content -LiteralPath $recordPath -Encoding utf8
    Wait-CsatReady -BackendPort $apiPort -FrontendPort $uiPort -BackendProcess $backend -FrontendProcess $frontend -BackendLogs $backendLogs -FrontendLogs $frontendLogs
    Write-Host "Frontend: http://127.0.0.1:$uiPort"
    Write-Host "Backend:  http://127.0.0.1:$apiPort"
    Write-Host "Reused existing services where available. Logs: $logRoot"
    Write-Host 'Use Stop CSAT to stop these services. Closing this launcher window does not stop them.'
    if ($OpenBrowser) { Start-Process "http://127.0.0.1:$uiPort" }
} finally {
    # Preserve failed-start evidence; do not retry or run alternate launch methods.
    $env:CSAT_API_TARGET=$priorTarget
    $lock.Dispose()
}
