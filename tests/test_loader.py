from __future__ import annotations

from pathlib import Path

from bhaashik.morph.api import DataLoader
from bhaashik.morph.io import MarkdownDataLoader


FIXTURES = Path(__file__).parent / "fixtures"


def test_markdown_data_loader_satisfies_data_loader_protocol() -> None:
    assert isinstance(MarkdownDataLoader(), DataLoader)


def test_format_name() -> None:
    loader = MarkdownDataLoader()
    assert "Markdown" in loader.format_name


def test_load_all_returns_correct_types(tmp_path: Path) -> None:
    paradigm_dir = tmp_path / "paradigms"
    paradigm_dir.mkdir()
    (paradigm_dir / "Noun_m.p").write_text(
        (FIXTURES / "sample_paradigm.p").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    loader = MarkdownDataLoader()
    fs_map, categories, lexicon = loader.load_all(
        feature_source=FIXTURES / "sample_feature_structures_structured.md",
        paradigm_dir=paradigm_dir,
        lexicon_file=FIXTURES / "sample_lexicon.csv",
    )

    assert fs_map.num_paradigm_categories > 0
    assert len(categories) > 0
    assert len(lexicon) > 0


def test_load_paradigms_requires_fs_map_first(tmp_path: Path) -> None:
    paradigm_dir = tmp_path / "paradigms"
    paradigm_dir.mkdir()
    (paradigm_dir / "Noun_m.p").write_text(
        (FIXTURES / "sample_paradigm.p").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    loader = MarkdownDataLoader()
    fs_map = loader.load_feature_structures(FIXTURES / "sample_feature_structures_structured.md")
    categories = loader.load_paradigms(paradigm_dir, fs_map)

    assert all(c.category_name for c in categories)


def test_lexicon_loaded_independently(tmp_path: Path) -> None:
    loader = MarkdownDataLoader()
    lexicon = loader.load_lexicon(FIXTURES / "sample_lexicon.csv")
    assert len(lexicon) > 0
    assert all(e.lemma for e in lexicon)
