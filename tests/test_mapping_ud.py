from pathlib import Path

from bhaashik_morph.util.mappings import (
    DEFAULT_MAPPINGS_DIR,
    coverage_report,
    extract_af_records,
    format_feature_bundle,
    load_mapping,
    map_features,
    parse_af_values_from_file,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_default_ud_mapping_file_loads() -> None:
    mapping = load_mapping(DEFAULT_MAPPINGS_DIR / "ShaktiToUDV2-morph.toml")
    assert mapping["meta"]["target"].startswith("UD")


def test_map_features_with_ud_mapping() -> None:
    mapping = load_mapping(DEFAULT_MAPPINGS_DIR / "ShaktiToUDV2-morph.toml")
    record = {"lemma": "XX", "pos": "n", "gend": "m", "num": "pl", "per": "3", "vib": "o", "tam": "0", "emph": "hI"}
    result = map_features(record, mapping)

    assert result.features["upos"] == "NOUN"
    assert result.features["Gender"] == "Masc"
    assert result.features["Number"] == "Plur"
    assert result.features["Person"] == "3"
    assert result.features["vib"] == "Obl"
    assert format_feature_bundle(result.features)


def test_extract_af_records() -> None:
    text = (FIXTURES_DIR / "sample_af_input.txt").read_text(encoding="utf-8")
    records = extract_af_records(text)

    assert len(records) == 2
    assert records[0]["emph"] == "hI"
    assert records[1]["tam2"] == "ba"


def test_coverage_report() -> None:
    mapping = load_mapping(DEFAULT_MAPPINGS_DIR / "ShaktiToUDV2-morph.toml")
    values = parse_af_values_from_file(FIXTURES_DIR / "sample_af_input.txt")
    report = coverage_report(values, mapping)

    assert "pos" in report
    assert report["pos"]["total"] >= 2


def test_custom_mapping_file_from_editor_style_text(tmp_path: Path) -> None:
    custom_mapping = tmp_path / "Custom.toml"
    custom_mapping.write_text(
        """
[meta]
source = "test"
target = "Custom"

[pos_map]
n.pos = "noun"

[features.gender.values]
m = "masc"

[features.number.values]
pl = "plural"

[case_from_tam]

[[tam_map]]
value = "0"
set.form = "finite"

[fallback]
store_unknown_in_extra = true
extra_key = "Unknown"

[extra_sources]
""".strip()
        + "\n",
        encoding="utf-8",
    )

    mapping = load_mapping(custom_mapping)
    result = map_features({"pos": "n", "gend": "m", "num": "pl", "tam": "0"}, mapping)

    assert result.features["pos"] == "noun"
    assert result.features["gender"] == "masc"
    assert result.features["number"] == "plural"
    assert result.features["form"] == "finite"
