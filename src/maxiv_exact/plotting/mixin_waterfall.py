"""Waterfall spacing and display updates for Plotted Data."""

import numpy as np
from PyQt6.QtCore import Qt

from ..qt_helpers import is_checked_state


class WaterfallMixin:
    def on_waterfall_toggled(self, state):
        checked = is_checked_state(state)
        self.waterfall_slider.setEnabled(checked)
        self.waterfall_spin.setEnabled(checked)
        self.recompute_waterfall_layout(preserve_view=True)

    def on_waterfall_slider_changed(self, value):
        self.waterfall_spin.blockSignals(True)
        self.waterfall_spin.setValue(value / 100.0)
        self.waterfall_spin.blockSignals(False)
        self.recompute_waterfall_layout(preserve_view=True)

    def on_waterfall_spin_changed(self, value):
        self.waterfall_slider.blockSignals(True)
        self.waterfall_slider.setValue(int(round(value * 100)))
        self.waterfall_slider.blockSignals(False)
        self.recompute_waterfall_layout(preserve_view=True)

    def recompute_waterfall_layout(self, *, preserve_view=False):
        offsets = {}
        if self.waterfall_checkbox.isChecked():
            visible = {key: line for key, line in self.plotted_lines.items() if line.get_visible()}
            ordered = []
            for row in range(self.plotted_list.count()):
                item = self.plotted_list.item(row)
                key = item.data(Qt.ItemDataRole.UserRole)
                if key in visible:
                    ordered.append(key)
            ordered.extend(key for key in visible if key not in ordered)
            # Original ranges keep waterfall spacing independent of individual adjustments.
            lows, highs = [], []
            for key in ordered:
                arrays = self.original_line_data.get(key)
                if arrays is None:
                    continue
                y = arrays[1]
                finite = y[np.isfinite(y)]
                if finite.size:
                    lows.append(float(finite.min()))
                    highs.append(float(finite.max()))
            if lows:
                extent = max(highs) - min(lows)
                if not np.isfinite(extent) or extent <= 0:
                    extent = 1.0
                step = self.waterfall_spin.value() * extent
                offsets = {key: (len(ordered) - 1 - index) * step for index, key in enumerate(ordered)}

        self.curve_manipulation.apply_waterfall(offsets)
        self.rescale_plotted_axes(preserve_view=preserve_view)
        self.canvas_plotted.draw_idle()
