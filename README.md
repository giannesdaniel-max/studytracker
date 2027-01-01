# StudyTracker

StudyTracker is a small desktop app I wrote to keep track of study hours during university exam periods. I wanted a record of what I actually sat down and did, split by course and by sitting, without putting that in a spreadsheet or an online account.

It is a local Python program (PySide6 and SQLite). The interface is in English. A normal launch creates an empty database. Sample data is only used by the tests and the screenshot script.

The examination periods in the app are Winter, Spring, and September. An exam period is identified by the academic year in which its studying starts. Winter 2026 covers study from October 2026 through the January and February 2027 examinations. Spring 2026 covers March through the June 2026 examinations. September 2026 covers July through the September 2026 examinations. January and February therefore belong to the previous Winter sitting, so a session on 15 January 2027 is Winter 2026. Still building needs a lot of improvment regarding the logging and the holding of the sessions.

## Screenshots

These were taken from the demonstration database used by the screenshot script.

![Overview with hours, weekly chart, next distinctions, and the year heatmap](docs/screenshots/01-overview.png)

The Overview page shows total hours, the weekly chart, the next few distinctions, and the year heatmap. A selected day lists its sessions on the right.

![Courses list with semester, standing, and hours](docs/screenshots/02-courses.png)

The Courses page lists each course with its semester, standing, and hours. Opening a row shows that course's history.

![Rewards page with locked and awarded distinctions](docs/screenshots/07-rewards.png)

The Rewards page lists distinctions with a progress line. Awarded items keep their date; some can be earned more than once.

## What it does

The window has five pages: Overview, Courses, Plan, Rewards, and Data.

**Overview** shows total hours, hours this week, hours this month, and the number of active study days. Under that there is a weekly bar chart, a compact panel for the next few distinctions, and a year heatmap. If more than one course was studied on the same day, the heatmap cell is split by course colour. Clicking a day opens a breakdown with the study-day number, the sessions, and buttons to add, edit, or delete. Backdated entries are allowed.

**Courses** lists each course with its semester, status, and hours. Opening a course shows its history by sitting, a heatmap for that course, and the session list. A course can be Not passed yet, Passed, or Retake. Passed can store the sitting and an optional date. Not passed yet can store a target sitting and the hours studied so far. Retake stores the unsuccessful sitting and the next target. You can also set the semester (1–10). There are 24 named course colours, plus a custom `#RRGGBB` picker, and you can change an existing course name or colour later.

Related sittings fill in as suggestions. A study date or a course target proposes the session sitting. A pass date proposes Passed in. A retake proposes September, or the same period one year later. Odd semesters usually suggest Winter and even semesters usually suggest Spring. The suggested values stay editable, and stored records are not rewritten unless you save a change.

**Plan** groups remaining courses by target sitting, with hours studied, overdue sittings, and a prompt to record a retake. Passed courses are grouped by the sitting they were passed in.

**Rewards** is a list of distinctions based on hours, consecutive study days, courses, and similar milestones. Hour milestones run through 1000 hours, course-hour milestones through 100 hours, and passed-course milestones through 40 courses. Each one has a seal, a progress line, and the remaining work. Overview shows the next few of these in a smaller panel.

**Data** can export JSON or CSV, import a JSON backup (this replaces the current archive after you confirm), and write a copy of the SQLite file. A backup is checked before anything is deleted. If a record is invalid, the current archive stays as it was.

Times are entered in half-hour steps. Each session also has a difficulty and optional notes.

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

## Pin to Windows Taskbar

1. From the repository root, create the Start Menu shortcut:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_shortcut.ps1
```

Add `-Desktop` if you also want a Desktop shortcut. The installer uses `pythonw.exe`, so StudyTracker opens without a console window.

2. Open Start, search `StudyTracker`, right-click the result, and choose **Pin to taskbar**.

The installer script uses plain ASCII so Windows PowerShell 5.1 can parse it.

After that, StudyTracker launches from the Taskbar with its own icon.

## Linux / macOS installation

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m studytracker
```

On Linux the database is stored at `~/.local/share/StudyTracker/studytracker.db`. On macOS it is stored at `~/Library/Application Support/StudyTracker/studytracker.db`.

## Tests

```bash
pip install -r requirements.txt
pytest
```

For offscreen screenshots:

```bash
QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py
```

The images are written to `docs/screenshots/`.

For a demonstration database:

```bash
python scripts/seed_demo.py --db /tmp/studytracker-demo.db
```

## Windows executable

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_exe.ps1
```

The result is created at `dist\StudyTracker\StudyTracker.exe`. The build embeds `studytracker\assets\studytracker.ico` and includes the assets folder so the standalone executable keeps the same Taskbar icon.

## Effort model

Each session duration is counted in 0.5 hour steps. Effort equals `hours × difficulty factor`:

- Easy: 1.0
- Medium: 1.2
- Hard: 1.45
- Very Hard: 1.7

Daily heatmap shading follows the thresholds 2.0 / 4.5 / 7.5. Those thresholds are applied to the day's weighted effort, not the raw hours.

## License

MIT. See `LICENSE`.
