from unittest.mock import patch
from hashlib import sha256
from pathlib import Path

import h5py
import numpy as np
import pytest

from maxiv_exact.data import lookup_energy
from maxiv_exact.processing import subtract_spectra


def test_subtraction_uses_only_overlap_and_preserves_descending_grid_and_negatives():
    sample = (np.array([405., 404., 403., 402., 401., 400.]), np.arange(6.))
    reference = (np.array([404.5, 402.5, 400.5]), np.array([6., 4., 2.]))
    x, y = subtract_spectra(sample, reference, 1.25)
    np.testing.assert_array_equal(x, [404., 403., 402., 401.])
    np.testing.assert_allclose(y, [-5.875, -3.625, -1.375, 0.875])
    np.testing.assert_array_equal(sample[1], np.arange(6.))
    with pytest.raises(ValueError, match="overlap"):
        subtract_spectra(sample, ([404.9, 406.], [1., 2.]), 1)
    with pytest.raises(ValueError, match="strictly"):
        subtract_spectra(sample, ([401., 401., 402.], [1., 2., 3.]), 1)


@pytest.mark.parametrize("decision", ["accept", "cancel", "no overlap", "single"])
def test_plotted_csv_aligns_only_on_confirmation(tmp_path, decision):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from matplotlib.lines import Line2D
    from PyQt6.QtWidgets import QMessageBox

    from maxiv_exact.export import ExportMixin

    first_x = [405., 404., 403., 402., 401., 400.]
    other_x = [400.5, 402.5, 404.5] if decision != "no overlap" else [410., 411., 412.]
    lines = {
        "first": Line2D(first_x, [5., 4., 3., 2., 1., 0.]),
        "other": Line2D(other_x, [2., 4., 6.], visible=decision != "single"),
    }
    filename = tmp_path / "combined.csv"
    plotted = SimpleNamespace(
        plotted_lines=lines,
        custom_labels={"first": "Sample", "other": "Reference"},
        _csv_save_dialog=Mock(return_value=str(filename)),
    )
    answer = QMessageBox.StandardButton.Ok if decision == "accept" else QMessageBox.StandardButton.Cancel
    with (patch.object(QMessageBox, "question", return_value=answer) as question,
          patch.object(QMessageBox, "warning") as warning):
        ExportMixin.export_ascii_plotted(plotted)

    assert question.call_count == (1 if decision in ("accept", "cancel") else 0)
    assert warning.call_count == (1 if decision == "no overlap" else 0)
    np.testing.assert_array_equal(lines["first"].get_xdata(), first_x)
    np.testing.assert_array_equal(lines["other"].get_xdata(), other_x)
    if decision in ("cancel", "no overlap"):
        plotted._csv_save_dialog.assert_not_called()
        assert not filename.exists()
    elif decision == "accept":
        assert filename.read_text().splitlines()[0] == "Energy (eV),Sample,Reference"
        np.testing.assert_array_equal(
            np.loadtxt(filename, delimiter=",", skiprows=1),
            [[404., 4., 5.5], [403., 3., 4.5], [402., 2., 3.5], [401., 1., 2.5]],
        )
    else:
        np.testing.assert_array_equal(np.loadtxt(filename, delimiter=",", skiprows=1)[:, 0], first_x)


@pytest.mark.parametrize("group_bg", [False, True])
def test_pass_transfers_multiple_displayed_spectra_on_their_own_grids(viewer, tmp_path, group_bg):
    from PyQt6.QtWidgets import QMessageBox

    path = str(tmp_path / "spectra.h5")
    y = np.linspace(1., 2., 101) + np.r_[np.zeros(35), np.ones(66)]
    reference = "spectra/Ni/000001"
    measurements = ["entry1/measurement", "entry2/measurement", "entry3/measurement"]
    with h5py.File(path, "w") as file:
        for index, parent in enumerate([*measurements, reference]):
            group = file.create_group(parent)
            group["x"] = np.linspace(840. + index / 10, 860., y.size)
            group["y"] = y + index / 10
            group["i0"] = np.ones_like(y)
            key = f"{path}##{parent}/y"
            viewer.plot_data[key] = group["y"][:]
            viewer.raw_visibility[key] = group_bg if parent == measurements[-1] else True
        file[reference].attrs.update(x_units="eV", label="Ni literature standard")
    viewer.update_plot_raw()
    viewer.data_tabs.setCurrentIndex(1)
    if group_bg:
        viewer.combo_bg.setCurrentText("Auto")
        viewer.chk_group_bg.setChecked(True)
        assert viewer.chk_show_without_bg.isChecked()
    viewer.update_plot_processed()
    expected = {key: tuple(np.asarray(values).copy() for values in line.get_data())
                for key, line in viewer._drawn_spectra().items()}
    assert len(expected) == (4 if group_bg else 3)
    assert viewer.pass_button.isEnabled()
    viewer.pass_button.click()
    assert viewer.data_tabs.currentIndex() == 2
    assert set(viewer.plotted_lines) == expected.keys()
    for key, (x_values, y_values) in expected.items():
        passed_x, passed_y = viewer.original_line_data[key]
        np.testing.assert_array_equal(passed_x, x_values)
        np.testing.assert_array_equal(passed_y, y_values)
        assert viewer.plotted_metadata[key]["post_normalization"] == ("Area" if group_bg else "None")
    reference_key = f"{path}##{reference}/y"
    assert viewer.plotted_metadata[reference_key]["reference_title"] == "Ni literature standard"

    viewer.data_tabs.setCurrentIndex(1)
    with patch.object(QMessageBox, "warning"):
        viewer.pass_button.click()
    assert viewer.plotted_list.count() == len(expected)

    for key in viewer.plot_data:
        viewer.raw_visibility[key] = False
    viewer.raw_visibility[f"{path}##stale/measurement/y"] = True
    viewer.update_plot_processed()
    assert not viewer.pass_button.isEnabled()


@pytest.fixture
def viewer(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from maxiv_exact.ui import HDF5Viewer
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    window = HDF5Viewer()
    yield window
    window.close()
    app.processEvents()


def test_live_calibration_is_independent_and_absolute(viewer, tmp_path):
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtTest import QTest

    path = str(tmp_path / "sample.h5")
    parent = "entry1/measurement"
    a, b = (f"{path}##{parent}/{channel}" for channel in ("tey", "pfy"))
    original = np.linspace(397., 407., 21)
    signal = np.linspace(0., 10., original.size)
    viewer.energy_cache[f"{path}::{parent}"] = (original, True)
    viewer.plot_data.update({a: signal, b: signal + 1})
    viewer.raw_visibility.update({a: True, b: True})
    viewer.update_plot_processed()
    limits = viewer.proc_ax.get_xlim()

    def edit(initial, first, second, accept):
        def interact():
            dialog = viewer._spectra_preview_dialog
            try:
                spin = dialog._inputs[a]
                assert spin.singleStep() == 0.05
                assert spin.value() == initial
                spin.lineEdit().selectAll()
                QTest.keyClicks(spin.lineEdit(), str(first).replace(".", spin.locale().decimalPoint()))
                QTest.keyClick(spin, Qt.Key.Key_Return)
                assert dialog.isVisible()
                assert spin.value() == first
                dialog._inputs[b].setValue(second)
                np.testing.assert_allclose(viewer._get_drawn_processed_xy(a)[0], original + first)
                np.testing.assert_allclose(viewer._get_drawn_processed_xy(b)[0], original + second)
                np.testing.assert_array_equal(viewer._get_drawn_processed_xy(a)[1], signal)
                assert viewer.proc_ax.get_xlim() == limits
            except BaseException as error:
                failures.append(error)
                dialog.reject()
            else:
                dialog.accept() if accept else dialog.reject()

        failures = []
        QTimer.singleShot(0, interact)
        viewer.open_energy_calibration_dialog()
        if failures:
            raise failures[0]

    edit(0, 0.153, -0.07, True)
    edit(0.153, 0.2, -0.8, False)
    assert viewer._energy_shifts == {a: 0.153, b: -0.07}
    edit(0.153, 0.2, 0, True)
    np.testing.assert_allclose(viewer._get_drawn_processed_xy(a)[0], original + 0.2)
    np.testing.assert_array_equal(viewer._get_drawn_processed_xy(b)[0], original)
    np.testing.assert_array_equal(lookup_energy(viewer, path, parent, len(original)), original)

    viewer.raw_visibility[b] = False
    viewer.update_plot_processed()
    assert list(viewer._drawn_spectra()) == [a]
    np.testing.assert_allclose(viewer.prepare_arrays_for_export()["x"], original + 0.2)
    assert viewer.sum_spectra_action.isEnabled()
    assert not viewer.subtract_spectra_action.isEnabled()
    from PyQt6.QtWidgets import QDialog
    from maxiv_exact.widgets.curve_summation_dialog import CurveSummationDialog

    with patch.object(CurveSummationDialog, "exec", return_value=QDialog.DialogCode.Accepted), \
         patch.object(CurveSummationDialog, "get_groups", return_value=[{"keys": [a], "name": "Test sum"}]):
        viewer.sum_spectra_action.trigger()
    sum_key, = viewer._summed_curve_sources
    assert viewer._summed_curve_sources[sum_key] == [a]
    assert list(viewer._drawn_spectra()) == [sum_key]
    np.testing.assert_allclose(viewer._get_drawn_processed_xy(sum_key)[0], original + 0.2)
    from PyQt6.QtWidgets import QTreeWidgetItemIterator

    sample = {"name": "Sample"}
    reference = {"name": "Reference"}
    viewer._add_difference_snapshot(original, signal - 1, sample, reference, "Single", 1.0)
    diff_key, = viewer._difference_sources
    viewer.raw_visibility[a] = True
    viewer.data_tabs.setCurrentIndex(1)
    viewer.data_tabs.setCurrentIndex(0)
    raw_line, = viewer.raw_ax.get_lines()
    assert raw_line.dataset_key == a
    assert viewer.raw_ax.get_xlabel() == "Photon energy (eV)"
    np.testing.assert_array_equal(raw_line.get_xdata(), original)
    rows = QTreeWidgetItemIterator(viewer.raw_tree)
    while rows.value():
        assert rows.value().data(0, Qt.ItemDataRole.UserRole) not in {sum_key, diff_key}
        rows += 1
    viewer.data_tabs.setCurrentIndex(1)
    assert set(viewer._drawn_spectra()) == {a, sum_key, diff_key}
    np.testing.assert_allclose(viewer._get_drawn_processed_xy(a)[0], original + 0.2)


def test_group_bg_series_and_i0_difference_use_actual_plot_and_snapshot(viewer, tmp_path):
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

    path = str(tmp_path / "scans.h5")
    x = np.linspace(520., 550., 301)
    keys = []
    with h5py.File(path, "w") as file:
        for i in range(4):
            parent = f"entry{i}/measurement"
            monitor = np.linspace(1., 2., x.size)
            signal = monitor * (1. + .01 * (x - 520) + (x > 530) + np.exp(-((x - 535 - i) / 2)**2))
            file[f"{parent}/i0"] = monitor
            file[f"{parent}/energy"] = x
            key = f"{path}##{parent}/signal"
            keys.append(key)
            viewer.plot_data[key] = signal
            viewer.raw_visibility[key] = i < 3
    viewer.combo_norm.addItem("i0")
    viewer.combo_norm.setCurrentText("i0")
    viewer.chk_normalize.setChecked(True)
    viewer._energy_shifts[keys[1]] = 0.15
    viewer.update_plot_processed()

    def run_dialog(*, group_bg, series, create):
        failures = []
        before = dict(viewer._drawn_spectra())
        assert list(before) == keys[:3]
        expected = {}

        def interact():
            dialog = viewer._spectra_preview_dialog
            try:
                assert list(dialog.spectra) == keys[:3]
                assert dialog.reference.currentData() == keys[0]
                assert dialog.multiplier.value() == 1
                assert ("Group BG" if group_bg else "I₀-normalized") in dialog.layout().itemAt(0).widget().text()
                dialog.mode.setCurrentText("Series" if series else "Single")
                dialog.multiplier.setValue(1.3)
                assert len(dialog.results) == (2 if series else 1)
                assert len(dialog._preview) == len(dialog.results)
                for key, (energy, result) in dialog.results.items():
                    sx, sy = before[key].get_data()
                    rx, ry = before[keys[0]].get_data()
                    keep = (sx >= rx.min()) & (sx <= rx.max())
                    np.testing.assert_array_equal(energy, sx[keep])
                    np.testing.assert_allclose(result, sy[keep] - 1.3 * np.interp(sx[keep], rx, ry))
                    expected[key] = energy, result
            except BaseException as error:
                failures.append(error)
                dialog.reject()
            else:
                dialog.accept() if create else dialog.reject()

        QTimer.singleShot(0, interact)
        viewer.open_spectrum_subtraction_dialog()
        if failures:
            raise failures[0]
        assert not any(line.get_label() == "_difference_preview" for line in viewer.proc_ax.lines)
        return expected

    run_dialog(group_bg=False, series=False, create=False)
    assert not viewer._difference_sources
    viewer.combo_bg.setCurrentText("Auto")
    viewer.chk_group_bg.setChecked(True)
    viewer.update_plot_processed()
    assert not viewer.calibrate_energy_action.isEnabled()
    assert viewer.subtract_spectra_action.isEnabled()
    expected = run_dialog(group_bg=True, series=True, create=True)
    assert len(viewer._difference_sources) == 2
    for key, origin in viewer._difference_sources.items():
        sample = origin["sample"]
        assert sample["processing"]["group_bg"]
        assert sample["processing"]["i0_applied"]
        assert origin["reference"]["key"] == keys[0]
        assert origin["multiplier"] == 1.3
        for actual, wanted in zip(viewer._get_drawn_processed_xy(key), expected[sample["key"]]):
            np.testing.assert_array_equal(actual, wanted)

    viewer.chk_group_bg.setChecked(False)
    assert viewer.calibrate_energy_action.isEnabled()
    viewer._energy_shifts[keys[1]] = -0.2
    viewer.chk_normalize.setChecked(False)
    differences = list(viewer._difference_sources)
    key = differences[0]
    origin = viewer._difference_sources[key]
    assert origin["sample"]["shift"] == 0.15
    assert len({viewer.curve_display_names[k] for k in differences}) == 2
    for other in viewer.raw_visibility:
        viewer.raw_visibility[other] = other == key
    viewer.update_plot_processed()
    with patch.object(QInputDialog, "getText", return_value=("O K-edge difference", True)):
        viewer._rename_summed_group(key, None, is_difference=True)
    assert viewer._difference_sources[key] is origin
    filename = tmp_path / "difference.csv"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(filename), "")):
        viewer.export_ascii()
    assert "O K-edge difference" in filename.read_text(encoding="utf-8").splitlines()[0]
    wanted = expected[origin["sample"]["key"]]
    np.testing.assert_array_equal(np.loadtxt(filename, delimiter=",", skiprows=1).T, wanted)
    viewer.pass_to_plotted_no_clear()
    np.testing.assert_array_equal(viewer.original_line_data[key], wanted)
    filename = tmp_path / "plotted-difference.csv"
    viewer.legend_mode_combo.setCurrentText("Entry number")
    with patch.object(viewer, "_csv_save_dialog", return_value=str(filename)):
        viewer.export_ascii_plotted()
    assert "O K-edge difference" in filename.read_text(encoding="utf-8").splitlines()[0]
    np.testing.assert_array_equal(np.loadtxt(filename, delimiter=",", skiprows=1).T, wanted)
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Ok):
        viewer._delete_summed_group(key)
    assert key not in viewer.plot_data
    assert key not in viewer._difference_sources
    assert all(source in viewer.plot_data for source in keys)


