from __future__ import annotations

import subprocess
from pathlib import Path

from bhaashik.morph.workflows import release_notes


def test_generate_release_notes_stub_from_git_tags(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "codex@example.com")
    _git(repo, "config", "user.name", "Codex")

    _write_commit(repo, "notes.txt", "initial", "Initial release notes")
    _git(repo, "tag", "-a", "v1.0.0", "-m", "v1.0.0")

    _write_commit(repo, "notes.txt", "second", "Add release notes generator")
    _write_commit(repo, "notes.txt", "third", "Add batch summary export")
    _git(repo, "tag", "-a", "v1.1.0", "-m", "v1.1.0")

    stub = release_notes.generate_release_notes_stub(repo)

    assert stub.latest_tag == "v1.1.0"
    assert stub.previous_tag == "v1.0.0"
    assert stub.commit_subjects == (
        "Add release notes generator",
        "Add batch summary export",
    )
    markdown = stub.to_markdown()
    assert markdown.startswith("## v1.1.0")
    assert "Compared with `v1.0.0`." in markdown
    assert "- Add release notes generator" in markdown
    assert "- Add batch summary export" in markdown


def test_release_notes_main_writes_output_file(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "codex@example.com")
    _git(repo, "config", "user.name", "Codex")

    _write_commit(repo, "notes.txt", "initial", "Initial release notes")
    _git(repo, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
    _write_commit(repo, "notes.txt", "second", "Add release notes generator")
    _git(repo, "tag", "-a", "v1.1.0", "-m", "v1.1.0")

    output = tmp_path / "release-notes.md"
    release_notes.main(["--repo-root", str(repo), "--output", str(output)])

    assert output.read_text(encoding="utf-8").startswith("## v1.1.0")


def _write_commit(repo: Path, filename: str, body: str, message: str) -> None:
    path = repo / filename
    path.write_text(body + "\n", encoding="utf-8")
    _git(repo, "add", filename)
    _git(repo, "commit", "-m", message)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
