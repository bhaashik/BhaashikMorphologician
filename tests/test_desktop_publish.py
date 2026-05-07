from __future__ import annotations

import json
from pathlib import Path

from bhaashik.morph.workflows import desktop_publish


def test_publish_desktop_release_promotes_versioned_tree(tmp_path: Path) -> None:
    release_dir = tmp_path / "release" / "linux" / "BhaashikMorphologician"
    release_dir.mkdir(parents=True)
    (release_dir / "BhaashikMorphologician").mkdir()
    (release_dir / "BhaashikMorphologician" / "BhaashikMorphologician").write_text("bundle", encoding="utf-8")
    (release_dir / "RELEASE_NOTES.md").write_text("## v1.2.0\n\n- Release notes\n", encoding="utf-8")

    publish_root = tmp_path / "publish" / "linux"
    result = desktop_publish.publish_desktop_release(release_dir, publish_root)

    assert result.release_tag == "v1.2.0"
    assert result.source_release_dir == release_dir.resolve()
    assert result.published_dir == (publish_root / "v1.2.0").resolve()
    assert result.manifest_output == (publish_root / "v1.2.0" / "publish-manifest.json").resolve()
    assert (publish_root / "v1.2.0" / "RELEASE_NOTES.md").exists()
    assert (publish_root / "v1.2.0" / "BhaashikMorphologician" / "BhaashikMorphologician").exists()

    manifest = json.loads(result.manifest_output.read_text(encoding="utf-8"))
    assert manifest["release_tag"] == "v1.2.0"
    assert manifest["published_dir"] == str(result.published_dir)
