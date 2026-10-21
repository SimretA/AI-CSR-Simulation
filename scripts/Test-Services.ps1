$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$helper=Join-Path $PSScriptRoot 'Services.ps1'
if(-not (Test-Path -LiteralPath $helper)){throw 'FAIL: project service ownership helper is missing.'}
. $helper
$python=Join-Path $root 'backend\.venv\Scripts\python.exe'
$vite=Join-Path $root 'frontend\node_modules\vite\bin\vite.js'
function Assert-Role($Name,$Command,$Want,$Executable='') {
 $process=[pscustomobject]@{Name=$Name;CommandLine=$Command;ExecutablePath=$Executable}
 $actual=Get-CsatRole $process $root
 if($actual -ne $Want){throw "FAIL: ownership expectation $Want was $actual for $Name"}
}
Assert-Role 'python.exe' ('"'+$python+'" -m uvicorn csat_backend.app:app --host 127.0.0.1 --port 8010 --no-access-log') 'backend'
Assert-Role 'node.exe' ('"C:\node\node.exe" "'+$vite+'" --host 127.0.0.1 --port 5180 --strictPort') 'frontend' 'C:\node\node.exe'
Assert-Role 'python.exe' '"C:\unrelated-project\backend\.venv\Scripts\python.exe" -m uvicorn csat_backend.app:app --host 127.0.0.1 --port 8010 --no-access-log' $null
Assert-Role 'node.exe' '"C:\node\node.exe" "C:\unrelated-project\frontend\node_modules\vite\bin\vite.js" --host 127.0.0.1 --port 5180 --strictPort' $null 'C:\node\node.exe'
Assert-Role 'python.exe' ('"'+$python+'" unrelated.py --note csat_backend.app:app --port 8010') $null
Assert-Role 'python.exe' ('"'+$python+'" -m uvicorn other.app:app --host 127.0.0.1 --port 8010 --no-access-log') $null
Assert-Role 'python.exe' ('"'+$python+'" -m uvicorn csat_backend.app:app --host 127.0.0.1 --port 8010 --no-access-log --app-dir C:\other') $null
Assert-Role 'node.exe' ('"C:\node\node.exe" unrelated.js "'+$vite+'" --host 127.0.0.1 --port 5180 --strictPort') $null 'C:\node\node.exe'
Assert-Role 'node.exe' ('"C:\node\node.exe" "'+$vite+'.other" --host 127.0.0.1 --port 5180 --strictPort') $null 'C:\node\node.exe'
Assert-Role 'python.exe' $null $null
$esbuild=Join-Path $root 'frontend\node_modules\@esbuild\win32-x64\esbuild.exe'
Assert-Role 'esbuild.exe' ('"'+$esbuild+'" --service=0.25.0 --ping') 'frontend worker' $esbuild
Assert-Role 'esbuild.exe' '"C:\other\esbuild.exe" --service=0.25.0 --ping' $null 'C:\other\esbuild.exe'
Write-Output 'PASS: 12 ownership cases; unrelated projects, misleading arguments, and path prefixes rejected.'
