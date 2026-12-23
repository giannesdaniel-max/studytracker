# Create a Start Menu shortcut so StudyTracker can be launched and pinned
# like a native Windows application. Run from the repository root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\install_shortcut.ps1
# Optional:
#   powershell -ExecutionPolicy Bypass -File .\scripts\install_shortcut.ps1 -Desktop

param(
    [switch]$Desktop
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPythonw = Join-Path $RepoRoot ".venv\Scripts\pythonw.exe"
$IconPath = Join-Path $RepoRoot "studytracker\assets\studytracker.ico"
$StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$StartMenuShortcut = Join-Path $StartMenuDir "StudyTracker.lnk"

if (-not (Test-Path $IconPath)) {
    throw "StudyTracker icon not found at $IconPath. Restore studytracker\assets\studytracker.ico and try again."
}

$TargetPath = $null
if (Test-Path $VenvPythonw) {
    $TargetPath = $VenvPythonw
} else {
    Write-Host "The project virtual environment was not found at:"
    Write-Host "  $RepoRoot\.venv"
    Write-Host "Create it first, then re-run this installer:"
    Write-Host "  py -3.12 -m venv .venv"
    Write-Host "  .\.venv\Scripts\Activate.ps1"
    Write-Host "  python -m pip install --upgrade pip"
    Write-Host "  pip install -r requirements.txt"
    Write-Host ""

    $Fallback = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if (-not $Fallback) {
        throw "pythonw.exe is not available. Create .venv first so the shortcut can launch StudyTracker without a console window."
    }

    $TargetPath = $Fallback.Source
    Write-Host "Falling back to pythonw.exe on PATH:"
    Write-Host "  $TargetPath"
    Write-Host "A shortcut created this way still needs the StudyTracker packages installed for that interpreter."
    Write-Host ""
}

function New-StudyTrackerShortcut {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ShortcutPath
    )

    $Shell = New-Object -ComObject WScript.Shell
    $Shortcut = $Shell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $TargetPath
    $Shortcut.Arguments = "-m studytracker"
    $Shortcut.WorkingDirectory = $RepoRoot
    $Shortcut.IconLocation = "$IconPath,0"
    $Shortcut.Description = "StudyTracker - Academic study ledger"
    $Shortcut.WindowStyle = 1
    $Shortcut.Save()
}

if (-not (Test-Path $StartMenuDir)) {
    New-Item -ItemType Directory -Path $StartMenuDir | Out-Null
}

New-StudyTrackerShortcut -ShortcutPath $StartMenuShortcut
Write-Host "Created Start Menu shortcut:"
Write-Host "  $StartMenuShortcut"

if ($Desktop) {
    $DesktopDir = [Environment]::GetFolderPath("Desktop")
    $DesktopShortcut = Join-Path $DesktopDir "StudyTracker.lnk"
    New-StudyTrackerShortcut -ShortcutPath $DesktopShortcut
    Write-Host "Created Desktop shortcut:"
    Write-Host "  $DesktopShortcut"
}

Write-Host ""
Write-Host "StudyTracker will start with pythonw.exe, so no console window appears."
Write-Host "Next: Open Start, search StudyTracker, right-click -> Pin to taskbar"
