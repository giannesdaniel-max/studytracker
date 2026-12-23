"""Icon assets and loader resolution."""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from studytracker.icons import APP_USER_MODEL_ID, assets_dir, icon_path, load_app_icon, set_windows_app_id
from studytracker.ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "studytracker" / "assets"
EXPECTED_ICO_SIZES = {16, 24, 32, 48, 64, 128, 256}


def _ico_sizes(path: Path) -> set[int]:
    data = path.read_bytes()
    reserved, image_type, count = struct.unpack_from("<HHH", data, 0)
    assert reserved == 0
    assert image_type == 1
    sizes: set[int] = set()
    for index in range(count):
        width, height = struct.unpack_from("<BB", data, 6 + index * 16)
        sizes.add(256 if width == 0 else width)
        assert (256 if height == 0 else height) == (256 if width == 0 else width)
    return sizes


def test_icon_asset_files_exist() -> None:
    ico = ASSETS / "studytracker.ico"
    png = ASSETS / "studytracker.png"
    assert ico.is_file()
    assert png.is_file()
    assert ico.stat().st_size > 0
    assert png.stat().st_size > 0
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert _ico_sizes(ico) == EXPECTED_ICO_SIZES


def test_icon_loader_resolves_committed_assets() -> None:
    directory = assets_dir()
    resolved = icon_path()
    assert directory == ASSETS
    assert resolved is not None
    assert resolved == ASSETS / "studytracker.ico"
    assert resolved.is_file()


def test_load_app_icon_is_not_null() -> None:
    app = QApplication.instance() or QApplication([])
    icon = load_app_icon()
    assert not icon.isNull()
    pixmap = icon.pixmap(32, 32)
    assert not pixmap.isNull()
    assert pixmap.width() == 32
    app.processEvents()


def test_windows_app_id_helper_is_safe_off_windows() -> None:
    assert APP_USER_MODEL_ID == "StudyTracker.AcademicLedger"
    set_windows_app_id()


def test_icon_loader_resolves_pyinstaller_bundle(monkeypatch, tmp_path: Path) -> None:
    bundle_assets = tmp_path / "studytracker" / "assets"
    bundle_assets.mkdir(parents=True)
    bundled_ico = bundle_assets / "studytracker.ico"
    bundled_ico.write_bytes((ASSETS / "studytracker.ico").read_bytes())
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert assets_dir() == bundle_assets
    assert icon_path() == bundled_ico


def test_icon_loader_falls_back_to_png(monkeypatch, tmp_path: Path) -> None:
    bundle_assets = tmp_path / "studytracker" / "assets"
    bundle_assets.mkdir(parents=True)
    bundled_png = bundle_assets / "studytracker.png"
    bundled_png.write_bytes((ASSETS / "studytracker.png").read_bytes())
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert icon_path() == bundled_png


def test_main_window_uses_app_icon(tmp_path: Path) -> None:
    from studytracker.database import Database

    app = QApplication.instance() or QApplication([])
    db = Database(tmp_path / "icon-window.db")
    window = MainWindow(db)
    assert not window.windowIcon().isNull()
    window.close()
    db.close()
    app.processEvents()
