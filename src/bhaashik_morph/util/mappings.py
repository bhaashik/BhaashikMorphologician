from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
import tomllib


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MAPPINGS_DIR = PROJECT_ROOT / "mappings"

AF_PATTERN = re.compile(r"af='([^']+)'")
EXTRA_ATTR_PATTERN = re.compile(r"\b(emph1?|emphasis)='?([\w]+)'?")


@dataclass(frozen=True, slots=True)
class MappingResult:
    features: dict[str, str]
    unknown: list[tuple[str, str]]


def load_mapping(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def parse_af(af: str) -> dict[str, str]:
    slots = ["lemma", "pos", "gend", "num", "per", "vib", "tam", "tam2"]
    parts = af.split(",")
    result: dict[str, str] = {}
    for index, part in enumerate(parts):
        value = part.strip()
        if not value:
            continue
        slot = slots[index] if index < len(slots) else f"extra{index}"
        result[slot] = value
    return result


def extract_af_records(text: str) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    for match in AF_PATTERN.finditer(text):
        values = parse_af(match.group(1))
        line_end = text.find("\n", match.start())
        context = text[match.start() : line_end if line_end != -1 else len(text)]
        for extra_match in EXTRA_ATTR_PATTERN.finditer(context):
            values[extra_match.group(1)] = extra_match.group(2)
        records.append(values)
    return records


def flatten_pos_map(pos_map: dict) -> dict[str, dict[str, str]]:
    flattened: dict[str, dict[str, str]] = defaultdict(dict)
    for compound_key, value in pos_map.items():
        if "." not in compound_key:
            flattened[compound_key] = value
            continue
        pos_key, nested_key = compound_key.split(".", 1)
        flattened[pos_key][nested_key] = value
    return dict(flattened)


def map_features(values: dict[str, str], mapping: dict) -> MappingResult:
    slot_alias = {
        "gend": "gender",
        "num": "number",
        "per": "person",
        "case": "case",
        "vib": "vib",
        "tam": "tam",
        "tam2": "tam",
        "emph": "emph",
        "emph1": "emph",
        "pos": "pos",
    }

    features_map = mapping.get("features", {})
    pos_map = flatten_pos_map(mapping.get("pos_map", {}))
    pos_patterns = mapping.get("pos_patterns", [])
    tam_entries = {entry["value"]: entry.get("set", {}) for entry in mapping.get("tam_map", [])}
    case_from_tam = mapping.get("case_from_tam", {})
    extra_sources = mapping.get("extra_sources", {})
    fallback = mapping.get("fallback", {})

    output: dict[str, str] = {}
    unknown: list[tuple[str, str]] = []

    pos_value = values.get("pos")
    if pos_value:
        pos_entry = pos_map.get(pos_value)
        if pos_entry:
            output.update(pos_entry.get("features", {}))
            for key in ("upos", "xpos", "pos", "cpos"):
                if key in pos_entry and pos_entry[key] != "":
                    output[key] = pos_entry[key]
        else:
            matched = False
            for pattern_entry in pos_patterns:
                pattern = pattern_entry.get("pattern")
                if pattern and re.search(pattern, pos_value):
                    for key, mapped_value in pattern_entry.items():
                        if key != "pattern" and mapped_value != "":
                            output[key] = mapped_value
                    matched = True
                    break
            if not matched:
                unknown.append(("pos", pos_value))

    misc_unknown: list[str] = []
    for raw_slot, value in values.items():
        slot = slot_alias.get(raw_slot, raw_slot)
        if slot == "pos":
            continue
        if slot == "tam":
            if value in case_from_tam:
                output["Case"] = case_from_tam[value]
            if value in tam_entries:
                output.update({key: mapped for key, mapped in tam_entries[value].items() if mapped != ""})
            else:
                unknown.append((slot, value))
                misc_unknown.append(f"{raw_slot}={value}")
            continue

        feature_spec = features_map.get(slot)
        if feature_spec and "values" in feature_spec:
            mapped = feature_spec["values"].get(value)
            if mapped is not None:
                if mapped != "":
                    target_key = _feature_output_key(slot, mapping)
                    output[target_key] = mapped
            else:
                unknown.append((slot, value))
                misc_unknown.append(f"{raw_slot}={value}")
        elif raw_slot in extra_sources:
            output[extra_sources[raw_slot]] = value
        elif raw_slot != "lemma":
            unknown.append((slot, value))
            misc_unknown.append(f"{raw_slot}={value}")

    if misc_unknown and fallback.get("store_unknown_in_misc"):
        misc_key = fallback.get("misc_key", "Other")
        output[misc_key] = "|".join(misc_unknown)
    if misc_unknown and fallback.get("store_unknown_in_extra"):
        extra_key = fallback.get("extra_key", "Other")
        output[extra_key] = "|".join(misc_unknown)

    return MappingResult(features=output, unknown=unknown)


def format_feature_bundle(features: dict[str, str]) -> str:
    return "|".join(f"{key}={value}" for key, value in sorted(features.items()) if value != "")


def parse_af_values_from_file(path: Path) -> dict[str, Counter]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    values: dict[str, Counter] = defaultdict(Counter)
    for record in extract_af_records(text):
        for slot, value in record.items():
            values[slot][value] += 1
    return values


def coverage_report(values: dict[str, Counter], mapping: dict) -> dict[str, dict]:
    features_map = mapping.get("features", {})
    pos_known = set(flatten_pos_map(mapping.get("pos_map", {})).keys())
    tam_known = {entry.get("value") for entry in mapping.get("tam_map", []) if entry.get("value")}
    tam_known.update(mapping.get("case_from_tam", {}).keys())

    slot_map = {
        "gend": "gender",
        "num": "number",
        "per": "person",
        "case": "case",
        "vib": "vib",
        "tam": "tam",
        "tam2": "tam",
        "emph": "emph",
        "emph1": "emph",
        "pos": "pos",
    }

    report: dict[str, dict] = {}
    for slot, counter in values.items():
        normalized = slot_map.get(slot, slot)
        if normalized == "pos":
            known = pos_known
        elif normalized == "tam":
            known = tam_known
        else:
            known = set(features_map.get(normalized, {}).get("values", {}).keys())

        known_count = 0
        unknown_counter: Counter = Counter()
        for value, count in counter.items():
            if value in known:
                known_count += count
            else:
                unknown_counter[value] += count

        report[slot] = {
            "total": sum(counter.values()),
            "known": known_count,
            "unknown_top": unknown_counter.most_common(20),
        }
    return report


def _feature_output_key(slot: str, mapping: dict) -> str:
    target = str(mapping.get("meta", {}).get("target", "")).lower()
    if "ud" in target:
        names = {
            "gender": "Gender",
            "number": "Number",
            "person": "Person",
            "case": "Case",
            "polarity": "Polarity",
            "emph": "Emph",
            "vib": "vib",
        }
        return names.get(slot, slot)
    names = {
        "gender": "gender",
        "number": "number",
        "person": "person",
        "case": "case",
        "polarity": "polarity",
        "emph": "emph",
        "vib": "vib",
    }
    return names.get(slot, slot)
