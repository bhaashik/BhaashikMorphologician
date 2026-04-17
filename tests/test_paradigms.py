from pathlib import Path

from bhaashik_morph.io.paradigms import DotPFormatParadigmReader


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_read_paradigm_category() -> None:
    reader = DotPFormatParadigmReader()
    category = reader.read_paradigm_category(FIXTURES_DIR / "sample_paradigm.p", num_forms=2)

    assert category.category_name == "Noun_m"
    assert len(category.paradigms) == 2

    first = category.paradigms[0]
    assert first.lemma.lemma_string == "Gara"
    assert len(first.word_forms) == 2
    assert first.word_forms[1].form == "GaroM"

    second = category.paradigms[1]
    assert second.word_forms[0].has_variants
    assert second.word_forms[0].variants == ("ladZikA", "ladZike")


def test_read_all_paradigms_skips_zero_form_categories(tmp_path: Path) -> None:
    paradigm_file = tmp_path / "Noun_m.p"
    paradigm_file.write_text("Noun_m\nGara\nGara\nGaroM\n", encoding="utf-8")

    skipped_file = tmp_path / "Verb.p"
    skipped_file.write_text("Verb\nkara\nkara\n", encoding="utf-8")

    reader = DotPFormatParadigmReader()
    categories = reader.read_all_paradigms(
        tmp_path,
        lambda name: 2 if name == "Noun_m" else 0,
    )

    assert len(categories) == 1
    assert categories[0].category_name == "Noun_m"
