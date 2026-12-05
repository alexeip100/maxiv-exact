"""Manage the writable experimental reference library and migrate legacy copies."""

import argparse
import os
import shutil
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import h5py
import numpy as np

from .reference_library import (
    HIERARCHICAL_VERSION, LEGACY_VERSION, ReferenceLibrary, library_version,
    spectrum_groups, spectrum_path, text,
)


def _assert_experimental(file):
    if (file.attrs.get("database_role") or file.attrs.get("disclaimer_summary")
            or file.attrs.get("created_with") == "xas_literature_pilot"
            or Path(file.filename).name.lower().startswith("literature_library")):
        raise ValueError(
            "This file is not a writable experimental library. Open literature libraries from the Literature tab."
        )


@contextmanager
def _new_file(destination):
    """Publish a complete file without replacing a concurrent or existing copy."""
    destination = Path(destination)
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as directory:
        temporary = Path(directory) / "library.h5"
        yield temporary
        if os.name == "nt":
            temporary.rename(destination)
        else:
            os.link(temporary, destination)


def initialize_personal_library(destination, seed):
    destination = Path(destination)
    if os.path.lexists(destination):
        return destination
    try:
        with _new_file(destination) as temporary:
            if seed.is_file():
                shutil.copyfile(seed, temporary)
                ExperimentalLibrary(temporary).reader.entries()
            else:
                with h5py.File(temporary, "x") as file:
                    file.attrs.update(library_version=HIERARCHICAL_VERSION,
                                      created_with="maxiv_exact",
                                      created=datetime.now(timezone.utc).isoformat())
                    file.create_group("spectra")
    except FileExistsError:
        if not destination.is_file():
            raise
    return destination


def _equal_values(original, copied):
    original, copied = np.asarray(original), np.asarray(copied)
    if original.dtype != copied.dtype or original.shape != copied.shape:
        raise ValueError("Migration changed a value's shape or dtype")
    if original.dtype.kind in "biufc":
        if original.tobytes() != copied.tobytes():
            raise ValueError("Migration changed numerical data")
    else:
        np.testing.assert_array_equal(original, copied)


def _verify_attributes(original, copied, exclude=()):
    keys = set(original.attrs) - set(exclude)
    if keys != set(copied.attrs) - set(exclude):
        raise ValueError(f"Migration changed attributes at {original.name}")
    for key in keys:
        if original.attrs.get_id(key).dtype != copied.attrs.get_id(key).dtype:
            raise ValueError(f"Migration changed attribute type for {key} at {original.name}")
        _equal_values(original.attrs[key], copied.attrs[key])


def _verify_object(original, copied):
    _verify_attributes(original, copied)
    if isinstance(original, h5py.Dataset):
        _equal_values(original[()], copied[()])
        return
    if set(original) != set(copied):
        raise ValueError(f"Migration changed contents at {original.name}")
    for name in original:
        _verify_object(original[name], copied[name])


def migrate_legacy_library(source, destination):
    """Create a verified hierarchical copy without replacing either input or destination."""
    source = Path(source)
    entries = ExperimentalLibrary(source).reader.entries()
    paths = {entry.group_path: spectrum_path(entry.metadata, entry.group_path.rsplit("/", 1)[-1])
             for entry in entries}
    with h5py.File(source, "r") as original:
        _assert_experimental(original)
        if library_version(original) != LEGACY_VERSION:
            raise ValueError("Migration requires a flat experimental library")
        with _new_file(destination) as temporary:
            shutil.copyfile(source, temporary)
            with h5py.File(temporary, "r+") as migrated:
                # Move all records aside first so a legacy ID cannot collide with a category.
                records = migrated.create_group(None)
                for index, old_path in enumerate(paths):
                    records[str(index)] = migrated[old_path]
                    del migrated[old_path]
                for index, new_path in enumerate(paths.values()):
                    parent, name = new_path.rsplit("/", 1)
                    migrated.require_group(parent)[name] = records[str(index)]
                migrated.attrs["library_version"] = HIERARCHICAL_VERSION

            if {entry.group_path for entry in ReferenceLibrary(temporary).entries()} != set(paths.values()):
                raise ValueError("Migrated reference inventory does not match the source")
            with h5py.File(temporary, "r") as migrated:
                if set(original) != set(migrated):
                    raise ValueError("Migration changed root contents")
                _verify_attributes(original, migrated, exclude=("library_version",))
                _verify_attributes(original["spectra"], migrated["spectra"])
                for name in original:
                    if name != "spectra":
                        _verify_object(original[name], migrated[name])
                for old_path, new_path in paths.items():
                    _verify_object(original[old_path], migrated[new_path])
    return len(paths)


