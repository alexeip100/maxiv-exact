"""Mouse and dialog controls for individual Plotted Data curve adjustments."""

from dataclasses import dataclass

import numpy as np
from matplotlib.artist import Artist
from matplotlib.backend_bases import MouseButton
from matplotlib.lines import Line2D
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PyQt6.QtCore import QEvent, QLineF, QSignalBlocker, Qt
from PyQt6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPalette, QPen, QPixmap, QShortcut
from PyQt6.QtWidgets import QLineEdit

from ..widgets.curve_manipulation_dialog import CurveManipulationDialog
from .curve_display import (
    DEFAULT_ADJUSTMENT, baseline_anchor, displayed_energy, displayed_intensity, intensity_match_factor,
)


class PlottedNavigationToolbar(NavigationToolbar2QT):
    """Keep navigation and curve dragging mutually exclusive."""

    def changeEvent(self, event):
        super().changeEvent(event)
        controller = getattr(self, "manipulation", None)
        if event.type() == QEvent.Type.PaletteChange:
            for mode, action in getattr(controller, "actions", {}).items():
                action.setIcon(self.adjustment_icon(mode))

    def adjustment_icon(self, mode):
        pixmap = QPixmap(48, 48)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        button_color = self.palette().color(QPalette.ColorRole.Button)
        color = QColor("#487FAF" if button_color.lightness() >= 128 else "#82AED5")
        with QPainter(pixmap) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(color, 2, cap=Qt.PenCapStyle.RoundCap))
            if mode == "horizontal":
                painter.translate(12, 12)
                painter.rotate(90)
                painter.translate(-12, -12)
            painter.drawLines([
                QLineF(12, 4, 12, 20),
                QLineF(12, 4, 8, 8), QLineF(12, 4, 16, 8),
                QLineF(12, 20, 8, 16), QLineF(12, 20, 16, 16),
            ])
        return QIcon(pixmap)

    def pan(self, *args):
        controller = getattr(self, "manipulation", None)
        if controller is not None and controller.enabled:
            controller.deactivate()
        super().pan(*args)

    def zoom(self, *args):
        controller = getattr(self, "manipulation", None)
        if controller is not None and controller.enabled:
            controller.deactivate()
        super().zoom(*args)


def _distance_to_curve(line, mouse):
    if not len(line.get_xydata()):
        return np.inf
    with np.errstate(over="ignore", invalid="ignore"):
        points = line.get_transform().transform(line.get_xydata())
        distance = np.sum((points - mouse) ** 2, axis=1)
        if line.get_linestyle() != "None" and len(points) > 1:
            starts = points[:-1]
            vectors = points[1:] - starts
            offsets = mouse - starts
            lengths = np.sum(vectors ** 2, axis=1)
            fraction = np.zeros_like(lengths)
            np.divide(np.sum(offsets * vectors, axis=1), lengths, out=fraction, where=lengths > 0)
            segments = offsets - np.clip(fraction, 0, 1)[:, None] * vectors
            distance = np.concatenate((distance, np.sum(segments ** 2, axis=1)))
    finite = distance[np.isfinite(distance)]
    return float(finite.min()) if finite.size else np.inf


class _CurveHighlight(Artist):
    """Interactive overlay excluded from the saved figure and stored line styles."""

    def __init__(self, selection):
        super().__init__()
        self.selection = selection
        self.set_zorder(3.5)

    def draw(self, renderer):
        if self.get_figure().canvas.is_saving():
            return
        for line, increase in self.selection():
            highlight = Line2D([], [])
            highlight.update_from(line)
            highlight.set_figure(self.get_figure())
            highlight.axes = self.axes
            highlight.set_data(*line.get_data())
            if line.get_linestyle() == "None":
                highlight.set_markersize(line.get_markersize() + increase)
            else:
                highlight.set_linewidth(line.get_linewidth() + increase)
            highlight.draw(renderer)


@dataclass
class _Drag:
    line: object
    button: MouseButton
    start_y: float
    data_position: tuple
    initial: tuple
    transform: object


