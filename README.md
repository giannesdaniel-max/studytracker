# StudyTracker

An academic study ledger for university examination periods. It records study sessions by course and sitting, computes weighted effort, and shows a GitHub-style contribution heatmap.

The application is a local desktop program in Python (PySide6 + SQLite). All interface text is in English.

## Features

- Overview with hour statistics, a weekly bar chart, and a year heatmap
- Split colours when more than one course is studied on the same day
- Day breakdown with study-day numbering, editing, and backdated entry
- Courses with history by sitting (`Winter`, `Spring`, `September`) and retake memory
- Progress distinctions with seals and progress lines
- JSON/CSV export, backup import, and a manual SQLite copy

A normal launch creates an empty database. Demonstration data exists only for tests and screenshots.

## Windows installation (PowerShell)

Python 3.12 is required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m studytracker
```

The database is stored at `%APPDATA%\StudyTracker\studytracker.db`.

## Linux / macOS installation

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m studytracker
```

On Linux the database is stored at `~/.local/share/StudyTracker/studytracker.db`.

## Tests

```bash
pip install -r requirements.txt
pytest
```

For offscreen screenshots:

```bash
QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py
```

For a demonstration database:

```bash
python scripts/seed_demo.py --db /tmp/studytracker-demo.db
```

## Windows executable

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_exe.ps1
```

The result is created at `dist\StudyTracker\StudyTracker.exe`.

## Effort model

Each session duration is counted in 0.5 hour steps. Effort equals `hours × difficulty factor`:

- Easy: 1.0
- Medium: 1.2
- Hard: 1.45
- Very Hard: 1.7

Daily heatmap shading follows the thresholds 2.0 / 4.5 / 7.5.
