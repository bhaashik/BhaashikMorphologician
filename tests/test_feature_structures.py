from pathlib import Path

from bhaashik_morph.io.feature_structures import MarkdownFeatureStructureReader


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_parse_feature_structure() -> None:
    reader = MarkdownFeatureStructureReader()
    feature_structure = reader.parse_feature_structure(
        "<fs af='XX,n,m,pl,3,o,0,0' emph='hI'>"
    )

    assert feature_structure is not None
    assert feature_structure.lemma.lemma_string == "XX"
    assert feature_structure.category == "n"
    assert feature_structure.gender == "m"
    assert feature_structure.number == "pl"
    assert feature_structure.grammatical_case == "o"
    assert feature_structure.additional_features["emph"] == "hI"


def test_read_structured_feature_structures() -> None:
    reader = MarkdownFeatureStructureReader()
    feature_map = reader.read_feature_structures(
        FIXTURES_DIR / "sample_feature_structures_structured.md"
    )

    assert feature_map.num_paradigm_categories == 2
    assert feature_map.get_word_form_count("Noun_m") == 2
    noun_entries = feature_map.get_paradigm_category_fs_set("Noun_m")
    assert noun_entries is not None

    noun_surfaces = {entry.surface_form for entry in noun_entries.entries}
    assert "घर" in noun_surfaces
    assert "घरों" in noun_surfaces


def test_read_unstructured_feature_structures() -> None:
    reader = MarkdownFeatureStructureReader()
    feature_map = reader.read_feature_structures(
        FIXTURES_DIR / "sample_feature_structures_unstructured.txt"
    )

    assert feature_map.num_paradigm_categories == 2
    assert feature_map.get_word_form_count("Noun_m") == 2
    assert feature_map.get_word_form_count("Verb") == 1


def test_directory_source_prefers_structured_input(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()

    structured = input_dir / "B_M_M_Word-generation-ver-1.9.0.formatted-structured-for-csv-for-dix-generation.md"
    structured.write_text(
        (FIXTURES_DIR / "sample_feature_structures_structured.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    reader = MarkdownFeatureStructureReader()
    feature_map = reader.read_feature_structures(tmp_path)

    assert feature_map.get_word_form_count("Noun_m") == 2


def test_read_single_file_handles_mixed_bracketed_and_plain_categories(tmp_path: Path) -> None:
    source = tmp_path / "mixed_feature_structures.txt"
    source.write_text(
        "\n".join(
            [
                "[[Noun_m]]",
                "<fs af='XX,n,m,sg,3,d,0,0'> :: ghar :: ghar",
                "",
                "Adj_All",
                "<fs af='XX,adj,any,any,any,,0,0'>",
                "<fs af='XX,adj,any,any,any,,0,0' emph='y'>",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    reader = MarkdownFeatureStructureReader()
    feature_map = reader.read_feature_structures(source)

    assert feature_map.get_word_form_count("Noun_m") == 1
    assert feature_map.get_word_form_count("Adj_All") == 2
