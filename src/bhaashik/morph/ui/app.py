from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from bhaashik.morph.fst import MonodixRuntime
from bhaashik.morph.workflows.ml_ranker_workflow import MorphRankerWorkflowPaths, run_workflow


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

    def load_monodix(self, dix_path: Path, *, build_exact_index: bool = False) -> MonodixRuntime:
        self.runtime = MonodixRuntime.from_monodix(
            dix_path,
            build_exact_index=build_exact_index,
        )
        self.loaded_path = dix_path
        return self.runtime

    def require_runtime(self) -> MonodixRuntime:
        if self.runtime is None:
            raise RuntimeError("Load a monodix file first.")
        return self.runtime


class WorkflowController:
    def run_ml_ranker_workflow(
        self,
        aligned_input: Path,
        output_dir: Path,
        train_config: Path,
        infer_config: Path,
        checkpoint_dir: Path | None = None,
        include_scores: bool = False,
    ) -> dict[str, object]:
        return run_workflow(
            MorphRankerWorkflowPaths(
                aligned_input=aligned_input,
                output_dir=output_dir,
                train_config=train_config,
                infer_config=infer_config,
                checkpoint_dir=checkpoint_dir,
                include_scores=include_scores,
            )
        )


class WorkflowTaskManager:
    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="bhaashik-morph-workflow")

    def submit_ml_ranker_workflow(
        self,
        aligned_input: Path,
        output_dir: Path,
        train_config: Path,
        infer_config: Path,
        checkpoint_dir: Path | None = None,
        include_scores: bool = False,
    ) -> Future[dict[str, object]]:
        controller = WorkflowController()
        return self._executor.submit(
            controller.run_ml_ranker_workflow,
            aligned_input,
            output_dir,
            train_config,
            infer_config,
            checkpoint_dir,
            include_scores,
        )

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
