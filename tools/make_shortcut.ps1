# Create the desktop shortcut for the app.
#
#   powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
#
# Re-run after moving the project folder.
#
# The .lnk is written into the project folder (an ASCII path) and then installed
# by tools\install_shortcut.py. WScript.Shell reaches the filesystem through
# ANSI, so it cannot save into a desktop whose path contains Hebrew, and a
# shortcut staged through an 8.3 short path does not survive being moved.

$ErrorActionPreference = "Stop"

$project  = Split-Path -Parent $PSScriptRoot
$launcher = Join-Path $project "run.pyw"
if (-not (Test-Path $launcher)) { throw "run.pyw not found at $launcher" }

# (Get-Command python) can resolve to the WindowsApps alias stub, which cannot
# be a shortcut target, so ask Python where it really lives.
$exe = & python -c "import sys; print(sys.executable)"
if (-not $exe -or -not (Test-Path $exe)) { throw "could not locate python.exe" }

# pythonw.exe runs without a console window; fall back if it is absent
$pythonw = Join-Path (Split-Path -Parent $exe) "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $exe }

$staged = Join-Path $project "courtreq-app.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($staged)
$shortcut.TargetPath       = $pythonw
$shortcut.Arguments        = '"{0}"' -f $launcher
$shortcut.WorkingDirectory = $project
$shortcut.Description      = "courtreq"
$shortcut.IconLocation     = "$env:SystemRoot\System32\shell32.dll,70"
$shortcut.Save()

& python (Join-Path $PSScriptRoot "install_shortcut.py") $staged
Remove-Item $staged -Force

Write-Output ("Launcher: " + $pythonw + " " + $launcher)
