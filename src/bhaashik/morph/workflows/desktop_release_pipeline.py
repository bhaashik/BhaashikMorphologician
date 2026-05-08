from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from bhaashik.morph.workflows.desktop_publish import DesktopReleasePublishResult, publish_desktop_release
from bhaashik.morph.workflows.desktop_release import DesktopReleasePackagingResult, package_desktop_release


@dataclass(frozen=True, slots=True)
class DesktopReleasePipelinePaths:
    bundle_dir: Path
    release_dir: Path
    publish_root: Path
    repo_root: Path = Path(".")
    latest_tag: str | None = None
    release_tag: str | None = None


@dataclass(frozen=True, slots=True)
class DesktopReleasePipelineResult:
    packaging: DesktopReleasePackagingResult
    publication: DesktopReleasePublishResult


def run_release_pipeline(paths: DesktopReleasePipelinePaths) -> DesktopReleasePipelineResult:
    packaging = package_desktop_release(
        paths.bundle_dir,
        paths.release_dir,
        repo_root=paths.repo_root,
        latest_tag=paths.latest_tag,
    )
    publication = publish_desktop_release(
        packaging.release_dir,
        paths.publish_root,
        release_tag=paths.release_tag or paths.latest_tag,
    )
    return DesktopReleasePipelineResult(packaging=packaging, publication=publication)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Package and publish a desktop release in one step.")
    parser.add_argument(
        "--bundle-dir",
        type=Path,
        default=Path("dist/BhaashikMorphologician"),
        help="Native bundle directory produced by PyInstaller",
    )
    parser.add_argument(
        "--release-dir",
        type=Path,
        default=Path("release/linux/BhaashikMorphologician"),
        help="Output release directory",
    )
    parser.add_argument(
        "--publish-root",
        type=Path,
        default=Path("publish/linux"),
        help="Base directory for published release trees",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root used to generate release notes from git tags",
    )
    parser.add_argument(
        "--latest-tag",
        type=str,
        default=None,
        help="Optional tag name to summarize instead of the latest tag",
    )
    parser.add_argument(
        "--release-tag",
        type=str,
        default=None,
        help="Optional release tag to use instead of the packaged release directory name",
    )
    args = parser.parse_args(argv)

    result = run_release_pipeline(
        DesktopReleasePipelinePaths(
            bundle_dir=args.bundle_dir,
            release_dir=args.release_dir,
            publish_root=args.publish_root,
            repo_root=args.repo_root,
            latest_tag=args.latest_tag,
            release_tag=args.release_tag,
        )
    )
    print(result.publication.published_dir)
