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

    throw "Python was not found. Install Python 3 first, then run this setup again."
}

$pythonCmd = Get-PythonCommand
$pythonExe = $pythonCmd[0]
$pythonArgs = @()
if ($pythonCmd.Count -gt 1) {
    $pythonArgs = $pythonCmd[1..($pythonCmd.Count - 1)]
}

Write-Host "Installing Python dependencies..."
& $pythonExe @pythonArgs -X utf8 -m pip install -r (Join-Path $root "requirements.txt") -i https://pypi.tuna.tsinghua.edu.cn/simple
if ($LASTEXITCODE -ne 0) {
    Write-Host "Tsinghua mirror failed, retrying with default pip index..."
    & $pythonExe @pythonArgs -X utf8 -m pip install -r (Join-Path $root "requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        throw "Dependency installation failed."
    }
}

Write-Host "Validating configuration..."
& $pythonExe @pythonArgs -X utf8 -c "import json, pathlib; c=json.load(open('config.json', encoding='utf-8')); missing=[s['template'] for s in c['steps'] if 'template' in s and not pathlib.Path('assets', s['template']).exists()]; print('steps:', len(c['steps'])); print('missing templates:', ', '.join(missing) if missing else 'none')"
if ($LASTEXITCODE -ne 0) {
    throw "Configuration validation failed."
}

Write-Host "Installing scheduled tasks..."
powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_task.ps1")

Write-Host ""
Write-Host "Setup completed."
Write-Host "Before unattended use, confirm WeChat is logged in and its open shortcut is Ctrl+Alt+W."
Write-Host "For a safe trial, double-click trial_run.bat."

