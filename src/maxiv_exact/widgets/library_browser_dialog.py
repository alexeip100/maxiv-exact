from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..reference_library import text


class LibraryBrowserDialog(QDialog):
    """Select spectra from the experimental library and optionally delete an entry."""

    def __init__(self, entries, delete_reference, parent=None):
        super().__init__(parent)
        self.delete_reference = delete_reference

        self.setWindowTitle("Load reference")
        self.resize(520, 420)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Select one or more reference spectra to load:"))

        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        layout.addWidget(self.list_widget)

        for entry in entries:
            item = QListWidgetItem(entry.label)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            chemistry = " ".join(
                value for field in ("element", "edge", "compound")
                if (value := text(entry.metadata.get(field)).strip())
            )
            comment = text(entry.metadata.get("comment")).strip()
            item.setToolTip("\n".join(filter(None, (f"Group: {entry.group_path}", chemistry, comment))))
            self.list_widget.addItem(item)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.btn_delete = QPushButton("Delete reference")
        self.button_box.addButton(self.btn_delete, QDialogButtonBox.ButtonRole.ActionRole)
        layout.addWidget(self.button_box)

        self.button_box.accepted.connect(self._on_accept)
        self.button_box.rejected.connect(self.reject)
        self.btn_delete.clicked.connect(self._on_delete_reference)

    def _on_accept(self):
        if self.list_widget.selectedItems():
            self.accept()
        else:
            self.reject()

    def get_selected_entries(self):
        return [item.data(Qt.ItemDataRole.UserRole) for item in self.list_widget.selectedItems()]

    def _on_delete_reference(self):
        selected = self.list_widget.selectedItems()
        if not selected:
            QMessageBox.information(self, "Delete reference", "Please select a reference spectrum to delete.")
            return

        item = selected[0]
        entry = item.data(Qt.ItemDataRole.UserRole)
        reply = QMessageBox.warning(
            self, "Delete reference",
            f"You are about to permanently delete\n\n  {entry.label}\n\nfrom the spectral library.\n\nContinue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.delete_reference(entry)
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, "Delete reference", f"Failed to delete reference from library:\n\n{exc}")
            return

        self.list_widget.takeItem(self.list_widget.row(item))
        QMessageBox.information(self, "Delete reference", "Reference deleted from the library.")
