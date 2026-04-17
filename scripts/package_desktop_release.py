from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def main() -> None:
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
    args = parser.parse_args()

    bundle_dir = args.bundle_dir.resolve()
    release_dir = args.release_dir.resolve()

    if not bundle_dir.exists():
        raise SystemExit(f"Bundle directory not found: {bundle_dir}")

    if release_dir.exists():
        shutil.rmtree(release_dir)
    release_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(bundle_dir, release_dir / bundle_dir.name)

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

    print(release_dir)


if __name__ == "__main__":
    main()
