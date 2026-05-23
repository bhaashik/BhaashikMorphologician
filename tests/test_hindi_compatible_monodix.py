from pathlib import Path

from bhaashik.morph.io.monodix import ApertiumMonodixWriter
from bhaashik.morph.model.features import (
    FeatureStructure,
    FeatureStructureEntry,
    ParadigmFeatureMap,
    ParadigmFeatureSet,
)
from bhaashik.morph.model.lexicon import LexiconEntry
from bhaashik.morph.model.paradigm import Lemma, ParadigmCategory, SpecificParadigm, WordForm
from bhaashik.morph.notation.hindi_monodix import HindiMonodixTagset, load_notation_mapping
from bhaashik.morph.workflows.hindi_compatible_monodix import (
    CustomToHindiMonodixTagConverter,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_custom_to_hindi_converter_maps_feature_structure_to_hindi_tags() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/CustomToHindiMonodix.toml")
    tagset = HindiMonodixTagset(frozenset({"n", "m", "sg", "p3", "obl", "acc"}))
    converter = CustomToHindiMonodixTagConverter(mapping, tagset)
    feature_structure = FeatureStructure(
        lemma=Lemma("Gara"),
        category="n",
        gender="m",
        number="sg",
        person="3",
        grammatical_case="o",
        vibhakti="ko",
        tam="0",
    )

    assert converter(feature_structure) == ["n", "m", "sg", "p3", "obl", "acc"]


def test_custom_to_hindi_converter_handles_legacy_duplicate_vib_tam() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/CustomToHindiMonodix.toml")
    tagset = HindiMonodixTagset(frozenset({"vblex", "inf"}))
    converter = CustomToHindiMonodixTagConverter(mapping, tagset)
    feature_structure = FeatureStructure(
        lemma=Lemma("kara"),
        category="v",
        gender="0",
        number="0",
        person="0",
        grammatical_case="0",
        vibhakti="ba",
        tam="ba",
    )

    assert converter(feature_structure) == ["vblex", "inf"]
    assert converter.stats.unknown == {}


def test_monodix_writer_uses_feature_tag_converter_for_sdefs_and_r_tags(tmp_path: Path) -> None:
    category = ParadigmCategory("Noun_m")
    paradigm = SpecificParadigm(Lemma("Gara"))
    paradigm.add_word_form(WordForm.from_text("Gara"))
    category.add_specific_paradigm(paradigm)

    feature_structure = FeatureStructure(
        lemma=Lemma("Gara"),
        category="n",
        gender="m",
        number="sg",
        person="3",
        grammatical_case="d",
        vibhakti="0",
        tam="0",
    )
    feature_set = ParadigmFeatureSet()
    feature_set.add_entry(FeatureStructureEntry(feature_structure, Lemma("Gara"), "Gara"))
    fs_map = ParadigmFeatureMap()
    fs_map.add_paradigm_category("Noun_m", feature_set)

    output = tmp_path / "sample.dix"
    writer = ApertiumMonodixWriter(
        script_name="WX",
        feature_tag_converter=lambda _feature_structure: ["n", "m", "sg", "p3", "nom"],
    )
    writer.write_dictionary(output, [category], fs_map, [LexiconEntry("Gara", "Gara", "Noun_m")])

    content = output.read_text(encoding="utf-8")
    assert '<sdef n="p3"/>' in content
    assert '<sdef n="3"/>' not in content
    assert '<s n="p3"/>' in content
    assert '<s n="3"/>' not in content
