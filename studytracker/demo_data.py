"""Realistic Chemical Engineering demo data — tests and screenshots only."""

from __future__ import annotations

from datetime import date, timedelta

from studytracker.database import Database

# name, colour, status, passed_period, passed_year, passed_date, target_period, target_year, failed_period, failed_year, semester
DEMO_COURSES = (
    ("Transport Phenomena II", "#3D7A5E", "Not passed yet", None, None, None, "Winter", 2027, None, None, 6),
    ("Thermodynamics", "#8F3D4C", "Not passed yet", None, None, None, "Winter", 2027, None, None, 4),
    ("Organic Chemistry", "#3B628F", "Retake", None, None, None, "Winter", 2027, "Spring", 2026, 3),
    ("Reaction Kinetics", "#B0883E", "Not passed yet", None, None, None, "Winter", 2027, None, None, 6),
    ("Physical Separations", "#724D82", "Passed", "Spring", 2026, "2026-06-18", None, None, None, None, 7),
    ("Fluid Mechanics", "#2F86A8", "Not passed yet", None, None, None, "Winter", 2027, None, None, 4),
    ("Process Control", "#C06E34", "Not passed yet", None, None, None, "September", 2026, None, None, 8),
    ("Numerical Methods", "#4A58A4", "Passed", "September", 2026, None, None, None, None, None, 5),
    ("Materials Science", "#9A4C78", "Not passed yet", None, None, None, None, None, None, None, 4),
    ("Heat Transfer", "#A65B3E", "Not passed yet", None, None, None, "Winter", 2027, None, None, 5),
    ("General Chemistry", "#8AAA70", "Passed", None, None, None, None, None, None, None, 1),
)

NOTES = {
    "General Chemistry": (
        "Stoichiometry and limiting reagents",
        "Atomic structure review",
    ),
    "Transport Phenomena II": (
        "Momentum balances in laminar flow",
        "Heat transfer coefficients",
        "Boundary layers and Reynolds number",
        "Diffusion in porous media",
    ),
    "Thermodynamics": (
        "Rankine cycle and thermal efficiency",
        "Phase equilibrium of binary mixtures",
        "Maxwell relations",
        "T-s and h-s diagrams",
    ),
    "Organic Chemistry": (
        "Nucleophilic substitution mechanisms",
        "NMR spectroscopy of aromatics",
        "Carbonyl reactions",
        "Stereochemistry and conformations",
    ),
    "Reaction Kinetics": (
        "Plug-flow reactors",
        "Arrhenius law and activation energy",
        "Langmuir-Hinshelwood catalysis",
        "Multiple reactions and selectivity",
    ),
    "Physical Separations": (
        "McCabe-Thiele distillation",
        "Extraction mass balances",
        "Drying and equilibrium moisture",
    ),
    "Fluid Mechanics": (
        "Bernoulli equation and pipe losses",
        "Pump curves and NPSH",
        "Dimensional analysis",
    ),
    "Process Control": (
        "PID tuning and stability",
        "Transfer functions",
        "Cascade control loops",
    ),
    "Numerical Methods": (
        "Newton iteration",
        "Finite differences",
        "Runge-Kutta integration",
    ),
    "Materials Science": (
        "Crystal defects",
        "Phase diagrams of alloys",
        "Mechanical testing",
    ),
    "Heat Transfer": (
        "Conduction through composite walls",
        "Convection correlations",
        "Radiation shape factors",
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
    ((2, "09:00", "11:00", 1), (5, "07:00", "08:30", 2)),
    ((0, "08:00", "12:00", 4), (3, "15:00", "17:30", 3)),
    ((1, "10:00", "12:00", 2), (2, "17:30", "20:00", 3)),
    ((4, "09:00", "10:30", 1), (6, "21:00", "22:30", 2)),
    ((7, "09:00", "11:00", 2), (8, "14:00", "16:00", 3)),
    ((9, "10:00", "12:30", 3), (5, "18:00", "20:00", 2)),
)


def seed_demo(db: Database, *, today: date | None = None) -> None:
    """Fill an empty database with demonstration history. Not used on a normal launch."""
    today = today or date(2026, 12, 23)
    courses = []
    for (
        name,
        color,
        status,
        passed_period,
        passed_year,
        passed_date,
        target_period,
        target_year,
        failed_period,
        failed_year,
        semester,
    ) in DEMO_COURSES:
        courses.append(
            db.add_course(
                name,
                color,
                status,
                passed_period=passed_period,
                passed_year=passed_year,
                passed_date=passed_date,
                target_period=target_period,
                target_year=target_year,
                failed_period=failed_period,
                failed_year=failed_year,
                semester=semester,
            )
        )
    by_name = {course.name: course for course in courses}

    # Previous sitting: retake memory for Organic Chemistry and passed Physical Separations.
    _seed_range(
        db,
        by_name,
        start=date(2026, 5, 4),
        days=28,
        exam_period="Spring",
        exam_year=2026,
        course_names=("Organic Chemistry", "Physical Separations", "Thermodynamics", "Numerical Methods"),
        skip_weekdays={6},
    )

    # September sitting for Numerical Methods and Materials Science.
    _seed_range(
        db,
        by_name,
        start=date(2026, 8, 17),
        days=21,
        exam_period="September",
        exam_year=2026,
        course_names=("Numerical Methods", "Materials Science", "Process Control"),
        skip_weekdays={6},
    )

    # Current winter preparation, with gaps and multi-course days.
    _seed_range(
        db,
        by_name,
        start=date(2026, 10, 6),
        days=78,
        exam_period="Winter",
        exam_year=2026,
        course_names=(
            "Transport Phenomena II",
            "Thermodynamics",
            "Organic Chemistry",
            "Reaction Kinetics",
            "Fluid Mechanics",
            "Process Control",
            "Heat Transfer",
        ),
        skip_weekdays={6},
        today=today,
    )

    # Backfilled earlier day to exercise study-day numbering.
    organic = by_name["Organic Chemistry"]
    db.add_session(
        organic.id,
        "Winter",
        2026,
        "2026-10-05",
        "18:00",
        "20:00",
        3,
        "Review of mechanisms before the cycle began",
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
