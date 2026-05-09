from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from bhaashik.morph.cli.main import app


FIXTURES_DIR = Path(__file__).parent / "fixtures"
runner = CliRunner()


def test_run_build_monodix_from_cli_args(tmp_path: Path) -> None:
    paradigm_dir = tmp_path / "paradigms"
    paradigm_dir.mkdir()
    (paradigm_dir / "Noun_m.p").write_text(
        (FIXTURES_DIR / "sample_paradigm.p").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    output_path = tmp_path / "sample.dix"
    result = runner.invoke(
        app,
        [
            "build-monodix",
            "--language", "Bhojpuri",
            "--paradigm-dir", str(paradigm_dir),
            "--lexicon-file", str(FIXTURES_DIR / "sample_lexicon.csv"),
            "--feature-source", str(FIXTURES_DIR / "sample_feature_structures_structured.md"),
            "--output", str(output_path),
            "--tam-mapping", str(FIXTURES_DIR / "sample_tam_mapping.tsv"),
            "--script", "WX",
            "--pardef-strategy", "LEXICON_STEM_SUFFIX",
            "--category-template-pardef-naming", "STEM_SUFFIX",
            "--vibhakti-mode", "ATTACHED",
            "--no-include-alphabet",
        ],
    )

    assert result.exit_code == 0, result.output
    output_text = output_path.read_text(encoding="utf-8")
    assert "<dictionary>" in output_text
    assert "<pardefs>" in output_text
    assert "<section id=\"main\" type=\"standard\">" in output_text


def test_run_build_monodix_from_config_file(tmp_path: Path) -> None:
    paradigm_dir = tmp_path / "paradigms"
    paradigm_dir.mkdir()
    (paradigm_dir / "Noun_m.p").write_text(
        (FIXTURES_DIR / "sample_paradigm.p").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    config_file = tmp_path / "build.toml"
    config_file.write_text(
        "\n".join(
            [
                'language = "Bhojpuri"',
                f'paradigm_dir = "{paradigm_dir}"',
                f'lexicon_file = "{FIXTURES_DIR / "sample_lexicon.csv"}"',
                f'feature_source = "{FIXTURES_DIR / "sample_feature_structures_structured.md"}"',
                f'output = "{tmp_path / "config-output.dix"}"',
                f'tam_mapping = "{FIXTURES_DIR / "sample_tam_mapping.tsv"}"',
                'script = "WX"',
                'pardef_strategy = "LEXICON_STEM_SUFFIX"',
                'category_template_pardef_naming = "STEM_SUFFIX"',
                'vibhakti_mode = "ATTACHED"',
                "include_alphabet = false",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["build-monodix", "--config", str(config_file)])

    assert result.exit_code == 0, result.output
    output_text = (tmp_path / "config-output.dix").read_text(encoding="utf-8")
    assert "<dictionary>" in output_text


def test_run_export_unimorph_from_cli_args(tmp_path: Path) -> None:
    paradigm_dir = tmp_path / "paradigms"
    paradigm_dir.mkdir()
    (paradigm_dir / "Noun_m.p").write_text(
        (FIXTURES_DIR / "sample_paradigm.p").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    feature_mapping = tmp_path / "unimorph.toml"
    feature_mapping.write_text(
        "\n".join(
            [
                "[slot_labels]",
                'pos = "UPOS"',
                'gender = "Gender"',
                'number = "Number"',
                "",
                "[values.pos]",
                'n = "NOUN"',
                'v = "VERB"',
                "",
                "[values.gender]",
                'm = "Masc"',
                "",
                "[values.number]",
                'sg = "Sing"',
                'pl = "Plur"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    output_path = tmp_path / "sample.tsv"
    result = runner.invoke(
        app,
        [
            "export-unimorph",
            "--feature-source",
            str(FIXTURES_DIR / "sample_feature_structures_structured.md"),
            "--paradigm-dir",
            str(paradigm_dir),
            "--lexicon-file",
            str(FIXTURES_DIR / "sample_lexicon.csv"),
            "--output",
            str(output_path),
            "--feature-mapping",
            str(feature_mapping),
        ],
    )

    assert result.exit_code == 0, result.output
    output_text = output_path.read_text(encoding="utf-8")
    assert output_text.strip()
    assert "UPOS=NOUN" in output_text
    assert "Gender=Masc" in output_text
    assert "Number=Sing" in output_text
    for line in output_text.splitlines():
        if line.strip():
            assert len(line.split("\t")) == 3
