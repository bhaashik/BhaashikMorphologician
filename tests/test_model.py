from bhaashik.morph.model.analysis import MorphologicalAnalysis, MorphologicalUnit
from bhaashik.morph.model.dictionary import MonolingualDictionary
from bhaashik.morph.model.features import FeatureStructure
from bhaashik.morph.model.paradigm import Lemma, WordForm


def test_single_word_unit() -> None:
    unit = MorphologicalUnit("घर")

    assert not unit.is_multi_word
    assert unit.word_count == 1
    assert unit.surface_form == "घर"
    assert unit.get_word(0) == "घर"


def test_multi_word_unit() -> None:
    unit = MorphologicalUnit("देख रहा है")

    assert unit.is_multi_word
    assert unit.word_count == 3
    assert unit.surface_form == "देख रहा है"
    assert unit.get_word(0) == "देख"
    assert unit.get_word(1) == "रहा"
    assert unit.get_word(2) == "है"


def test_empty_unit() -> None:
    unit = MorphologicalUnit("")

    assert unit.word_count == 0
    assert unit.surface_form == ""


def test_unit_from_word_list() -> None:
    unit = MorphologicalUnit(words=["देख", "रहा", "है"])

    assert unit.is_multi_word
    assert unit.word_count == 3
    assert unit.surface_form == "देख रहा है"


def test_unit_equality() -> None:
    assert MorphologicalUnit("घर में") == MorphologicalUnit("घर में")
    assert MorphologicalUnit("घर में") != MorphologicalUnit("घर")


def test_word_form_single_variant() -> None:
    word_form = WordForm.from_text("घर")

    assert word_form.form == "घर"
    assert not word_form.has_variants
    assert word_form.variant_count == 1
    assert word_form.variants == ("घर",)


def test_word_form_multiple_variants() -> None:
    word_form = WordForm.from_text("amIrai/amIre/amIrE")

    assert word_form.form == "amIrai"
    assert word_form.has_variants
    assert word_form.variant_count == 3
    assert word_form.variants == ("amIrai", "amIre", "amIrE")


def test_add_analysis() -> None:
    dictionary = MonolingualDictionary("Hindi")
    lemma = Lemma("घर")
    unit = MorphologicalUnit("घरों")
    feature_structure = FeatureStructure(
        lemma=lemma,
        category="n",
        gender="m",
        number="pl",
        person="",
        grammatical_case="o",
        vibhakti="0",
        tam="0",
    )
    analysis = MorphologicalAnalysis(unit, lemma, feature_structure, "Noun_m")

    dictionary.add_analysis(analysis)

    assert dictionary.contains("घरों")
    assert len(dictionary.get_analyses("घरों")) == 1


def test_multiple_analyses_make_surface_ambiguous() -> None:
    dictionary = MonolingualDictionary("Hindi")
    lemma = Lemma("घर")
    unit = MorphologicalUnit("घरों")

    noun_fs = FeatureStructure(
        lemma=lemma,
        category="n",
        gender="m",
        number="pl",
        person="",
        grammatical_case="o",
        vibhakti="0",
        tam="0",
    )
    verb_fs = FeatureStructure(
        lemma=lemma,
        category="v",
        gender="m",
        number="sg",
        person="",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
    )

    dictionary.add_analysis(MorphologicalAnalysis(unit, lemma, noun_fs, "Noun_m"))
    dictionary.add_analysis(MorphologicalAnalysis(unit, lemma, verb_fs, "Verb"))

    assert dictionary.is_ambiguous("घरों")
    assert len(dictionary.get_analyses("घरों")) == 2


def test_get_surface_forms_for_lemma() -> None:
    dictionary = MonolingualDictionary("Hindi")
    lemma = Lemma("घर")
    feature_structure = FeatureStructure(
        lemma=lemma,
        category="n",
        gender="m",
        number="sg",
        person="",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
    )

    dictionary.add_analysis(MorphologicalAnalysis(MorphologicalUnit("घरों"), lemma, feature_structure, "Noun_m"))
    dictionary.add_analysis(MorphologicalAnalysis(MorphologicalUnit("घर"), lemma, feature_structure, "Noun_m"))

    surfaces = dictionary.get_surface_forms("घर")

    assert len(surfaces) == 2
    assert "घरों" in surfaces
    assert "घर" in surfaces


def test_dictionary_counts() -> None:
    dictionary = MonolingualDictionary("Hindi")
    lemma_one = Lemma("घर")
    lemma_two = Lemma("लड़का")

    feature_one = FeatureStructure(
        lemma=lemma_one,
        category="n",
        gender="m",
        number="sg",
        person="",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
    )
    feature_two = FeatureStructure(
        lemma=lemma_two,
        category="n",
        gender="m",
        number="sg",
        person="",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
    )

    dictionary.add_analysis(
        MorphologicalAnalysis(MorphologicalUnit("घरों"), lemma_one, feature_one, "Noun_m")
    )
    dictionary.add_analysis(
        MorphologicalAnalysis(MorphologicalUnit("लड़का"), lemma_two, feature_two, "Noun_m")
    )

    assert dictionary.surface_form_count == 2
    assert dictionary.lemma_count == 2


def test_empty_dictionary() -> None:
    dictionary = MonolingualDictionary("Hindi")

    assert not dictionary.contains("test")
    assert not dictionary.is_ambiguous("test")
    assert dictionary.surface_form_count == 0
    assert dictionary.lemma_count == 0


def test_dictionary_language() -> None:
    dictionary = MonolingualDictionary("Hindi")
    assert dictionary.language == "Hindi"
