from pathlib import Path

from bhaashik.morph.io.lexicon import CSVLexiconReader


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_read_lexicon() -> None:
    reader = CSVLexiconReader()
    entries = reader.read_lexicon(FIXTURES_DIR / "sample_lexicon.csv")

    assert len(entries) == 2
    assert entries[0].lemma == "घर"
    assert entries[0].specific_paradigm == "Gara"
    assert entries[0].paradigm_category == "Noun_m"
    assert entries[1].lemma == "लड़का"
