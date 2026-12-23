# StudyTracker

Ακαδημαϊκό ημερολόγιο μελέτης για πανεπιστημιακές εξεταστικές. Καταγράφει συνεδρίες διαβάσματος ανά μάθημα και εξεταστική περίοδο, υπολογίζει σταθμισμένη προσπάθεια και εμφανίζει θερμοχάρτη συνεισφοράς τύπου GitHub.

Η εφαρμογή είναι τοπική εφαρμογή επιφάνειας εργασίας σε Python (PySide6 + SQLite). Όλα τα κείμενα διεπαφής είναι στα Ελληνικά.

## Δυνατότητες

- Επισκόπηση με στατιστικά ωρών, εβδομαδιαίο ραβδόγραμμα και θερμοχάρτη έτους
- Διαχωρισμός χρωμάτων όταν την ίδια ημέρα μελετώνται περισσότερα μαθήματα
- Ανάλυση ημέρας με αριθμό ημέρας διαβάσματος, επεξεργασία και αναδρομική καταχώριση
- Μαθήματα με ιστορικό ανά εξεταστική (`Χειμερινή`, `Εαρινή`, `Σεπτεμβρίου`) και μνήμη επανεξέτασης
- Διακρίσεις προόδου με σφραγίδες και γραμμές προόδου
- Εξαγωγή JSON/CSV, εισαγωγή αντιγράφου και χειροκίνητο αντίγραφο SQLite

Η κανονική εκκίνηση δημιουργεί κενή βάση. Τα δεδομένα επίδειξης υπάρχουν μόνο για δοκιμές και στιγμιότυπα.

## Εγκατάσταση στα Windows (PowerShell)

Απαιτείται Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m studytracker
```

Η βάση αποθηκεύεται στο `%APPDATA%\StudyTracker\studytracker.db`.

## Εγκατάσταση σε Linux / macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m studytracker
```

Σε Linux η βάση αποθηκεύεται στο `~/.local/share/StudyTracker/studytracker.db`.

## Δοκιμές

```bash
pip install -r requirements.txt
pytest
```

Για στιγμιότυπα εκτός οθόνης:

```bash
QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py
```

Για βάση επίδειξης:

```bash
python scripts/seed_demo.py --db /tmp/studytracker-demo.db
```

## Εκτελέσιμο Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_exe.ps1
```

Το αποτέλεσμα δημιουργείται στο `dist\StudyTracker\StudyTracker.exe`.

## Μοντέλο προσπάθειας

Η διάρκεια κάθε συνεδρίας υπολογίζεται σε βήματα 0,5 ωρών. Η προσπάθεια ισούται με `ώρες × συντελεστή δυσκολίας`:

- Εύκολο: 1,0
- Μέτριο: 1,2
- Δύσκολο: 1,45
- Πολύ δύσκολο: 1,7

Η ημερήσια σκίαση του θερμοχάρτη ακολουθεί τα όρια 2,0 / 4,5 / 7,5.
