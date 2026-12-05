"""Check the HDF5 resource allowlist in Git and optional release archives."""

import argparse
import subprocess
import tarfile
import zipfile
from pathlib import Path, PurePosixPath


APPROVED_HDF5 = frozenset({
    "src/maxiv_exact/library.h5",
    "src/maxiv_exact/example_data/example_Cu_oxide_mixtures.h5",
    "src/maxiv_exact/resources/xray_reference.h5",
})


def forbidden(paths, *, archive_layout=None):
    members = [(name, PurePosixPath(name.replace("\\", "/"))) for name in paths if name]
    allowed = APPROVED_HDF5
    source_prefix = None
    if archive_layout == "wheel":
        allowed = {name.removeprefix("src/") for name in allowed}
    elif archive_layout == "source":
        # A Git ZIP may have an enclosing directory, and an sdist normally does.
        roots = {member.parts[0] for _, member in members if member.parts}
        if len(roots) == 1 and all(len(member.parts) > 1 for _, member in members):
            candidate = next(iter(roots))
            if candidate not in ("src", "/", ".."):
                source_prefix = candidate

    for name, member in members:
        basename = member.name.lower()
        if not basename.endswith((".h5", ".hdf5")):
            continue
        if source_prefix:
            member = member.relative_to(source_prefix)
        if basename.startswith("literature_library") or member.as_posix() not in allowed:
            yield name


def archive_paths(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            yield from (member.filename for member in archive.infolist() if not member.is_dir())
    else:
        with tarfile.open(path) as archive:
            yield from (member.name for member in archive.getmembers() if not member.isdir())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="*", help="Source ZIPs, sdists or wheels to inspect")
    args = parser.parse_args()
    tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode("utf-8", "surrogateescape")
    violations = [f"Git index: {path}" for path in forbidden(tracked.split("\0"))]
    for archive in args.archives:
        layout = "wheel" if Path(archive).suffix.lower() == ".whl" else "source"
        violations.extend(f"{archive}: {path}"
                          for path in forbidden(archive_paths(archive), archive_layout=layout))
    if violations:
        parser.exit(1, "Unexpected HDF5 resource found:\n" + "\n".join(violations) + "\n")


if __name__ == "__main__":
    main()
