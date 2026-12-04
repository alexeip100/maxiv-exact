"""Display spectrum properties without changing HDF5 metadata."""

import re
from html import escape

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QFrame, QGridLayout, QLabel, QSizePolicy, QWidget

from ..hdf5_metadata import format_hdf5_value


_SECTIONS = (
    ("Identification", "label element edge compound formula sample sample_type sample_phase "
     "sample_coordination spectrum_type electronic_environment electronic_structure spin_state "
     "formal_oxidation_state oxidation_state_basis phase_purity_evidence", ()),
    ("Experimental conditions", "detector detection_mode beamline resolution resolution_meV energy_resolution "
     "polarization temperature_K retardation_voltage_V", ("measurement_", "sample_preparation")),
    ("Publication", "title paper_title publication_title authors journal year volume issue pages doi "
     "article_number article_url source_url figure panel", ("publication_", "figure_publication_")),
    ("Energy calibration", "absolute_energy_uncertainty photon_energy_calibration x_axis_calibration "
     "experimental_energy_calibration published_energy_reference x_units energy_alignment_applied",
     ("proposed_energy_", "reported_energy_", "measured_", "reported_L", "figure_energy_", "figure_axis_")),
    ("Data processing", "y_units original_y_units published_intensity post_normalization "
     "incident_flux_normalization published_processing source_processing", (
         "area_", "background_", "normalization_", "prior_background_", "spectral_marker_",
     )),
    ("Digitization", "extraction_method curve_identification review_overlay", ("digitization_",)),
    ("Provenance", "created provenance storage_key license include_in_curated data_origin original_data_note "
     "quality_assessment validation_status beamline_archive_url", (
         "source_", "original_digitization_", "original_numeric_", "trace_figure_", "curation_", "figure_source_",
     )),
)
_SECTIONS = tuple((heading, frozenset(fields.split()), prefixes) for heading, fields, prefixes in _SECTIONS)
_LABELS = {
    "label": "Spectrum label",
    "edge": "Absorption edge",
    "detector": "Detection mode",
    "doi": "DOI",
    "x_units": "Photon-energy units",
    "y_units": "Intensity units",
    "original_y_units": "Original intensity units",
    "area_normalization_interval_eV": "Normalization interval",
    "area_normalization_interval_relative_eV": "Relative normalization interval",
    "background_interval_eV": "Background interval",
    "background_interval_relative_eV": "Relative background interval",
    "background_mean_weighting": "Background averaging",
}
_UNITS = {
    "eV_per_coordinate": "eV/coordinate",
    "eV_per_pixel": "eV/pixel",
    "meV": "meV", "eV": "eV", "px": "px", "au": "a.u.", "K": "K", "V": "V",
}
_ABBREVIATIONS = {"doi": "DOI", "url": "URL", "sha256": "SHA-256", "hdf5": "HDF5",
                  "id": "ID", "json": "JSON", "rms": "RMS", "csv": "CSV", "pdf": "PDF"}


def _property_name(name):
    for suffix, unit in _UNITS.items():
        if name.endswith("_" + suffix):
            stem = name.removesuffix("_" + suffix)
            break
    else:
        stem, unit = name, ""
    words = stem.split("_")
    words[0] = words[0][:1].upper() + words[0][1:]
    return _LABELS.get(name, " ".join(_ABBREVIATIONS.get(word.lower(), word) for word in words)), unit


def _number(value, energy):
    if isinstance(value, (bool, np.bool_, int, np.integer)):
        return str(value)
    if not isinstance(value, (float, np.floating)):
        return format_hdf5_value(value)
    magnitude = abs(value)
    if not np.isfinite(value):
        return str(value).replace("-", "−")
    if magnitude >= 1e6 or 0 < magnitude < 1e-3:
        return np.format_float_scientific(value, precision=3 if energy else 4,
                                          unique=False, trim="-").replace(".e", "e").replace("-", "−")
    return format(value, ".3f" if energy else ".5g").replace("-", "−")