class ExperimentalLibrary:
    """Write references only to the independently managed experimental file."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        self.reader = ReferenceLibrary(self.path, validate_file=_assert_experimental)

    @contextmanager
    def _edit(self):
        # EXACT disables HDF5 file locking for beamline data. Serialize these
        # writes separately so two application instances cannot allocate the same ID.
        from PyQt6.QtCore import QLockFile

        lock = QLockFile(str(self.path) + ".lock")
        if not lock.tryLock():
            raise OSError("The experimental library is in use or its directory is not writable")
        try:
            with h5py.File(self.path, "r") as file:
                _assert_experimental(file)
            with h5py.File(self.path, "r+") as file:
                yield file
        finally:
            lock.unlock()

    def _records(self, file):
        _assert_experimental(file)
        return list(spectrum_groups(file, library_version(file)))

    @staticmethod
    def _same_metadata(record, metadata, keys):
        return all(text(record.attrs.get(key)).strip() == text(metadata.get(key)).strip()
                   for key in keys)

    def _check_add(self, records, metadata):
        provenance = ("source_file", "source_entry", "detector", "post_normalization")
        chemistry = ("element", "edge", "compound")
        duplicate = any(self._same_metadata(record, metadata, provenance) for record in records)
        count = 0
        if all(text(metadata.get(key)).strip() for key in chemistry):
            count = sum(self._same_metadata(record, metadata, chemistry) for record in records)
        return duplicate, count

    def check_add(self, metadata):
        with h5py.File(self.path, "r") as file:
            return self._check_add(self._records(file), metadata)

    @staticmethod
    def _next_id(file, records):
        identifiers = (record.name.rsplit("/", 1)[-1] for record in records)
        greatest = max((int(value) for value in identifiers if value.isascii() and value.isdecimal()), default=0)
        return max(greatest + 1, int(file.attrs.get("next_spectrum_id", 1)))

    def add(self, x, y, metadata, expected_count):
        x, y = np.asarray(x), np.asarray(y)
        if x.ndim != 1 or y.shape != x.shape or not x.size or any(a.dtype.kind not in "iuf" for a in (x, y)):
            raise ValueError("Expected aligned, non-empty numerical x and y arrays")
        with self._edit() as file:
            records = self._records(file)
            if self._check_add(records, metadata) != (False, expected_count):
                raise ValueError("The reference library changed. Please retry adding the spectrum.")
            next_id = self._next_id(file, records)
            identifier = f"{next_id:06d}"
            path = (f"/spectra/{identifier}" if library_version(file) == LEGACY_VERSION
                    else spectrum_path(metadata, identifier))
            group = file.create_group(None)
            group.create_dataset("x", data=x)
            group.create_dataset("y", data=y)
            group.attrs.update(metadata)
            parent, name = path.rsplit("/", 1)
            file.attrs["next_spectrum_id"] = next_id + 1
            file.require_group(parent)[name] = group

    def delete(self, entry):
        if entry.library_path != self.path:
            raise ValueError("Spectrum belongs to a different reference library")
        with self._edit() as file:
            records = self._records(file)
            if entry.group_path not in {record.name for record in records}:
                raise KeyError(entry.group_path)
            file.attrs["next_spectrum_id"] = self._next_id(file, records)
            del file[entry.group_path]


def main():
    parser = argparse.ArgumentParser(description=migrate_legacy_library.__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    count = migrate_legacy_library(args.source, args.destination)
    print(f"Verified {count} spectra in {args.destination}")


if __name__ == "__main__":
    main()
