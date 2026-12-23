# Build a standalone StudyTracker executable for Windows.
# Run from the repository root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_exe.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    py -3.12 -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m pip install pyinstaller

$Icon = "studytracker\assets\studytracker.ico"
if (-not (Test-Path $Icon)) {
    throw "Missing $Icon. Run python scripts\generate_icon.py before building the executable."
}

& .\.venv\Scripts\pyinstaller.exe --noconfirm --clean --windowed --noconsole --name StudyTracker --icon "studytracker\assets\studytracker.ico" --add-data "studytracker\assets;studytracker\assets" --collect-all PySide6 --hidden-import studytracker studytracker\__main__.py

Write-Host "The executable is at dist\StudyTracker\StudyTracker.exe"
