$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$configPath = Join-Path $root "config.json"

if (-not (Test-Path $configPath)) {
    throw "config.json not found: $configPath"
}

$config = Get-Content $configPath -Raw -Encoding UTF8 | ConvertFrom-Json

if (-not $config.enabled) {
    Write-Host "config.enabled is false. Scheduled tasks were not changed."
    exit 0
}

function Get-PythonCommand {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return @{
            Execute = $python.Source
            PrefixArgs = @()
        }
    }

    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        return @{
            Execute = $py.Source
            PrefixArgs = @("-3")
        }
    }

    throw "Python was not found. Install Python 3 first."
}

$pythonCommand = Get-PythonCommand
$main = Join-Path $root "main.py"
$taskName = "WeChatGroupCheckin"
$taskPath = "\"

$existingTasks = Get-ScheduledTask -TaskName "$taskName*" -ErrorAction SilentlyContinue
foreach ($task in $existingTasks) {
    Unregister-ScheduledTask -TaskName $task.TaskName -Confirm:$false
}

$action = New-ScheduledTaskAction `
    -Execute $pythonCommand.Execute `
    -Argument "$($pythonCommand.PrefixArgs -join ' ') `"$main`" --once" `
    -WorkingDirectory $root

$settings = New-ScheduledTaskSettingsSet `
    -WakeToRun `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew

$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel LeastPrivilege

$index = 1
foreach ($checkinTime in $config.checkin_times) {
    $trigger = New-ScheduledTaskTrigger -Daily -At $checkinTime
    $name = "{0}-{1:D2}" -f $taskName, $index
    $task = New-ScheduledTask -Action $action -Trigger $trigger -Settings $settings -Principal $principal
    Register-ScheduledTask -TaskName $name -TaskPath $taskPath -InputObject $task | Out-Null
    Write-Host "Registered task $name at $checkinTime"
    $index += 1
}

Write-Host "Done. Make sure Windows power settings allow wake timers."