def drop_hdf5_in_raw_data(viewer, path):
    from PyQt6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PyQt6.QtGui import QDropEvent
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QMessageBox

    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    event = QDropEvent(QPointF(), Qt.DropAction.CopyAction, mime,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    with patch.object(QMessageBox, "critical", side_effect=AssertionError("HDF5 drop failed")):
        assert viewer.eventFilter(viewer.canvas_raw, event)
        assert event.isAccepted()
        for _ in range(300):
            root = viewer._tree_item_for_hdf5_path(str(path))
            if root is not None and getattr(viewer, "_hdf5_load_process", None) is None:
                break
            QTest.qWait(100)

    assert root is not None and root.text(0) == path.name
    return root


def test_raw_library_drop_and_select_y(viewer):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QTreeWidgetItemIterator

    path = Path(__file__).resolve().parents[1] / "src/maxiv_exact/library.h5"
    before = sha256(path.read_bytes()).digest()
    root = drop_hdf5_in_raw_data(viewer, path)
    compound = root
    for name in ("spectra", "O", "K", "CuO"):
        compound.setExpanded(True)
        compound = next(compound.child(i) for i in range(compound.childCount())
                        if compound.child(i).text(0) == name)
    compound.setExpanded(True)
    for i, identifier in enumerate(("000001", "000002")):
        entry = compound.child(i)
        assert entry.data(0, Qt.ItemDataRole.UserRole)[1].endswith(f"/{identifier}")
        assert entry.text(0).startswith("O K (1s) in CuO")
        assert identifier in entry.toolTip(0)
        entry.setExpanded(True)
        assert entry.child(0).text(0) == "x"
        y_item = entry.child(1)
        assert y_item.text(0) == "y"
        y_item.setCheckState(0, Qt.CheckState.Checked)
        assert entry.child(0).checkState(0) == Qt.CheckState.Unchecked
    assert viewer.raw_ax.get_xlabel() == "Photon energy (eV)"
    assert len(viewer.raw_ax.lines) == 2
    names = {}
    rows = QTreeWidgetItemIterator(viewer.raw_tree)
    while rows.value():
        item = rows.value()
        names[item.data(0, Qt.ItemDataRole.UserRole)] = item.text(0)
        rows += 1
    with h5py.File(path, "r") as file:
        for line in viewer.raw_ax.lines:
            y_path = line.dataset_key.split("##", 1)[1]
            np.testing.assert_array_equal(line.get_xdata(), file[y_path].parent["x"][:])
            np.testing.assert_array_equal(line.get_ydata(), file[y_path][:])
            assert line.get_label() == file[y_path].parent.attrs["label"]
            assert names[line.dataset_key] == line.get_label()
    viewer.data_tabs.setCurrentIndex(1)
    assert len(viewer._drawn_spectra()) == 2
    for key, line in viewer._drawn_spectra().items():
        with h5py.File(path, "r") as file:
            group = file[key.split("##", 1)[1]].parent
            np.testing.assert_array_equal(line.get_xdata(), group["x"][:])
            np.testing.assert_array_equal(line.get_ydata(), group["y"][:])
        assert line.get_label() == names[key]
    compound.child(0).child(1).setCheckState(0, Qt.CheckState.Unchecked)
    assert len(viewer.raw_ax.lines) == 1
    assert viewer.raw_ax.lines[0].dataset_key.endswith("/000002/y")
    viewer.update_plot_processed()
    key, = viewer._drawn_spectra()
    assert viewer._is_reference_spectrum(key)
    viewer.pass_to_plotted_no_clear()
    with h5py.File(path, "r") as file:
        group = file[key.split("##", 1)[1]].parent
        np.testing.assert_array_equal(viewer.original_line_data[key], [group["x"][:], group["y"][:]])
    viewer.legend_mode_combo.setCurrentText("Entry number")
    assert [entry.get_text() for entry in viewer.plotted_ax.get_legend().get_texts()] == [names[key]]
    assert sha256(path.read_bytes()).digest() == before


@pytest.mark.parametrize("accepted", [True, False])
def test_legend_name_dialog_keeps_dragged_location(viewer, accepted):
    from matplotlib.backend_bases import MouseButton, MouseEvent
    from PyQt6.QtWidgets import QApplication, QInputDialog

    viewer._add_reference_curve_to_plotted("reference", [401., 402.], [1., 3.], "Stored title")
    viewer.custom_labels["reference"] = None
    viewer.plotted_lines["reference"].set_label("<select curve name>")
    viewer.update_legend()
    ax = viewer.plotted_ax
    canvas = viewer.canvas_plotted
    legend = ax.get_legend()
    legend.set_loc((0.35, 0.45))
    canvas.draw()

    def click(event_name, x, y, button=MouseButton.LEFT):
        event = MouseEvent(event_name, canvas, x, y, button=button)
        canvas.callbacks.process(event_name, event)

    def corner():
        bounds = ax.get_legend().get_window_extent().transformed(ax.transAxes.inverted())
        return bounds.x0, bounds.y1

    expected = corner()
    text_box = legend.get_texts()[0].get_window_extent()
    x = (text_box.x0 + text_box.x1) / 2
    y = (text_box.y0 + text_box.y1) / 2

    def answer(*args, **kwargs):
        assert not legend._draggable.got_artist
        return "New name", accepted

    with patch.object(QInputDialog, "getText", side_effect=answer) as dialog:
        click("button_press_event", x, y)
        dialog.assert_not_called()
        click("button_release_event", x, y)
        QApplication.processEvents()
        dialog.assert_called_once()

    click("motion_notify_event", x + 60, y - 40, button=None)
    canvas.draw()
    np.testing.assert_allclose(corner(), expected, atol=0.01)
    assert ax.get_legend().get_texts()[0].get_text() == (
        "New name" if accepted else "<select curve name>"
    )


def test_waterfall_controls_preserve_toolbar_zoom(viewer):
    from matplotlib.backend_bases import MouseButton, MouseEvent

    viewer._add_reference_curve_to_plotted("a", [400., 405., 410.], [1., 2., 4.], "A")
    viewer._add_reference_curve_to_plotted("b", [400., 405., 410.], [0., 1., 3.], "B")
    viewer.rescale_plotted_axes()
    ax, toolbar, canvas = viewer.plotted_ax, viewer.toolbar_plotted, viewer.canvas_plotted
    full = ax.get_xlim(), ax.get_ylim()
    toolbar.zoom()
    for event_name, point in (("button_press_event", (0.2, 0.2)),
                              ("button_release_event", (0.7, 0.7))):
        x, y = ax.transAxes.transform(point)
        canvas.callbacks.process(event_name, MouseEvent(event_name, canvas, x, y, MouseButton.LEFT))
    toolbar.zoom()
    zoom = ax.get_xlim(), ax.get_ylim()
    assert zoom != full

    viewer.waterfall_checkbox.setChecked(True)
    assert ax.get_xlim() == zoom[0]
    assert ax.get_ylim() == full[1]
    viewer.waterfall_slider.setValue(40)
    assert ax.get_xlim() == zoom[0]
    assert ax.get_ylim()[1] == pytest.approx(5.6 * 1.05)
    viewer.waterfall_spin.setValue(0.5)
    assert ax.get_xlim() == zoom[0]
    assert ax.get_ylim()[1] == pytest.approx(6 * 1.05)
    assert max(viewer.plotted_lines["a"].get_ydata()) == 6
    viewer.waterfall_checkbox.setChecked(False)
    assert ax.get_xlim() == zoom[0]
    assert ax.get_ylim() == full[1]
    viewer.waterfall_checkbox.setChecked(True)

    toolbar.back()
    assert ax.get_ylim()[1] > 6
    toolbar.forward()
    assert (ax.get_xlim(), ax.get_ylim()) == zoom
    toolbar.home()
    assert ax.get_xlim() == full[0]
    assert ax.get_ylim()[1] > 6
    viewer.waterfall_checkbox.setChecked(False)
    assert (ax.get_xlim(), ax.get_ylim()) == full


def test_raw_pair_names_disambiguate_duplicate_titles(viewer, tmp_path):
    path = str(tmp_path / "pairs.h5")
    with h5py.File(path, "w") as file:
        for name in ("a", "b", "c"):
            file[f"{name}/x"] = [10, 20]
            file[f"{name}/y"] = [1, 2]
            if name != "c":
                file[name].attrs["title"] = "Reference"
    for name in ("a", "b", "c"):
        key = f"{path}##{name}/y"
        viewer.plot_data[key] = np.array([1, 2])
        viewer.raw_visibility[key] = name != "b"
    viewer.update_plot_raw()
    assert viewer._raw_pair_names == {
        f"{path}##a/y": "Reference (pairs.h5:/a)",
        f"{path}##b/y": "Reference (pairs.h5:/b)",
        f"{path}##c/y": "/c",
    }
    assert [line.get_label() for line in viewer.raw_ax.lines] == ["Reference (pairs.h5:/a)", "/c"]
    viewer.update_plot_processed()
    assert not viewer._drawn_spectra()
    assert not viewer._is_reference_spectrum(f"{path}##a/y")


def test_shared_raw_processed_curve_color(viewer, tmp_path, monkeypatch):
    from matplotlib.colors import to_hex
    from matplotlib import rcParams
    from PyQt6.QtCore import QPoint, Qt
    from PyQt6.QtGui import QColor
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication, QColorDialog, QStyle, QStyleOptionViewItem, QTreeWidgetItemIterator

    channel = "entry1/measurement/b107a_em_03_ch1"
    files = [tmp_path / name for name in ("left.h5", "right.h5")]
    x = np.linspace(400., 410., 33)
    for i, path in enumerate(files):
        with h5py.File(path, "w") as file:
            file["entry1/measurement/pcap_energy_av"] = x
            file[channel] = x + i
        assert viewer.load_hdf5_file(path) is not False
    original = [sha256(path.read_bytes()).digest() for path in files]
    keys = [f"{path}##{channel}" for path in files]
    left = []
    for path in files:
        node = viewer._tree_item_for_hdf5_path(path)
        for part in channel.split("/"):
            node.setExpanded(True)
            node = next(node.child(i) for i in range(node.childCount()) if node.child(i).text(0) == part)
        left.append(node)
        node.setCheckState(0, Qt.CheckState.Checked)

    def row(tree, key):
        rows = QTreeWidgetItemIterator(tree)
        while item := rows.value():
            if item.data(0, Qt.ItemDataRole.UserRole) == key:
                return item
            rows += 1
        pytest.fail(f"Missing curve row: {key}")

    def color(ax, key):
        return to_hex(viewer.get_line_color_for_key(key, ax))

    def swatch(tree, key):
        return row(tree, key).icon(0).pixmap(16, 16).toImage().pixelColor(8, 8).name()

    def double_click(tree, key):
        item = row(tree, key)
        tree.scrollToItem(item)
        QApplication.processEvents()
        rect = tree.visualItemRect(item)
        assert rect.isValid()
        QTest.mouseDClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(rect.left() + 64, rect.center().y()))

    chosen = iter([QColor("#145a78"), QColor(), QColor("#de7123"), QColor("#a63891"), QColor("#346a51")])
    requests = []

    def choose(initial, parent, title):
        requests.append(initial.name())
        assert parent is viewer and title == "Choose curve color"
        return next(chosen)

    monkeypatch.setattr(QColorDialog, "getColor", choose)
    viewer.show()
    QApplication.processEvents()
    raw, proc = viewer.raw_tree, viewer.proc_tree
    assert row(raw, keys[0]).text(0) == row(raw, keys[1]).text(0)
    cycle = rcParams["axes.prop_cycle"].by_key()["color"]
    assert [color(viewer.raw_ax, key) for key in keys] == [to_hex(cycle[i]) for i in range(2)]

    item = row(raw, keys[0])
    option = QStyleOptionViewItem()
    option.initFrom(raw)
    option.rect = raw.visualItemRect(item)
    option.features = QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
    checkbox = raw.style().subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, option, raw)
    assert checkbox.isValid()
    QTest.mouseDClick(raw.viewport(), Qt.MouseButton.LeftButton, pos=checkbox.center())
    QApplication.processEvents()
    assert not requests
    row(raw, keys[0]).setCheckState(0, Qt.CheckState.Checked)
    QApplication.processEvents()
    QTest.mouseDClick(raw.viewport(), Qt.MouseButton.LeftButton,
                      pos=raw.visualItemRect(row(raw, keys[0]).parent()).center())
    assert not requests
    row(raw, keys[0]).parent().setExpanded(True)

    double_click(raw, keys[0])
    assert requests == [to_hex(cycle[0])]
    assert color(viewer.raw_ax, keys[0]) == color(viewer.proc_ax, keys[0]) == "#145a78"
    assert swatch(raw, keys[0]) == swatch(proc, keys[0]) == "#145a78"
    assert color(viewer.raw_ax, keys[1]) == to_hex(cycle[1])
    viewer.data_tabs.setCurrentIndex(1)
    QApplication.processEvents()
    double_click(proc, keys[0])
    assert requests[-1] == "#145a78"
    assert color(viewer.proc_ax, keys[0]) == swatch(proc, keys[0]) == "#145a78"
    double_click(proc, keys[1])
    assert requests[-1] == to_hex(cycle[1])
    assert color(viewer.raw_ax, keys[1]) == color(viewer.proc_ax, keys[1]) == "#de7123"
    assert swatch(raw, keys[1]) == swatch(proc, keys[1]) == "#de7123"

    left[0].setCheckState(0, Qt.CheckState.Unchecked)
    viewer.update_plot_raw()
    viewer.update_plot_processed()
    assert color(viewer.proc_ax, keys[1]) == "#de7123"
    viewer.combo_bg.setCurrentIndex(viewer.combo_bg.findText("Auto"))
    viewer.chk_show_without_bg.setChecked(True)
    assert color(viewer.proc_ax, keys[1]) == "#de7123"
    viewer.combo_bg.setCurrentIndex(0)
    viewer.chk_show_without_bg.setChecked(False)
    left[0].setCheckState(0, Qt.CheckState.Checked)
    assert color(viewer.raw_ax, keys[0]) == color(viewer.proc_ax, keys[0]) == "#145a78"

    viewer.pass_to_plotted_no_clear()
    assert set(keys) <= viewer.plotted_lines.keys()
    plotted_colors = {key: viewer.plotted_lines[key].get_color() for key in keys}
    assert {to_hex(value) for value in plotted_colors.values()} == {to_hex(value) for value in cycle[:2]}
    viewer.data_tabs.setCurrentIndex(1)
    double_click(proc, keys[0])
    assert color(viewer.proc_ax, keys[0]) == "#a63891"
    assert {key: viewer.plotted_lines[key].get_color() for key in keys} == plotted_colors

    derived_key = viewer._create_summed_curve(keys, "Color test sum")
    assert derived_key is not None
    viewer.data_tabs.setCurrentIndex(1)
    viewer.update_plot_processed()
    double_click(proc, derived_key)
    viewer.update_plot_processed()
    assert swatch(proc, derived_key) == "#346a51"
    assert color(viewer.proc_ax, derived_key) == "#346a51"

    viewer.clear_button.click()
    viewer.data_tabs.setCurrentIndex(0)
    left[1].setCheckState(0, Qt.CheckState.Checked)
    assert swatch(raw, keys[1]) == color(viewer.raw_ax, keys[1]) == "#de7123"
    assert [sha256(path.read_bytes()).digest() for path in files] == original


