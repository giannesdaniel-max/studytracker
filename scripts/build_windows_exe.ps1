# Δημιουργία αυτόνομου εκτελέσιμου StudyTracker για Windows.
# Εκτέλεση από τη ρίζα του έργου:
#   powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_exe.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    py -3.12 -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m pip install pyinstaller

& .\.venv\Scripts\pyinstaller.exe --noconfirm --clean studytracker.spec

Write-Host "Το εκτελέσιμο βρίσκεται στο dist\StudyTracker\StudyTracker.exe"
