from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import argparse
import subprocess


@dataclass(frozen=True, slots=True)
class ReleaseNotesStub:
    latest_tag: str
    previous_tag: str | None
    commit_subjects: tuple[str, ...]

    @property
    def commit_count(self) -> int:
        return len(self.commit_subjects)

    def to_markdown(self) -> str:
        lines = [f"## {self.latest_tag}", ""]
        if self.previous_tag:
            lines.append(f"Compared with `{self.previous_tag}`.")
            lines.append("")
        if self.commit_subjects:
            lines.extend(f"- {subject}" for subject in self.commit_subjects)
        else:
            lines.append("- No commits found in the tag range.")
        lines.append("")
        return "\n".join(lines)


def generate_release_notes_stub(repo_root: Path = Path("."), latest_tag: str | None = None) -> ReleaseNotesStub:
    repo_root = repo_root.resolve()
    resolved_latest_tag = latest_tag or _latest_tag(repo_root)
    tags = _sorted_tags(repo_root)
    if resolved_latest_tag not in tags:
        tags = [tag for tag in tags if tag != resolved_latest_tag]
        tags.insert(0, resolved_latest_tag)
    previous_tag = _previous_tag(tags, resolved_latest_tag)
    commit_subjects = _commit_subjects(repo_root, previous_tag, resolved_latest_tag)
    return ReleaseNotesStub(
        latest_tag=resolved_latest_tag,
        previous_tag=previous_tag,
        commit_subjects=commit_subjects,
    )


def write_release_notes_stub(
    output_path: Path,
    repo_root: Path = Path("."),
    latest_tag: str | None = None,
) -> ReleaseNotesStub:
    stub = generate_release_notes_stub(repo_root, latest_tag=latest_tag)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(stub.to_markdown(), encoding="utf-8")
    return stub


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate a changelog stub for the latest git tag.")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root containing the git metadata",
    )
    parser.add_argument(
        "--latest-tag",
        type=str,
        default=None,
        help="Optional tag name to summarize instead of the latest tag",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output file for the generated markdown stub",
    )
    args = parser.parse_args(argv)

    stub = generate_release_notes_stub(args.repo_root, latest_tag=args.latest_tag)
    markdown = stub.to_markdown()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(markdown, encoding="utf-8")
    else:
        print(markdown, end="")


def _latest_tag(repo_root: Path) -> str:
    tags = _sorted_tags(repo_root)
    if not tags:
        raise RuntimeError("No git tags found in the repository")
    return tags[0]


def _sorted_tags(repo_root: Path) -> list[str]:
    result = _run_git(repo_root, ["tag", "--sort=-version:refname"])
    return [line.strip() for line in result.splitlines() if line.strip()]


def _previous_tag(tags: list[str], latest_tag: str) -> str | None:
    try:
        index = tags.index(latest_tag)
    except ValueError:
        return tags[1] if len(tags) > 1 else None
    if index + 1 < len(tags):
        return tags[index + 1]
    return None


def _commit_subjects(repo_root: Path, previous_tag: str | None, latest_tag: str) -> tuple[str, ...]:
    range_spec = f"{previous_tag}..{latest_tag}" if previous_tag else latest_tag
    result = _run_git(repo_root, ["log", "--format=%s", range_spec])
    subjects = [line.strip() for line in result.splitlines() if line.strip()]
    return tuple(reversed(subjects))


def _run_git(repo_root: Path, args: list[str]) -> str:
    completed = subprocess.run(
        ["git", *args],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout
