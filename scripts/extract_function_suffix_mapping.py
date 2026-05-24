from __future__ import annotations

import sys
from pathlib import Path


def _bootstrap_paths() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    sibling_src = repo_root.parent / "BhaashikPyAlign" / "src"
    for path in (repo_root / "src", sibling_src):
        path_str = str(path)
        if path.exists() and path_str not in sys.path:
            sys.path.insert(0, path_str)


_bootstrap_paths()

from bhaashik.morph.reports.function_suffix_mapping import main  # noqa: E402


if __name__ == "__main__":
    main()