@pytest.mark.parametrize("kind", ["hierarchical", "literature", "legacy"])
def test_direct_reference_raw_tree_and_clear(viewer, tmp_path, monkeypatch, kind):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QTreeWidgetItemIterator
    from maxiv_exact import data as data_module

    accepted = []
    monkeypatch.setattr(data_module, "accept_literature_terms", lambda _, terms: accepted.append(terms.path) or True)
    library_path = tmp_path / "references.h5"
    experimental_path = tmp_path / "ordinary.h5"
    groups = [f"spectra/{i:06d}" if kind == "legacy" else f"spectra/Cu/L2,3/CuO/{i:06d}"
              for i in (1, 2)]
    x = np.array([930.1, 931.3, 933.0])
    with h5py.File(library_path, "w") as file:
        if kind == "literature":
            file.attrs.update(library_version="2.0", database_role="curated", master_database_version="2.0")
            file["documentation/disclaimer"] = "Purpose\n\n### Acceptance statement\n\nI accept."
        else:
            file.attrs.update(library_version="1.0" if kind == "legacy" else "2.0", created_with="maxiv_exact")
        for i, group in enumerate(groups):
            record = file.create_group(group)
            record.attrs.update(label="CuO reference", element="Cu", edge="L2,3", compound="CuO", x_units="eV")
            record["x"] = x
            record["y"] = np.arange(3) + i
    ordinary = "entry1/measurement"
    with h5py.File(experimental_path, "w") as file:
        file[f"{ordinary}/pcap_energy_av"] = [400., 401., 402.]
        file[f"{ordinary}/b107a_em_03_ch1"] = [2., 3., 4.]
    original = sha256(library_path.read_bytes()).digest()
    ref_root = drop_hdf5_in_raw_data(viewer, library_path)
    ordinary_root = drop_hdf5_in_raw_data(viewer, experimental_path)

    def dataset_item(root, path):
        item = root
        current = ""
        for part in path.split("/"):
            current = f"{current}/{part}".lstrip("/")
            item.setExpanded(True)
            for i in range(item.childCount()):
                child = item.child(i)
                payload = child.data(0, Qt.ItemDataRole.UserRole)
                if isinstance(payload, tuple) and payload[1] == current:
                    item = child
                    break
            else:
                pytest.fail(f"Missing tree item {current}")
        return item

    datasets = [dataset_item(ref_root, f"{group}/y") for group in groups]
    other = dataset_item(ordinary_root, f"{ordinary}/b107a_em_03_ch1")
    key1, key2 = (f"{library_path}##{group}/y" for group in groups)
    measurement_key = f"{experimental_path}##{ordinary}/b107a_em_03_ch1"

    def right_rows():
        rows = {}
        items = QTreeWidgetItemIterator(viewer.raw_tree)
        while item := items.value():
            if key := item.data(0, Qt.ItemDataRole.UserRole):
                rows[key] = item
            items += 1
        return rows

    checked, unchecked = Qt.CheckState.Checked, Qt.CheckState.Unchecked
    datasets[0].setCheckState(0, checked)
    assert right_rows()[key1].text(0) == "CuO reference"
    viewer.clear_button.click()
    assert datasets[0].checkState(0) == unchecked
    assert not right_rows() and not viewer.raw_ax.lines

    for item in [*datasets, other]:
        item.setCheckState(0, checked)
    rows = right_rows()
    assert set(rows) == {key1, key2, measurement_key}
    for key in (key1, key2):
        assert rows[key].text(0).startswith("CuO reference (")
        assert key.split("##", 1)[1] in rows[key].toolTip(0)
        assert rows[key].checkState(0) == checked
    assert rows[key1].text(0) != rows[key2].text(0)
    lines = {line.dataset_key: line for line in viewer.raw_ax.lines}
    assert set(lines) == set(rows)
    for i, key in enumerate((key1, key2)):
        np.testing.assert_array_equal(lines[key].get_xdata(), x)
        np.testing.assert_array_equal(lines[key].get_ydata(), np.arange(3) + i)

    from PyQt6.QtCore import QPoint
    from PyQt6.QtGui import QColor
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QColorDialog
    monkeypatch.setattr(QColorDialog, "getColor", lambda *_: QColor("#205da1"))
    viewer.show()
    QApplication.processEvents()
    rect = viewer.raw_tree.visualItemRect(rows[key1])
    QTest.mouseDClick(viewer.raw_tree.viewport(), Qt.MouseButton.LeftButton,
                      pos=QPoint(rect.left() + 64, rect.center().y()))
    assert lines[key1].get_color() == "#205da1"
    assert lines[key2].get_color() != "#205da1"

    rows[key1].setCheckState(0, unchecked)
    QApplication.processEvents()
    assert datasets[0].checkState(0) == unchecked
    assert right_rows()[key1].checkState(0) == unchecked
    assert {line.dataset_key for line in viewer.raw_ax.lines} == {key2, measurement_key}
    datasets[0].setCheckState(0, checked)
    assert right_rows()[key1].checkState(0) == checked

    datasets[1].setCheckState(0, unchecked)
    assert key2 not in right_rows()
    assert key2 not in {line.dataset_key for line in viewer.raw_ax.lines}
    datasets[1].setCheckState(0, checked)
    region = right_rows()[key1].parent()
    region.setCheckState(0, unchecked)
    QApplication.processEvents()
    assert all(item.checkState(0) == unchecked for item in datasets)
    right_rows()[key2].setCheckState(0, checked)
    QApplication.processEvents()
    assert datasets[1].checkState(0) == checked
    assert {line.dataset_key for line in viewer.raw_ax.lines} == {key2, measurement_key}

    if kind == "literature":
        assert accepted == [library_path.resolve()]
        assert set(viewer.plot_data) == {measurement_key}
        assert {line.dataset_key for line in viewer.proc_ax.lines} == {measurement_key}
        assert not viewer._is_reference_spectrum(key2)
    else:
        assert not accepted
        assert set(viewer.plot_data) == {key1, key2, measurement_key}

    viewer.clear_button.click()
    QApplication.processEvents()
    assert all(item.checkState(0) == unchecked for item in [*datasets, other])
    assert not right_rows() and not viewer.raw_ax.lines and not viewer.proc_ax.lines
    assert not viewer.raw_visibility and not viewer._raw_key_sources and not viewer.plot_data
    assert not getattr(viewer, "_literature_raw_data", {}) and not viewer._raw_pair_names
    assert not viewer._raw_reference_ranges
    assert viewer.tree.topLevelItemCount() == 2

    datasets[0].setCheckState(0, checked)
    assert right_rows()[key1].text(0) == "CuO reference"
    assert [line.dataset_key for line in viewer.raw_ax.lines] == [key1]
    assert viewer.raw_ax.lines[0].get_color() == "#205da1"
    assert len(accepted) == (kind == "literature")
    assert sha256(library_path.read_bytes()).digest() == original


