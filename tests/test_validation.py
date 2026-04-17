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
from bhaashik.morph.util.validation import DixValidator


def make_sample_dix(tmp_path: Path) -> Path:
    lemma = Lemma("Gara")
    paradigm = SpecificParadigm(lemma)
    paradigm.add_word_form(WordForm.from_text("Gara"))
    paradigm.add_word_form(WordForm.from_text("GaroM"))
    category = ParadigmCategory("Noun_m")
    category.add_specific_paradigm(paradigm)

    singular = FeatureStructure(Lemma("XX"), "n", "m", "sg", "3", "d", "0", "0")
    plural = FeatureStructure(Lemma("XX"), "n", "m", "pl", "3", "o", "0", "0")
    feature_set = ParadigmFeatureSet()
    feature_set.add_entry(FeatureStructureEntry(singular, singular.lemma, ""))
    feature_set.add_entry(FeatureStructureEntry(plural, plural.lemma, ""))
    feature_map = ParadigmFeatureMap()
    feature_map.add_paradigm_category("Noun_m", feature_set)

    output = tmp_path / "sample.dix"
    ApertiumMonodixWriter(script_name="WX").write_dictionary(
        output,
        [category],
        feature_map,
        [LexiconEntry("Gara", "Gara", "Noun_m")],
    )
    return output


def test_validate_xml_structure(tmp_path: Path) -> None:
    report = DixValidator().validate_xml_structure(make_sample_dix(tmp_path))
    assert report.ok
    assert not report.issues


def test_validate_xml_structure_fails_for_bad_reference(tmp_path: Path) -> None:
    dix_file = tmp_path / "bad.dix"
    dix_file.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<dictionary>
  <alphabet>abc</alphabet>
  <sdefs><sdef n="n"/></sdefs>
  <pardefs><pardef n="good__N"/></pardefs>
  <section id="main" type="standard">
    <e lm="x"><i>x</i><par n="missing__N"/></e>
  </section>
</dictionary>
""",
        encoding="utf-8",
    )
    report = DixValidator().validate_xml_structure(dix_file)
    assert not report.ok
    assert any("undefined" in issue.message for issue in report.issues)
