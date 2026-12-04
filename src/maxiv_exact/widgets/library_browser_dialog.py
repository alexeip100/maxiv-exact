"""Common hierarchical spectrum browser for Plotted Data."""

from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QSplitter, QTabWidget, QToolButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..appearance import SETTINGS_APPLICATION, SETTINGS_ORGANIZATION
from ..hdf5_metadata import format_hdf5_value
from ..literature_library import read_literature_terms
from ..reference_library import ReferenceLibrary, text
from .literature_terms_dialog import LiteratureTermsDialog, accept_literature_terms


_ERRORS = (OSError, ValueError, KeyError, TypeError, RuntimeError)
_ROLE = Qt.ItemDataRole.UserRole
_SETTINGS_KEY = "referenceLibrary/literaturePath"


def display_label(entry):
    return entry.label if entry.label != entry.group_path.rsplit("/", 1)[-1] else "Reference spectrum"


def metadata_link(value, label=None):
    if not value:
        return ""
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return ""
    return f'<a href="{escape(value, quote=True)}">{escape(label or value)}</a>'


def publication_reference(attrs):
    """Format the available bibliographic fields and link to the original paper."""
    def value(*fields):
        return next((content for field in fields if (content := text(attrs.get(field)).strip())), "")

    title = value("title", "paper_title", "publication_title")
    authors = value("authors")
    journal = value("journal")
    volume = value("volume")
    pages = value("pages")
    year = value("year", "publication_year")
    journal_details = [f"<i>{escape(journal)}</i>" if journal else "", escape(volume), escape(pages)]
    citation = ", ".join(part for part in journal_details if part)
    if year:
        citation = f"{citation} ({escape(year)})" if citation else escape(year)

    doi = value("doi")
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "doi:"):
        if doi.lower().startswith(prefix):
            doi = doi[len(prefix):].strip()
            break
    if not doi.startswith("10."):
        source = value("source_url", "article_url")
        doi = source.partition("doi.org/")[2] if source.startswith(("https://doi.org/", "http://doi.org/")) else ""
    link = metadata_link(f"https://doi.org/{doi}", f"DOI: {doi}") if doi else ""
    if not link:
        link = metadata_link(value("source_url", "article_url", "source_document_url"), "Open source")
    return "<br>".join(part for part in (
        f"<b>{escape(title)}</b>" if title else "", escape(authors), citation, link
    ) if part)


