"""Read the experimental and external XAS reference library formats."""

import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import h5py


LEGACY_VERSION = "1.0"
HIERARCHICAL_VERSION = "2.0"


def text(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return "" if value is None else str(value)


def library_version(file):
    version = text(file.attrs.get("library_version", LEGACY_VERSION))
    if version not in (LEGACY_VERSION, HIERARCHICAL_VERSION):
        raise ValueError(f"Unsupported reference library version {version!r}")
    if not isinstance(file.get("spectra"), h5py.Group):
        raise ValueError("Reference library has no /spectra group")
    return version


def spectrum_groups(file, version):
    """Walk only the schema's spectrum tree, excluding documentation and archives."""
    depth = 1 if version == LEGACY_VERSION else 4

    def walk(group, remaining):
        for name in group:
            if not isinstance(group.get(name, getlink=True), h5py.HardLink):
                raise ValueError(f"Unexpected link at {group.name}/{name}")
            child = group[name]
            if not isinstance(child, h5py.Group):
                raise ValueError(f"Expected a group at {child.name}")
            if remaining == 1:
                yield child
            else:
                yield from walk(child, remaining - 1)

    yield from walk(file["spectra"], depth)


def spectrum_datasets(group):
    datasets = []
    for axis in ("x", "y"):
        if not isinstance(group.get(axis, getlink=True), h5py.HardLink):
            raise ValueError(f"Missing local dataset {axis} at {group.name}")
        dataset = group[axis]
        if (not isinstance(dataset, h5py.Dataset) or dataset.ndim != 1
                or dataset.dtype.kind not in "iuf"
                or dataset.is_virtual or dataset.external):
            raise ValueError(f"Invalid numerical dataset at {group.name}/{axis}")
        datasets.append(dataset)
    x, y = datasets
    if not x.size or x.shape != y.shape:
        raise ValueError(f"Empty or unaligned spectrum at {group.name}")
    return x, y


def spectrum_title(metadata, identifier):
    label = text(metadata.get("label")).strip()
    if label:
        return label
    element, edge, compound = (
        text(metadata.get(field)).strip() for field in ("element", "edge", "compound")
    )
    if element and compound:
        return f"{element} {edge} in {compound}" if edge else f"{element} in {compound}"
    return f"{element} {edge}" if element and edge else identifier


def spectrum_path(metadata, identifier):
    element, edge, compound = (
        text(metadata.get(field)).strip() for field in ("element", "edge", "compound")
    )
    # Use the literature convention for shell notation while retaining the raw attribute.
    edge = re.sub(r" \([0-9]+[spdf]\)$", "", edge)

    def component(value):
        if not value:
            return "%00"
        if value in (".", ".."):
            return value.replace(".", "%2E")
        return quote(value, safe=",()+ -", encoding="utf-8").replace("%00", "%00_")

    return "/spectra/" + "/".join((*map(component, (element, edge, compound)), identifier))


@dataclass(frozen=True)
class ReferenceEntry:
    library_path: Path
    group_path: str
    label: str
    metadata: dict

    @property
    def identifier(self):
        return self.library_path, self.group_path


class ReferenceLibrary:
    """A read-only handle to one library, with file-scoped record identities."""

    def __init__(self, path, *, validate_file=None):
        self.path = Path(path).resolve()
        self._validate_file = validate_file

    @contextmanager
    def _open(self):
        with h5py.File(self.path, "r") as file:
            if self._validate_file is not None:
                self._validate_file(file)
            yield file

    def entries(self):
        with self._open() as file:
            entries = []
            identifiers = set()
            for group in spectrum_groups(file, library_version(file)):
                spectrum_datasets(group)
                identifier = group.name.rsplit("/", 1)[-1]
                if identifier in identifiers:
                    raise ValueError(f"Duplicate spectrum ID {identifier} in {self.path}")
                identifiers.add(identifier)
                metadata = dict(group.attrs)
                entries.append(ReferenceEntry(
                    self.path, group.name, spectrum_title(metadata, identifier), metadata
                ))
        return sorted(entries, key=lambda entry: entry.group_path.rsplit("/", 1)[-1])

    def _group(self, file, entry):
        if entry.library_path != self.path:
            raise ValueError("Spectrum belongs to a different reference library")
        return file[entry.group_path]

    def entry_at(self, group_path):
        group_path = "/" + group_path.lstrip("/")
        with self._open() as file:
            version = library_version(file)
            if (not group_path.startswith("/spectra/")
                    or group_path.count("/") != (2 if version == LEGACY_VERSION else 5)):
                raise ValueError("Select a reference spectrum or its y dataset.")
            group = file[group_path]
            spectrum_datasets(group)
            metadata = dict(group.attrs)
            return ReferenceEntry(self.path, group_path,
                                  spectrum_title(metadata, group_path.rsplit("/", 1)[-1]), metadata)

    def energy(self, entry):
        with self._open() as file:
            library_version(file)
            x, _ = spectrum_datasets(self._group(file, entry))
            return x[...]

    def load(self, entry):
        return self.load_many((entry,))[0]

    def load_many(self, entries):
        """Read selected array pairs with one read-only file open."""
        with self._open() as file:
            library_version(file)
            arrays = []
            for entry in entries:
                x, y = spectrum_datasets(self._group(file, entry))
                arrays.append((x[...], y[...]))
            return arrays

    def information(self):
        with self._open() as file:
            version = library_version(file)
            documentation = {}
            group = file.get("documentation")
            if isinstance(group, h5py.Group):
                def collect(name, obj):
                    if isinstance(obj, h5py.Dataset):
                        if h5py.check_string_dtype(obj.dtype):
                            documentation[name] = obj.asstr()[()]
                        else:
                            documentation[name] = obj[()]

                group.visititems(collect)
            return version, dict(file.attrs), documentation


def discover_libraries(paths):
    """Discover existing candidate files and identify their formats."""
    libraries = {}
    for path in paths:
        library = ReferenceLibrary(path)
        if library.path.is_file() and library.path not in libraries:
            with h5py.File(library.path, "r") as file:
                libraries[library.path] = (library, library_version(file))
    return list(libraries.values())
