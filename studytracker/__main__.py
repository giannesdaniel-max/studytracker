"""Entry point for `python -m studytracker`."""

from studytracker.icons import set_windows_app_id

set_windows_app_id()

from studytracker.app import run

if __name__ == "__main__":
    raise SystemExit(run())
