"""Data screen: export, import, and backups."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from studytracker.database import Database
from studytracker.export import backup_sqlite, export_csv, export_json, import_json
from studytracker.ui.widgets import muted_label, primary_button, secondary_button, section_title


class DataScreen(QWidget):
    dataChanged = None  # set by MainWindow via callback

    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._on_changed = None
        self._on_status = None

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.addWidget(section_title("Data"))
        root.addWidget(
            muted_label("Export, restore, and back up the local SQLite archive.")
        )

        path_panel = QFrame()
        path_panel.setObjectName("Panel")
        path_layout = QVBoxLayout(path_panel)
        path_layout.addWidget(muted_label("Database location"))
        self.path_label = QLabel(str(self.db.path))
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(self.path_label.textInteractionFlags())
        path_layout.addWidget(self.path_label)
        root.addWidget(path_panel)

        actions = QFrame()
        actions.setObjectName("Panel")
        actions_layout = QVBoxLayout(actions)
        row1 = QHBoxLayout()
        export_json_btn = primary_button("Export JSON")
        export_csv_btn = secondary_button("Export CSV")
        export_json_btn.clicked.connect(self._export_json)
        export_csv_btn.clicked.connect(self._export_csv)
        row1.addWidget(export_json_btn)
        row1.addWidget(export_csv_btn)
        row1.addStretch()
        actions_layout.addLayout(row1)

        row2 = QHBoxLayout()
        import_btn = secondary_button("Import / Restore JSON")
        backup_btn = secondary_button("SQLite backup")
        import_btn.clicked.connect(self._import_json)
        backup_btn.clicked.connect(self._backup)
        row2.addWidget(import_btn)
        row2.addWidget(backup_btn)
        row2.addStretch()
        actions_layout.addLayout(row2)
        root.addWidget(actions)

        note = muted_label(
            "JSON import replaces the current archive after confirmation. "
            "CSV files are protected against spreadsheet formula execution."
        )
        note.setWordWrap(True)
        root.addWidget(note)
        root.addStretch()

    def set_changed_callback(self, callback) -> None:
        self._on_changed = callback

    def set_status_callback(self, callback) -> None:
        self._on_status = callback

    def refresh(self) -> None:
        self.path_label.setText(str(self.db.path))

    def _notify(self) -> None:
        if self._on_changed:
            self._on_changed()

    def _status(self, text: str) -> None:
        if self._on_status:
            self._on_status(text)

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export JSON", "studytracker-backup.json", "JSON (*.json)"
        )
        if not path:
            return
        export_json(self.db, path)
        self._status(f"JSON backup saved: {path}")
        QMessageBox.information(self, "Export", f"The backup was saved:\n{path}")

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", "studytracker-sessions.csv", "CSV (*.csv)"
        )
        if not path:
            return
        export_csv(self.db, path)
        self._status(f"CSV export saved: {path}")
        QMessageBox.information(self, "Export", f"The CSV file was saved:\n{path}")

    def _import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import JSON", "", "JSON (*.json)")
        if not path:
            return
        answer = QMessageBox.question(
            self,
            "Restore",
            "Import will replace all current data. Continue?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            import_json(self.db, path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Import", f"Restore failed:\n{exc}")
            return
        self._notify()
        self._status("Archive restored from JSON.")
        QMessageBox.information(self, "Import", "Restore completed.")

    def _backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "SQLite backup", "studytracker-backup.db", "SQLite (*.db)"
        )
        if not path:
            return
        backup_sqlite(self.db, Path(path))
        self._status(f"SQLite backup saved: {path}")
        QMessageBox.information(self, "Backup", f"The SQLite backup was saved:\n{path}")