def _property_value(name, value, unit):
    energy = unit in {"eV", "meV"} or name == "energy_resolution"
    if isinstance(value, np.ndarray):
        if (unit in {"eV", "meV"} and name.endswith(("_interval_eV", "_relative_eV", "_search_eV", "_coverage_eV"))
                and value.shape == (2,) and value.dtype.kind in "iuf"
                and np.isfinite(value).all() and value[0] <= value[1]):
            left, right = (_number(number, energy=True) for number in value)
            separator = " to " if value[0] < 0 else "–"
            return f"{left}{separator}{right} {unit}"
        formatted = np.array2string(value, threshold=value.size, separator=", ",
                                    formatter={"all": lambda item: _number(item, energy)})
    else:
        formatted = _number(value, energy)
    if unit and (isinstance(value, (int, float, np.integer, np.floating, np.ndarray))
                 and not isinstance(value, (bool, np.bool_))):
        if not isinstance(value, np.ndarray) or value.dtype.kind in "iuf":
            return f"{formatted} {unit}"
    return formatted


def _wrap(value):
    # Allow narrow panels to wrap paths, URLs and hashes as well as ordinary prose.
    return re.sub(r"\S{17,}", lambda match: "\u200b".join(
        match[0][index:index + 8] for index in range(0, len(match[0]), 8)
    ), value)


class ReferenceMetadata(QWidget):
    """Two-column, theme-aware inspector embedded in the browser's scroll area."""

    def __init__(self):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(3)
        self.grid.setColumnStretch(0, 2)
        self.grid.setColumnStretch(1, 3)

    def set_entry(self, entry):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        if entry is None:
            return

        groups = {heading: [] for heading, _, _ in _SECTIONS}
        groups["Other metadata"] = []
        identifier = entry.group_path.rsplit("/", 1)[-1]
        groups["Identification"].extend((
            ("Spectrum ID", identifier, f"HDF5 group name\n{identifier}"),
            ("HDF5 path", entry.group_path, f"HDF5 group path\n{entry.group_path}"),
        ))
        for name, value in sorted(entry.metadata.items()):
            heading = next((title for title, names, prefixes in _SECTIONS
                            if name in names or name.startswith(prefixes)), "Other metadata")
            label, unit = _property_name(name)
            tooltip = f"{name}\n{format_hdf5_value(value)}"
            groups[heading].append((label, _property_value(name, value, unit), tooltip))

        palette = self.palette()
        mid = palette.color(QPalette.ColorRole.Mid)
        surface = palette.color(QPalette.ColorRole.Window)
        border = QColor((mid.red() + surface.red()) // 2, (mid.green() + surface.green()) // 2,
                        (mid.blue() + surface.blue()) // 2).name()
        row = 0
        for heading, properties in groups.items():
            if not properties:
                continue
            title = QLabel(heading)
            font = title.font()
            font.setBold(True)
            title.setFont(font)
            title.setWordWrap(True)
            title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            title.setContentsMargins(0, 8 if row else 3, 0, 2)
            self.grid.addWidget(title, row, 0, 1, 2)
            row += 1
            for label, value, original in properties:
                tooltip = "<qt>" + escape(original).replace("\n", "<br>") + "</qt>"
                line = QFrame()
                line.setFixedHeight(1)
                line.setStyleSheet(f"background: {border};")
                self.grid.addWidget(line, row, 0, 1, 2)
                for column, content in enumerate((label, value)):
                    cell = QLabel(_wrap(content))
                    cell.setTextFormat(Qt.TextFormat.PlainText)
                    cell.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    cell.setWordWrap(True)
                    cell.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
                    cell.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                    cell.setContentsMargins(0, 1, 0, 2)
                    cell.setToolTip(tooltip)
                    self.grid.addWidget(cell, row + 1, column)
                row += 2
