$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$shell = New-Object -ComObject WScript.Shell
$powerShellPath = Join-Path $PSHOME 'powershell.exe'
foreach ($action in @('Start', 'Stop')) {
    $scriptPath = Join-Path $PSScriptRoot "$action.ps1"
    if (-not (Test-Path -LiteralPath $scriptPath)) { throw "Missing launcher: $scriptPath" }
    $shortcutPath = Join-Path $projectRoot "$action CSAT.lnk"
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $powerShellPath
    $shortcut.Arguments = '-NoProfile -NoExit -File "' + $scriptPath + '"'
    if ($action -eq 'Start') { $shortcut.Arguments += ' -OpenBrowser' }
    $shortcut.WorkingDirectory = $projectRoot
    $shortcut.WindowStyle = 1
    $shortcut.Description = "$action the local CSAT application"
    $shortcut.Save()
    Write-Host "Created $shortcutPath"
}
Write-Host 'Shortcuts are local to this clone. Regenerate them if you move the folder.'
