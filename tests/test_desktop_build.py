from pathlib import Path

from bhaashik.morph.deploy import DesktopBuildConfig, build_pyinstaller_command


def test_build_pyinstaller_command_contains_core_flags() -> None:
    config = DesktopBuildConfig(
        name="MorphClient",
        script_path=Path("src/bhaashik/morph/ui/app.py"),
        dist_dir=Path("dist"),
        work_dir=Path("build/work"),
        spec_dir=Path("build/spec"),
        add_data=[
            (Path("mappings"), "mappings"),
            (Path("input"), "input"),
        ],
        hidden_imports=["bhaashik.morph.ui.window"],
        collect_submodules=["PySide6", "bhaashik.morph"],
    )

    command = build_pyinstaller_command(config)
    command_text = " ".join(str(part) for part in command)

    assert command[0]
    assert command[1:3] == ["-m", "PyInstaller"]
    assert "--name MorphClient" in command_text
    assert "--windowed" in command_text
    assert "--onedir" in command_text
    assert "src/bhaashik/morph/ui/app.py" in command_text
    assert "--hidden-import bhaashik.morph.ui.window" in command_text
    assert "--collect-submodules PySide6" in command_text


def test_build_pyinstaller_command_supports_onefile_console() -> None:
    config = DesktopBuildConfig(
        onefile=True,
        windowed=False,
        add_data=[],
        hidden_imports=[],
        collect_submodules=[],
    )

    command = build_pyinstaller_command(config)

    assert "--onefile" in command
    assert "--console" in command
