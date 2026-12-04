from pathlib import Path

import h5py
import numpy as np
import pytest

from maxiv_exact.experimental_library import (
    ExperimentalLibrary, initialize_personal_library, migrate_legacy_library,
)
from maxiv_exact.reference_library import ReferenceLibrary, discover_libraries


def _legacy_library(path):
    with h5py.File(path, "w") as file:
        file.attrs.update(library_version="1.0", created_with="test")
        file.create_group("spectra").attrs["description"] = "Example"
        file["documentation/method"] = "Supplied data"
        for index in range(3):
            group = file.create_group(f"spectra/{index + 1:06}")
            group["x"] = np.array([3, 2, 1], dtype=">f4") + index / 4
            group["y"] = np.array([-0., -3., 1.], dtype=">f8")
            group["y"].attrs["units"] = "counts"
            group.attrs["processing"] = [index, 0]
            group.attrs["source_file"] = f"original-{index}"
            if index < 2:
                group.attrs.update(element="O", edge="K (1s)", compound="A/B", label=f"Title {index}")


def test_migration_preserves_arrays_and_provenance(tmp_path):
    original, migrated = tmp_path / "source.h5", tmp_path / "library.h5"
    _legacy_library(original)
    snapshot = original.read_bytes()

    assert migrate_legacy_library(original, migrated) == 3
    with pytest.raises(FileExistsError):
        migrate_legacy_library(original, migrated)
    assert original.read_bytes() == snapshot

    with h5py.File(original, "r") as legacy, h5py.File(migrated, "r") as converted:
        assert converted.attrs["created_with"] == "test"
        assert converted["spectra"].attrs["description"] == "Example"
        assert converted["documentation/method"].asstr()[()] == "Supplied data"
        reader = ReferenceLibrary(migrated)
        entries = reader.entries()
        assert [entry.group_path for entry in entries] == [
            "/spectra/O/K/A%2FB/000001", "/spectra/O/K/A%2FB/000002",
            "/spectra/%00/%00/%00/000003",
        ]
        for index, entry in enumerate(entries):
            group = legacy[f"spectra/{index + 1:06}"]
            assert entry.label == (f"Title {index}" if index < 2 else "000003")
            assert entry.metadata["source_file"] == f"original-{index}"
            np.testing.assert_array_equal(entry.metadata["processing"], [index, 0])
            assert ("element" in entry.metadata) == (index < 2)
            for axis, data in zip(("x", "y"), reader.load(entry), strict=True):
                expected = group[axis][...]
                assert data.dtype == expected.dtype
                assert data.tobytes() == expected.tobytes()
            assert converted[entry.group_path]["y"].attrs["units"] == "counts"


def test_failed_migration_leaves_original_and_no_destination(tmp_path):
    original, destination = tmp_path / "source.h5", tmp_path / "library.h5"
    _legacy_library(original)
    with h5py.File(original, "r+") as file:
        del file["spectra/000001/y"]
    snapshot = original.read_bytes()
    with pytest.raises(ValueError, match="Missing local dataset"):
        migrate_legacy_library(original, destination)
    assert not destination.exists()
    assert original.read_bytes() == snapshot


@pytest.mark.parametrize("hierarchical", [False, True])
def test_personal_copy_and_writes_preserve_seed(tmp_path, hierarchical):
    legacy = tmp_path / "legacy.h5"
    _legacy_library(legacy)
    seed = legacy
    if hierarchical:
        seed = tmp_path / "seed.h5"
        migrate_legacy_library(legacy, seed)
    snapshot = seed.read_bytes()
    path = tmp_path / "personal" / "library.h5"
    assert initialize_personal_library(path, seed) == path
    assert path.read_bytes() == snapshot

    reader = ReferenceLibrary(path)
    writer = ExperimentalLibrary(path)
    metadata = dict(source_file="new", source_entry="entry1", detector="TEY")
    assert writer.check_add(metadata) == (False, 0)
    writer.add([1., 2.], [3., 4.], metadata, 0)
    assert writer.check_add(metadata) == (True, 0)
    added = reader.entries()[-1]
    assert added.group_path.endswith("000004")
    writer.delete(added)
    writer.add([1., 2.], [3., 4.], metadata, 0)
    assert reader.entries()[-1].group_path.endswith("000005")
    with pytest.raises(KeyError):
        writer.delete(added)

    snapshot_personal = path.read_bytes()
    initialize_personal_library(path, Path("missing"))
    assert path.read_bytes() == snapshot_personal
    assert seed.read_bytes() == snapshot


def test_independent_libraries_with_matching_ids(tmp_path):
    experimental = tmp_path / "library.h5"
    literature = tmp_path / "literature_library.h5"
    _legacy_library(experimental)
    migrate_legacy_library(experimental, literature)
    with h5py.File(literature, "r+") as file:
        file.attrs["database_role"] = "curated"
        file["documentation/disclaimer"] = "Example disclaimer"

    snapshot = literature.read_bytes()
    discovered = discover_libraries([experimental, literature, tmp_path / "absent.h5", experimental])
    assert [version for _, version in discovered] == ["1.0", "2.0"]
    first, second = [library for library, _ in discovered]
    same_id = first.entries()[0], second.entries()[0]
    assert all(entry.group_path.endswith("000001") for entry in same_id)
    assert same_id[0].identifier != same_id[1].identifier
    with pytest.raises(ValueError, match="different reference library"):
        first.load(same_id[1])
    with pytest.raises(ValueError, match="different reference library"):
        ExperimentalLibrary(experimental).delete(same_id[1])
    with pytest.raises(ValueError, match="not a writable experimental library"):
        ExperimentalLibrary(literature).delete(same_id[1])
    assert second.information()[2]["disclaimer"] == "Example disclaimer"
    assert literature.read_bytes() == snapshot
