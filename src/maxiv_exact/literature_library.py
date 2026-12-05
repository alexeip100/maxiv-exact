"""Identify literature files and read their authoritative conditions of use."""

import os
import sys
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import h5py

from .reference_library import HIERARCHICAL_VERSION, library_version, text


DISCLAIMER_PATH = "/documentation/disclaimer"
ACCEPTANCE_HEADING = "\n\n### Acceptance statement\n\n"


def literature_library_candidates(configured_path):
    """Return configured and shared locations in discovery order."""
    shared = None
    if sys.platform == "win32":
        program_data = os.environ.get("ProgramData") or os.environ.get("ALLUSERSPROFILE")
        if program_data:
            shared = Path(program_data) / "MAXIV-EXACT" / "literature_library.h5"
    paths = (configured_path, os.environ.get("EXACT_LITERATURE_LIBRARY"), shared)
    return list(dict.fromkeys(Path(path) for path in paths if path and Path(path).is_absolute()))


def is_literature_library(file):
    attrs = file.attrs
    return ("database_role" in attrs and text(attrs["database_role"]) in {"curated", "master"}
            and (text(attrs.get("master_database_version")) == HIERARCHICAL_VERSION
                 or text(attrs.get("created_with")) == "xas_literature_pilot"))


@dataclass(frozen=True)
class LiteratureTerms:
    path: Path
    identity: tuple
    disclaimer: str
    acceptance: str

    def matches_file(self, path=None):
        try:
            if path is not None and Path(path).resolve() != self.path:
                return False
            info = self.path.stat()
        except OSError:
            return False
        return self.identity[1:5] == (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def read_literature_terms(path):
    path = Path(path).resolve()
    info = path.stat()
    with h5py.File(path, "r") as file:
        if not is_literature_library(file) or library_version(file) != HIERARCHICAL_VERSION:
            raise ValueError("Choose a compatible hierarchical XAS literature reference library.")
        documentation = file.get("documentation", getlink=True)
        if not isinstance(documentation, h5py.HardLink) or not isinstance(file["documentation"], h5py.Group):
            raise ValueError("The library has no local documentation group.")
        link = file.get(DISCLAIMER_PATH, getlink=True)
        dataset = file.get(DISCLAIMER_PATH) if isinstance(link, h5py.HardLink) else None
        if (not isinstance(dataset, h5py.Dataset) or dataset.shape != ()
                or dataset.is_virtual or dataset.external
                or not h5py.check_string_dtype(dataset.dtype)):
            raise ValueError("The library has no readable disclaimer.")
        contents = dataset.asstr()[()].replace("\r\n", "\n").strip()

    disclaimer, separator, acceptance = contents.partition(ACCEPTANCE_HEADING)
    if not separator or not disclaimer.strip() or not acceptance.strip():
        raise ValueError("The library disclaimer needs an Acceptance statement section. Contact the library maintainer.")
    digest = sha256(contents.encode("utf-8")).hexdigest()
    identity = (path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, digest)
    return LiteratureTerms(path, identity, disclaimer, acceptance)


def is_literature_curve(metadata):
    return metadata.get("reference_library_kind") == "literature"
