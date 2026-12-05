"""Connect the experimental reference library to the existing Plotted Data UI."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QStandardPaths
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from .experimental_library import ExperimentalLibrary, initialize_personal_library
from .literature_library import is_literature_curve
from .reference_library import ReferenceLibrary, spectrum_title, text
from .widgets.library_browser_dialog import LibraryBrowserDialog
from .widgets.library_dialog import AddToLibraryDialog


class LibraryMixin:
    def _get_library_path(self):
        base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        directory = Path(base) if base else Path.home() / ".maxiv_exact"
        return directory / "library.h5"

    def _ensure_library_file(self):
        seed = Path(__file__).with_name("library.h5")
        path = self._get_library_path()
        if path.is_file() and seed.is_file() and path.samefile(seed):
            raise ValueError("The personal library points to the bundled seed file")
        return initialize_personal_library(path, seed)

    def _warn_experimental_library(self):
        app = QApplication.instance()
        if getattr(app, "_experimental_library_warning_shown", False):
            return
        app._experimental_library_warning_shown = True
        QMessageBox.warning(
            self, "Reference library (experimental)",
            "The reference-data library functionality is in an early, experimental state. "
            "The current library content is only a demonstration and may include placeholder, "
            "test or otherwise unverified spectra. Please treat any reference spectra with caution.",
        )

    def on_add_to_library_requested(self, storage_key):
        if not storage_key:
            return

        auto_metadata = getattr(self, "plotted_metadata", {}).get(storage_key) or {}
        if auto_metadata.get("is_reference") or is_literature_curve(auto_metadata):
            QMessageBox.information(
                self, "Library", "This curve is already a reference from the library and cannot be added again.",
            )
            return

        dialog = AddToLibraryDialog(auto_metadata, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        arrays = getattr(self, "original_line_data", {}).get(storage_key)
        if arrays is None:
            line = getattr(self, "plotted_lines", {}).get(storage_key)
            if line is None:
                QMessageBox.warning(self, "Library", "Could not retrieve curve data for this spectrum.")
                return
            arrays = line.get_xdata(), line.get_ydata()
        x, y = map(np.asarray, arrays)

        fields = dialog.get_metadata()
        metadata = {field: text(fields.get(field)) for field in (
            "element", "edge", "compound", "detector", "source_file", "source_entry", "comment"
        )}
        metadata.update(
            post_normalization=text(fields.get("post_normalization")) or "None",
            resolution_meV=fields["resolution_meV"],
            created=datetime.now(timezone.utc).isoformat(),
            storage_key=storage_key,
        )
        for field in ("x_units", "y_units"):
            if field in fields:
                metadata[field] = fields[field]

        try:
            writer = ExperimentalLibrary(self._ensure_library_file())
            duplicate, count = writer.check_add(metadata)
            if duplicate:
                QMessageBox.information(
                    self, "Library", "This spectrum (same source, detector and normalization) "
                    "is already present in the library.",
                )
                return
            if all(metadata[field] for field in ("element", "edge", "compound")):
                label = spectrum_title(metadata, "")
                if count:
                    reply = QMessageBox.question(
                        self, "Library",
                        "A spectrum with the same element, absorption edge and compound\n"
                        f"({label}) is already present in the library.\n\n"
                        "Do you want to add another version? It will be stored with a suffix (-2, -3, ...).",
                        QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                    )
                    if reply != QMessageBox.StandardButton.Ok:
                        return
                    label = f"{label}-{count + 1}"
                metadata["label"] = label

            writer.add(x, y, metadata, count)
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.critical(self, "Library error", f"Could not add the reference spectrum:\n{exc}")
            return

        QMessageBox.information(self, "Library", "Spectrum has been added to the library.")

    def on_load_reference_clicked(self):
        self._warn_experimental_library()
        try:
            path = self._ensure_library_file()
            experimental = ExperimentalLibrary(path)
            library = experimental.reader
            entries = library.entries()
            delete_reference = experimental.delete
            error = ""
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            library, entries, delete_reference = None, [], None
            error = f"Could not read the experimental reference library:\n{exc}"

        dialog = LibraryBrowserDialog(library, entries, delete_reference, self, experimental_error=error)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            selected_library, selected, literature = dialog.get_selection()
            self._plot_library_entries(selected_library, selected, literature=literature)

    def pass_literature_hdf5_spectrum(self, path, group_path):
        try:
            terms = self._direct_literature_terms(path)
            if terms is None:
                return
            library = ReferenceLibrary(terms.path)
            entry = library.entry_at(group_path)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            QMessageBox.warning(self, "Library error", f"Could not read the reference spectrum:\n{exc}")
            return
        self._plot_library_entries(library, [entry], literature=True)

    def _plot_library_entries(self, library, entries, *, literature):
        added = False
        for entry in entries:
            try:
                x, y = library.load(entry)
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                QMessageBox.warning(self, "Library error", f"Could not load {entry.label}:\n{exc}")
                continue

            attributes = entry.metadata
            metadata = {
                **attributes,
                "reference_provenance": dict(attributes),
                "reference_library_kind": "literature" if literature else "experimental",
                "reference_library_path": str(entry.library_path),
                "reference_group_path": entry.group_path,
                "source_file": str(entry.library_path),
                "source_entry": f"{entry.group_path.lstrip('/')}/y",
                "detector": text(attributes.get("detector")),
                "is_reference": True,
            }
            base_key = "LIBRARY#" + json.dumps((str(entry.library_path), entry.group_path))
            key = base_key
            serial = 1
            existing = getattr(self, "plotted_curves", set())
            while key in existing:
                serial += 1
                key = f"{base_key}#{serial}"
            self._add_reference_curve_to_plotted(key, x, y, entry.label, metadata)
            added |= key in self.plotted_lines

        if added:
            self.recompute_waterfall_layout()
