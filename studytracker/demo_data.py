"""Ρεαλιστικά δεδομένα επίδειξης Χημικής Μηχανικής — μόνο για δοκιμές και στιγμιότυπα."""

from __future__ import annotations

from datetime import date, timedelta

from studytracker.database import Database

DEMO_COURSES = (
    ("Φαινόμενα Μεταφοράς 2", "#3D7A5E", "Ενεργό"),
    ("Θερμοδυναμική", "#8F3D4C", "Ενεργό"),
    ("Οργανική Χημεία", "#3B628F", "Επανεξέταση"),
    ("Κινητική Αντιδράσεων", "#B0883E", "Ενεργό"),
    ("Φυσικές Διεργασίες", "#724D82", "Περασμένο"),
)

NOTES = {
    "Φαινόμενα Μεταφοράς 2": (
        "Ισοζύγια ορμής σε στρωτή ροή",
        "Συντελεστές μεταφοράς θερμότητας",
        "Οριακά στρώματα και αριθμός Reynolds",
        "Διάχυση σε πορώδη μέσα",
    ),
    "Θερμοδυναμική": (
        "Κύκλος Rankine και βαθμός απόδοσης",
        "Ισορροπία φάσεων δυαδικών μιγμάτων",
        "Εξισώσεις Maxwell",
        "Διαγράμματα T-s και h-s",
    ),
    "Οργανική Χημεία": (
        "Μηχανισμοί πυρηνόφιλης υποκατάστασης",
        "Φασματοσκοπία NMR αρωματικών",
        "Αντιδράσεις καρβονυλίου",
        "Στερεοχημεία και διαμορφώσεις",
    ),
    "Κινητική Αντιδράσεων": (
        "Αντιδραστήρες εμβολικής ροής",
        "Νόμος Arrhenius και ενέργεια ενεργοποίησης",
        "Κατάλυση Langmuir-Hinshelwood",
        "Πολλαπλές αντιδράσεις και εκλεκτικότητα",
    ),
    "Φυσικές Διεργασίες": (
        "Απόσταξη McCabe-Thiele",
        "Ισοζύγια εκχύλισης",
        "Ξήρανση και υγρασία ισορροπίας",
    ),
}

# (course_index, start, end, difficulty)
DAY_PATTERNS = (
    ((0, "09:00", "11:30", 3), (1, "17:00", "19:00", 2)),
    ((2, "10:00", "13:00", 4),),
    ((3, "08:30", "10:30", 2), (0, "18:00", "20:30", 3)),
    ((1, "09:30", "12:30", 3),),
    ((0, "16:00", "18:00", 2), (2, "19:00", "21:00", 3)),
    ((3, "11:00", "14:00", 4), (1, "16:30", "18:00", 2)),
    ((2, "09:00", "11:00", 1),),
    ((0, "08:00", "12:00", 4), (3, "15:00", "17:30", 3)),
    ((1, "10:00", "12:00", 2), (2, "17:30", "20:00", 3)),
    ((4, "09:00", "10:30", 1),),
)


def seed_demo(db: Database, *, today: date | None = None) -> None:
    """Γεμίζει κενή βάση με ιστορικό επίδειξης. Δεν καλείται στην κανονική εκκίνηση."""
    today = today or date(2026, 12, 23)
    courses = [db.add_course(name, color, status) for name, color, status in DEMO_COURSES]
    by_name = {course.name: course for course in courses}

    # Προηγούμενη εξεταστική: μνήμη επανεξέτασης Οργανικής Χημείας και περασμένων Φυσικών Διεργασιών.
    _seed_range(
        db,
        by_name,
        start=date(2026, 5, 4),
        days=28,
        exam_period="Εαρινή",
        exam_year=2026,
        course_names=("Οργανική Χημεία", "Φυσικές Διεργασίες", "Θερμοδυναμική"),
        skip_weekdays={6},
    )

    # Τρέχουσα χειμερινή προετοιμασία, με κενά και πολυθεματικές ημέρες.
    _seed_range(
        db,
        by_name,
        start=date(2026, 10, 6),
        days=78,
        exam_period="Χειμερινή",
        exam_year=2026,
        course_names=(
            "Φαινόμενα Μεταφοράς 2",
            "Θερμοδυναμική",
            "Οργανική Χημεία",
            "Κινητική Αντιδράσεων",
        ),
        skip_weekdays={6},
        today=today,
    )

    # Αναδρομική καταχώριση παλαιότερης ημέρας για έλεγχο αρίθμησης.
    organic = by_name["Οργανική Χημεία"]
    db.add_session(
        organic.id,
        "Χειμερινή",
        2026,
        "2026-10-05",
        "18:00",
        "20:00",
        3,
        "Επανάληψη μηχανισμών πριν από την έναρξη του κύκλου",
    )


def _seed_range(
    db: Database,
    by_name: dict,
    *,
    start: date,
    days: int,
    exam_period: str,
    exam_year: int,
    course_names: tuple[str, ...],
    skip_weekdays: set[int],
    today: date | None = None,
) -> None:
    for offset in range(days):
        day = start + timedelta(days=offset)
        if today and day > today:
            break
        if day.weekday() in skip_weekdays:
            continue
        if offset % 11 == 5:
            continue
        pattern = DAY_PATTERNS[offset % len(DAY_PATTERNS)]
        for course_index, start_time, end_time, difficulty in pattern:
            course_name = DEMO_COURSES[course_index][0]
            if course_name not in course_names:
                # Αντικατάσταση με το πρώτο επιτρεπόμενο μάθημα της περιόδου.
                course_name = course_names[course_index % len(course_names)]
            course = by_name[course_name]
            notes_pool = NOTES[course_name]
            note = notes_pool[offset % len(notes_pool)]
            db.add_session(
                course.id,
                exam_period,
                exam_year,
                day.isoformat(),
                start_time,
                end_time,
                difficulty,
                note,
            )
