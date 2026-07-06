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

$argList = @()
if ($pythonCommand.PrefixArgs.Count -gt 0) {
    $argList += $pythonCommand.PrefixArgs
}
$argList += "`"$main`""
$argList += "--once"
$argument = $argList -join ' '

$action = New-ScheduledTaskAction `
    -Execute $pythonCommand.Execute `
    -Argument $argument `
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
    -RunLevel Limited

Write-Host "Checking wake timer settings..."
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "Warning: Not running as Administrator. Cannot automatically enable wake timers."
    Write-Host "Please enable manually: Control Panel -> Power Options -> Change plan settings -> Change advanced power settings -> Sleep -> Allow wake timers -> Enable."
} else {
    $powerOutput = powercfg /getactivescheme 2>$null
    $err = $LASTEXITCODE
    if ($err -ne 0) {
        Write-Host "Warning: Could not query power plan. Please enable wake timers manually."
    } else {
        if ($powerOutput -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
            $activePlan = $Matches[1]
            $SUB_SLEEP_GUID = "238c9fa8-0aad-41ed-83f4-97be242c8f20"
            $WAKE_TIMER_GUID = "bd3b718a-0680-4d9d-8ab2-e1d2b4ac806d"
            powercfg /setacvalueindex $activePlan $SUB_SLEEP_GUID $WAKE_TIMER_GUID 1 2>$null
            $err1 = $LASTEXITCODE
            powercfg /setdcvalueindex $activePlan $SUB_SLEEP_GUID $WAKE_TIMER_GUID 1 2>$null
            $err2 = $LASTEXITCODE
            powercfg /setactive $activePlan 2>$null
            $err3 = $LASTEXITCODE
            if ($err1 -eq 0 -and $err2 -eq 0 -and $err3 -eq 0) {
                Write-Host "Wake timers are enabled for the current power plan."
            } else {
                Write-Host "Warning: Could not enable wake timers. Please enable manually in Power Options."
            }
        } else {
            Write-Host "Warning: Could not detect active power plan. Please enable wake timers manually."
        }
    }
}

$index = 1
foreach ($checkinTime in $config.checkin_times) {
    $trigger = New-ScheduledTaskTrigger -Daily -At $checkinTime
    $name = "{0}-{1:D2}" -f $taskName, $index
    $task = New-ScheduledTask -Action $action -Trigger $trigger -Settings $settings -Principal $principal
    Register-ScheduledTask -TaskName $name -TaskPath $taskPath -InputObject $task | Out-Null
    Write-Host "Registered task $name at $checkinTime"
    $index += 1
}

Write-Host "Done. All tasks registered successfully."
Write-Host "Wake timers must be enabled for the PC to wake from sleep for check-in."
Write-Host "If you change checkin_times in config.json, re-run setup.bat to update tasks."
