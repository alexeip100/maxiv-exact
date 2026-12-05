"""Controls for visual adjustments on the active plotted curve."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)


class CurveManipulationDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Tool)
        self.setWindowTitle("Curve manipulation")
        self.setMinimumWidth(300)

        layout = QVBoxLayout(self)
        self.curve_name = QLabel()
        self.curve_name.setTextFormat(Qt.TextFormat.PlainText)
        self.curve_name.setWordWrap(True)
        font = self.curve_name.font()
        font.setBold(True)
        self.curve_name.setFont(font)
        layout.addWidget(self.curve_name)

        self.scale = QLineEdit()
        self.displacement = QLineEdit()
        self.energy_shift = QLineEdit()
        form = QFormLayout()
        form.addRow("&Scaling factor", self.scale)
        form.addRow("&Vertical displacement", self.displacement)
        form.addRow("Visual &energy shift (eV)", self.energy_shift)
        layout.addLayout(form)

        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)

        buttons = QHBoxLayout()
        self.apply = QPushButton("Apply")
        self.undo = QPushButton("Undo")
        self.reset = QPushButton("Reset curve")
        self.reset_all = QPushButton("Reset all")
        for button in (self.apply, self.undo, self.reset, self.reset_all):
            button.setAutoDefault(False)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.scale.returnPressed.connect(self.apply.click)
        self.displacement.returnPressed.connect(self.apply.click)
        self.energy_shift.returnPressed.connect(self.apply.click)
        self.match = QPushButton("Match intensity to…")
        self.match.setAutoDefault(False)
        layout.addWidget(self.match, alignment=Qt.AlignmentFlag.AlignLeft)
        self.instructions = QLabel()
        self.instructions.setWordWrap(True)
        layout.addWidget(self.instructions)

    def set_mode(self, mode, *, matching=False):
        self.match.setText("Cancel matching" if matching else "Match intensity to…")
        self.instructions.setText(
            "Click the target curve on the plot. Esc to cancel." if matching else
            "Horizontal mode\nLeft drag — visual energy shift" if mode == "horizontal" else
            "Vertical mode\nLeft drag — vertical displacement\nRight drag — expansion/compression"
        )

    def set_curve(self, name, scale, displacement, energy_shift, *, editable=True):
        active = name is not None
        self.curve_name.setText(name if active else "Click a visible curve to adjust it.")
        self.scale.setText(str(scale) if active else "")
        self.displacement.setText(str(displacement) if active else "")
        self.energy_shift.setText(str(energy_shift) if active else "")
        for widget in (self.scale, self.displacement, self.energy_shift, self.apply, self.reset):
            widget.setEnabled(active and editable)
        self.error.hide()

    def show_input_error(self, message):
        self.error.setText(message)
        self.error.show()
