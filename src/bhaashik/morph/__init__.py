from __future__ import annotations

from importlib import import_module
from pathlib import Path

__version__ = "0.1.0"

_package_dir = Path(__file__).resolve().parent
_legacy_package_dir = _package_dir.parents[2] / "bhaashik_morph"
__path__ = [str(_package_dir), str(_legacy_package_dir)]


def __getattr__(name: str):
    legacy_package = import_module("bhaashik_morph")
    return getattr(legacy_package, name)
