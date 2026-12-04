"""Read-only plot and compact legend for the reference browser."""

from matplotlib import rcParams
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.colors import to_hex
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.offsetbox import AnnotationBbox, DrawingArea
from matplotlib.patches import FancyBboxPatch, Rectangle
from PyQt6.QtCore import QLineF, Qt
from PyQt6.QtGui import QColor, QPainter, QPalette, QPen, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from ..reference_library import text


_LINE_STYLES = (
    ("-", Qt.PenStyle.SolidLine), ("--", Qt.PenStyle.DashLine),
    ("-.", Qt.PenStyle.DashDotLine), (":", Qt.PenStyle.DotLine),
)


class SpectrumPreview(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(250, 200)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(5, 4), layout="constrained"))
        self.canvas.setMinimumSize(100, 145)
        self.axes = self.canvas.figure.subplots()
        layout.addWidget(self.canvas, 1)
        self.legend = QScrollArea()
        self.legend.setWidgetResizable(True)
        self.legend.setMaximumHeight(96)
        self.legend.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.legend)
        self.show_spectra([])

    def show_spectra(self, spectra, message="Select one or more spectra to preview."):
        """Plot (entry, label, energy, intensity) records on their native grids."""
        palette = self.palette()
        base = palette.color(QPalette.ColorRole.Base)
        ink = palette.color(QPalette.ColorRole.Text)
        background = base.name()
        foreground = ink.name()
        muted = QColor.fromRgbF(
            0.64 * ink.redF() + 0.36 * base.redF(),
            0.64 * ink.greenF() + 0.36 * base.greenF(),
            0.64 * ink.blueF() + 0.36 * base.blueF(),
        ).name()
        self.canvas.figure.set_facecolor(background)
        ax = self.axes
        ax.clear()
        ax.set_facecolor(background)
        self.legend.hide()
        if not spectra:
            ax.set_axis_off()
            figure_space = self.canvas.figure.transFigure
            ax.add_artist(Rectangle((0.002, 0.002), 0.996, 0.996, transform=figure_space,
                                    fill=False, edgecolor=muted, alpha=0.40,
                                    linewidth=0.8, clip_on=False))
            icon = DrawingArea(42, 42)
            icon.add_artist(FancyBboxPatch((0, 0), 42, 42, boxstyle="round,pad=0,rounding_size=8",
                                           facecolor=muted, alpha=0.10, edgecolor="none"))
            icon.add_artist(Line2D([9, 14, 18, 22, 27, 31, 34], [15, 15, 28, 17, 23, 16, 16],
                                   color=muted, linewidth=1.5, solid_capstyle="round",
                                   solid_joinstyle="round"))
            ax.add_artist(AnnotationBbox(icon, (0.5, 0.5), xycoords=figure_space,
                                         xybox=(0, -8), boxcoords="offset points",
                                         box_alignment=(0.5, 0), frameon=False))
            ax.annotate(message, (0.5, 0.5), xycoords=figure_space,
                        xytext=(0, -22), textcoords="offset points", color=muted,
                        ha="center", va="top", wrap=True, fontsize=self.font().pointSizeF())
            self.canvas.draw_idle()
            return

        ax.set_axis_on()
        colors = rcParams["axes.prop_cycle"].by_key().get("color") or ["#1f77b4"]
        legend = QWidget()
        rows = QVBoxLayout(legend)
        rows.setContentsMargins(8, 3, 8, 3)
        rows.setSpacing(3)
        for index, (_, label, x, y) in enumerate(spectra):
            color = to_hex(colors[index % len(colors)])
            style, pen_style = _LINE_STYLES[(index // len(colors)) % len(_LINE_STYLES)]
            ax.plot(x, y, color=color, linestyle=style, linewidth=1.5, label=label)
            row = QHBoxLayout()
            swatch = QLabel()
            pixmap = QPixmap(32, 12)
            pixmap.fill(Qt.GlobalColor.transparent)
            with QPainter(pixmap) as painter:
                painter.setPen(QPen(QColor(color), 2, pen_style))
                painter.drawLine(QLineF(1, 6, 31, 6))
            swatch.setPixmap(pixmap)
            row.addWidget(swatch)
            title = QLabel(label)
            title.setTextFormat(Qt.TextFormat.PlainText)
            title.setWordWrap(True)
            row.addWidget(title, 1)
            rows.addLayout(row)
        self.legend.setWidget(legend)
        self.legend.setFixedHeight(min(96, legend.sizeHint().height() + 2))
        self.legend.show()

        x_units = {text(entry.metadata.get("x_units")).strip() or "eV" for entry, *_ in spectra}
        y_units = {text(entry.metadata.get("y_units")).strip() for entry, *_ in spectra}
        energy_unit = next(iter(x_units)) if len(x_units) == 1 else "mixed units"
        intensity_unit = next(iter(y_units)) if len(y_units) == 1 else ""
        ax.set_xlabel(f"Photon energy ({energy_unit})", color=foreground)
        ax.set_ylabel(f"Intensity ({intensity_unit})" if intensity_unit else "Intensity", color=foreground)
        ax.tick_params(colors=foreground, labelsize="small")
        for spine in ax.spines.values():
            spine.set_color(muted)
        ax.grid(alpha=0.16, color=foreground)
        self.canvas.draw_idle()