def test_raw_nested_library_drop_and_metadata(viewer, tmp_path):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QDialog, QPlainTextEdit, QTreeWidgetItemIterator

    file_path = tmp_path / "nested_reference.h5"
    names = {
        "spectra/Ni/L2,3/NiO/000003": "NiO | TEY | Finazzi et al. 1999",
        "spectra/O/K/NiO/000003": "NiO | TEY | O K-edge",
    }
    disclaimer = "Data usage and provenance.\n" * 60 + "End of disclaimer."
    processing = "Background subtracted and area normalized."
    citation = "Citation and acquisition metadata. " * 50 + "End of citation."
    with h5py.File(file_path, "w") as file:
        file.attrs.update(library_version="1.0", created_with="maxiv_exact")
        file["documentation/disclaimer"] = disclaimer
        file["documentation/processing_method"] = processing
        for index, (path, title) in enumerate(names.items()):
            group = file.create_group(path)
            group.attrs.update(title=title, citation=citation)
            group["x"] = np.array([849.05, 851.42, 855.18]) - index * 320
            group["y"] = [0.03, 0.4 + index, -0.02]
            group["y"].attrs["processing"] = processing
        file["instrument/status_values"] = [7, 8]
    before = sha256(file_path.read_bytes()).digest()
    root = drop_hdf5_in_raw_data(viewer, file_path)

    def find_item(*segments):
        item = root
        for name in segments:
            item.setExpanded(True)
            item = next(item.child(i) for i in range(item.childCount())
                        if item.child(i).text(0) == name)
        return item

    role = Qt.ItemDataRole.CheckStateRole
    for path in names:
        group = find_item(*path.split("/"))
        assert group.data(0, role) is None
        x_item = find_item(*path.split("/"), "x")
        y_item = find_item(*path.split("/"), "y")
        assert x_item.checkState(0) == Qt.CheckState.Unchecked
        y_item.setCheckState(0, Qt.CheckState.Checked)
        assert x_item.checkState(0) == Qt.CheckState.Unchecked

    displayed = {}
    rows = QTreeWidgetItemIterator(viewer.raw_tree)
    while rows.value():
        item = rows.value()
        displayed[item.data(0, Qt.ItemDataRole.UserRole)] = item.text(0)
        rows += 1
    assert viewer.raw_ax.get_xlabel() == "Photon energy (eV)"
    assert len(viewer.raw_ax.lines) == len(names)
    with h5py.File(file_path, "r") as file:
        for line in viewer.raw_ax.lines:
            path = line.dataset_key.split("##", 1)[1].rpartition("/")[0]
            assert line.get_label() == displayed[line.dataset_key] == names[path]
            np.testing.assert_array_equal(line.get_xdata(), file[f"{path}/x"][:])
            np.testing.assert_array_equal(line.get_ydata(), file[f"{path}/y"][:])

    viewer.data_tabs.setCurrentIndex(1)
    assert len(viewer._drawn_spectra()) == len(names)
    for key, line in viewer._drawn_spectra().items():
        path = key.split("##", 1)[1].rpartition("/")[0]
        assert line.get_label() == names[path]
        np.testing.assert_array_equal(line.get_data(), next(
            raw.get_data() for raw in viewer.raw_ax.lines if raw.dataset_key == key
        ))
    key = next(iter(viewer._drawn_spectra()))
    original_x, original_y = (array.copy() for array in viewer._get_drawn_processed_xy(key))
    viewer._energy_shifts[key] = 0.153
    viewer.update_plot_processed()
    np.testing.assert_allclose(viewer._get_drawn_processed_xy(key)[0], original_x + 0.153)
    np.testing.assert_array_equal(viewer._get_drawn_processed_xy(key)[1], original_y)

    finazzi = next(iter(names)).split("/")
    for item, expected in (
        (find_item("documentation", "disclaimer"), disclaimer),
        (find_item("documentation", "processing_method"), processing),
        (find_item(*finazzi, "Attributes", "citation"), citation),
        (find_item(*finazzi, "y", "Attributes", "processing"), processing),
    ):
        assert item.data(0, role) is None
        captured = []

        def inspect_dialog(dialog):
            captured.append(dialog.findChild(QPlainTextEdit).toPlainText())
            return QDialog.DialogCode.Accepted

        with patch.object(QDialog, "exec", inspect_dialog):
            viewer.tree.itemDoubleClicked.emit(item, 0)
        assert captured == [expected]

    find_item("instrument", "status_values").setCheckState(0, Qt.CheckState.Checked)
    standalone = next(line for line in viewer.raw_ax.lines
                      if line.dataset_key.endswith("instrument/status_values"))
    np.testing.assert_array_equal(standalone.get_xdata(), [0, 1])
    assert sha256(file_path.read_bytes()).digest() == before


