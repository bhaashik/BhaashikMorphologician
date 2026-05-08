from __future__ import annotations

from pathlib import Path

from bhaashik.morph.workflows import desktop_release_pipeline
from bhaashik.morph.workflows.desktop_publish import DesktopReleasePublishResult
from bhaashik.morph.workflows.desktop_release import DesktopReleasePackagingResult


def test_run_release_pipeline_packages_then_publishes(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "dist" / "BhaashikMorphologician"
    release_dir = tmp_path / "release" / "linux" / "BhaashikMorphologician"
    publish_root = tmp_path / "publish" / "linux"

    calls: list[tuple[str, Path, Path | None]] = []

    def fake_package_desktop_release(bundle_path: Path, release_path: Path, *, repo_root: Path, latest_tag: str | None):
        calls.append(("package", bundle_path, release_path))
        release_path.mkdir(parents=True, exist_ok=True)
        return DesktopReleasePackagingResult(
            bundle_output=release_path / bundle_path.name,
            release_dir=release_path,
            release_notes_output=release_path / "RELEASE_NOTES.md",
        )

    def fake_publish_desktop_release(release_path: Path, publish_path: Path, *, release_tag: str | None = None):
        calls.append(("publish", release_path, publish_path))
        published_dir = publish_path / (release_tag or "v0.0.0")
        published_dir.mkdir(parents=True, exist_ok=True)
        return DesktopReleasePublishResult(
            release_tag=release_tag or "v0.0.0",
            source_release_dir=release_path,
            published_dir=published_dir,
            manifest_output=published_dir / "publish-manifest.json",
        )

    monkeypatch.setattr(desktop_release_pipeline, "package_desktop_release", fake_package_desktop_release)
    monkeypatch.setattr(desktop_release_pipeline, "publish_desktop_release", fake_publish_desktop_release)

    result = desktop_release_pipeline.run_release_pipeline(
        desktop_release_pipeline.DesktopReleasePipelinePaths(
            bundle_dir=bundle_dir,
            release_dir=release_dir,
            publish_root=publish_root,
            repo_root=tmp_path / "repo",
            latest_tag="v1.2.3",
        )
    )

    assert calls == [
        ("package", bundle_dir, release_dir),
        ("publish", release_dir, publish_root),
    ]
    assert result.packaging.release_dir == release_dir
    assert result.publication.release_tag == "v1.2.3"
    assert result.publication.published_dir == publish_root / "v1.2.3"
