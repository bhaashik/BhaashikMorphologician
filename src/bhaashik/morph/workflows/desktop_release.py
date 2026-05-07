from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path

from bhaashik.morph.workflows.release_notes import write_release_notes_stub


@dataclass(frozen=True, slots=True)
class DesktopReleasePackagingResult:
    bundle_output: Path
    release_dir: Path
    release_notes_output: Path


def package_desktop_release(
    bundle_dir: Path,
    release_dir: Path,
    *,
    repo_root: Path = Path("."),
    latest_tag: str | None = None,
) -> DesktopReleasePackagingResult:
    bundle_dir = bundle_dir.resolve()
    release_dir = release_dir.resolve()
    repo_root = repo_root.resolve()

    if not bundle_dir.exists():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")

    if release_dir.exists():
        shutil.rmtree(release_dir)
    release_dir.mkdir(parents=True, exist_ok=True)

    bundle_output = release_dir / bundle_dir.name
    shutil.copytree(bundle_dir, bundle_output)

    packaging_root = Path("packaging/linux").resolve()
    applications_dir = release_dir / "share" / "applications"
    metainfo_dir = release_dir / "share" / "metainfo"
    icons_dir = release_dir / "share" / "icons" / "hicolor" / "scalable" / "apps"
    applications_dir.mkdir(parents=True, exist_ok=True)
    metainfo_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(
        packaging_root / "bhaashik-morphologician.desktop",
        applications_dir / "bhaashik-morphologician.desktop",
    )
    shutil.copy2(
        packaging_root / "org.bhaashik.Morphologician.appdata.xml",
        metainfo_dir / "org.bhaashik.Morphologician.appdata.xml",
    )
    shutil.copy2(Path("assets/icon.svg").resolve(), icons_dir / "bhaashik-morphologician.svg")

    launcher = release_dir / "run-bhaashik-morphologician.sh"
    launcher.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        'exec "$SCRIPT_DIR/BhaashikMorphologician/BhaashikMorphologician" "$@"\n',
        encoding="utf-8",
    )
    launcher.chmod(0o755)

    release_notes_output = release_dir / "RELEASE_NOTES.md"
    write_release_notes_stub(release_notes_output, repo_root=repo_root, latest_tag=latest_tag)

    return DesktopReleasePackagingResult(
        bundle_output=bundle_output,
        release_dir=release_dir,
        release_notes_output=release_notes_output,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Assemble a release directory around a built desktop bundle."
    )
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
    args = parser.parse_args(argv)

    result = package_desktop_release(
        args.bundle_dir,
        args.release_dir,
        repo_root=args.repo_root,
        latest_tag=args.latest_tag,
    )
    print(result.release_dir)