class SpectrumPane(QWidget):
    def __init__(self):
        super().__init__()
        self.library = None
        self.terms = None
        self.layout = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.layout.addWidget(self.status)
        self.controls = QHBoxLayout()
        self.layout.addLayout(self.controls)

        self.splitter = QSplitter()
        self.layout.addWidget(self.splitter, 1)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.splitter.addWidget(self.tree)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        details = QWidget()
        scroll.setWidget(details)
        self.splitter.addWidget(scroll)
        self.splitter.setSizes([330, 395])
        panel = QVBoxLayout(details)
        self.essential = QLabel()
        self.essential.setWordWrap(True)
        self.essential.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.essential.setOpenExternalLinks(True)
        self.essential.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        panel.addWidget(self.essential)
        self.full_button = QToolButton()
        self.full_button.setText("Full metadata")
        self.full_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.full_button.setCheckable(True)
        panel.addWidget(self.full_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.full = QLabel()
        self.full.setTextFormat(Qt.TextFormat.PlainText)
        self.full.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.full.setWordWrap(True)
        self.full.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        panel.addWidget(self.full)
        panel.addStretch()
        self.full_button.toggled.connect(self._show_full)
        self._show_full(False)
        self.tree.itemSelectionChanged.connect(self._update_metadata)
        self.set_library(None, [], "")

    def set_library(self, library, entries, message="", *, terms=None):
        self.library = library
        self.terms = terms
        self.tree.clear()
        self._update_metadata()
        self.status.setText(message)
        self.status.setVisible(bool(message))
        self.splitter.setVisible(bool(entries))
        compounds = defaultdict(list)
        for entry in entries:
            path = tuple(text(entry.metadata.get(field)).strip() for field in ("element", "edge", "compound"))
            compounds[path].append(entry)
        groups = {}
        for (element, edge, compound), records in sorted(compounds.items(), key=lambda item: tuple(
            (not value, value.casefold(), value) for value in item[0]
        )):
            parent = self.tree
            for key, name, missing in (((element,), element, "Element unspecified"),
                                        ((element, edge), edge, "Edge unspecified")):
                if key not in groups:
                    groups[key] = self._branch(parent, name or missing)
                parent = groups[key]
            if len(records) > 1:
                parent = self._branch(parent, compound or "Compound unspecified")
            for entry in records:
                item = QTreeWidgetItem(parent, [display_label(entry)])
                item.setData(0, _ROLE, entry)
                item.setToolTip(0, f"Spectrum ID: {entry.group_path.rsplit('/', 1)[-1]}\nHDF5 path: {entry.group_path}")
        self.tree.expandToDepth(0)

    @staticmethod
    def _branch(parent, title):
        item = QTreeWidgetItem(parent, [title])
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        return item

    def selected(self):
        return [entry for item in self.tree.selectedItems() if (entry := item.data(0, _ROLE)) is not None]

    def _show_full(self, expanded):
        self.full_button.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.full.setVisible(expanded)

    def _update_metadata(self):
        entries = self.selected()
        single = len(entries) == 1
        self.full_button.setVisible(single)
        self.full.setVisible(single and self.full_button.isChecked())
        if not single:
            self.essential.setTextFormat(Qt.TextFormat.PlainText)
            self.essential.setText(
                f"{len(entries)} spectra selected" if entries else "Select a spectrum to view its metadata."
            )
            self.full.clear()
            return
        entry = entries[0]
        attrs = entry.metadata
        self.essential.setTextFormat(Qt.TextFormat.RichText)
        sections = [f"<b>{escape(display_label(entry))}</b>"]

        def add_row(label, content):
            if content:
                sections.append(f"<b>{label}</b><br>{content}")

        add_row("Detection mode", escape(text(attrs.get("detection_mode") or attrs.get("detector"))))
        try:
            if self.terms and not self.terms.matches_file():
                raise ValueError("The library changed while browsing.")
            x = self.library.energy(entry)
            finite = x[np.isfinite(x)]
            if finite.size:
                units = text(attrs.get("x_units"))
                add_row("Photon-energy range", escape(f"{finite.min():.6g}–{finite.max():.6g} {units}".strip()))
        except _ERRORS:
            pass
        add_row("Publication", publication_reference(attrs))
        self.essential.setText("<p>" + "</p><p>".join(sections) + "</p>")
        identifier = entry.group_path.rsplit("/", 1)[-1]
        rows = [f"Spectrum ID: {identifier}", f"HDF5 path: {entry.group_path}"]
        rows.extend(f"{name}: {format_hdf5_value(value)}" for name, value in sorted(attrs.items()))
        self.full.setText("\n\n".join(rows))


class LibraryBrowserDialog(QDialog):
    def __init__(self, library, entries, delete_reference, parent=None, *, experimental_error=""):
        super().__init__(parent)
        self.delete_reference = delete_reference
        self.terms = None
        self._selection = None
        self.settings = QSettings(SETTINGS_ORGANIZATION, SETTINGS_APPLICATION)
        self.setWindowTitle("Load reference")
        self.resize(800, 570)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.experimental = SpectrumPane()
        self.literature = SpectrumPane()
        self.tabs.addTab(self.experimental, "Experimental")
        self.tabs.addTab(self.literature, "Literature")
        self.experimental.set_library(library, entries, experimental_error or (
            "The experimental library is empty." if not entries else ""
        ))
        self.btn_delete = QPushButton("Delete reference")
        self.experimental.controls.addWidget(self.btn_delete)
        self.experimental.controls.addStretch()
        self.btn_delete.clicked.connect(self._on_delete_reference)
        self.locate = QPushButton("Locate library…")
        self.disclaimer = QPushButton("Disclaimer")
        self.literature.controls.addWidget(self.locate)
        self.literature.controls.addWidget(self.disclaimer)
        self.literature.controls.addStretch()
        self.disclaimer.hide()
        self.locate.clicked.connect(self._locate)
        self.disclaimer.clicked.connect(self._show_disclaimer)
        actions = QHBoxLayout()
        actions.addStretch()
        self.load_button = QPushButton("Load selected")
        self.load_button.setDefault(True)
        self.load_button.clicked.connect(self._load_selected)
        actions.addWidget(self.load_button)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        layout.addLayout(actions)
        self.tabs.currentChanged.connect(self._tab_changed)
        for pane in (self.experimental, self.literature):
            pane.tree.itemSelectionChanged.connect(self._sync_controls)
        self._sync_controls()

    def _sync_controls(self):
        self.load_button.setEnabled(bool(self.tabs.currentWidget().selected()))
        self.btn_delete.setEnabled(len(self.experimental.selected()) == 1)

    def _tab_changed(self, index):
        if index == 1:
            path = self.settings.value(_SETTINGS_KEY, "", type=str)
            if path:
                self._open_literature(path)
            else:
                self._literature_unavailable("Locate a separately maintained XAS literature reference library to browse it.")
        self._sync_controls()

    def _literature_unavailable(self, message):
        self.terms = None
        self.disclaimer.hide()
        self.literature.set_library(None, [], message)
        self._sync_controls()

    def _locate(self):
        previous = self.settings.value(_SETTINGS_KEY, "", type=str)
        start = str(Path(previous).parent) if previous else ""
        path, _ = QFileDialog.getOpenFileName(self, "Locate literature library", start, "HDF5 files (*.h5 *.hdf5)")
        if path and self._open_literature(path):
            self.settings.setValue(_SETTINGS_KEY, str(self.terms.path))

    def _open_literature(self, path):
        try:
            terms = read_literature_terms(path)
            if not accept_literature_terms(self, terms):
                self._literature_unavailable("")
                self.tabs.setCurrentWidget(self.experimental)
                return False
            if not terms.matches_file():
                raise ValueError("The library changed while opening it. Try again.")
            if self.terms and self.terms.identity == terms.identity:
                return True
            library = ReferenceLibrary(terms.path)
            entries = library.entries()
            if not entries:
                raise ValueError("The literature library contains no reference spectra.")
        except _ERRORS as exc:
            self._literature_unavailable(f"Literature library unavailable. {exc}")
            return False
        self.terms = terms
        self.literature.set_library(library, entries, terms=terms)
        self.disclaimer.show()
        self._sync_controls()
        return True

    def _show_disclaimer(self):
        if self.terms:
            LiteratureTermsDialog(self.terms, self, read_only=True).exec()

    def _load_selected(self):
        pane = self.tabs.currentWidget()
        entries = pane.selected()
        if not entries:
            return
        if pane is self.literature:
            try:
                if read_literature_terms(self.terms.path).identity != self.terms.identity:
                    raise ValueError("The library changed. Reopen it before loading spectra.")
            except _ERRORS as exc:
                self._literature_unavailable(str(exc))
                return
        self._selection = pane.library, entries, pane is self.literature
        self.accept()

    def get_selection(self):
        return self._selection

    def _on_delete_reference(self):
        selected = self.experimental.selected()
        if len(selected) != 1:
            return
        entry = selected[0]
        reply = QMessageBox.warning(
            self, "Delete reference", f"Permanently delete {display_label(entry)} from the experimental library?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.delete_reference(entry)
            library = self.experimental.library
            entries = library.entries()
        except _ERRORS as exc:
            QMessageBox.critical(self, "Delete reference", f"Could not delete the reference.\n\n{exc}")
            return
        self.experimental.set_library(library, entries, "The experimental library is empty." if not entries else "")
        self._sync_controls()
