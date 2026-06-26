$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Get-PythonCommand {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return @($python.Source)
    }

    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        return @($py.Source, "-3")
    }

    throw "Python was not found. Install Python 3 first, or run setup.bat after installing Python."
}

$pythonCmd = Get-PythonCommand
$pythonExe = $pythonCmd[0]
$pythonArgs = @()
if ($pythonCmd.Count -gt 1) {
    $pythonArgs = $pythonCmd[1..($pythonCmd.Count - 1)]
}

Write-Host "Trial run will start in 30 seconds."
Write-Host "It will stop after step 8 and will not put Windows to sleep."
& $pythonExe @pythonArgs -X utf8 (Join-Path $root "main.py") --once --no-sleep --start-delay-seconds 30 --stop-after-step 8
exit $LASTEXITCODE