class CurveManipulation:
    def __init__(self, viewer):
        self.viewer = viewer
        self.canvas = viewer.canvas_plotted
        self.toolbar = viewer.toolbar_plotted
        self.toolbar.manipulation = self
        self.mode = None
        self.matching = False
        self._previous_cursor = None
        self._cancel_shortcuts = []
        self.active = None
        self.drag = None
        self._hover = None
        self._highlight_artist = _CurveHighlight(self._highlighted_curves)
        self._adjustments = {}
        self._anchors = {}
        self._offsets = {}
        self._history = []
        self.dialog = CurveManipulationDialog(viewer)
        self.dialog.finished.connect(self.deactivate)
        self.dialog.apply.clicked.connect(self._apply_fields)
        self.dialog.undo.clicked.connect(self.undo)
        self.dialog.reset.clicked.connect(self.reset_curve)
        self.dialog.reset_all.clicked.connect(self.reset_all)
        self.dialog.match.clicked.connect(self._toggle_matching)

        self.actions = {}
        coordinates = getattr(self.toolbar, "locLabel", None)
        coordinates_action = next(
            (action for action in self.toolbar.actions()
             if coordinates is not None and self.toolbar.widgetForAction(action) is coordinates),
            None,
        )
        self.toolbar.insertSeparator(coordinates_action)
        for mode, tip in (
            ("vertical", "Left drag: vertical displacement\nRight drag: expansion/compression"),
            ("horizontal", "Left drag: visual energy shift"),
        ):
            title = f"{mode.title()} curve manipulation"
            action = QAction(self.toolbar.adjustment_icon(mode), title, self.toolbar)
            action.setToolTip(f"{title}\n\n{tip}")
            self.toolbar.insertAction(coordinates_action, action)
            action.setCheckable(True)
            action.toggled.connect(lambda checked, selected=mode: self._toggle(selected, checked))
            self.actions[mode] = action
        self.canvas.mpl_connect("motion_notify_event", self._move)
        self.canvas.mpl_connect("button_press_event", self._press)
        self.canvas.mpl_connect("button_release_event", self._release)
        self.canvas.mpl_connect("figure_leave_event", self._leave)
        self.canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for widget in (self.canvas, self.dialog):
            shortcut = QShortcut(QKeySequence(QKeySequence.StandardKey.Undo), widget)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(self._shortcut_undo)
            cancel = QShortcut(QKeySequence(Qt.Key.Key_Escape), widget)
            cancel.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            cancel.setEnabled(False)
            cancel.activated.connect(self._cancel_matching)
            self._cancel_shortcuts.append(cancel)

    @property
    def enabled(self):
        return self.mode is not None

    def deactivate(self, _result=None):
        if self.mode is not None:
            self.actions[self.mode].setChecked(False)

    def _toggle(self, mode, checked):
        if not checked:
            if self.mode == mode:
                self._finish_drag()
                self._cancel_matching()
                self.mode = None
                self._highlight(None)
                self.canvas.draw_idle()
                self.dialog.hide()
            return

        previous = self.mode
        if previous is not None:
            self._finish_drag()
            self._cancel_matching()
            with QSignalBlocker(self.actions[previous]):
                self.actions[previous].setChecked(False)
        elif self.toolbar.mode.name == "PAN":
            self.toolbar.pan()
        elif self.toolbar.mode.name == "ZOOM":
            self.toolbar.zoom()
        self.mode = mode
        self.dialog.set_mode(mode)
        if previous is None:
            self.sync()
            self.dialog.show()
            self.canvas.draw_idle()

    def _shortcut_undo(self):
        if self.matching:
            return
        if self.enabled and not isinstance(self.dialog.focusWidget(), QLineEdit):
            self.undo()
        elif self.enabled and self.canvas.hasFocus():
            self.undo()

    def _key(self, line):
        return next((key for key, artist in self.viewer.plotted_lines.items() if artist is line), None)

    def sync(self):
        """Prune state and history for curves that have left the plot."""
        live = set(self.viewer.plotted_lines.values())
        for mapping in (self._adjustments, self._anchors, self._offsets):
            for line in mapping.keys() - live:
                del mapping[line]
        self._history = [remaining for operation in self._history
                         if (remaining := {line: old for line, old in operation.items() if line in live})]
        if self.drag is not None and self.drag.line not in live:
            self.drag = None
        if self.active not in live:
            self.active = None
        if self._hover not in live:
            self._highlight(None)
        if self.matching and not self._can_match():
            self._cancel_matching()
        if self.enabled:
            self._sync_dialog()

    def has_energy_shift(self, line):
        return self.adjustment(line)[2] != 0.0

    def adjustment(self, line):
        return self._adjustments.get(line, DEFAULT_ADJUSTMENT)

    def _original(self, line):
        key = self._key(line)
        if key is None:
            return None
        return self.viewer.original_line_data.get(key)

    def _values(self, line, original, adjustment, offset):
        x, y = original
        energy = displayed_energy(x, adjustment[2])
        if energy is None:
            return None
        anchor = 0.0
        if adjustment[0] != 1.0:
            if line not in self._anchors:
                self._anchors[line] = baseline_anchor(y)
            anchor = self._anchors[line]
        intensity = displayed_intensity(y, anchor, adjustment[:2], offset)
        return (energy, intensity) if intensity is not None else None

    def apply_waterfall(self, offsets):
        """Rebuild the display from transferred data and current visual parameters."""
        self.sync()
        self._offsets.clear()
        for key, line in self.viewer.plotted_lines.items():
            arrays = self.viewer.original_line_data.get(key)
            if arrays is None:
                continue
            offset = offsets.get(key, 0.0)
            adjustment = self.adjustment(line)
            values = self._values(line, arrays, adjustment, offset)
            if values is None:
                offset = 0.0
                values = self._values(line, arrays, adjustment, offset)
            if values is not None:
                self._offsets[line] = offset
                line.set_data(*values)

    def _sync_dialog(self):
        name = None
        if (key := self._key(self.active)) is not None:
            name = self.viewer.custom_labels.get(key)
            if not name or name == "<select curve name>":
                row = self.viewer.plotted_list
                for index in range(row.count()):
                    item = row.item(index)
                    if item.data(Qt.ItemDataRole.UserRole) == key:
                        widget = row.itemWidget(item)
                        name = widget.label.text() if widget else item.text()
                        break
                name = name or self.active.get_label()
        self.dialog.set_curve(name, *self.adjustment(self.active), editable=not self.matching)
        self.dialog.undo.setEnabled(bool(self._history) and not self.matching)
        self.dialog.reset_all.setEnabled(bool(self._adjustments) and not self.matching)
        self.dialog.match.setEnabled(self.matching or self._can_match())

    def _can_match(self):
        return (self.active is not None and self.active.get_visible()
                and any(line is not self.active and line.get_visible()
                        for line in self.viewer.plotted_lines.values()))

    def _toggle_matching(self):
        if self.matching:
            self._cancel_matching()
        elif self._can_match():
            self._finish_drag()
            self.matching = True
            self._previous_cursor = self.canvas.cursor()
            self.canvas.setCursor(Qt.CursorShape.CrossCursor)
            for shortcut in self._cancel_shortcuts:
                shortcut.setEnabled(True)
            self._highlight(None)
            self.dialog.set_mode(self.mode, matching=True)
            self._sync_dialog()

    def _cancel_matching(self):
        if not self.matching:
            return
        self.matching = False
        self.canvas.setCursor(self._previous_cursor)
        self._previous_cursor = None
        for shortcut in self._cancel_shortcuts:
            shortcut.setEnabled(False)
        self._highlight(None)
        self.dialog.set_mode(self.mode)
        self._sync_dialog()

    def _match_to(self, target):
        source_data = self._original(self.active)
        target_data = self._original(target)
        if source_data is None or target_data is None:
            self.dialog.show_input_error("Original intensity data are unavailable for one of the curves.")
            return
        try:
            scale = intensity_match_factor(
                (self.active.get_xdata(), source_data[1]), (target.get_xdata(), target_data[1]),
                self.viewer.plotted_ax.get_xlim(), self.adjustment(target)[0],
            )
            _, displacement, shift = self.adjustment(self.active)
            if not self._apply({self.active: (scale, displacement, shift)}):
                raise ValueError("Matching would produce non-finite displayed intensities.")
        except ValueError as exc:
            self.dialog.show_input_error(str(exc))
            return
        self._cancel_matching()

    def _apply(self, changes, *, record=True, finish=True, restoring=False):
        before = {}
        values = {}
        omitted_offsets = set()
        for line, adjustment in changes.items():
            old = self.adjustment(line)
            if adjustment == old:
                continue
            original = self._original(line)
            if original is None:
                continue
            transformed = self._values(line, original, adjustment, self._offsets.get(line, 0.0))
            if transformed is None and restoring:
                transformed = self._values(line, original, adjustment, 0.0)
                omitted_offsets.add(line)
            if transformed is None:
                return False
            before[line] = old
            values[line] = transformed
        for line, transformed in values.items():
            if line in omitted_offsets:
                self._offsets[line] = 0.0
            if changes[line] == DEFAULT_ADJUSTMENT:
                self._adjustments.pop(line, None)
            else:
                self._adjustments[line] = changes[line]
            line.set_data(*transformed)
        if any(old[2] != changes[line][2] for line, old in before.items()):
            self.viewer.refresh_plotted_legend_shifts()
        if record and before:
            self._history.append(before)
        if finish and before:
            self.viewer.rescale_plotted_axes(home_only=True)
        self._sync_dialog()
        if before:
            self.canvas.draw_idle()
        return True

    def _apply_fields(self):
        self._finish_drag()
        if self.active is None:
            return
        try:
            values = tuple(float(field.text()) for field in (
                self.dialog.scale, self.dialog.displacement, self.dialog.energy_shift,
            ))
        except ValueError:
            self.dialog.show_input_error("Enter a positive scaling factor and finite displacement and energy shift values.")
            return
        if not self._apply({self.active: values}):
            self.dialog.show_input_error("Use a positive finite scaling factor and adjustments that keep the displayed values finite.")

    def undo(self):
        self._finish_drag()
        self.sync()
        if self._history and self._apply(self._history[-1], record=False, restoring=True):
            self._history.pop()
            self._sync_dialog()
        elif self._history:
            self.dialog.show_input_error("This adjustment exceeds the display range at the current waterfall spacing.")

    def reset_curve(self):
        self._finish_drag()
        if self.active is not None:
            self._apply({self.active: DEFAULT_ADJUSTMENT}, restoring=True)

    def reset_all(self):
        self._finish_drag()
        self._apply(dict.fromkeys(self._adjustments, DEFAULT_ADJUSTMENT), restoring=True)

    def _over_plot(self, event):
        ax = self.viewer.plotted_ax
        overlays = (ax.get_legend(), getattr(self.viewer, "plotted_annotation", None))
        return event.inaxes is ax and not any(
            overlay is not None and overlay.get_visible() and overlay.contains(event)[0]
            for overlay in overlays
        )

    def _pick(self, event):
        if not self._over_plot(event):
            return None
        tolerance = (6 * self.canvas.device_pixel_ratio) ** 2
        mouse = np.array([event.x, event.y])
        candidates = sorted(self.viewer.plotted_lines.values(), key=lambda line: line.get_zorder())
        closest = None
        for line in reversed(candidates):
            if line.get_visible() and (not self.matching or line is not self.active):
                distance = _distance_to_curve(line, mouse)
                if distance < tolerance:
                    closest, tolerance = line, distance
        return closest

    def _highlighted_curves(self):
        if self.enabled:
            if self._hover is not None and self._hover is not self.active and self._hover.get_visible():
                yield self._hover, 1.0
            if self.active is not None and self.active.get_visible():
                yield self.active, 2.0

    def _highlight(self, line):
        if self._hover is not line:
            self._hover = line
            self._draw_highlights()

    def _draw_highlights(self):
        ax = self.viewer.plotted_ax
        if self._highlight_artist not in ax.artists and any(self._highlighted_curves()):
            ax.add_artist(self._highlight_artist)
        self.canvas.draw_idle()

    def _press(self, event):
        if not self.enabled or self.drag is not None or event.button not in (MouseButton.LEFT, MouseButton.RIGHT):
            return
        if self.matching:
            if event.button == MouseButton.LEFT and (target := self._pick(event)) is not None:
                self._match_to(target)
            return
        if self.mode == "horizontal" and event.button != MouseButton.LEFT:
            return
        if not self._over_plot(event):
            return
        self.canvas.setFocus()
        line = self._pick(event)
        self.active = line
        self._highlight(None)
        self._sync_dialog()
        self._draw_highlights()
        if line is None:
            return
        transform = self.viewer.plotted_ax.transData.inverted().frozen()
        self.drag = _Drag(line, event.button, event.y, tuple(transform.transform((event.x, event.y))),
                          self.adjustment(line), transform)

    def _move(self, event):
        if not self.enabled:
            return
        if self.drag is None:
            self._highlight(self._pick(event))
            return
        drag = self.drag
        if event.y is None or event.x is None:
            return
        scale, displacement, shift = drag.initial
        if self.mode == "horizontal":
            shift += drag.transform.transform((event.x, event.y))[0] - drag.data_position[0]
        elif drag.button == MouseButton.LEFT:
            displacement += drag.transform.transform((event.x, event.y))[1] - drag.data_position[1]
        else:
            try:
                scale *= 2.0 ** ((event.y - drag.start_y) / (100 * self.canvas.device_pixel_ratio))
            except OverflowError:
                return
        self._apply({drag.line: (scale, displacement, shift)}, record=False, finish=False)

    def _finish_drag(self):
        drag, self.drag = self.drag, None
        if drag and self._key(drag.line) is not None and self.adjustment(drag.line) != drag.initial:
            self._history.append({drag.line: drag.initial})
            self.viewer.rescale_plotted_axes(home_only=True)
            self._sync_dialog()

    def _release(self, event):
        if self.drag is not None and event.button == self.drag.button:
            self._move(event)
            self._finish_drag()
            self._highlight(self._pick(event))

    def _leave(self, _event):
        if self.drag is None:
            self._highlight(None)
