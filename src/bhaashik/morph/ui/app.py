from __future__ import annotations

from pathlib import Path

from bhaashik.morph.fst import MonodixRuntime


def main() -> None:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        raise RuntimeError(
            "PySide6 is not installed in the current environment. Install the desktop extra first."
        ) from exc

    from bhaashik.morph.ui.window import MainWindow

    application = QApplication([])
    window = MainWindow(default_dix=Path("input/hindi/apertium-hin.hin.dix"))
    window.show()  # MainWindow is a QMainWindow subclass — show() is inherited directly
    application.exec()


class RuntimeController:
    def __init__(self) -> None:
        self.runtime: MonodixRuntime | None = None
        self.loaded_path: Path | None = None

    def load_monodix(self, dix_path: Path, *, build_pyfoma_index: bool = False) -> MonodixRuntime:
        self.runtime = MonodixRuntime.from_monodix(
            dix_path,
            build_pyfoma_index=build_pyfoma_index,
        )
        self.loaded_path = dix_path
        return self.runtime

    def require_runtime(self) -> MonodixRuntime:
        if self.runtime is None:
            raise RuntimeError("Load a monodix file first.")
        return self.runtime
