from pathlib import Path

from bhaashik.morph.io.monodix import (
    ApertiumMonodixWriter,
    CategoryTemplatePardefNaming,
    PardefStrategy,
)
from bhaashik.morph.model.features import (
    FeatureStructure,
    FeatureStructureEntry,
    ParadigmFeatureMap,
    ParadigmFeatureSet,
)
from bhaashik.morph.model.lexicon import LexiconEntry
from bhaashik.morph.model.paradigm import Lemma, ParadigmCategory, SpecificParadigm, WordForm


def test_category_template_strategy_reuses_single_pardef(tmp_path: Path) -> None:
    lemma = Lemma("aba")
    paradigm = SpecificParadigm(lemma)
    paradigm.add_word_form(WordForm.from_text("aba"))
    paradigm.add_word_form(WordForm.from_text("abahi"))
    category = ParadigmCategory("Advrb")
    category.add_specific_paradigm(paradigm)

    fs_one = FeatureStructure(Lemma("XX"), "adv", "", "", "", "", "0", "0")
    fs_two = FeatureStructure(Lemma("XX"), "adv", "", "", "", "", "0", "0")
    feature_set = ParadigmFeatureSet()
    feature_set.add_entry(FeatureStructureEntry(fs_one, fs_one.lemma, ""))
    feature_set.add_entry(FeatureStructureEntry(fs_two, fs_two.lemma, ""))
    feature_map = ParadigmFeatureMap()
    feature_map.add_paradigm_category("Advrb", feature_set)

    lexicon = [
        LexiconEntry("100_gunA", "x", "Advrb"),
        LexiconEntry("100gunA", "x", "Advrb"),
    ]

    output = tmp_path / "category-template.dix"
    ApertiumMonodixWriter(
        script_name="WX",
        pardef_strategy=PardefStrategy.CATEGORY_TEMPLATE,
    ).write_dictionary(output, [category], feature_map, lexicon)

    text = output.read_text(encoding="utf-8")
    assert text.count("<pardef ") == 1
    assert text.count('<par n="aba/__Advrb"/>') == 2


def test_category_template_strategy_can_use_plain_category_names(tmp_path: Path) -> None:
    lemma = Lemma("aba")
    paradigm = SpecificParadigm(lemma)
    paradigm.add_word_form(WordForm.from_text("aba"))
    paradigm.add_word_form(WordForm.from_text("abahi"))
    category = ParadigmCategory("Advrb")
    category.add_specific_paradigm(paradigm)

    fs_one = FeatureStructure(Lemma("XX"), "adv", "", "", "", "", "0", "0")
    fs_two = FeatureStructure(Lemma("XX"), "adv", "", "", "", "", "0", "0")
    feature_set = ParadigmFeatureSet()
    feature_set.add_entry(FeatureStructureEntry(fs_one, fs_one.lemma, ""))
    feature_set.add_entry(FeatureStructureEntry(fs_two, fs_two.lemma, ""))
    feature_map = ParadigmFeatureMap()
    feature_map.add_paradigm_category("Advrb", feature_set)

    lexicon = [
        LexiconEntry("100_gunA", "x", "Advrb"),
        LexiconEntry("100gunA", "x", "Advrb"),
    ]

    output = tmp_path / "category-name-template.dix"
    ApertiumMonodixWriter(
        script_name="WX",
        pardef_strategy=PardefStrategy.CATEGORY_TEMPLATE,
        category_template_pardef_naming=CategoryTemplatePardefNaming.CATEGORY_NAME,
    ).write_dictionary(output, [category], feature_map, lexicon)

    text = output.read_text(encoding="utf-8")
    assert text.count("<pardef ") == 1
    assert '<pardef n="Advrb">' in text
    assert text.count('<par n="Advrb"/>') == 2
