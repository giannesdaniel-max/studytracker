"""Application icon loading and Windows taskbar identity."""

from __future__ import annotations

import sys
from pathlib import Path

APP_USER_MODEL_ID = "StudyTracker.AcademicLedger"
ICON_FILENAMES = ("studytracker.ico", "studytracker.png")


def set_windows_app_id() -> None:
    """Give Windows a stable AppUserModelID so the taskbar groups StudyTracker."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        return


def assets_dir() -> Path:
    """Return the assets directory for source checkouts and PyInstaller bundles."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "studytracker" / "assets"
        if bundled.is_dir():
            return bundled
        fallback = Path(meipass) / "assets"
        if fallback.is_dir():
            return fallback
    return Path(__file__).resolve().parent / "assets"


def icon_path() -> Path | None:
    """Prefer the multi-resolution .ico, then the 256 px .png fallback."""
    directory = assets_dir()
    for name in ICON_FILENAMES:
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def load_app_icon():
    """Load the StudyTracker window icon, or an empty QIcon if assets are missing."""
    from PySide6.QtGui import QIcon

    path = icon_path()
    if path is None:
        return QIcon()
    return QIcon(str(path))
