from pathlib import Path

from bhaashik_morph.io.paradigms import DotPFormatParadigmReader


class DummyFormCountProvider:
    category_names = ["Noun_m", "Verb"]

    def __call__(self, name: str) -> int:
        return 2 if name in {"Noun_m", "Verb"} else 0


def test_load_paradigms_with_fallback(tmp_path: Path) -> None:
    primary = tmp_path / "primary"
    fallback = tmp_path / "fallback"
    primary.mkdir()
    fallback.mkdir()

    (primary / "Noun_m.p").write_text("Noun_m\nGara\nGara\nGaroM\n", encoding="utf-8")
    (fallback / "Verb.p").write_text("Verb\nkara\nkara\nkarat\n", encoding="utf-8")

    categories = DotPFormatParadigmReader().load_paradigms_with_fallback(
        primary,
        DummyFormCountProvider(),
        [fallback],
    )

    names = sorted(category.category_name for category in categories)
    assert names == ["Noun_m", "Verb"]
