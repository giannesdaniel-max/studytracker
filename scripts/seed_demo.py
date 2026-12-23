#!/usr/bin/env python3
"""Fill a demonstration database. Not used on a normal launch."""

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
    parser = argparse.ArgumentParser(description="Create a StudyTracker demonstration database")
    parser.add_argument("--db", required=True, help="Path to the SQLite file")
    args = parser.parse_args()
    path = Path(args.db)
    if path.exists():
        path.unlink()
    db = Database(path)
    seed_demo(db)
    evaluate_rewards(db, persist=True)
    print(f"Created demonstration database: {path}")
    print(f"Courses: {len(db.list_courses())}  Sessions: {len(db.list_sessions())}")
    db.close()


if __name__ == "__main__":
    main()
