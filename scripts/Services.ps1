# Shared by the terminal launcher and project-local shortcuts.
function Get-CsatTokens($Process) {
    if (-not $Process.CommandLine) { return @() }
    @([regex]::Matches($Process.CommandLine, '"([^"]*)"|(\S+)') | ForEach-Object {
        if ($_.Groups[1].Success) { $_.Groups[1].Value } else { $_.Groups[2].Value }
    })
}
function Get-CsatRole($Process, [string]$Root) {
    $tokens = @(Get-CsatTokens $Process)
    if ($tokens.Count -eq 9 -and $Process.Name -ieq 'python.exe' -and
        $tokens[0] -ieq (Join-Path $Root 'backend\.venv\Scripts\python.exe') -and
        ($tokens[1..6] -join ' ') -ceq '-m uvicorn csat_backend.app:app --host 127.0.0.1 --port' -and
        $tokens[7] -match '^\d{4,5}$' -and $tokens[8] -ceq '--no-access-log') { return 'backend' }
    if ($tokens.Count -eq 7 -and $Process.Name -ieq 'node.exe' -and
        $tokens[0] -ieq $Process.ExecutablePath -and
        $tokens[1] -ieq (Join-Path $Root 'frontend\node_modules\vite\bin\vite.js') -and
        ($tokens[2..4] -join ' ') -ceq '--host 127.0.0.1 --port' -and
        $tokens[5] -match '^\d{4,5}$' -and $tokens[6] -ceq '--strictPort') { return 'frontend' }
    $esbuildPath=Join-Path $Root 'frontend\node_modules\@esbuild\win32-x64\esbuild.exe'
    if ($tokens.Count -eq 3 -and $Process.Name -ieq 'esbuild.exe' -and
        $Process.ExecutablePath -ieq $esbuildPath -and $tokens[0] -ieq $esbuildPath -and
        $tokens[1] -match '^--service=\d+\.\d+\.\d+$' -and $tokens[2] -ceq '--ping') { return 'frontend worker' }
    return $null
}
function Get-CsatServices([string]$Root) {
    foreach ($process in @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='node.exe' OR Name='esbuild.exe'")) {
        $role = Get-CsatRole $process $Root
        if ($role) {
            $tokens = @(Get-CsatTokens $process)
            $port = if ($role -eq 'backend') { [int]$tokens[7] } elseif ($role -eq 'frontend') { [int]$tokens[5] } else { 0 }
            [pscustomobject]@{ Role=$role; Port=$port; Process=$process }
        }
    }
}
function Stop-CsatProcess($Expected, [string]$Root) {
    if (-not $Expected) { return }
    $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($Expected.ProcessId)"
    if (-not $current) { return }
    if ($current.CreationDate -ne $Expected.CreationDate -or
        $current.CommandLine -cne $Expected.CommandLine -or -not (Get-CsatRole $current $Root)) {
        throw "Process $($Expected.ProcessId) changed identity; it was not stopped."
    }
    $handle = Get-Process -Id $current.ProcessId -ErrorAction SilentlyContinue
    if (-not $handle) { return }
    try {
        $null = $handle.Handle
        if ([math]::Abs(($handle.StartTime.ToUniversalTime() - $current.CreationDate.ToUniversalTime()).TotalMilliseconds) -gt 10) {
            throw "Process $($current.ProcessId) changed identity; it was not stopped."
        }
        $handle.Kill()
        if (-not $handle.WaitForExit(5000)) { throw "Process $($current.ProcessId) did not exit within five seconds. No further stop attempts were made." }
    } finally { $handle.Dispose() }
}
function Enter-CsatLock([string]$Root) {
    $folder=Join-Path $Root '.run\launchers'
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    $deadline=[DateTime]::UtcNow.AddSeconds(45)
    do {
        try { return [IO.File]::Open((Join-Path $folder 'services.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None) }
        catch [IO.IOException] {
            $cause=$_.Exception
            while ($cause -isnot [IO.IOException] -and $cause.InnerException) { $cause=$cause.InnerException }
            if (($cause.HResult -band 65535) -ne 32) { throw }
            Start-Sleep -Milliseconds 300
        }
    } while ([DateTime]::UtcNow -lt $deadline)
    throw 'Another CSAT start/stop operation is still running. Try again shortly.'
}
function Find-FreePort([int]$Start, [int]$Exclude = 0) {
    for ($candidate=$Start; $candidate -lt $Start+30; $candidate++) {
        if ($candidate -eq $Exclude) { continue }
        # Any existing listener on the port (loopback or wildcard) belongs to another service; never share it.
        if (@(Get-CsatListenerOwners $candidate).Count) { continue }
        $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$candidate)
        try { $listener.Start(); return $candidate }
        catch [Net.Sockets.SocketException] {
            $cause=$_.Exception
            while ($cause -isnot [Net.Sockets.SocketException] -and $cause.InnerException) { $cause=$cause.InnerException }
            if ($cause.SocketErrorCode -ne [Net.Sockets.SocketError]::AddressAlreadyInUse) { throw }
        }
        finally { $listener.Stop() }
    }
    throw "No free localhost port found near $Start."
}
function Get-CsatListenerOwners([int]$Port) {
    try {
        @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction Stop | Select-Object -ExpandProperty OwningProcess -Unique)
    } catch {
        # CIM treats an empty filtered result as an error. Only that case is absence.
        if ($_.FullyQualifiedErrorId -match '^CmdletizationQuery_NotFound(?:,|$)' -and
            $_.CategoryInfo.Category -eq [Management.Automation.ErrorCategory]::ObjectNotFound) { return @() }
        throw
    }
}
function Get-CsatFailureDetails([string[]]$Logs) {
    $details=@()
    foreach ($path in $Logs) {
        if ($path -and (Test-Path -LiteralPath $path -PathType Leaf)) {
            $lines=@(Get-Content -LiteralPath $path -Tail 8 | ForEach-Object {
                if ($_ -match '(?i)sk-[a-z0-9_-]+|api[_ -]?key|authorization|bearer\s|secret|password') {
                    '[Sensitive log line omitted]'
                } else { $_ }
            })
            $tail=if ($lines.Count) { $lines -join [Environment]::NewLine } else { '(empty)' }
            $details+="$path`n$tail"
        }
    }
    if (-not $details.Count) { return 'No log file was recorded for this service.' }
    return $details -join [Environment]::NewLine
}
function Wait-CsatReady(
    [int]$BackendPort, [int]$FrontendPort,
    $BackendProcess, $FrontendProcess,
    [string[]]$BackendLogs=@(), [string[]]$FrontendLogs=@(),
    [ValidateRange(1,60)][int]$TimeoutSeconds=30,
    [ValidateRange(10,1000)][int]$PollMilliseconds=300
) {
    $apiUrl="http://127.0.0.1:$BackendPort"
    $uiUrl="http://127.0.0.1:$FrontendPort"
    $deadline=[DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        $owned=@(Get-CsatServices (Split-Path -Parent $PSScriptRoot))
        foreach ($service in @(
            @{Name='Backend';Url=$apiUrl;Expected=$BackendProcess;Logs=$BackendLogs},
            @{Name='Frontend';Url=$uiUrl;Expected=$FrontendProcess;Logs=$FrontendLogs}
        )) {
            $expected=$service.Expected
            $matching=@($owned | Where-Object {
                $_.Process.ProcessId -eq $expected.ProcessId -and
                $_.Process.CreationDate -eq $expected.CreationDate -and
                $_.Process.CommandLine -ceq $expected.CommandLine
            })
            if (-not $matching.Count) {
                throw "$($service.Name) exited or changed identity before readiness: $($service.Url), PID $($expected.ProcessId).`n$(Get-CsatFailureDetails $service.Logs)"
            }
        }
        $apiOwners=@(Get-CsatListenerOwners $BackendPort)
        $uiOwners=@(Get-CsatListenerOwners $FrontendPort)
        $knownApi=@($owned | Where-Object { $_.Role -eq 'backend' -and $_.Port -eq $BackendPort }).Process.ProcessId
        $knownUi=@($owned | Where-Object { $_.Role -eq 'frontend' -and $_.Port -eq $FrontendPort }).Process.ProcessId
        # Nonempty listeners are required. Empty sets must never pass ownership checks.
        if ($apiOwners.Count -and $uiOwners.Count -and
            -not @($apiOwners | Where-Object { $_ -notin $knownApi }).Count -and
            -not @($uiOwners | Where-Object { $_ -notin $knownUi }).Count) {
            try {
                # Public probes only: /healthz needs no sign-in, and /api/auth/session proves the Vite proxy reaches this backend.
                $api=Invoke-RestMethod "$apiUrl/healthz" -TimeoutSec 2
                $proxy=Invoke-RestMethod "$uiUrl/api/auth/session" -TimeoutSec 2
                $page=Invoke-WebRequest "$uiUrl/" -UseBasicParsing -TimeoutSec 2
                if ($api.status -eq 'ok' -and $null -ne $proxy.authRequired -and $page.StatusCode -eq 200) { return }
            } catch [Net.WebException] {
                $cause=$_.Exception
                while ($cause -isnot [Net.WebException] -and $cause.InnerException) { $cause=$cause.InnerException }
                if ($cause.Status -notin @([Net.WebExceptionStatus]::ConnectFailure,[Net.WebExceptionStatus]::Timeout)) { throw }
            }
        }
        Start-Sleep -Milliseconds $PollMilliseconds
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "Timed out waiting for backend $apiUrl (PID $($BackendProcess.ProcessId)) and frontend $uiUrl (PID $($FrontendProcess.ProcessId)).`n$(Get-CsatFailureDetails $BackendLogs)`n$(Get-CsatFailureDetails $FrontendLogs)"
}