def test_experimental_reference_browser_and_csv(viewer, tmp_path, monkeypatch):
    from PyQt6.QtCore import QTimer, Qt
    from PyQt6.QtWidgets import QDialog, QMessageBox, QTreeWidgetItemIterator

    from maxiv_exact.experimental_library import ExperimentalLibrary
    from maxiv_exact.reference_library import ReferenceLibrary
    from maxiv_exact.widgets.library_browser_dialog import LibraryBrowserDialog
    from maxiv_exact.widgets.library_dialog import AddToLibraryDialog

    path = tmp_path / "personal" / "library.h5"
    monkeypatch.setattr(viewer, "_get_library_path", lambda: path)
    seed = Path(__file__).resolve().parents[1] / "src/maxiv_exact/library.h5"
    checksum = sha256(seed.read_bytes()).digest()

    def respond(parent, title, *args):
        return QMessageBox.StandardButton.Yes if title == "Delete reference" else QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", respond)
    monkeypatch.setattr(QMessageBox, "information", respond)
    monkeypatch.setattr(QMessageBox, "question", respond)

    def choose_rows(rows, delete=False):
        def execute(dialog):
            def interact():
                iterator = QTreeWidgetItemIterator(dialog.experimental.tree)
                records = {}
                while item := iterator.value():
                    record = item.data(0, Qt.ItemDataRole.UserRole)
                    if record is not None:
                        records[record.group_path.rsplit("/", 1)[-1]] = item
                    iterator += 1
                pane = dialog.experimental
                assert pane.essential.text() == "Select a spectrum to view its metadata."
                assert pane.full_button.isHidden()
                assert not pane.preview.axes.axison and pane.preview.legend.isHidden()
                assert pane.preview.axes.texts[0].get_text() == "Select one or more spectra to preview."
                plotted_before = set(viewer.plotted_lines)
                for index in rows:
                    records[f"{index + 1:06}"].setSelected(True)
                if len(rows) == 1:
                    assert not pane.full_button.isHidden()
                    assert records[f"{rows[0] + 1:06}"].text(0) in pane.essential.text()
                else:
                    assert pane.essential.text() == f"{len(rows)} spectra selected"
                    assert pane.full_button.isHidden()
                assert len(pane.preview.axes.lines) == len(rows)
                assert pane.preview.axes.axison and not pane.preview.legend.isHidden()
                assert pane.preview.axes.get_xlabel() == "Photon energy (eV)"
                assert pane.preview.axes.get_ylabel() == "Intensity"
                assert set(viewer.plotted_lines) == plotted_before
                if delete:
                    dialog.btn_delete.click()
                    dialog.reject()
                else:
                    dialog.load_button.click()

            QTimer.singleShot(0, interact)
            return QDialog.exec(dialog)

        monkeypatch.setattr(LibraryBrowserDialog, "exec", execute)

    choose_rows((0, 2))
    viewer.load_reference_button.click()
    reader = ReferenceLibrary(path)
    entries = reader.entries()
    keys = list(viewer.plotted_lines)
    assert len(keys) == 2
    by_path = {entry.group_path: entry for entry in entries}
    for key in keys:
        entry = by_path[viewer.plotted_metadata[key]["reference_group_path"]]
        x, y = reader.load(entry)
        np.testing.assert_array_equal(viewer.original_line_data[key][0], x)
        np.testing.assert_array_equal(viewer.original_line_data[key][1], y)
        assert viewer.custom_labels[key] == entry.label
        meta = viewer.plotted_metadata[key]
        assert meta["reference_provenance"]["source_file"] == entry.metadata["source_file"]
        assert meta["source_file"] == str(path.resolve())

    choose_rows((0,))
    viewer.load_reference_button.click()
    duplicate_key = next(reversed(viewer.plotted_lines))
    assert duplicate_key not in keys
    viewer.on_curve_remove_requested(duplicate_key)
    key = next(k for k in keys if viewer.plotted_metadata[k]["reference_group_path"] == entries[0].group_path)
    for other in keys:
        viewer.change_curve_visibility(other, other == key)
    viewer.legend_mode_combo.setCurrentText("User-defined")
    output = tmp_path / "reference.csv"
    monkeypatch.setattr(viewer, "_csv_save_dialog", lambda *args: str(output))
    viewer.export_ascii_plotted()
    csv_data = np.loadtxt(output, delimiter=",", skiprows=1)
    np.testing.assert_allclose(csv_data[:, 0], viewer.original_line_data[key][0])

    # The included O and Cu references have separate edges. Use overlapping
    # native grids for a combined export through the same viewer.
    writer = ExperimentalLibrary(path)
    grid = viewer.original_line_data[key][0][1:-1:2] + 0.01
    viewer._add_reference_curve_to_plotted(
        "measurement", grid, np.arange(grid.size), "Sample",
        {"is_reference": False, "source_file": "measurement.h5", "source_entry": "entry9"},
    )

    def add_metadata(dialog):
        def interact():
            dialog.compound_edit.setText("Test specimen")
            dialog.resolution_edit.setText("40")
            dialog.button_box.button(dialog.button_box.StandardButton.Ok).click()

        QTimer.singleShot(0, interact)
        return QDialog.exec(dialog)

    monkeypatch.setattr(AddToLibraryDialog, "exec", add_metadata)
    viewer.on_add_to_library_requested("measurement")
    assert len(reader.entries()) == len(entries) + 1
    assert writer.check_add(reader.entries()[-1].metadata)[0]
    viewer.export_ascii_plotted()
    combined = np.loadtxt(output, delimiter=",", skiprows=1)
    assert combined.shape[1] == 3
    assert grid.min() <= combined[0, 0] <= combined[-1, 0] <= grid.max()

    choose_rows((len(entries),), delete=True)
    viewer.load_reference_button.click()
    assert len(reader.entries()) == len(entries)
    assert sha256(seed.read_bytes()).digest() == checksum


def test_literature_access_and_restrictions(viewer, tmp_path, monkeypatch):
    from PyQt6.QtCore import QSettings, QTimer, Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QLabel, QMessageBox, QPushButton, QTreeWidgetItemIterator

    from maxiv_exact.hdf5_worker import scan_file
    from maxiv_exact.literature_library import read_literature_terms
    from maxiv_exact.reference_library import ReferenceLibrary
    from maxiv_exact.widgets import library_browser_dialog as browser
    from maxiv_exact.widgets.literature_terms_dialog import LiteratureTermsDialog

    monkeypatch.delenv("EXACT_LITERATURE_LIBRARY", raising=False)
    monkeypatch.setattr(browser, "literature_library_candidates",
                        lambda path: [Path(path)] if path else [])
    path = tmp_path / "renamed-reference.h5"
    disclaimer = "### Test conditions\n\n**Exploratory use only.**\n\n### Acceptance statement\n\nI accept."
    with h5py.File(path, "w") as file:
        file.attrs.update(library_version="2.0", database_role="curated", master_database_version="2.0")
        file["documentation/disclaimer"] = disclaimer
        for index, compound in enumerate(("CuO", "CuO", "NiO"), 1):
            record = file.create_group(f"spectra/O/K/{compound}/{index:06}")
            record["x"] = [531.0 + index / 10, 532.0, 533.0]
            record["y"] = [index, 0.1, 0.5]
            record.attrs.update(element="O", edge="K", compound=compound,
                                label=f"Curated {index}", detector="TEY", x_units="eV",
                                y_units="eV^-1", doi="10.0000/example", authors="Test author", year=2020,
                                area_normalization_interval_relative_eV=[-2.2928942720250234, 4.667105727974899],
                                normalization_peak_eV=431.97956746631564, tiny_value=1.234567e-12,
                                unfamiliar_identifier="000035")

    app = QApplication.instance()
    monkeypatch.setattr(app, "_accepted_literature_terms", set(), raising=False)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(browser, "QSettings", lambda *args: settings)
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: messages.append(args[2]))
    decisions = iter((False, True, True))
    prompts = []

    def prompt(dialog):
        def interact():
            prompts.append(dialog.document.toPlainText())
            assert not dialog.checkbox.isChecked()
            assert not dialog.agree.isEnabled()
            if next(decisions):
                dialog.checkbox.click()
                assert dialog.agree.isEnabled()
                dialog.agree.click()
            else:
                dialog.reject()

        QTimer.singleShot(0, interact)
        return QDialog.exec(dialog)

    monkeypatch.setattr(LiteratureTermsDialog, "exec", prompt)
    assert scan_file(path) == {"abs_path": str(path), "literature_library": True}
    assert viewer.load_hdf5_file(path) is False
    assert viewer.tree.topLevelItemCount() == 0
    assert not viewer.hdf5_files

    invalid = tmp_path / "ordinary.h5"
    with h5py.File(invalid, "w") as file:
        file["ordinary"] = [1., 2.]
    original = browser.ReferenceLibrary(Path(__file__).resolve().parents[1] / "src/maxiv_exact/library.h5")
    dialog = browser.LibraryBrowserDialog(original, original.entries(), None, viewer)
    assert dialog.tabs.currentIndex() == 0
    dialog.tabs.setCurrentIndex(1)
    dialog.show()
    empty = dialog._literature_empty
    locate = empty.findChild(QPushButton)
    assert locate.isVisible()
    assert not dialog.literature.status.isVisible()
    assert not dialog.literature.splitter.isVisible()
    for width, height in ((640, 410), (1030, 620)):
        dialog.resize(width, height)
        QApplication.processEvents()
        labels = empty.findChildren(QLabel)
        block = labels[0].geometry().united(locate.geometry())
        center = empty.mapTo(dialog.literature, block.center())
        assert (center - dialog.literature.rect().center()).manhattanLength() <= 2
    assert not dialog._open_literature(invalid)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(path), "HDF5"))
    locate.click()
    assert not empty.isVisible()
    assert dialog.locate.isVisible()
    assert dialog.literature.splitter.isVisible()
    assert dialog.literature.splitter.count() == 3
    assert settings.value(browser._SETTINGS_KEY) == str(path.resolve())
    assert len(prompts) == 2

    tree = dialog.literature.tree
    tree.expandAll()
    dialog.show()
    iterator = QTreeWidgetItemIterator(tree)
    items = []
    while item := iterator.value():
        if item.data(0, Qt.ItemDataRole.UserRole):
            items.append(item)
        else:
            assert not item.flags() & Qt.ItemFlag.ItemIsSelectable
        iterator += 1
    assert [item.text(0) for item in items] == ["Curated 1", "Curated 2", "Curated 3"]
    assert items[0].parent().text(0) == "CuO"
    assert items[2].parent().text(0) == "K"
    pane = dialog.literature
    assert pane.essential.text() == "Select a spectrum to view its metadata."
    assert pane.full_button.isHidden()
    assert not pane.preview.axes.axison and pane.preview.legend.isHidden()
    assert pane.preview.axes.texts[0].get_text() == "Select one or more spectra to preview."
    library_checksum = sha256(path.read_bytes()).digest()
    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     tree.visualItemRect(items[0]).center())
    assert "https://doi.org/10.0000/example" in pane.essential.text()
    assert "Photon-energy range" in pane.essential.text()
    assert len(pane.preview.axes.lines) == 1
    assert pane.preview.axes.get_ylabel() == "Intensity (eV^-1)"
    assert not pane.full_button.isChecked()
    pane.full_button.click()
    properties = {label.text().replace("\u200b", ""): label.toolTip()
                  for label in pane.full.findChildren(QLabel)}
    assert "/spectra/O/K/CuO/000001" in properties
    assert "000001" in properties and "000035" in properties
    assert "Identification" in properties and "Other metadata" in properties
    assert "Relative normalization interval" in properties
    assert "-2.2928942720250234" in properties["−2.293 to 4.667 eV"]
    assert "normalization_peak_eV" in properties["431.980 eV"]
    assert "431.97956746631564" in properties["431.980 eV"]
    assert "1.2346e−12" in properties
    pane.full_button.click()
    assert pane.full.isHidden()
    pane.full_button.click()
    for index, modifier in ((1, Qt.KeyboardModifier.ControlModifier), (2, Qt.KeyboardModifier.ShiftModifier)):
        QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, modifier,
                         tree.visualItemRect(items[index]).center())
        assert pane.essential.text() == f"{index + 1} spectra selected"
        assert pane.full_button.isHidden() and pane.full.isHidden()
        assert len(pane.preview.axes.lines) == index + 1
    ax = pane.preview.axes
    assert len({line.get_color() for line in ax.lines}) == 3
    assert {line.get_label() for line in ax.lines} == {item.text(0) for item in items}
    for line, entry in zip(ax.lines, pane.selected(), strict=True):
        np.testing.assert_array_equal(line.get_data(), pane.library.load(entry))
    assert ax.get_xlim()[0] < 531.1 < 533.0 < ax.get_xlim()[1]
    assert ax.get_ylim()[0] < 0.1 < 3.0 < ax.get_ylim()[1]
    assert not viewer.plotted_lines
    assert sha256(path.read_bytes()).digest() == library_checksum
    tree.clearSelection()
    assert not ax.axison and not ax.lines and pane.preview.legend.isHidden()
    assert ax.texts[0].get_text() == "Select one or more spectra to preview."
    assert pane.essential.text() == "Select a spectrum to view its metadata."
    assert pane.full_button.isHidden() and pane.full.isHidden()
    items[2].setSelected(True)
    assert "Curated 3" in pane.essential.text()
    assert not pane.full_button.isHidden()
    for item in items[:2]:
        item.setSelected(True)
    assert len(pane.selected()) == 3
    dialog.load_button.click()
    reader, selected, literature = dialog.get_selection()
    viewer._plot_library_entries(reader, selected, literature=literature)
    for key, entry in zip(viewer.plotted_lines, selected, strict=True):
        assert viewer.custom_labels[key] == entry.label
        np.testing.assert_array_equal(viewer.original_line_data[key], reader.load(entry))

    root = drop_hdf5_in_raw_data(viewer, path)
    assert len(prompts) == 2
    group = root
    for label in ("spectra", "O", "K", "CuO", "Curated 1"):
        group.setExpanded(True)
        group = next(group.child(i) for i in range(group.childCount()) if group.child(i).text(0) == label)
    group.setExpanded(True)
    _, group_path = group.data(0, Qt.ItemDataRole.UserRole)
    assert group_path == "spectra/O/K/CuO/000001"
    assert group_path in group.toolTip(0)
    y_item = next(group.child(i) for i in range(group.childCount()) if group.child(i).text(0) == "y")
    y_item.setCheckState(0, Qt.CheckState.Checked)
    assert len(viewer.raw_ax.lines) == 1
    assert not viewer.plot_data
    viewer.pass_literature_hdf5_spectrum(str(path), group_path)
    direct_key = next(reversed(viewer.plotted_lines))
    assert viewer.plotted_metadata[direct_key]["reference_library_kind"] == "literature"
    np.testing.assert_array_equal(viewer.original_line_data[direct_key], reader.load(reader.entry_at(group_path)))
    viewer.custom_labels[direct_key] = "Renamed"
    viewer.change_curve_style(direct_key, "--", 2)
    viewer.waterfall_checkbox.setChecked(True)
    viewer.waterfall_checkbox.setChecked(False)
    viewer._warn_experimental_library = lambda: None
    viewer.on_add_to_library_requested(direct_key)
    assert "cannot be added again" in messages[-1]
    viewer.legend_mode_combo.setCurrentText("User-defined")
    output = tmp_path / "export.csv"
    monkeypatch.setattr(viewer, "_csv_save_dialog", lambda *args: str(output))
    viewer.export_ascii_plotted()
    assert not output.exists()
    assert "cannot be exported" in messages[-1]
    viewer._plot_library_entries(original, original.entries()[:1], literature=False)
    viewer.export_ascii_plotted()
    assert "excluded" in messages[-1]
    np.testing.assert_allclose(np.loadtxt(output, delimiter=",", skiprows=1).T,
                               original.load(original.entries()[0]))
    image = tmp_path / "overlay.png"
    viewer.plotted_ax.figure.savefig(image)
    assert image.stat().st_size > 0

    # A new application session requires acceptance even with a remembered path.
    app._accepted_literature_terms.clear()
    reopened = browser.LibraryBrowserDialog(original, original.entries(), None, viewer)
    reopened.tabs.setCurrentIndex(1)
    assert len(prompts) == 3
    assert reopened.terms.identity == read_literature_terms(path).identity


