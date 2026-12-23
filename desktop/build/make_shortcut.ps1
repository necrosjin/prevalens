# Windows only. Creates a shortcut with the app's name in the app's folder (or, for an older installation that keeps its
# database inside the app folder, in the folder above it, where it always was). It starts the desktop app
# with its own icon and no console window. Pass -Destination to put a copy somewhere else (your Desktop).
param([string]$Destination)

$desktopDir = Split-Path -Parent $PSScriptRoot          # <app>\desktop
$studioDir  = Split-Path -Parent $desktopDir            # <app>
$appName    = (Get-Content (Join-Path $desktopDir "package.json") -Raw -Encoding UTF8 | ConvertFrom-Json).productName
$legacy     = Test-Path (Join-Path $studioDir "data\thesis_studio.db")
$electron   = Join-Path $desktopDir "node_modules\electron\dist\electron.exe"
$icon       = Join-Path $PSScriptRoot "icon.ico"
if (-not $Destination) { $Destination = $(if ($legacy) { Split-Path -Parent $studioDir } else { $studioDir }) }

if (-not (Test-Path $electron)) { Write-Error "Electron is not installed yet: run setup.bat first."; exit 1 }

$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path $Destination "$appName.lnk"))
$link.TargetPath = $electron
$link.Arguments = '"' + $desktopDir + '"'
$link.WorkingDirectory = $desktopDir
$link.IconLocation = "$icon,0"
$link.Description = "${appName}: find and defend your thesis topic"
$link.WindowStyle = 1
$link.Save()
Write-Output ("Shortcut: " + (Join-Path $Destination "$appName.lnk"))
