from __future__ import annotations

from pathlib import Path

from bhaashik.morph.workflows import desktop_release
from bhaashik.morph.workflows.release_notes import ReleaseNotesStub


def test_package_desktop_release_writes_release_notes(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "dist" / "BhaashikMorphologician"
    bundle_dir.mkdir(parents=True)
    (bundle_dir / "BhaashikMorphologician").write_text("bundle", encoding="utf-8")

    release_dir = tmp_path / "release" / "linux" / "BhaashikMorphologician"
    expected_notes = release_dir / "RELEASE_NOTES.md"

    def fake_write_release_notes_stub(output_path: Path, repo_root: Path = Path("."), latest_tag: str | None = None):
        output_path.write_text("## v9.9.9\n\n- Stub release notes\n", encoding="utf-8")
        return ReleaseNotesStub(
            latest_tag=latest_tag or "v9.9.9",
            previous_tag="v9.9.8",
            commit_subjects=("Stub release notes",),
        )

    monkeypatch.setattr(desktop_release, "write_release_notes_stub", fake_write_release_notes_stub)

    result = desktop_release.package_desktop_release(
        bundle_dir,
        release_dir,
        repo_root=tmp_path / "repo",
        latest_tag="v9.9.9",
    )

    assert result.release_dir == release_dir.resolve()
    assert result.bundle_output == (release_dir / "BhaashikMorphologician").resolve()
    assert result.release_notes_output == expected_notes.resolve()
    assert expected_notes.read_text(encoding="utf-8").startswith("## v9.9.9")
    assert (release_dir / "BhaashikMorphologician" / "BhaashikMorphologician").exists()
    assert (release_dir / "share" / "applications" / "bhaashik-morphologician.desktop").exists()
    assert (release_dir / "share" / "metainfo" / "org.bhaashik.Morphologician.appdata.xml").exists()
    assert (
        release_dir / "share" / "icons" / "hicolor" / "scalable" / "apps" / "bhaashik-morphologician.svg"
    ).exists()
