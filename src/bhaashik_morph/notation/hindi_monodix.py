from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib


SDEF_PATTERN = re.compile(r'<sdef n="([^"]+)"')
R_PATTERN = re.compile(r"<r>(.*?)</r>", re.DOTALL)
S_TAG_PATTERN = re.compile(r'<s n="([^"]+)"')
AF_PATTERN = re.compile(r"af='([^']+)'")
EXTRA_ATTR_PATTERN = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)='([^']*)'")


@dataclass(frozen=True, slots=True)
class HindiMonodixTagset:
    tags: frozenset[str]

    def contains(self, tag: str) -> bool:
        return tag in self.tags


@dataclass(frozen=True, slots=True)
class NotationConversionResult:
    tags: list[str]
    features: dict[str, str]
    unknown: list[tuple[str, str]]
    invalid_tags: list[str]


def load_notation_mapping(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def extract_hindi_monodix_tagset(path: Path) -> HindiMonodixTagset:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return HindiMonodixTagset(frozenset(SDEF_PATTERN.findall(text)))


def extract_hindi_monodix_bundles(path: Path) -> list[list[str]]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    bundles: list[list[str]] = []
    for block in R_PATTERN.findall(text):
        tags = S_TAG_PATTERN.findall(block)
        if tags:
            bundles.append(tags)
    return bundles


def parse_af(af: str) -> dict[str, str]:
    slots = ["lemma", "pos", "gender", "number", "person", "case", "vib", "tam"]
    result: dict[str, str] = {}
    for index, part in enumerate(af.split(",")):
        value = part.strip()
        if not value:
            continue
        slot = slots[index] if index < len(slots) else f"extra{index}"
        result[slot] = value
    return result


def extract_custom_records(text: str) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    for match in AF_PATTERN.finditer(text):
        values = parse_af(match.group(1))
        line_end = text.find("\n", match.start())
        context = text[match.start() : line_end if line_end != -1 else len(text)]
        for extra_match in EXTRA_ATTR_PATTERN.finditer(context):
            attr_name = extra_match.group(1)
            if attr_name == "af":
                continue
            values[attr_name] = extra_match.group(2)
        records.append(values)
    return records


def parse_tag_bundle(bundle: str, separator: str = "|") -> list[str]:
    return [part.strip() for part in bundle.split(separator) if part.strip()]


def parse_feature_bundle(bundle: str, separator: str = "|") -> dict[str, str]:
    result: dict[str, str] = {}
    for part in bundle.split(separator):
        item = part.strip()
        if not item or "=" not in item:
            continue
        key, value = item.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def format_tag_bundle(tags: list[str], separator: str = "|") -> str:
    return separator.join(tags)


def format_feature_bundle(features: dict[str, str]) -> str:
    return "|".join(f"{key}={value}" for key, value in sorted(features.items()) if value != "")


def convert_custom_record_to_hindi_monodix(
    values: dict[str, str],
    mapping: dict,
    tagset: HindiMonodixTagset | None = None,
) -> NotationConversionResult:
    tags: list[str] = []
    unknown: list[tuple[str, str]] = []

    allowed_extra_tags = set(mapping.get("allowed_extra_tags", []))

    slot_order = mapping.get(
        "slot_order",
        ["pos", "gender", "number", "person", "case", "vib", "tam", "extras"],
    )
    slot_aliases = mapping.get("slot_aliases", {})

    normalized_values = {
        slot_aliases.get(key, key): value for key, value in values.items() if value != ""
    }

    for slot in slot_order:
        if slot == "extras":
            extra_values = normalized_values.get("extras")
            if extra_values:
                for extra_value in extra_values.split("|"):
                    tags.extend(_mapping_values(mapping, "extras", extra_value, unknown))
            for key, value in normalized_values.items():
                if key in {
                    "lemma",
                    "pos",
                    "gender",
                    "number",
                    "person",
                    "case",
                    "vib",
                    "tam",
                }:
                    continue
                tags.extend(_mapping_values(mapping, "extras", f"{key}={value}", unknown, raw=(key, value)))
            continue

        value = normalized_values.get(slot)
        if value is None:
            continue
        tags.extend(_mapping_values(mapping, slot, value, unknown))

    tags = _stable_unique(tags)

    invalid_tags = []
    if tagset is not None:
        invalid_tags = [
            tag
            for tag in tags
            if tag not in tagset.tags and tag not in allowed_extra_tags
        ]
    return NotationConversionResult(tags=tags, features={}, unknown=unknown, invalid_tags=invalid_tags)


def convert_hindi_monodix_tags_to_features(
    tags: list[str],
    mapping: dict,
) -> NotationConversionResult:
    feature_map = mapping.get("tag_map", {})
    features: dict[str, str] = {}
    unknown: list[tuple[str, str]] = []

    for tag in tags:
        mapped = feature_map.get(tag)
        if mapped is None:
            unknown.append(("tag", tag))
            continue
        if isinstance(mapped, dict):
            for key, value in mapped.items():
                if value != "":
                    features[key] = value

    return NotationConversionResult(tags=list(tags), features=features, unknown=unknown, invalid_tags=[])


def convert_feature_record_to_hindi_monodix(
    values: dict[str, str],
    mapping: dict,
    tagset: HindiMonodixTagset | None = None,
) -> NotationConversionResult:
    tags: list[str] = []
    unknown: list[tuple[str, str]] = []
    allowed_extra_tags = set(mapping.get("allowed_extra_tags", []))
    slot_order = mapping.get("slot_order", ["pos", "features", "extras"])
    slot_aliases = mapping.get("slot_aliases", {})

    normalized_values = {
        slot_aliases.get(key, key): value for key, value in values.items() if value != ""
    }

    for slot in slot_order:
        if slot == "pos":
            value = (
                normalized_values.get("pos")
                or normalized_values.get("XPOS")
                or normalized_values.get("xpos")
                or normalized_values.get("UPOS")
                or normalized_values.get("cpos")
            )
            if value is not None:
                tags.extend(_mapping_values(mapping, "pos", value, unknown, raw=("pos", value)))
            continue

        if slot == "features":
            for key, value in normalized_values.items():
                if key in {"pos", "UPOS", "cpos", "XPOS", "xpos"}:
                    continue
                if _should_skip_feature_mapping(normalized_values, key, value):
                    continue
                tags.extend(_mapping_values(mapping, key, value, unknown, raw=(key, value)))
            continue

        if slot == "extras":
            extra_values = normalized_values.get("extras")
            if extra_values:
                for extra_value in extra_values.split("|"):
                    tags.extend(_mapping_values(mapping, "extras", extra_value, unknown))

    tags = _stable_unique(tags)
    invalid_tags = []
    if tagset is not None:
        invalid_tags = [
            tag
            for tag in tags
            if tag not in tagset.tags and tag not in allowed_extra_tags
        ]
    return NotationConversionResult(tags=tags, features=dict(values), unknown=unknown, invalid_tags=invalid_tags)


def _mapping_values(
    mapping: dict,
    slot: str,
    value: str,
    unknown: list[tuple[str, str]],
    raw: tuple[str, str] | None = None,
) -> list[str]:
    slot_mapping = mapping.get(slot, {}).get("values", {})
    mapped = slot_mapping.get(value)
    if mapped is None:
        if raw is None:
            unknown.append((slot, value))
        else:
            unknown.append(raw)
        return []
    if isinstance(mapped, str):
        return [mapped] if mapped else []
    return [item for item in mapped if item]


def _stable_unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def _should_skip_feature_mapping(values: dict[str, str], key: str, value: str) -> bool:
    exact_pos = values.get("pos")
    if key in {"punctype", "punctside"} and exact_pos in {
        "cm",
        "sent",
        "lpar",
        "rpar",
        "lquot",
        "rquot",
        "guio",
    }:
        return True
    if key == "Case" and value == "Acc" and values.get("ObjCase") == "Yes":
        return True
    if key == "case" and value == "acc" and values.get("objcase") == "yes":
        return True
    if key == "Gender" and value == "Com" and values.get("GenderForm") in {"Mf", "Mfn"}:
        return True
    if key == "PronType" and value == "Ind" and values.get("Quantifier") == "Yes":
        return True
    if key == "PronType" and value == "Int" and values.get("Interrogative") == "Yes":
        return True
    if key == "PronType" and value == "Rel" and values.get("Relative") == "Yes":
        return True
    if key == "prontype" and value == "ind" and values.get("quantifier") == "yes":
        return True
    if key == "prontype" and value == "int" and values.get("interrogative") == "yes":
        return True
    if key == "prontype" and value == "rel" and values.get("relative") == "yes":
        return True
    if key == "Polite" and value == "Form":
        return values.get("Honorific") == "Yes" or values.get("Register") == "Form"
    return False
