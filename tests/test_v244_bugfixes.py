from pathlib import Path


def _read(rel):
    return Path(rel).read_text(encoding="utf-8")


def test_csv_save_directory_is_session_only_and_shared_between_main_csv_exports():
    src = _read("src/maxiv_exact/export.py")
    assert 'getattr(self, "_last_csv_save_dir", "")' in src
    assert 'self._last_csv_save_dir = directory' in src
    assert 'default_dir = self._csv_save_start_dir(default_dir)' in src
    assert 'self._remember_csv_save_path(save_path)' in src
    # The remembered folder is intentionally just an instance attribute; no persistent settings.
    assert "QSettings" not in src


def test_waterfall_visual_order_matches_plotted_list_and_legend_order():
    from types import SimpleNamespace
    from unittest.mock import Mock

    import numpy as np
    from matplotlib.lines import Line2D

    from maxiv_exact.plotting.mixin_waterfall import WaterfallMixin

    # List order takes precedence over artist insertion order, with the top
    # row receiving the largest offset.
    lines = {key: Line2D([1, 2], [1, 5]) for key in ("first", "second", "third")}
    keys = ("third", "first", "second")
    items = [SimpleNamespace(data=lambda role, key=key: key) for key in keys]
    viewer = SimpleNamespace(
        waterfall_checkbox=SimpleNamespace(isChecked=lambda: True),
        waterfall_spin=SimpleNamespace(value=lambda: 0.25),
        plotted_lines=lines,
        original_line_data={key: (np.array([1, 2]), np.array([1, 5])) for key in lines},
        plotted_list=SimpleNamespace(count=lambda: len(items), item=items.__getitem__),
        curve_manipulation=Mock(), canvas_plotted=Mock(), rescale_plotted_axes=Mock(),
    )
    WaterfallMixin.recompute_waterfall_layout(viewer)
    viewer.curve_manipulation.apply_waterfall.assert_called_once_with({"third": 2., "first": 1., "second": 0.})
