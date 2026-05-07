from __future__ import annotations

import argparse
import json
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DesktopReleasePublishResult:
    release_tag: str
    source_release_dir: Path
    published_dir: Path
    manifest_output: Path


def publish_desktop_release(
    release_dir: Path,
    publish_root: Path,
    *,
    release_tag: str | None = None,
) -> DesktopReleasePublishResult:
    release_dir = release_dir.resolve()
    publish_root = publish_root.resolve()

    if not release_dir.exists():
        raise FileNotFoundError(f"Release directory not found: {release_dir}")

    release_notes_output = release_dir / "RELEASE_NOTES.md"
    if not release_notes_output.exists():
        raise FileNotFoundError(f"Release notes not found: {release_notes_output}")

    resolved_tag = release_tag or _read_release_tag(release_notes_output)
    published_dir = publish_root / resolved_tag

    if published_dir.exists():
        shutil.rmtree(published_dir)
    published_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(release_dir, published_dir)

    manifest_output = published_dir / "publish-manifest.json"
    manifest_output.write_text(
        json.dumps(
            {
                "release_tag": resolved_tag,
                "source_release_dir": str(release_dir),
                "published_dir": str(published_dir),
                "release_notes": str(published_dir / "RELEASE_NOTES.md"),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    return DesktopReleasePublishResult(
        release_tag=resolved_tag,
        source_release_dir=release_dir,
        published_dir=published_dir,
        manifest_output=manifest_output,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Publish a prepared desktop release tree into a versioned directory."
    )
    parser.add_argument(
        "--release-dir",
        type=Path,
        default=Path("release/linux/BhaashikMorphologician"),
        help="Input release directory assembled by the packager",
    )
    parser.add_argument(
        "--publish-root",
        type=Path,
        default=Path("publish/linux"),
        help="Base directory for published release trees",
    )
    parser.add_argument(
        "--release-tag",
        type=str,
        default=None,
        help="Optional tag name to use instead of reading RELEASE_NOTES.md",
    )
    args = parser.parse_args(argv)

    result = publish_desktop_release(
        args.release_dir,
        args.publish_root,
        release_tag=args.release_tag,
    )
    print(result.published_dir)


def _read_release_tag(notes_path: Path) -> str:
    for line in notes_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("## "):
            return line.removeprefix("## ").strip()
    raise ValueError(f"Unable to determine release tag from {notes_path}")
