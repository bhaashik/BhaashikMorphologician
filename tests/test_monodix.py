from pathlib import Path
import xml.etree.ElementTree as ET

from bhaashik.morph.io.monodix import ApertiumMonodixWriter
from bhaashik.morph.model.features import (
    FeatureStructure,
    FeatureStructureEntry,
    ParadigmFeatureMap,
    ParadigmFeatureSet,
)
from bhaashik.morph.model.lexicon import LexiconEntry
from bhaashik.morph.model.paradigm import Lemma, ParadigmCategory, SpecificParadigm, WordForm
from bhaashik.morph.util.tam import TAMMapper


def build_sample_data():
    lemma = Lemma("Gara")
    paradigm = SpecificParadigm(lemma)
    paradigm.add_word_form(WordForm.from_text("Gara"))
    paradigm.add_word_form(WordForm.from_text("GaroM"))

    category = ParadigmCategory("Noun_m")
    category.add_specific_paradigm(paradigm)

    singular = FeatureStructure(
        lemma=Lemma("XX"),
        category="n",
        gender="m",
        number="sg",
        person="3",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
    )
    plural = FeatureStructure(
        lemma=Lemma("XX"),
        category="n",
        gender="m",
        number="pl",
        person="3",
        grammatical_case="o",
        vibhakti="0",
        tam="0",
    )

    feature_set = ParadigmFeatureSet()
    feature_set.add_entry(FeatureStructureEntry(singular, singular.lemma, "घर"))
    feature_set.add_entry(FeatureStructureEntry(plural, plural.lemma, "घरों"))

    feature_map = ParadigmFeatureMap()
    feature_map.add_paradigm_category("Noun_m", feature_set)

    lexicon = [LexiconEntry("Gara", "Gara", "Noun_m")]
    return [category], feature_map, lexicon


def test_write_dictionary(tmp_path: Path) -> None:
    categories, feature_map, lexicon = build_sample_data()
    writer = ApertiumMonodixWriter(
        tam_mapper=TAMMapper.create_default_bmm_to_hindi_mapper(),
        script_name="WX",
    )

    output = tmp_path / "sample.dix"
    writer.write_dictionary(output, categories, feature_map, lexicon)

    assert output.exists()
    text = output.read_text(encoding="utf-8")
    assert "<dictionary>" in text
    assert "<pardefs>" in text
    assert "<section id=\"main\" type=\"standard\">" in text
    assert "<par n=\"Gar/a__Noun_m\"/>" in text
    assert "<i>Gar</i>" in text

    root = ET.fromstring(text)
    assert root.tag == "dictionary"


def test_write_dictionary_uses_tam_mapping(tmp_path: Path) -> None:
    lemma = Lemma("kara")
    paradigm = SpecificParadigm(lemma)
    paradigm.add_word_form(WordForm.from_text("kara"))
    paradigm.add_word_form(WordForm.from_text("karat"))

    category = ParadigmCategory("Verb")
    category.add_specific_paradigm(paradigm)

    fs_one = FeatureStructure(
        lemma=Lemma("XX"),
        category="v",
        gender="m",
        number="sg",
        person="3",
        grammatical_case="d",
        vibhakti="0",
        tam="ba",
    )
    fs_two = FeatureStructure(
        lemma=Lemma("XX"),
        category="v",
        gender="m",
        number="sg",
        person="3",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
    )

    feature_set = ParadigmFeatureSet()
    feature_set.add_entry(FeatureStructureEntry(fs_one, fs_one.lemma, ""))
    feature_set.add_entry(FeatureStructureEntry(fs_two, fs_two.lemma, ""))
    feature_map = ParadigmFeatureMap()
    feature_map.add_paradigm_category("Verb", feature_set)

    lexicon = [LexiconEntry("kara", "kara", "Verb")]
    writer = ApertiumMonodixWriter(tam_mapper=TAMMapper.create_default_bmm_to_hindi_mapper())

    output = tmp_path / "verb.dix"
    writer.write_dictionary(output, [category], feature_map, lexicon)
    text = output.read_text(encoding="utf-8")

    assert '<s n="nA"/>' in text


def test_additional_feature_tag_order_matches_java_hashmap_iteration(tmp_path: Path) -> None:
    lemma = Lemma("wU")
    paradigm = SpecificParadigm(lemma)
    paradigm.add_word_form(WordForm.from_text("wU"))
    category = ParadigmCategory("Pro_self")
    category.add_specific_paradigm(paradigm)

    fs = FeatureStructure(
        lemma=Lemma("XX"),
        category="pn",
        gender="0",
        number="0",
        person="2",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
        additional_features={"emph": "y", "hon": "y"},
    )

    feature_set = ParadigmFeatureSet()
    feature_set.add_entry(FeatureStructureEntry(fs, fs.lemma, ""))
    feature_map = ParadigmFeatureMap()
    feature_map.add_paradigm_category("Pro_self", feature_set)

    lexicon = [LexiconEntry("wU", "wU", "Pro_self")]
    writer = ApertiumMonodixWriter(script_name="WX")

    output = tmp_path / "priority.dix"
    writer.write_dictionary(output, [category], feature_map, lexicon)
    text = output.read_text(encoding="utf-8")

    assert '<r><s n="pn"/><s n="2"/><s n="d"/><s n="hon"/><s n="emph"/></r>' in text

    fs_dexis = FeatureStructure(
        lemma=Lemma("XX"),
        category="pn",
        gender="0",
        number="0",
        person="3",
        grammatical_case="0",
        vibhakti="0",
        tam="0",
        additional_features={"emph": "y", "dexis": "y"},
    )
    assert (
        writer._generate_tags_from_feature_structure(fs_dexis)
        == '<s n="pn"/><s n="3"/><s n="dexis"/><s n="emph"/>'
    )

    fs_emph1_hon = FeatureStructure(
        lemma=Lemma("XX"),
        category="pn",
        gender="0",
        number="0",
        person="2",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
        additional_features={"emph1": "y", "hon": "y"},
    )
    assert (
        writer._generate_tags_from_feature_structure(fs_emph1_hon)
        == '<s n="pn"/><s n="2"/><s n="d"/><s n="emph1"/><s n="hon"/>'
    )
