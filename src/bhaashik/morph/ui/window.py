from __future__ import annotations

from pathlib import Path

try:
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import (
        QCheckBox,
        QFileDialog,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )
    _PYSIDE6_AVAILABLE = True
except ImportError:
    _PYSIDE6_AVAILABLE = False

from bhaashik.morph.ui.app import RuntimeController, WorkflowTaskManager


class MainWindow(QMainWindow):
    def __init__(self, default_dix: Path) -> None:
        super().__init__()
        self.setWindowTitle("Bhaashik Morphologician")
        self.resize(980, 700)

        self._QFileDialog = QFileDialog
        self._QMessageBox = QMessageBox
        self._Qt = Qt
        self.controller = RuntimeController()
        self.workflow_manager = WorkflowTaskManager()
        self._workflow_future = None
        self._workflow_timer = QTimer(self)
        self._workflow_timer.setInterval(200)
        self._workflow_timer.timeout.connect(self._poll_workflow_task)

        root = QWidget()
        layout = QVBoxLayout(root)

        file_group = QGroupBox("Monodix")
        file_layout = QHBoxLayout(file_group)
        self.dix_path_edit = QLineEdit(str(default_dix))
        self.load_button = QPushButton("Load")
        self.browse_button = QPushButton("Browse")
        self.exact_button = QPushButton("Load With Exact FST")
        file_layout.addWidget(QLabel("File"))
        file_layout.addWidget(self.dix_path_edit, 1)
        file_layout.addWidget(self.browse_button)
        file_layout.addWidget(self.load_button)
        file_layout.addWidget(self.exact_button)
        layout.addWidget(file_group)

        grid = QGridLayout()

        analyze_group = QGroupBox("Analyze")
        analyze_layout = QVBoxLayout(analyze_group)
        self.surface_edit = QLineEdit()
        self.surface_edit.setPlaceholderText("Enter a surface form")
        self.analyze_button = QPushButton("Analyze")
        self.analyze_results = QListWidget()
        analyze_layout.addWidget(self.surface_edit)
        analyze_layout.addWidget(self.analyze_button)
        analyze_layout.addWidget(self.analyze_results, 1)
        grid.addWidget(analyze_group, 0, 0)

        generate_group = QGroupBox("Generate")
        generate_layout = QVBoxLayout(generate_group)
        self.lemma_edit = QLineEdit()
        self.lemma_edit.setPlaceholderText("Enter a lemma")
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("Optional tag bundle, e.g. n|m|sg")
        self.generate_button = QPushButton("Generate")
        self.generate_results = QListWidget()
        generate_layout.addWidget(self.lemma_edit)
        generate_layout.addWidget(self.tags_edit)
        generate_layout.addWidget(self.generate_button)
        generate_layout.addWidget(self.generate_results, 1)
        grid.addWidget(generate_group, 0, 1)

        workflow_group = QGroupBox("ML Workflow")
        workflow_layout = QVBoxLayout(workflow_group)
        workflow_grid = QGridLayout()
        self.aligned_input_edit = QLineEdit("reports/morph-aligned.jsonl")
        self.output_dir_edit = QLineEdit("reports/morph-ranker-workflow")
        self.train_config_edit = QLineEdit("configs/morph-train.template.toml")
        self.infer_config_edit = QLineEdit("configs/morph-infer.template.toml")
        self.checkpoint_dir_edit = QLineEdit()
        self.include_scores_check = QCheckBox("Include candidate scores in report")
        self.run_workflow_button = QPushButton("Run ML Workflow")
        workflow_grid.addWidget(QLabel("Aligned input"), 0, 0)
        workflow_grid.addWidget(self.aligned_input_edit, 0, 1)
        workflow_grid.addWidget(QLabel("Output dir"), 1, 0)
        workflow_grid.addWidget(self.output_dir_edit, 1, 1)
        workflow_grid.addWidget(QLabel("Train config"), 2, 0)
        workflow_grid.addWidget(self.train_config_edit, 2, 1)
        workflow_grid.addWidget(QLabel("Infer config"), 3, 0)
        workflow_grid.addWidget(self.infer_config_edit, 3, 1)
        workflow_grid.addWidget(QLabel("Checkpoint dir"), 4, 0)
        workflow_grid.addWidget(self.checkpoint_dir_edit, 4, 1)
        workflow_layout.addLayout(workflow_grid)
        workflow_layout.addWidget(self.include_scores_check)
        workflow_layout.addWidget(self.run_workflow_button)
        grid.addWidget(workflow_group, 1, 0, 1, 2)

        layout.addLayout(grid, 1)

        status_group = QGroupBox("Status")
        status_layout = QVBoxLayout(status_group)
        self.status_box = QTextEdit()
        self.status_box.setReadOnly(True)
        self.status_box.setMinimumHeight(180)
        status_layout.addWidget(self.status_box)
        layout.addWidget(status_group)

        self.setCentralWidget(root)

        self.browse_button.clicked.connect(self._choose_dix)
        self.load_button.clicked.connect(lambda: self._load_runtime(False))
        self.exact_button.clicked.connect(lambda: self._load_runtime(True))
        self.analyze_button.clicked.connect(self._run_analysis)
        self.generate_button.clicked.connect(self._run_generation)
        self.run_workflow_button.clicked.connect(self._run_ml_workflow)

        if default_dix.exists():
            self._load_runtime(False)

    def _choose_dix(self) -> None:
        path, _ = self._QFileDialog.getOpenFileName(
            self,
            "Choose monodix file",
            self.dix_path_edit.text(),
            "Apertium Dictionary (*.dix);;All Files (*)",
        )
        if path:
            self.dix_path_edit.setText(path)

    def _load_runtime(self, build_exact_index: bool) -> None:
        dix_path = Path(self.dix_path_edit.text()).expanduser()
        try:
            runtime = self.controller.load_monodix(
                dix_path,
                build_exact_index=build_exact_index,
            )
        except Exception as exc:
            self._show_error(str(exc))
            return

        backend = (
            f"{runtime.exact_index.backend} exact transducer"
            if runtime.exact_index.available
            else "Python runtime"
        )
        self.status_box.append(
            f"Loaded {dix_path}\n"
            f"  surfaces: {runtime.surface_count}\n"
            f"  lemmas: {runtime.lemma_count}\n"
            f"  backend: {backend}\n"
        )

    def _run_analysis(self) -> None:
        self.analyze_results.clear()
        surface = self.surface_edit.text().strip()
        if not surface:
            return
        try:
            runtime = self.controller.require_runtime()
            results = runtime.analyze(surface)
        except Exception as exc:
            self._show_error(str(exc))
            return

        for result in results:
            self.analyze_results.addItem(
                f"{result.analysis_string}   [{result.pardef_name} | {result.section}]"
            )
        if not results:
            self.analyze_results.addItem("(no analyses)")

    def _run_generation(self) -> None:
        self.generate_results.clear()
        lemma = self.lemma_edit.text().strip()
        tags = self.tags_edit.text().strip() or None
        if not lemma:
            return
        try:
            runtime = self.controller.require_runtime()
            results = runtime.generate(lemma, tags)
        except Exception as exc:
            self._show_error(str(exc))
            return

        for result in results:
            self.generate_results.addItem(
                f"{result.surface}   [{result.tag_bundle or '-'} | {result.pardef_name}]"
            )
        if not results:
            self.generate_results.addItem("(no generated forms)")

    def _run_ml_workflow(self) -> None:
        aligned_input = Path(self.aligned_input_edit.text()).expanduser()
        output_dir = Path(self.output_dir_edit.text()).expanduser()
        train_config = Path(self.train_config_edit.text()).expanduser()
        infer_config = Path(self.infer_config_edit.text()).expanduser()
        checkpoint_text = self.checkpoint_dir_edit.text().strip()
        checkpoint_dir = Path(checkpoint_text).expanduser() if checkpoint_text else None
        if self._workflow_future is not None and not self._workflow_future.done():
            self._show_error("A workflow run is already in progress.")
            return

        self.run_workflow_button.setEnabled(False)
        self.status_box.append(
            "ML workflow started\n"
            f"  aligned input: {aligned_input}\n"
            f"  output dir: {output_dir.resolve()}\n"
        )
        self._workflow_future = self.workflow_manager.submit_ml_ranker_workflow(
            aligned_input=aligned_input,
            output_dir=output_dir,
            train_config=train_config,
            infer_config=infer_config,
            checkpoint_dir=checkpoint_dir,
            include_scores=self.include_scores_check.isChecked(),
        )
        self._workflow_timer.start()

    def _poll_workflow_task(self) -> None:
        if self._workflow_future is None or not self._workflow_future.done():
            return

        self._workflow_timer.stop()
        future = self._workflow_future
        self._workflow_future = None
        self.run_workflow_button.setEnabled(True)
        try:
            result = future.result()
        except Exception as exc:
            self._show_error(str(exc))
            return

        self.status_box.append(
            "ML workflow completed\n"
            f"  checkpoint dir: {result['checkpoint_dir']}\n"
            f"  report: {result['report_output']}\n"
            f"  predictions: {result['predictions_output']}\n"
        )

    def _show_error(self, message: str) -> None:
        self.status_box.append(f"ERROR: {message}\n")
        self._QMessageBox.critical(self, "Bhaashik Morphologician", message)
