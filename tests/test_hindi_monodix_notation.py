from pathlib import Path

from bhaashik_morph.notation import (
    convert_custom_record_to_hindi_monodix,
    convert_feature_record_to_hindi_monodix,
    convert_hindi_monodix_tags_to_features,
    extract_custom_records,
    extract_hindi_monodix_bundles,
    extract_hindi_monodix_tagset,
    load_notation_mapping,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_extract_hindi_monodix_tagset_reads_verified_hindi_dix() -> None:
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")
    assert "n" in tagset.tags
    assert "adj" in tagset.tags
    assert "m" in tagset.tags
    assert "sg" in tagset.tags
    assert "p1" in tagset.tags
    assert "obl" in tagset.tags


def test_extract_hindi_monodix_bundles_reads_real_analysis_bundles() -> None:
    bundles = extract_hindi_monodix_bundles(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")

    assert bundles
    assert ["num"] in bundles
    assert ["adj", "ord"] in bundles


def test_convert_custom_record_to_hindi_monodix_tags() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/CustomToHindiMonodix.toml")
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")
    record = extract_custom_records(
        "<fs af='XX,n,m,sg,3,o,0,0' emph1='BI'>"
    )[0]

    result = convert_custom_record_to_hindi_monodix(record, mapping, tagset=tagset)

    assert result.tags[:5] == ["n", "m", "sg", "p3", "obl"]
    assert "emph_exc" in result.tags
    assert result.invalid_tags == ["emph_exc"]


def test_convert_hindi_monodix_tags_to_cpg_features() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/HindiMonodixToCPG.toml")
    result = convert_hindi_monodix_tags_to_features(
        ["prn", "m", "sg", "p3", "obl", "emph_inc"],
        mapping,
    )

    assert result.features["cpos"] == "PRON"
    assert result.features["pos"] == "pn"
    assert result.features["gender"] == "m"
    assert result.features["number"] == "sg"
    assert result.features["person"] == "3"
    assert result.features["case"] == "o"
    assert result.features["emph"] == "inc"


def test_convert_hindi_monodix_tags_to_ud_features() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/HindiMonodixToUD.toml")
    result = convert_hindi_monodix_tags_to_features(
        ["prn", "m", "sg", "p3", "obl", "dem", "emph_exc"],
        mapping,
    )

    assert result.features["UPOS"] == "PRON"
    assert result.features["XPOS"] == "prn"
    assert result.features["Gender"] == "Masc"
    assert result.features["Number"] == "Sing"
    assert result.features["Person"] == "3"
    assert result.features["Case"] == "Obl"
    assert result.features["PronType"] == "Dem"
    assert result.features["Emph"] == "Exc"


def test_convert_hindi_monodix_tags_to_ud_with_extra_information() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/HindiMonodixToUD.toml")
    result = convert_hindi_monodix_tags_to_features(
        ["vblex", "tv", "gna", "obj", "abbr"],
        mapping,
    )

    assert result.features["UPOS"] == "VERB"
    assert result.features["XPOS"] == "vblex"
    assert result.features["Transitivity"] == "Trans"
    assert result.features["VerbForm"] == "Conv"
    assert result.features["Converb"] == "Yes"
    assert result.features["Case"] == "Acc"
    assert result.features["ObjCase"] == "Yes"
    assert result.features["Abbr"] == "Yes"


def test_hindi_monodix_to_ud_mapping_covers_verified_hindi_tag_inventory() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/HindiMonodixToUD.toml")
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")

    missing = sorted(set(tagset.tags) - set(mapping["tag_map"].keys()))

    assert missing == []


def test_convert_ud_features_to_hindi_monodix_tags() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/UDToHindiMonodix.toml")
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")
    result = convert_feature_record_to_hindi_monodix(
        {
            "UPOS": "PRON",
            "Gender": "Masc",
            "Number": "Sing",
            "Person": "3",
            "Case": "Obl",
            "PronType": "Dem",
            "Emph": "Exc",
        },
        mapping,
        tagset=tagset,
    )

    assert result.tags == ["prn", "m", "sg", "p3", "obl", "dem", "emph_exc"]
    assert result.invalid_tags == ["emph_exc"]


def test_convert_ud_features_prefers_xpos_when_present() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/UDToHindiMonodix.toml")
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")
    result = convert_feature_record_to_hindi_monodix(
        {
            "UPOS": "PROPN",
            "XPOS": "na",
            "Gender": "Masc",
            "Number": "Sing",
        },
        mapping,
        tagset=tagset,
    )

    assert result.tags == ["na", "m", "sg"]


def test_convert_ud_quantifier_features_to_hindi_monodix_tags() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/UDToHindiMonodix.toml")
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")
    result = convert_feature_record_to_hindi_monodix(
        {
            "UPOS": "PRON",
            "PronType": "Ind",
            "Quantifier": "Yes",
        },
        mapping,
        tagset=tagset,
    )

    assert result.tags == ["prn", "qnt"]


def test_convert_cpg_features_to_hindi_monodix_tags() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/CPGToHindiMonodix.toml")
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")
    result = convert_feature_record_to_hindi_monodix(
        {
            "pos": "v",
            "gender": "m",
            "number": "sg",
            "person": "3",
            "case": "o",
            "aspect": "prog",
            "transitivity": "trans",
            "emph": "exc",
        },
        mapping,
        tagset=tagset,
    )

    assert result.tags == ["vblex", "m", "sg", "p3", "obl", "prs", "tv", "emph_exc"]
    assert result.invalid_tags == ["emph_exc"]


def test_convert_cpg_quantifier_features_to_hindi_monodix_tags() -> None:
    mapping = load_notation_mapping(PROJECT_ROOT / "mappings/CPGToHindiMonodix.toml")
    tagset = extract_hindi_monodix_tagset(PROJECT_ROOT / "input/hindi/apertium-hin.hin.dix")
    result = convert_feature_record_to_hindi_monodix(
        {
            "cpos": "PRON",
            "pos": "pn",
            "prontype": "ind",
            "quantifier": "yes",
        },
        mapping,
        tagset=tagset,
    )

    assert result.tags == ["prn", "qnt"]
