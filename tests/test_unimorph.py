from __future__ import annotations

from pathlib import Path

from bhaashik.morph.api import MorphologyExporter
from bhaashik.morph.io import MarkdownDataLoader, UniMorphExporter
from bhaashik.morph.workflows.unimorph_export import build_unimorph_mapper


FIXTURES = Path(__file__).parent / "fixtures"


def _load_data(tmp_path: Path):
    paradigm_dir = tmp_path / "paradigms"
    paradigm_dir.mkdir()
    (paradigm_dir / "Noun_m.p").write_text(
        (FIXTURES / "sample_paradigm.p").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    loader = MarkdownDataLoader()
    return loader.load_all(
        feature_source=FIXTURES / "sample_feature_structures_structured.md",
        paradigm_dir=paradigm_dir,
        lexicon_file=FIXTURES / "sample_lexicon.csv",
    )


def test_unimorph_exporter_satisfies_protocol() -> None:
    assert isinstance(UniMorphExporter(), MorphologyExporter)


def test_format_name_and_extension() -> None:
    exp = UniMorphExporter()
    assert exp.format_name == "UniMorph"
    assert exp.file_extension == ".tsv"


def test_export_creates_tsv_file(tmp_path: Path) -> None:
    fs_map, categories, lexicon = _load_data(tmp_path)
    output = tmp_path / "out.tsv"

    UniMorphExporter().export(output, categories, fs_map, lexicon)

    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert content.strip()


def test_export_tsv_has_three_columns(tmp_path: Path) -> None:
    fs_map, categories, lexicon = _load_data(tmp_path)
    output = tmp_path / "out.tsv"

    UniMorphExporter().export(output, categories, fs_map, lexicon)

    lines = [ln for ln in output.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert lines, "TSV must not be empty"
    for line in lines:
        cols = line.split("\t")
        assert len(cols) == 3, f"Expected 3 columns, got: {line!r}"


def test_export_feature_bundle_not_empty(tmp_path: Path) -> None:
    fs_map, categories, lexicon = _load_data(tmp_path)
    output = tmp_path / "out.tsv"

    UniMorphExporter().export(output, categories, fs_map, lexicon)

    lines = output.read_text(encoding="utf-8").splitlines()
    for line in lines:
        if line.strip():
            lemma, surface, bundle = line.split("\t")
            assert bundle and bundle != "", f"Empty feature bundle for {lemma}/{surface}"


def test_custom_mapper_is_applied(tmp_path: Path) -> None:
    fs_map, categories, lexicon = _load_data(tmp_path)
    output = tmp_path / "out.tsv"

    def upper_mapper(slot: str, value: str) -> str | None:
        return value.upper() if value else None

    UniMorphExporter(feature_mapper=upper_mapper).export(output, categories, fs_map, lexicon)

    content = output.read_text(encoding="utf-8")
    # All feature values should be uppercase; lowercase letters in bundles would be wrong
    for line in content.splitlines():
        if line.strip():
            bundle = line.split("\t")[2]
            # The bundle uses ';' as separator — values themselves should not have lowercase
            for token in bundle.split(";"):
                if token and token != "_":
                    assert token == token.upper(), f"Expected uppercase token: {token!r}"


def test_hindi_unimorph_preset_builds_expected_mapper() -> None:
    mapper = build_unimorph_mapper(Path("mappings/HindiUniMorph.toml"))

    assert mapper("pos", "n") == "UPOS=NOUN"
    assert mapper("gender", "m") == "Gender=Masc"
    assert mapper("tam", "0") == "TAM=VerbForm=Fin"


def test_apertium_writer_satisfies_exporter_protocol() -> None:
    from bhaashik.morph.io import ApertiumMonodixWriter
    assert isinstance(ApertiumMonodixWriter(), MorphologyExporter)


def test_apertium_writer_format_metadata() -> None:
    from bhaashik.morph.io import ApertiumMonodixWriter
    w = ApertiumMonodixWriter()
    assert w.format_name == "Apertium Monolingual Dictionary"
    assert w.file_extension == ".dix"