def test_literature_discovery_order_and_fallback(viewer, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from PyQt6.QtCore import QSettings

    from maxiv_exact import literature_library
    from maxiv_exact.widgets import library_browser_dialog as browser

    settings = QSettings(str(tmp_path / "discovery.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(browser, "QSettings", lambda *args: settings)
    configured = tmp_path / "manual.h5"
    network = tmp_path / "central.hdf5"
    root = tmp_path / "ProgramData"
    shared = root / "MAXIV-EXACT" / "literature_library.h5"
    shared.parent.mkdir(parents=True)
    monkeypatch.setenv("EXACT_LITERATURE_LIBRARY", str(network))
    monkeypatch.setenv("ProgramData", str(root))
    monkeypatch.setattr(literature_library, "sys", SimpleNamespace(platform="win32"))
    settings.setValue(browser._SETTINGS_KEY, str(configured))

    for path in (configured, network, shared):
        with h5py.File(path, "w") as file:
            file.attrs.update(library_version="2.0", database_role="curated", master_database_version="2.0")
            file["documentation/disclaimer"] = "Purpose\n\n### Acceptance statement\n\nI accept."
            group = file.create_group("spectra/Cu/K/Cu/000001")
            group["x"] = [9000., 9010.]
            group["y"] = [0., 1.]
            group.attrs["label"] = path.stem

    prompted = []
    accept = True

    def decide(_parent, terms):
        prompted.append(terms.path)
        return accept

    monkeypatch.setattr(browser, "accept_literature_terms", decide)

    def open_tab():
        dialog = browser.LibraryBrowserDialog(None, [], None, viewer)
        dialog.tabs.setCurrentIndex(1)
        return dialog

    assert open_tab().terms.path == configured.resolve()
    accept = False
    declined = open_tab()
    assert declined.tabs.currentIndex() == 0 and declined.terms is None
    assert prompted == [configured.resolve(), configured.resolve()]
    accept = True

    # Valid terms with an incompatible record should fall through before consent.
    with h5py.File(configured, "r+") as file:
        del file["spectra/Cu/K/Cu/000001/y"]
    assert open_tab().terms.path == network.resolve()
    assert settings.value(browser._SETTINGS_KEY) == str(configured)
    assert prompted[-1] == network.resolve()

    read_terms = browser.read_literature_terms

    def with_permission_error(path):
        if path == network:
            raise PermissionError("Unreadable test share")
        return read_terms(path)

    monkeypatch.setattr(browser, "read_literature_terms", with_permission_error)
    assert open_tab().terms.path == shared.resolve()

    monkeypatch.delenv("EXACT_LITERATURE_LIBRARY")
    settings.setValue(browser._SETTINGS_KEY, str(tmp_path / "missing.h5"))
    assert open_tab().terms.path == shared.resolve()
    monkeypatch.setattr(literature_library, "sys", SimpleNamespace(platform="linux"))
    unavailable = open_tab()
    assert unavailable.terms is None
    assert not unavailable._literature_empty.isHidden()
    assert unavailable.locate.isHidden()


def test_experimental_tab_rejects_literature_at_personal_path(viewer, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QDialog
    from maxiv_exact.widgets.library_browser_dialog import LibraryBrowserDialog

    path = tmp_path / "library.h5"
    with h5py.File(path, "w") as file:
        file.attrs.update(library_version="2.0", database_role="curated", master_database_version="2.0")
        group = file.create_group("spectra/Cu/K/Cu/000001")
        group["x"] = [9000., 9010.]
        group["y"] = [0., 1.]
    snapshot = path.read_bytes()
    monkeypatch.setattr(viewer, "_get_library_path", lambda: path)
    monkeypatch.setattr(viewer, "_warn_experimental_library", lambda: None)

    seen = []

    def inspect(dialog):
        assert dialog.experimental.tree.topLevelItemCount() == 0
        assert dialog.experimental.library is None
        assert not dialog.load_button.isEnabled() and not dialog.btn_delete.isEnabled()
        seen.append(dialog.experimental.status.text())
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(LibraryBrowserDialog, "exec", inspect)
    viewer.load_reference_button.click()
    assert len(seen) == 1 and "Open literature libraries from the Literature tab" in seen[0]
    assert not viewer.plotted_lines and path.read_bytes() == snapshot


def test_pca_checks_original_grid_and_excludes_literature(viewer, monkeypatch):
    from unittest.mock import Mock
    from PyQt6.QtWidgets import QMessageBox

    x = np.array([529., 530., 531.])
    y = np.array([1., 5., 3.])
    meta = {"is_reference": False, "post_normalization": "Area"}
    viewer._add_reference_curve_to_plotted("first", x, y, "First", meta)
    viewer._add_reference_curve_to_plotted("equal", x, y + 1, "Equal", meta)
    viewer._add_reference_curve_to_plotted("different", x + 1, y + 2, "Different", meta)
    viewer._add_reference_curve_to_plotted(
        "literature", x + 2, y + 3, "Literature",
        {**meta, "reference_library_kind": "literature"},
    )
    viewer.change_curve_visibility("different", False)
    decomp = Mock()
    monkeypatch.setattr(viewer, "_decomp_window", decomp, raising=False)
    info, warnings = [], []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: info.append(args[2]))
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: pytest.fail(args[2]))

    controller = viewer.curve_manipulation
    assert controller._apply({viewer.plotted_lines["equal"]: (2., 1., 1.)})
    viewer.send_plotted_to_pca()
    decomp.set_dataset.assert_called_once()
    energy, intensities, labels = decomp.set_dataset.call_args.args
    np.testing.assert_array_equal(energy, x)
    np.testing.assert_array_equal(intensities, [y, y + 1])
    assert labels == ["First", "Equal"]
    assert len(info) == 1 and "excluded" in info[0] and not warnings

    viewer.change_curve_visibility("equal", False)
    viewer.change_curve_visibility("different", True)
    assert controller._apply({viewer.plotted_lines["different"]: (1., 0., -1.)})
    np.testing.assert_array_equal(viewer.plotted_lines["different"].get_xdata(), x)
    viewer.send_plotted_to_pca()
    decomp.set_dataset.assert_called_once()
    assert len(warnings) == 1 and "different original photon-energy grids" in warnings[0]


def test_curve_manipulation_math_preserves_native_values():
    from maxiv_exact.plotting.curve_display import baseline_anchor, displayed_intensity

    original = np.array([np.nan, -2., 2., 9., np.inf])
    baseline = baseline_anchor(original)
    assert baseline == np.percentile([-2., 2., 9.], 5)
    result = displayed_intensity(original, baseline, (2., -3.), 7.)
    np.testing.assert_array_equal(result[1:4], 2 * (original[1:4] - baseline) + baseline - 3 + 7)
    assert np.isnan(result[[0, 4]]).all()
    np.testing.assert_array_equal(original, [np.nan, -2., 2., 9., np.inf])
    assert displayed_intensity(original, baseline, (float("inf"), 0.)) is None
    assert displayed_intensity(original, baseline, (1e308, 0.)) is None
    np.testing.assert_array_equal(displayed_intensity(np.ones(3), 1., (4., 1.)), [2., 2., 2.])
    np.testing.assert_array_equal(
        displayed_intensity(np.array([1., 2.], dtype=np.float32), 1., (1e40, 0.)), [1., 1e40]
    )


def test_plotted_curve_manipulation_workflow(viewer, tmp_path, monkeypatch):
    from matplotlib.backend_bases import MouseButton, MouseEvent
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QMessageBox

    controller = viewer.curve_manipulation
    canvas = viewer.canvas_plotted
    ax = viewer.plotted_ax
    x = np.array([1., 2., 3.])
    measured = np.array([20., 40., 44.])
    reference = np.array([0.02, 0.04, 0.05])
    viewer._add_reference_curve_to_plotted("measured", x, measured, "Measured", {"is_reference": False})
    viewer._add_reference_curve_to_plotted("reference", x, reference, "Reference")
    first = viewer.plotted_lines["measured"]
    second = viewer.plotted_lines["reference"]
    original_meta = {key: dict(value) for key, value in viewer.plotted_metadata.items()}
    viewer.show()
    viewer.legend_mode_combo.setCurrentText("None")
    ax.set_xlim(0, 4)
    ax.set_ylim(-50, 100)
    canvas.draw()
    limits = ax.get_xlim(), ax.get_ylim()

    def mouse(name, position, button=None):
        event = MouseEvent(name, canvas, *position, button=button)
        canvas.callbacks.process(name, event)
        return event

    def drag(button, y, pixels):
        pos = ax.transData.transform((2, y))
        start = mouse("button_press_event", pos, button)
        end = (pos[0], pos[1] + pixels * canvas.device_pixel_ratio)
        mouse("motion_notify_event", end, button)
        assert controller.drag is not None
        release = mouse("button_release_event", end, button)
        return start, release

    viewer.toolbar_plotted.pan()
    assert viewer.toolbar_plotted.mode.name == "PAN"
    controller.actions["vertical"].trigger()
    assert controller.enabled and viewer.toolbar_plotted.mode.name == "NONE"
    assert not controller.dialog.apply.isEnabled()
    linewidth = first.get_linewidth()
    mouse("motion_notify_event", ax.transData.transform((2, 40)))
    assert list(controller._highlighted_curves()) == [(first, 1.0)]
    assert first.get_linewidth() == linewidth
    mouse("motion_notify_event", ax.transData.transform((2, -40)))
    assert not list(controller._highlighted_curves())
    start, end = drag(MouseButton.LEFT, 40., 25)
    inverse = ax.transData.inverted()
    delta = inverse.transform((end.x, end.y))[1] - inverse.transform((start.x, start.y))[1]
    np.testing.assert_allclose(first.get_ydata(), measured + delta)
    assert controller.active is first and controller.dialog.curve_name.text() == "Measured"
    mouse("motion_notify_event", ax.transData.transform((2, 0.04)))
    assert list(controller._highlighted_curves()) == [(second, 1.0), (first, 2.0)]
    controller._leave(None)
    assert list(controller._highlighted_curves()) == [(first, 2.0)]
    from io import BytesIO
    from matplotlib.image import imread

    canvas.draw()
    on_screen = np.asarray(canvas.buffer_rgba()).copy()
    highlighted_export = BytesIO()
    canvas.figure.savefig(highlighted_export, format="png")
    controller.deactivate()
    canvas.draw()
    assert not np.array_equal(on_screen, np.asarray(canvas.buffer_rgba()))
    plain_export = BytesIO()
    canvas.figure.savefig(plain_export, format="png")
    highlighted_export.seek(0)
    plain_export.seek(0)
    np.testing.assert_array_equal(imread(highlighted_export), imread(plain_export))
    controller.actions["vertical"].trigger()
    drag(MouseButton.RIGHT, 40. + delta, 100)
    baseline = np.percentile(measured, 5)
    np.testing.assert_allclose(first.get_ydata(), 2 * (measured - baseline) + baseline + delta)
    assert np.isclose(float(controller.dialog.scale.text()), 2.)
    drag(MouseButton.RIGHT, 2 * (40. - baseline) + baseline + delta, -100)
    np.testing.assert_allclose(first.get_ydata(), measured + delta)
    assert (ax.get_xlim(), ax.get_ylim()) == limits

    empty = ax.transData.transform((2, -40))
    mouse("button_press_event", empty, MouseButton.LEFT)
    mouse("button_release_event", empty, MouseButton.LEFT)
    assert controller.active is None and not controller.dialog.apply.isEnabled()

    pos = ax.transData.transform((2, 0.04))
    mouse("button_press_event", pos, MouseButton.LEFT)
    mouse("button_release_event", pos, MouseButton.LEFT)
    assert controller.active is second
    controller.dialog.scale.setText("2.5e2")
    controller.dialog.displacement.setText("-2e0")
    controller.dialog.apply.click()
    assert controller.adjustment(second) == (250., -2., 0.)
    controller.dialog.scale.setText("inf")
    controller.dialog.apply.click()
    assert not controller.dialog.error.isHidden()
    assert controller.adjustment(second) == (250., -2., 0.)
    controller.dialog.scale.setFocus()
    controller.dialog.scale.selectAll()
    QTest.keyClicks(controller.dialog.scale, "3")
    QTest.keyClick(controller.dialog.scale, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert controller.dialog.scale.text() == "inf"
    assert controller.adjustment(second) == (250., -2., 0.)
    controller.dialog.undo.click()
    assert controller.adjustment(second) == (1., 0., 0.)
    controller.undo()
    assert np.isclose(controller.adjustment(first)[0], 2.)
    assert (ax.get_xlim(), ax.get_ylim()) == limits

    controller.dialog.close()
    assert not controller.enabled
    controller.actions["vertical"].trigger()
    assert controller.enabled and controller.dialog.undo.isEnabled()
    viewer.toolbar_plotted.zoom()
    assert not controller.enabled and viewer.toolbar_plotted.mode.name == "ZOOM"
    controller.actions["vertical"].trigger()
    assert controller.enabled and viewer.toolbar_plotted.mode.name == "NONE"

    viewer.waterfall_checkbox.setChecked(True)
    viewer.waterfall_spin.setValue(0.25)
    waterfall = (measured.max() - reference.min()) * 0.25
    np.testing.assert_allclose(first.get_ydata(), 2 * (measured - baseline) + baseline + delta + waterfall)
    watcher_limits = ax.get_xlim(), ax.get_ylim()
    controller.reset_all()
    np.testing.assert_allclose(first.get_ydata(), measured + waterfall)
    assert viewer.waterfall_checkbox.isChecked() and viewer.waterfall_spin.value() == 0.25
    assert (ax.get_xlim(), ax.get_ylim()) == watcher_limits
    controller.undo()
    controller.active = first
    controller.reset_curve()
    np.testing.assert_allclose(first.get_ydata(), measured + waterfall)
    controller.undo()
    viewer.waterfall_checkbox.setChecked(False)
    np.testing.assert_allclose(first.get_ydata(), 2 * (measured - baseline) + baseline + delta)
    viewer.waterfall_checkbox.setChecked(True)

    viewer._add_reference_curve_to_plotted("literature", x, reference, "Literature",
                                            {"reference_library_kind": "literature"})
    viewer.legend_mode_combo.setCurrentText("User-defined")
    displayed = [line.get_ydata().copy() for line in (first, second)]
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: messages.append(args[2]))
    for as_plotted in (True, False):
        output = tmp_path / ("plotted.csv" if as_plotted else "original.csv")
        monkeypatch.setattr(viewer, "_csv_save_dialog", lambda *args: str(output))
        viewer.export_ascii_plotted(as_plotted=as_plotted)
        assert output.read_text().splitlines()[0] == "X,Measured,Reference"
        expected = displayed if as_plotted else (measured, reference)
        np.testing.assert_array_equal(np.loadtxt(output, delimiter=",", skiprows=1).T, [x, *expected])
    assert len(messages) == 2 and all("excluded" in msg for msg in messages)
    for line, values in zip((first, second), displayed, strict=True):
        np.testing.assert_array_equal(line.get_ydata(), values)
    np.testing.assert_array_equal(viewer.original_line_data["measured"][1], measured)
    np.testing.assert_array_equal(viewer.original_line_data["reference"][1], reference)
    assert all(viewer.plotted_metadata[key] == value for key, value in original_meta.items())

    ax.set_ylim(-1, 1)
    viewer.toolbar_plotted.home()
    assert ax.get_ylim()[1] > max(first.get_ydata())
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Ok)
    viewer.on_curve_remove_requested("measured")
    viewer._add_reference_curve_to_plotted("measured", x, measured, "New measured")
    assert controller.adjustment(viewer.plotted_lines["measured"]) == (1., 0., 0.)
    controller.undo()
    assert controller.adjustment(viewer.plotted_lines["measured"]) == (1., 0., 0.)
    viewer.clear_plotted_data()
    assert controller.active is None and not controller.dialog.undo.isEnabled()


@pytest.mark.parametrize("waterfall", [False, True])
def test_loading_references_fits_existing_plotted_view(viewer, waterfall):
    from maxiv_exact.reference_library import ReferenceLibrary

    seed = Path(__file__).resolve().parents[1] / "src/maxiv_exact/library.h5"
    library = ReferenceLibrary(seed)
    viewer._add_reference_curve_to_plotted(
        "measured", [521., 522., 523.], [100., 105., 101.], "Measured", {"is_reference": False},
    )
    measured = viewer.plotted_lines["measured"]
    viewer.curve_manipulation._apply({measured: (2., 3., 0.)})
    if waterfall:
        viewer.waterfall_checkbox.setChecked(True)
        viewer.waterfall_spin.setValue(0.25)
    viewer.plotted_ax.set_xlim(521., 523.)
    viewer.plotted_ax.set_ylim(100., 115.)
    selected = library.entries()[::2]
    viewer._plot_library_entries(library, selected, literature=False)

    assert len(viewer.plotted_lines) == len(selected) + 1
    assert viewer.curve_manipulation.adjustment(measured) == (2., 3., 0.)
    xlim, ylim = viewer.plotted_ax.get_xlim(), viewer.plotted_ax.get_ylim()
    for entry, line in zip(selected, list(viewer.plotted_lines.values())[1:], strict=True):
        x, y = library.load(entry)
        np.testing.assert_array_equal(line.get_xdata(), x)
        assert xlim[0] < x.min() <= x.max() < xlim[1]
        assert ylim[0] < line.get_ydata().min() <= line.get_ydata().max() < ylim[1]
        if not waterfall:
            np.testing.assert_array_equal(line.get_ydata(), y)
    viewer.plotted_ax.set_xlim(521., 523.)
    viewer.toolbar_plotted.home()
    assert viewer.plotted_ax.get_xlim() == xlim


def test_horizontal_curve_manipulation_and_original_csv_grid(viewer, tmp_path, monkeypatch):
    from matplotlib.backend_bases import MouseButton, MouseEvent
    from PyQt6.QtWidgets import QFileDialog, QInputDialog, QLabel, QMessageBox
    from matplotlib import rc_context

    controller = viewer.curve_manipulation
    energy = np.array([529., 530., 531.])
    signal = np.array([1., 5., 3.])
    viewer._add_reference_curve_to_plotted("reference", energy, signal, "Reference")
    viewer._add_reference_curve_to_plotted("sample", energy, [11., 15., 13.], "Sample", {"is_reference": False})
    viewer._add_reference_curve_to_plotted("literature", energy, signal, "Literature",
                                            {"reference_library_kind": "literature"})
    viewer.change_curve_visibility("literature", False)
    first = viewer.plotted_lines["reference"]
    ax, canvas = viewer.plotted_ax, viewer.canvas_plotted
    def legend_labels():
        return [text.get_text() for text in ax.get_legend().get_texts()]

    legend = ax.get_legend()
    legend.set_loc((0.2, 0.6))
    legend.get_texts()[0].set_fontstyle("italic")
    ax.set_xlim(528, 532)
    ax.set_ylim(0, 20)
    canvas.draw()
    limits = ax.get_xlim(), ax.get_ylim()

    def mouse(name, position, button):
        event = MouseEvent(name, canvas, *position, button=button)
        canvas.callbacks.process(name, event)
        return event

    def click(position, button):
        mouse("button_press_event", position, button)
        mouse("button_release_event", position, button)

    controller.actions["vertical"].trigger()
    point = ax.transData.transform((530, 5))
    click(point, MouseButton.LEFT)
    controller.dialog.scale.setText("2")
    controller.dialog.displacement.setText("1")
    controller.dialog.apply.click()
    transformed = first.get_ydata().copy()
    point = ax.transData.transform((530, transformed[1]))
    controller.actions["horizontal"].trigger()
    assert controller.active is first and controller.dialog.isVisible()
    assert not controller.actions["vertical"].isChecked()
    assert controller.dialog.instructions.text().startswith("Horizontal mode")
    click(point, MouseButton.RIGHT)
    assert controller.adjustment(first) == (2., 1., 0.)

    start = mouse("button_press_event", point, MouseButton.LEFT)
    offset = np.array([40, 35])
    motion = mouse("motion_notify_event", point + offset, MouseButton.LEFT)
    expected_shift = ax.transData.inverted().transform((motion.x, motion.y))[0] - (
        ax.transData.inverted().transform((start.x, start.y))[0]
    )
    assert np.isclose(float(controller.dialog.energy_shift.text()), expected_shift)
    assert legend_labels() == [f"Reference (E-shift: {expected_shift:+.2f} eV)", "Sample"]
    assert ax.get_legend() is legend
    assert legend._loc == (0.2, 0.6) and legend.get_texts()[0].get_fontstyle() == "italic"
    mouse("button_release_event", point + offset, MouseButton.LEFT)
    np.testing.assert_array_equal(first.get_ydata(), transformed)
    np.testing.assert_allclose(first.get_xdata(), energy + expected_shift)
    assert (ax.get_xlim(), ax.get_ylim()) == limits
    assert not ax.texts

    controller.dialog.energy_shift.setText("1.2e1")
    controller.dialog.apply.click()
    assert controller.adjustment(first) == (2., 1., 12.)
    np.testing.assert_array_equal(first.get_xdata(), energy + 12)
    controller.dialog.close()
    assert not controller.enabled
    assert legend_labels() == ["Reference (E-shift: +12.00 eV)", "Sample"]
    viewer.toggle_plotted_legend(False)
    assert not ax.get_legend().get_visible()
    viewer.toggle_plotted_legend(True)
    viewer.change_curve_visibility("reference", False)
    assert legend_labels() == ["Sample"]
    viewer.change_curve_visibility("reference", True)
    viewer.change_curve_visibility("literature", True)
    assert legend_labels() == ["Reference (E-shift: +12.00 eV)", "Sample", "Literature"]
    viewer.waterfall_checkbox.setChecked(True)
    viewer.waterfall_spin.setValue(0.25)
    np.testing.assert_array_equal(first.get_xdata(), energy + 12)
    viewer.plotted_ax.set_xlim(528., 532.)
    viewer.toolbar_plotted.home()
    assert viewer.plotted_ax.get_xlim()[1] > 543.

    viewer.legend_mode_combo.setCurrentText("User-defined")
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: messages.append(args[2]))
    for as_plotted in (True, False):
        output = tmp_path / f"export-{as_plotted}.csv"

        def save_dialog(dialog):
            note = next(label for label in dialog.findChildren(QLabel)
                        if label.text() == "Visual energy shifts are not included in CSV export.")
            assert note.font().bold()
            dialog.selectFile(str(output))
            return QFileDialog.DialogCode.Accepted

        monkeypatch.setattr(QFileDialog, "exec", save_dialog)
        viewer.export_ascii_plotted(as_plotted=as_plotted)
        assert output.read_text().splitlines()[0] == "X,Reference,Sample"
        table = np.loadtxt(output, delimiter=",", skiprows=1)
        np.testing.assert_array_equal(table[:, 0], energy)
        np.testing.assert_array_equal(table[:, 1], first.get_ydata() if as_plotted else signal)
    assert len(messages) == 2 and all("excluded" in message for message in messages)

    controller.actions["horizontal"].trigger()
    viewer.toolbar_plotted.pan()
    assert not controller.enabled and not controller.actions["horizontal"].isChecked()
    controller.actions["vertical"].trigger()
    assert viewer.toolbar_plotted.mode.name == "NONE"
    controller.reset_curve()
    np.testing.assert_array_equal(first.get_xdata(), energy)
    assert legend_labels()[0] == "Reference"
    controller.undo()
    assert controller.adjustment(first) == (2., 1., 12.)
    controller.undo()
    assert np.isclose(controller.adjustment(first)[2], expected_shift)
    controller.undo()
    assert controller.adjustment(first) == (2., 1., 0.)
    controller.dialog.energy_shift.setText("-2.5e-1")
    controller.dialog.apply.click()
    controller.reset_all()
    assert controller.adjustment(first) == (1., 0., 0.)
    assert legend_labels()[0] == "Reference"
    assert viewer.waterfall_checkbox.isChecked() and viewer.waterfall_spin.value() == 0.25
    controller.undo()
    assert controller.adjustment(first) == (2., 1., -0.25)
    assert legend_labels()[0] == "Reference (E-shift: -0.25 eV)"

    sample = viewer.plotted_lines["sample"]
    assert controller._apply({sample: (1., 0., -0.001)})
    assert legend_labels()[1] == "Sample"
    assert controller._apply({sample: (1., 0., 0.45)})
    assert legend_labels()[:2] == ["Reference (E-shift: -0.25 eV)", "Sample (E-shift: +0.45 eV)"]
    assert first.get_label() == viewer.custom_labels["reference"] == "Reference"
    assert sample.get_label() == viewer.custom_labels["sample"] == "Sample"

    def rename(*args, text):
        assert text == "Sample"
        return "Reference", True  # Identical display names must still resolve by key.

    monkeypatch.setattr(QInputDialog, "getText", rename)
    current_legend = ax.get_legend()
    viewer._rename_legend_entry(current_legend, current_legend.get_texts()[1])
    assert sample.get_label() == viewer.custom_labels["sample"] == "Reference"
    assert legend_labels()[:2] == ["Reference (E-shift: -0.25 eV)", "Reference (E-shift: +0.45 eV)"]
    svg = tmp_path / "plot.svg"
    with rc_context({"svg.fonttype": "none"}):
        ax.figure.savefig(svg)
    graphic = svg.read_text(encoding="utf-8")
    assert "Reference (E-shift: -0.25 eV)" in graphic
    assert "Reference (E-shift: +0.45 eV)" in graphic
    assert "Visual energy shifts applied" not in graphic

    np.testing.assert_array_equal(viewer.original_line_data["reference"][0], energy)
    np.testing.assert_array_equal(viewer.original_line_data["reference"][1], signal)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Ok)
    viewer.on_curve_remove_requested("reference")
    assert legend_labels() == ["Reference (E-shift: +0.45 eV)", "Literature"]
    np.testing.assert_array_equal(viewer.original_line_data["sample"][0], energy)
    np.testing.assert_array_equal(viewer.original_line_data["sample"][1], [11., 15., 13.])


