"""Check tracked files and optional release archives for external literature libraries."""

import argparse
import subprocess
import tarfile
import zipfile
from pathlib import PurePosixPath


def forbidden(paths):
    for path in paths:
        name = PurePosixPath(path.replace("\\", "/")).name.lower()
        if name.startswith("literature_library") and name.endswith(".h5"):
            yield path


def archive_paths(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            yield from archive.namelist()
    else:
        with tarfile.open(path) as archive:
            yield from archive.getnames()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="*", help="Source ZIPs, sdists or wheels to inspect")
    args = parser.parse_args()
    tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode("utf-8", "surrogateescape")
    violations = [f"Git index: {path}" for path in forbidden(tracked.split("\0"))]
    for archive in args.archives:
        violations.extend(f"{archive}: {path}" for path in forbidden(archive_paths(archive)))
    if violations:
        parser.exit(1, "External literature library found:\n" + "\n".join(violations) + "\n")


if __name__ == "__main__":
    main()
