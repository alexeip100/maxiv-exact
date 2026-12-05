from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRID = ROOT / "src" / "maxiv_exact" / "plotting" / "mixin_grid_axes.py"
RAW = ROOT / "src" / "maxiv_exact" / "plotting" / "mixin_raw_plot.py"


def test_rescale_updates_matplotlib_home_view():
    text = GRID.read_text(encoding="utf-8")
    assert 'toolbar = getattr(self, "toolbar_plotted", None)' in text
    assert "toolbar.update()" in text
    assert "toolbar.push_current()" in text


def test_passing_curves_refreshes_plotted_full_view():
    text = RAW.read_text(encoding="utf-8")
    # Both pass paths refresh the waterfall display, including the full-data view.
    passing = text.split("def pass_to_plotted_no_clear", 1)[1].split("    def ", 1)[0]
    assert passing.count("self.recompute_waterfall_layout()") == 2
