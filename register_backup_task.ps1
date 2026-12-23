# Windows only. Sets up the daily backup:
#   1. a Windows Task Scheduler task that runs backup_routine.py every day (21:00 by default), or at the next
#      start if the PC was off at that time. It runs as you, only while you are logged in, with no window.
#   2. optionally (-RepoUrl), a local clone of a PRIVATE git repository that receives a readable snapshot of
#      the database each day, so your data survives if this computer fails. Without it, the routine still
#      makes, checks and thins the local backups.
#
#   powershell -ExecutionPolicy Bypass -File register_backup_task.ps1                         set up, or update
#   powershell -ExecutionPolicy Bypass -File register_backup_task.ps1 -Time 13:30
#   powershell -ExecutionPolicy Bypass -File register_backup_task.ps1 -RepoUrl https://github.com/<you>/<private-repo>.git
#   powershell -ExecutionPolicy Bypass -File register_backup_task.ps1 -Remove                 remove the scheduled task
#
# macOS and Linux: run backup_routine.py from cron or a systemd timer instead (see README.md).
param([switch]$Remove, [string]$Time = "21:00", [string]$RepoUrl = "")

$studio   = $PSScriptRoot
$appName  = (Get-Content (Join-Path $studio "desktop\package.json") -Raw -Encoding UTF8 | ConvertFrom-Json).productName
$taskName = "Thesis Studio daily backup"   # kept for existing installations
$python   = Join-Path $studio ".venv\Scripts\python.exe"
$pythonw  = Join-Path $studio ".venv\Scripts\pythonw.exe"

if ($Remove) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "Removed the scheduled task '$taskName'. Backups already made are kept."
    exit 0
}
if (-not (Test-Path $pythonw)) { Write-Error "Python environment not found; run setup.bat first."; exit 1 }

# ---------------------------------------------------------------- 1. off-site clone (optional)
$offsite = & $python -c "from thesis_studio import config; print(config.OFFSITE_REPO)"
if ($RepoUrl) {
    if (Test-Path (Join-Path $offsite ".git")) {
        Write-Output "Off-site clone already set up: $offsite"
    } else {
        New-Item -ItemType Directory -Force -Path (Split-Path $offsite) | Out-Null
        git clone -q $RepoUrl $offsite 2>$null
        if (-not (Test-Path (Join-Path $offsite ".git"))) { Write-Error "Could not clone $RepoUrl (are you signed in to it?)"; exit 1 }
        git -C $offsite rev-parse --verify -q HEAD 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            # A new, empty repository: give it a README and a main branch.
            git -C $offsite checkout -q -b main 2>$null
            $readme = @'
# {app} data (private)

Daily snapshots of the {app} database, written by its backup routine.
`thesis_studio_data.json` is the whole database as readable JSON; git keeps every day's version.
Keep this repository private: it holds your research records.

## Restore

1. Close {app} and quit Claude.
2. Download `thesis_studio_data.json` (or check out an older commit for an earlier day).
3. In the {app} folder:

       .venv\Scripts\python.exe -m thesis_studio restore path\to\thesis_studio_data.json --yes

The current database is backed up before anything is replaced.
'@
            Set-Content -Path (Join-Path $offsite "README.md") -Value $readme.Replace("{app}", $appName) -Encoding UTF8
            git -C $offsite add README.md
            git -C $offsite commit -q -m "Start the off-site snapshots for $appName"
            git -C $offsite push -q -u origin main 2>$null
            if ($LASTEXITCODE -ne 0) { Write-Error "Could not push the first commit to $RepoUrl"; exit 1 }
        }
        Write-Output "Off-site clone ready: $offsite"
    }
} elseif (Test-Path (Join-Path $offsite ".git")) {
    Write-Output "Off-site clone already set up: $offsite"
} else {
    Write-Output "No off-site copy (optional). Add one later with -RepoUrl <a private git repository>."
}

# ---------------------------------------------------------------- 2. scheduled task
$script  = Join-Path $studio "backup_routine.py"
$action  = New-ScheduledTaskAction -Execute $pythonw -Argument ('"' + $script + '"') -WorkingDirectory $studio
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) `
    -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description "Backs up the $appName database, checks it, thins old copies and, if set up, pushes a snapshot to a private repository." `
    -Force | Out-Null
$info = Get-ScheduledTaskInfo -TaskName $taskName
Write-Output "Scheduled '$taskName' daily at $Time. Next run: $($info.NextRunTime)"
