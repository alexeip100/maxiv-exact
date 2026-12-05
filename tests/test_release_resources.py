from io import BytesIO
from pathlib import Path
import runpy
import sys
import tarfile
import zipfile

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "tools/check_release_resources.py"
APPROVED = (
    "src/maxiv_exact/library.h5",
    "src/maxiv_exact/example_data/example_Cu_oxide_mixtures.h5",
    "src/maxiv_exact/resources/xray_reference.h5",
)


def test_hdf5_allowlist_reports_index_and_archive_members(tmp_path, monkeypatch, capsys):
    checker = runpy.run_path(str(SCRIPT))
    source = tmp_path / "source.zip"
    wheel = tmp_path / "package.whl"
    sdist = tmp_path / "source.tar.gz"

    def zip_members(archive, paths):
        with zipfile.ZipFile(archive, "w") as out:
            for path in paths:
                out.writestr(path, b"synthetic")

    zip_members(source, ["README.md", *APPROVED])
    wheel_paths = [path.removeprefix("src/") for path in APPROVED]
    zip_members(wheel, wheel_paths)
    with tarfile.open(sdist, "w:gz") as out:
        for path in APPROVED:
            member = tarfile.TarInfo(f"maxiv-exact-2.7.2/{path}")
            member.size = 9
            out.addfile(member, BytesIO(b"synthetic"))

    def index_paths(extra):
        monkeypatch.setattr(checker["subprocess"], "check_output",
                            lambda _: "\0".join((*APPROVED, *extra, "")).encode())

    index_paths([])
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(source), str(wheel), str(sdist)])
    checker["main"]()

    index_paths(["notes/renamed.HdF5"])
    zip_members(source, ["README.md", *APPROVED, "extra/src/maxiv_exact/library.h5"])
    zip_members(wheel, [*wheel_paths, "maxiv_exact/resources/unknown.h5",
                        "maxiv_exact/Literature_Library.hdf5"])
    with pytest.raises(SystemExit) as failure:
        checker["main"]()
    assert failure.value.code == 1
    error = capsys.readouterr().err
    assert "Git index: notes/renamed.HdF5" in error
    assert "source.zip: extra/src/maxiv_exact/library.h5" in error
    assert "package.whl: maxiv_exact/resources/unknown.h5" in error
    assert "package.whl: maxiv_exact/Literature_Library.hdf5" in error
    assert "source.tar.gz" not in error
