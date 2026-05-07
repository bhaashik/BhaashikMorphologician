from pathlib import Path
import importlib.util

from bhaashik.morph.fst import MonodixRuntime


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_runtime_analyzes_exact_forms() -> None:
    runtime = MonodixRuntime.from_monodix(PROJECT_ROOT / "tests/fixtures/sample_runtime.dix")

    analyses = runtime.analyze("houses")

    assert len(analyses) == 1
    assert analyses[0].lemma == "house"
    assert analyses[0].tags == ("n", "pl")


def test_runtime_generates_by_lemma_and_tags() -> None:
    runtime = MonodixRuntime.from_monodix(PROJECT_ROOT / "tests/fixtures/sample_runtime.dix")

    generations = runtime.generate("house", "n|pl")

    assert len(generations) == 1
    assert generations[0].surface == "houses"


def test_runtime_handles_inline_lemma_text_in_right_side() -> None:
    runtime = MonodixRuntime.from_monodix(PROJECT_ROOT / "tests/fixtures/sample_runtime.dix")

    generations = runtime.generate("doctorDr.", "abbr")
    analyses = runtime.analyze("doctorDr")

    assert [item.surface for item in generations] == ["doctorDr", "doctorDr."]
    assert {item.lemma for item in analyses} == {"doctorDr."}


def test_runtime_handles_final_regex_entries() -> None:
    runtime = MonodixRuntime.from_monodix(PROJECT_ROOT / "tests/fixtures/sample_runtime.dix")

    analyses = runtime.analyze(",")

    assert len(analyses) == 1
    assert analyses[0].tags == ("cm",)


def test_runtime_builds_exact_transducer() -> None:
    runtime = MonodixRuntime.from_monodix(
        PROJECT_ROOT / "tests/fixtures/sample_runtime.dix",
        build_exact_index=True,
    )

    if not (importlib.util.find_spec("pynini") or importlib.util.find_spec("pyfoma")):
        assert not runtime.exact_index.available
        return

    assert runtime.exact_index.available
    assert runtime.exact_index.backend in {"pynini", "pyfoma"}
    assert "house<n><pl>" in runtime.analyze_with_exact_index("houses")
    assert "houses" in runtime.generate_with_exact_index("house<n><pl>")
