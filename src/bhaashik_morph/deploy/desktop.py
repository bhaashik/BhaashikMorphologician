from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import subprocess
import sys


@dataclass(slots=True)
class DesktopBuildConfig:
    name: str = "BhaashikMorphologician"
    script_path: Path = Path("src/bhaashik_morph/ui/app.py")
    dist_dir: Path = Path("dist")
    work_dir: Path = Path("build/pyinstaller")
    spec_dir: Path = Path("build/pyinstaller-spec")
    onefile: bool = False
    windowed: bool = True
    clean: bool = True
    noconfirm: bool = True
    icon_path: Path | None = None
    add_data: list[tuple[Path, str]] = field(default_factory=list)
    hidden_imports: list[str] = field(default_factory=list)
    collect_submodules: list[str] = field(default_factory=lambda: ["PySide6"])


def build_pyinstaller_command(config: DesktopBuildConfig) -> list[str]:
    project_root = Path.cwd()
    command = [sys.executable, "-m", "PyInstaller"]
    if config.noconfirm:
        command.append("--noconfirm")
    if config.clean:
        command.append("--clean")
    command.extend(["--name", config.name])
    command.extend(["--distpath", str(config.dist_dir)])
    command.extend(["--workpath", str(config.work_dir)])
    command.extend(["--specpath", str(config.spec_dir)])
    command.append("--windowed" if config.windowed else "--console")
    command.append("--onefile" if config.onefile else "--onedir")

    if config.icon_path is not None:
        command.extend(["--icon", str(config.icon_path.resolve())])

    for source, destination in config.add_data:
        separator = ";" if sys.platform == "win32" else ":"
        source_path = source if source.is_absolute() else (project_root / source)
        command.extend(["--add-data", f"{source_path.resolve()}{separator}{destination}"])

    for module_name in config.hidden_imports:
        command.extend(["--hidden-import", module_name])

    for module_name in config.collect_submodules:
        command.extend(["--collect-submodules", module_name])

    command.append(str(config.script_path))
    return command


def run_pyinstaller_build(config: DesktopBuildConfig) -> subprocess.CompletedProcess[str]:
    try:
        import PyInstaller  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "PyInstaller is not installed in the current environment. "
            "Install the bundle tooling first, for example with the project bundle extra."
        ) from exc

    config.dist_dir.mkdir(parents=True, exist_ok=True)
    config.work_dir.mkdir(parents=True, exist_ok=True)
    config.spec_dir.mkdir(parents=True, exist_ok=True)

    command = build_pyinstaller_command(config)
    result = subprocess.run(
        command,
        check=False,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "PyInstaller build failed.\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )
    return result
