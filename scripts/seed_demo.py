#!/usr/bin/env python3
"""Γεμίζει βάση επίδειξης. Δεν χρησιμοποιείται στην κανονική εκκίνηση."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studytracker.database import Database
from studytracker.demo_data import seed_demo
from studytracker.rewards import evaluate_rewards


def main() -> None:
    parser = argparse.ArgumentParser(description="Δημιουργία βάσης επίδειξης StudyTracker")
    parser.add_argument("--db", required=True, help="Διαδρομή αρχείου SQLite")
    args = parser.parse_args()
    path = Path(args.db)
    if path.exists():
        path.unlink()
    db = Database(path)
    seed_demo(db)
    evaluate_rewards(db, persist=True)
    print(f"Δημιουργήθηκε βάση επίδειξης: {path}")
    print(f"Μαθήματα: {len(db.list_courses())}  Συνεδρίες: {len(db.list_sessions())}")
    db.close()


if __name__ == "__main__":
    main()
