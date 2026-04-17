from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from bhaashik_morph.cli.main import run_build_monodix


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_run_build_monodix_from_cli_args(tmp_path: Path) -> None:
    paradigm_dir = tmp_path / "paradigms"
    paradigm_dir.mkdir()
    (paradigm_dir / "Noun_m.p").write_text(
        (FIXTURES_DIR / "sample_paradigm.p").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    args = Namespace(
        config=None,
        language="Bhojpuri",
        paradigm_dir=paradigm_dir,
        lexicon_file=FIXTURES_DIR / "sample_lexicon.csv",
        feature_source=FIXTURES_DIR / "sample_feature_structures_structured.md",
        fallback_paradigm_dir=None,
        output=tmp_path / "sample.dix",
        tam_mapping=FIXTURES_DIR / "sample_tam_mapping.tsv",
        script="WX",
        pardef_strategy="LEXICON_STEM_SUFFIX",
        category_template_pardef_naming="STEM_SUFFIX",
        vibhakti_mode="ATTACHED",
        include_alphabet=False,
    )

    run_build_monodix(args)

    output_text = (tmp_path / "sample.dix").read_text(encoding="utf-8")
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

    args = Namespace(
        config=config_file,
        language=None,
        paradigm_dir=None,
        lexicon_file=None,
        feature_source=None,
        fallback_paradigm_dir=None,
        output=None,
        tam_mapping=None,
        script=None,
        pardef_strategy=None,
        category_template_pardef_naming=None,
        vibhakti_mode=None,
        include_alphabet=None,
    )

    run_build_monodix(args)

    output_text = (tmp_path / "config-output.dix").read_text(encoding="utf-8")
    assert "<dictionary>" in output_text
