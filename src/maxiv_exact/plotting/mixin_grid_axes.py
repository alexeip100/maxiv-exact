"""Grid/axes helpers for the plotted canvas (Phase 2 refactor)."""

import numpy as np
from matplotlib.ticker import AutoMinorLocator


class GridAxesMixin:
    def on_grid_toggled(self, index=None):
        """Handle change of grid density from combo box.

        ``index`` is optional because the default grid setting is also applied
        programmatically during UI setup, before any Qt signal supplies an index.
        """
        try:
            self._apply_grid_mode()
        except Exception:
            pass

    def _apply_grid_mode(self, mode_text=None):
        """Apply grid mode ('None', 'Coarse', 'Fine', 'Finest') to plotted_ax.

        'Coarse' reproduces the original checkbox behavior (major-grid only).
        'Fine' uses 1 minor division (2× finer), 'Finest' uses 5 divisions
        (~5× finer). Minor grid lines are shown less prominently than major
        grid lines."""
        ax = getattr(self, 'plotted_ax', None)
        if ax is None:
            return

# Determine mode from combo if not provided
        if mode_text is None:
            try:
                combo = getattr(self, 'grid_mode_combo', None)
                if combo is not None:
                    mode_text = combo.currentText()
            except Exception:
                mode_text = None
        if not mode_text:
            mode_text = 'None'
        mode = str(mode_text).strip().lower()

# Start from a clean grid state
        try:
            ax.grid(False, which='both')
        except Exception:
            pass

        if mode == 'none':
# No grid at all, turn off minor ticks too
            try:
                ax.minorticks_off()
            except Exception:
                pass
        else:
# Always show major grid lines for any non-'None' mode, as solid lines
            try:
                ax.grid(True, which='major', linestyle='-')
            except Exception:
                pass

# 'Coarse' -> only major grid (no extra minor divisions)
            if mode == 'coarse':
                try:
                    ax.minorticks_off()
                except Exception:
                    pass
            else:
# 'Fine' and 'Finest' -> add minor grid with more divisions, / drawn as softer dashed lines between the major grid lines.
                n = 2 if mode == 'fine' else 5
                try:
                    ax.minorticks_on()
                    ax.xaxis.set_minor_locator(AutoMinorLocator(n))
                    ax.yaxis.set_minor_locator(AutoMinorLocator(n))
# Minor grid only; keep major grid style unchanged
                    ax.grid(True, which='minor', linestyle='--', linewidth=0.5, alpha=0.6)
                except Exception:
                    pass

# Redraw canvas if available
        try:
            if hasattr(self, 'canvas_plotted'):
                self.canvas_plotted.draw()
        except Exception:
            pass

    def rescale_plotted_axes(self, *, preserve_view=False, home_only=False):
        ranges = [[], []]
        for line in self.plotted_lines.values():
            if line.get_visible():
                for ranges_for_axis, values in zip(ranges, line.get_data(), strict=True):
                    values = np.asarray(values)
                    values = values[np.isfinite(values)]
                    if values.size:
                        ranges_for_axis.append((float(values.min()), float(values.max())))

        def padded_limits(bounds):
            low = min(pair[0] for pair in bounds)
            high = max(pair[1] for pair in bounds)
            margin = high * 0.05 - low * 0.05 if high != low else max(1.0, abs(high) * 0.05)
            limit = np.finfo(float).max
            return max(-limit, low - margin), min(limit, high + margin)

        if all(ranges):
            xlim, ylim = map(padded_limits, ranges)
            ax = self.plotted_ax
            toolbar = getattr(self, "toolbar_plotted", None)
            stack = getattr(toolbar, "_nav_stack", None)
            if home_only:
                if toolbar is not None:
                    if not stack:
                        toolbar.push_current()
                    home = stack[0].get(ax)
                    if home is not None:
                        home[0].update(xlim=xlim, ylim=ylim)
                return
            home = stack[0].get(ax) if preserve_view and stack else None
            if home is not None:
                # Home and the full-view history entries share this view.
                home_view, _positions = home
                was_full_energy_range = ax.get_xlim() == home_view["xlim"]
                home_view.update(xlim=xlim, ylim=ylim)
                if was_full_energy_range:
                    ax.set_xlim(xlim)
                ax.set_ylim(ylim)
                self.canvas_plotted.draw_idle()
                return
            ax.set_xlim(xlim)
            ax.set_ylim(ylim)
# Re-apply grid mode after rescaling axes
            try:
                self._apply_grid_mode()
            except Exception:
                pass
            self.canvas_plotted_fig.tight_layout()
            # Keep Matplotlib's Home/"Reset original view" target in sync
            # with the current full-data limits. Otherwise the toolbar may
            # restore a stale range from a previously plotted energy region.
            try:
                if toolbar is not None:
                    toolbar.update()
                    toolbar.push_current()
            except Exception:
                pass
            self.canvas_plotted.draw()
