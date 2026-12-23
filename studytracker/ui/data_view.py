"""Οθόνη δεδομένων: εξαγωγή, εισαγωγή και αντίγραφα ασφαλείας."""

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

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.addWidget(section_title("Δεδομένα"))
        root.addWidget(
            muted_label("Εξαγωγή, επαναφορά και αντίγραφα της τοπικής βάσης SQLite.")
        )

        path_panel = QFrame()
        path_panel.setObjectName("Panel")
        path_layout = QVBoxLayout(path_panel)
        path_layout.addWidget(muted_label("Θέση βάσης δεδομένων"))
        self.path_label = QLabel(str(self.db.path))
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(self.path_label.textInteractionFlags())
        path_layout.addWidget(self.path_label)
        root.addWidget(path_panel)

        actions = QFrame()
        actions.setObjectName("Panel")
        actions_layout = QVBoxLayout(actions)
        row1 = QHBoxLayout()
        export_json_btn = primary_button("Εξαγωγή JSON")
        export_csv_btn = secondary_button("Εξαγωγή CSV")
        export_json_btn.clicked.connect(self._export_json)
        export_csv_btn.clicked.connect(self._export_csv)
        row1.addWidget(export_json_btn)
        row1.addWidget(export_csv_btn)
        row1.addStretch()
        actions_layout.addLayout(row1)

        row2 = QHBoxLayout()
        import_btn = secondary_button("Εισαγωγή / Επαναφορά JSON")
        backup_btn = secondary_button("Αντίγραφο SQLite")
        import_btn.clicked.connect(self._import_json)
        backup_btn.clicked.connect(self._backup)
        row2.addWidget(import_btn)
        row2.addWidget(backup_btn)
        row2.addStretch()
        actions_layout.addLayout(row2)
        root.addWidget(actions)

        note = muted_label(
            "Η εισαγωγή JSON αντικαθιστά το τρέχον αρχείο μετά από επιβεβαίωση. "
            "Τα αρχεία CSV προστατεύονται από εκτέλεση τύπων υπολογιστικού φύλλου."
        )
        note.setWordWrap(True)
        root.addWidget(note)
        root.addStretch()

    def set_changed_callback(self, callback) -> None:
        self._on_changed = callback

    def refresh(self) -> None:
        self.path_label.setText(str(self.db.path))

    def _notify(self) -> None:
        if self._on_changed:
            self._on_changed()

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Εξαγωγή JSON", "studytracker-backup.json", "JSON (*.json)"
        )
        if not path:
            return
        export_json(self.db, path)
        QMessageBox.information(self, "Εξαγωγή", f"Το αντίγραφο αποθηκεύτηκε:\n{path}")

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Εξαγωγή CSV", "studytracker-sessions.csv", "CSV (*.csv)"
        )
        if not path:
            return
        export_csv(self.db, path)
        QMessageBox.information(self, "Εξαγωγή", f"Το αρχείο CSV αποθηκεύτηκε:\n{path}")

    def _import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Εισαγωγή JSON", "", "JSON (*.json)")
        if not path:
            return
        answer = QMessageBox.question(
            self,
            "Επαναφορά",
            "Η εισαγωγή θα αντικαταστήσει όλα τα τρέχοντα δεδομένα. Να συνεχίσω;",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            import_json(self.db, path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Εισαγωγή", f"Η επαναφορά απέτυχε:\n{exc}")
            return
        self._notify()
        QMessageBox.information(self, "Εισαγωγή", "Η επαναφορά ολοκληρώθηκε.")

    def _backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Αντίγραφο SQLite", "studytracker-backup.db", "SQLite (*.db)"
        )
        if not path:
            return
        backup_sqlite(self.db, Path(path))
        QMessageBox.information(self, "Αντίγραφο", f"Το αντίγραφο SQLite αποθηκεύτηκε:\n{path}")
