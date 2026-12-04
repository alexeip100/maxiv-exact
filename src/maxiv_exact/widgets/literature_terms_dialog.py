"""Session-local acceptance shared by both reference library entry points."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
    QTextBrowser, QVBoxLayout,
)


class LiteratureTermsDialog(QDialog):
    def __init__(self, terms, parent=None, *, read_only=False):
        super().__init__(parent)
        self.setWindowTitle("Literature XAS Reference Library")
        self.resize(685, 590)
        layout = QVBoxLayout(self)
        self.document = QTextBrowser()
        self.document.setMarkdown(terms.disclaimer)
        layout.addWidget(self.document, 1)
        if read_only:
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        else:
            self.checkbox = QCheckBox()
            row = QHBoxLayout()
            row.setAlignment(Qt.AlignmentFlag.AlignTop)
            row.addWidget(self.checkbox, 0, Qt.AlignmentFlag.AlignTop)
            statement = QLabel(terms.acceptance)
            statement.setTextFormat(Qt.TextFormat.PlainText)
            statement.setWordWrap(True)
            self.checkbox.setAccessibleName(terms.acceptance)
            row.addWidget(statement, 1)
            layout.addLayout(row)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
            self.agree = buttons.addButton("I agree — Open library", QDialogButtonBox.ButtonRole.AcceptRole)
            self.agree.setEnabled(False)
            self.checkbox.toggled.connect(self.agree.setEnabled)
            buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


def accept_literature_terms(parent, terms):
    app = QApplication.instance()
    accepted = getattr(app, "_accepted_literature_terms", None)
    if accepted is None:
        accepted = app._accepted_literature_terms = set()
    if terms.identity in accepted:
        return True
    if LiteratureTermsDialog(terms, parent).exec() != QDialog.DialogCode.Accepted:
        return False
    accepted.add(terms.identity)
    return True
