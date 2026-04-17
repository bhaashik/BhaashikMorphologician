from pathlib import Path

from bhaashik_morph.util.tam import TAMMapper


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_basic_mapping() -> None:
    mapper = TAMMapper("Bhojpuri", "Hindi")
    mapper.add_mapping("ba", "nA")
    mapper.add_mapping("yeke", "nA")

    assert mapper.map("ba") == "nA"
    assert mapper.map("yeke") == "nA"


def test_default_mapping() -> None:
    mapper = TAMMapper.create_default_bmm_to_hindi_mapper()

    assert mapper.map("ba") == "nA"
    assert mapper.map("yeke") == "nA"
    assert mapper.map("ilA") == "wA_hE"
    assert mapper.map("wa") == "rahA"
    assert mapper.map("gA") == "gA"


def test_unmapped_value_returns_itself() -> None:
    mapper = TAMMapper("Bhojpuri", "Hindi")
    mapper.add_mapping("ba", "nA")

    assert mapper.map("xyz") == "xyz"


def test_has_mapping() -> None:
    mapper = TAMMapper("Bhojpuri", "Hindi")
    mapper.add_mapping("ba", "nA")

    assert mapper.has_mapping("ba")
    assert not mapper.has_mapping("xyz")


def test_get_all_mappings() -> None:
    mapper = TAMMapper("Bhojpuri", "Hindi")
    mapper.add_mapping("ba", "nA")
    mapper.add_mapping("wa", "rahA")

    mappings = mapper.get_all_mappings()

    assert len(mappings) == 2
    assert "ba" in mappings
    assert "wa" in mappings


def test_language_info() -> None:
    mapper = TAMMapper("Bhojpuri", "Hindi")

    assert mapper.source_lang == "Bhojpuri"
    assert mapper.target_lang == "Hindi"


def test_load_mappings_from_file() -> None:
    mapper = TAMMapper("BMM", "Hindi")
    mapper.load_mappings_from_file(FIXTURES_DIR / "sample_tam_mapping.tsv")

    assert mapper.map("ba") == "nA"
    assert mapper.map("wa") == "rahA"