def test_intensity_match_factor_uses_only_finite_native_samples():
    from maxiv_exact.plotting.curve_display import intensity_match_factor

    source = (np.array([0., 1., 2., 3., 4.]), np.array([100., 1., np.nan, 3., 200.]))
    target = (np.array([1.2, 1.8, 2.8, 5.]), np.array([3., 4., 7., 600.]))
    assert intensity_match_factor(source, target, (3, 1), 2.) == 4.
    with pytest.raises(ValueError, match="two finite points"):
        intensity_match_factor(source, target, (1.1, 2.2), 1.)
    with pytest.raises(ValueError, match="positive, finite intensity range"):
        intensity_match_factor(source, (target[0], np.ones(4)), (1, 3), 1.)


def test_semi_automatic_intensity_matching(viewer):
    from matplotlib.backend_bases import MouseButton, MouseEvent
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication

    v = viewer
    x = np.array([0., 1., 2., 3.])
    y = np.array([1e-15, 2e-15, 3e-15, 9e-14])
    target_x = np.array([0., 1.3, 2.4, 4.])
    target_y = np.array([100., 4., 8., 7.])
    v._add_reference_curve_to_plotted("source", x, y, "Source", {"reference_library_kind": "literature"})
    v._add_reference_curve_to_plotted("target", target_x, target_y, "Target", {"is_reference": False})
    v._add_reference_curve_to_plotted("flat", x, [60., 60., 60., 60.], "Flat")
    source, target, flat = v.plotted_lines.values()
    c = v.curve_manipulation
    assert c._apply({source: (3., -2., 1.), target: (2., 2., -0.5)})
    v.waterfall_checkbox.setChecked(True)
    v.waterfall_spin.setValue(0.25)
    v.legend_mode_combo.setCurrentText("None")
    v.show()
    c.actions["horizontal"].trigger()
    v.plotted_ax.set_xlim(0.5, 3.5)
    v.plotted_ax.set_ylim(-5, 100)
    canvas, ax = v.canvas_plotted, v.plotted_ax
    canvas.draw()
    limits = ax.get_xlim(), ax.get_ylim()

    def mouse(name, xy, button=None):
        event = MouseEvent(name, canvas, *ax.transData.transform(xy), button=button)
        canvas.callbacks.process(name, event)

    def click(xy):
        mouse("button_press_event", xy, MouseButton.LEFT)
        mouse("button_release_event", xy, MouseButton.LEFT)

    source_point = (source.get_xdata()[1], source.get_ydata()[1])
    target_point = (target.get_xdata()[2], target.get_ydata()[2])
    click(source_point)
    assert c.active is source and c.dialog.match.isEnabled()
    source_original = c.adjustment(source)
    target_original = c.adjustment(target)
    target_display = [values.copy() for values in target.get_data()]
    offset = c._offsets[source]
    anchor = c._anchors[source]
    history_size = len(c._history)

    c.dialog.match.click()
    assert c.matching and c.dialog.match.text() == "Cancel matching"
    assert c.dialog.instructions.text() == "Click the target curve on the plot. Esc to cancel."
    assert canvas.cursor().shape() == Qt.CursorShape.CrossCursor
    mouse("motion_notify_event", target_point)
    assert list(c._highlighted_curves()) == [(target, 1.0), (source, 2.0)]
    click((3.3, 90))
    assert c.matching and c.active is source and c.drag is None
    click((flat.get_xdata()[1], flat.get_ydata()[1]))
    assert "positive, finite intensity range" in c.dialog.error.text()
    assert c.adjustment(source) == source_original and c.matching
    c.dialog.match.setFocus()
    c.dialog.activateWindow()
    QApplication.processEvents()
    QTest.keyClick(c.dialog.match, Qt.Key.Key_Escape)
    assert not c.matching and c.enabled and c.active is source
    assert canvas.cursor().shape() != Qt.CursorShape.CrossCursor
    assert len(c._history) == history_size
    c.dialog.match.click()
    c.dialog.match.click()
    assert not c.matching and c.adjustment(source) == source_original

    c.dialog.match.click()
    click(target_point)
    assert not c.matching and c.mode == "horizontal" and c.active is source
    expected = (8. - 4.) * 2. / (3e-15 - 1e-15)
    assert c.adjustment(source) == (expected, -2., 1.)
    assert float(c.dialog.scale.text()) == expected
    assert c._offsets[source] == offset and c._anchors[source] == anchor
    np.testing.assert_allclose(source.get_ydata(), expected * (y - anchor) + anchor - 2 + offset)
    assert c.adjustment(target) == target_original
    np.testing.assert_array_equal(target.get_data(), target_display)
    np.testing.assert_array_equal(v.original_line_data["source"], [x, y])
    assert (ax.get_xlim(), ax.get_ylim()) == limits
    assert len(c._history) == history_size + 1
    c.undo()
    assert c.adjustment(source) == source_original
    c.reset_curve()
    assert c.adjustment(source) == (1., 0., 0.)
    c.undo()
    assert c.adjustment(source) == source_original
    assert v.plotted_metadata["source"]["reference_library_kind"] == "literature"
