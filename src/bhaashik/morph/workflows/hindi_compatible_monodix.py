from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from bhaashik.morph.io.feature_structures import MarkdownFeatureStructureReader
from bhaashik.morph.io.lexicon import CSVLexiconReader
from bhaashik.morph.io.monodix import (
    ApertiumMonodixWriter,
    CategoryTemplatePardefNaming,
    PardefStrategy,
    VibhaktiHandling,
)
from bhaashik.morph.io.paradigms import DotPFormatParadigmReader
from bhaashik.morph.model.features import FeatureStructure, ParadigmFeatureMap
from bhaashik.morph.notation.hindi_monodix import (
    HindiMonodixTagset,
    convert_custom_record_to_hindi_monodix,
    extract_hindi_monodix_tagset,
    load_notation_mapping,
)
from bhaashik.morph.util.validation import DixValidator


@dataclass(frozen=True, slots=True)
class LanguageBuildConfig:
    language: str
    paradigm_dir: Path
    lexicon_file: Path
    output_name: str
    category_template_pardef_naming: CategoryTemplatePardefNaming


@dataclass(frozen=True, slots=True)
class MonodixInventory:
    pardefs: int
    main_entries: int
    sdefs: tuple[str, ...]
    used_tags: tuple[str, ...]


@dataclass(slots=True)
class HindiTagConversionStats:
    unknown: Counter[tuple[str, str]] = field(default_factory=Counter)
    dropped_non_hindi_tags: Counter[str] = field(default_factory=Counter)

    def to_dict(self) -> dict[str, object]:
        return {
            "unknown": {
                f"{slot}={value}": count
                for (slot, value), count in sorted(self.unknown.items())
            },
            "dropped_non_hindi_tags": dict(sorted(self.dropped_non_hindi_tags.items())),
        }


@dataclass(frozen=True, slots=True)
class HindiCompatibleBuildResult:
    language: str
    output: Path
    paradigm_categories: int
    lexicon_entries: int
    skipped_empty_lemma_entries: int
    inventory: MonodixInventory
    xml_valid: bool
    non_hindi_sdefs: tuple[str, ...]
    conversion_stats: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return {
            "language": self.language,
            "output": str(self.output),
            "paradigm_categories": self.paradigm_categories,
            "lexicon_entries": self.lexicon_entries,
            "skipped_empty_lemma_entries": self.skipped_empty_lemma_entries,
            "pardefs": self.inventory.pardefs,
            "main_entries": self.inventory.main_entries,
            "sdefs": len(self.inventory.sdefs),
            "used_tags": len(self.inventory.used_tags),
            "xml_valid": self.xml_valid,
            "non_hindi_sdefs": list(self.non_hindi_sdefs),
            "conversion_stats": self.conversion_stats,
        }


class CustomToHindiMonodixTagConverter:
    def __init__(
        self,
        mapping: dict,
        tagset: HindiMonodixTagset,
        *,
        keep_project_extensions: bool = False,
    ) -> None:
        self.mapping = mapping
        self.tagset = tagset
        self.keep_project_extensions = keep_project_extensions
        self.stats = HindiTagConversionStats()
        self._cache: dict[FeatureStructure, tuple[str, ...]] = {}

    def __call__(self, feature_structure: FeatureStructure) -> list[str]:
        cached = self._cache.get(feature_structure)
        if cached is not None:
            return list(cached)

        values = self._feature_structure_to_custom_record(feature_structure)
        self._normalize_legacy_duplicate_vib_tam(values)
        result = convert_custom_record_to_hindi_monodix(values, self.mapping)

        self.stats.unknown.update(result.unknown)

        tags: list[str] = []
        for tag in result.tags:
            if tag in self.tagset.tags or self.keep_project_extensions:
                tags.append(tag)
                continue
            self.stats.dropped_non_hindi_tags[tag] += 1

        cached_tags = tuple(tags)
        self._cache[feature_structure] = cached_tags
        return list(cached_tags)

    @staticmethod
    def _feature_structure_to_custom_record(
        feature_structure: FeatureStructure,
    ) -> dict[str, str]:
        values = {
            "lemma": feature_structure.lemma.lemma_string,
            "pos": feature_structure.category,
            "gender": feature_structure.gender,
            "number": feature_structure.number,
            "person": feature_structure.person,
            "case": feature_structure.grammatical_case,
            "vib": feature_structure.vibhakti,
            "tam": feature_structure.tam,
        }
        values.update(feature_structure.additional_features)
        return values

    def _normalize_legacy_duplicate_vib_tam(self, values: dict[str, str]) -> None:
        vib = values.get("vib")
        tam = values.get("tam")
        if not vib or not tam or vib != tam:
            return

        vib_values = set(self.mapping.get("vib", {}).get("values", {}))
        tam_values = set(self.mapping.get("tam", {}).get("values", {}))
        if vib not in vib_values and vib in tam_values:
            values["vib"] = "0"
        elif tam not in tam_values and tam in vib_values:
            values["tam"] = "0"


DEFAULT_LANGUAGE_CONFIGS = (
    LanguageBuildConfig(
        language="Bhojpuri",
        paradigm_dir=Path("input/bhojpuri/morphological-paradigms-and-lexicon/paradigms"),
        lexicon_file=Path("input/bhojpuri/morphological-paradigms-and-lexicon/lexicon/dict.final.txt"),
        output_name="bhojpuri-hindi-compatible.dix",
        category_template_pardef_naming=CategoryTemplatePardefNaming.STEM_SUFFIX,
    ),
    LanguageBuildConfig(
        language="Maithili",
        paradigm_dir=Path("input/maithili/morphological-paradigms-and-lexicon/lexicon"),
        lexicon_file=Path("input/maithili/morphological-paradigms-and-lexicon/lexicon/dict.final"),
        output_name="maithili-hindi-compatible.dix",
        category_template_pardef_naming=CategoryTemplatePardefNaming.CATEGORY_NAME,
    ),
    LanguageBuildConfig(
        language="Magahi",
        paradigm_dir=Path("input/magahi/morphological-paradigms-and-lexicon/lexicon"),
        lexicon_file=Path("input/magahi/morphological-paradigms-and-lexicon/lexicon/dict.final"),
        output_name="magahi-hindi-compatible.dix",
        category_template_pardef_naming=CategoryTemplatePardefNaming.CATEGORY_NAME,
    ),
)


def build_hindi_compatible_monodix(
    *,
    feature_source: Path = Path("../ApertiumDataCreator"),
    output_dir: Path = Path("output/hindi-compatible"),
    mapping_path: Path = Path("mappings/CustomToHindiMonodix.toml"),
    hindi_dix: Path = Path("input/hindi/apertium-hin.hin.dix"),
    keep_project_extensions: bool = False,
    languages: tuple[str, ...] = ("Bhojpuri", "Maithili", "Magahi"),
) -> list[HindiCompatibleBuildResult]:
    fs_map = MarkdownFeatureStructureReader().read_feature_structures(feature_source)
    mapping = load_notation_mapping(mapping_path)
    tagset = extract_hindi_monodix_tagset(hindi_dix)

    requested = {language.lower() for language in languages}
    results: list[HindiCompatibleBuildResult] = []
    for config in DEFAULT_LANGUAGE_CONFIGS:
        if config.language.lower() not in requested:
            continue
        results.append(
            _build_language(
                config,
                fs_map,
                output_dir,
                mapping,
                tagset,
                keep_project_extensions=keep_project_extensions,
            )
        )

    _write_summary(output_dir, results)
    return results


def _build_language(
    config: LanguageBuildConfig,
    fs_map: ParadigmFeatureMap,
    output_dir: Path,
    mapping: dict,
    tagset: HindiMonodixTagset,
    *,
    keep_project_extensions: bool,
) -> HindiCompatibleBuildResult:
    paradigm_reader = DotPFormatParadigmReader()
    lexicon_reader = CSVLexiconReader()
    converter = CustomToHindiMonodixTagConverter(
        mapping,
        tagset,
        keep_project_extensions=keep_project_extensions,
    )

    categories = paradigm_reader.read_all_paradigms(
        config.paradigm_dir,
        fs_map.get_word_form_count,
    )
    raw_lexicon = lexicon_reader.read_lexicon(config.lexicon_file)
    lexicon = [entry for entry in raw_lexicon if entry.lemma]
    skipped_empty_lemma_entries = len(raw_lexicon) - len(lexicon)
    output = output_dir / config.output_name

    writer = ApertiumMonodixWriter(
        script_name="WX",
        vibhakti_handling=VibhaktiHandling.ATTACHED,
        pardef_strategy=PardefStrategy.CATEGORY_TEMPLATE,
        category_template_pardef_naming=config.category_template_pardef_naming,
        feature_tag_converter=converter,
    )
    writer.write_dictionary(output, categories, fs_map, lexicon)

    inventory = inspect_monodix_inventory(output)
    xml_report = DixValidator().validate_xml_structure(output)
    non_hindi_sdefs = tuple(tag for tag in inventory.sdefs if tag not in tagset.tags)

    return HindiCompatibleBuildResult(
        language=config.language,
        output=output,
        paradigm_categories=len(categories),
        lexicon_entries=len(raw_lexicon),
        skipped_empty_lemma_entries=skipped_empty_lemma_entries,
        inventory=inventory,
        xml_valid=xml_report.ok,
        non_hindi_sdefs=non_hindi_sdefs,
        conversion_stats=converter.stats.to_dict(),
    )


def inspect_monodix_inventory(path: Path) -> MonodixInventory:
    sdefs: set[str] = set()
    used_tags: set[str] = set()
    pardefs = 0
    main_entries = 0
    in_main = False

    for event, element in ET.iterparse(path, events=("start", "end")):
        if event == "start":
            if element.tag == "section" and element.get("id") == "main":
                in_main = True
            elif element.tag == "pardef":
                pardefs += 1
            elif element.tag == "sdef":
                tag = element.get("n")
                if tag:
                    sdefs.add(tag)
            elif element.tag == "s":
                tag = element.get("n")
                if tag:
                    used_tags.add(tag)
            elif in_main and element.tag == "e":
                main_entries += 1
        else:
            if element.tag == "section" and element.get("id") == "main":
                in_main = False
            element.clear()

    return MonodixInventory(
        pardefs=pardefs,
        main_entries=main_entries,
        sdefs=tuple(sorted(sdefs)),
        used_tags=tuple(sorted(used_tags)),
    )


def _write_summary(output_dir: Path, results: list[HindiCompatibleBuildResult]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "description": "Hindi monodix-compatible Apertium dictionaries for BMM languages",
        "results": [result.to_dict() for result in results],
    }
    (output_dir / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "summary.md").write_text(_format_summary_markdown(results), encoding="utf-8")


def _format_summary_markdown(results: list[HindiCompatibleBuildResult]) -> str:
    lines = [
        "# Hindi-Compatible BMM Monodix Builds",
        "",
        "These files use Hindi monodix tag names in the right-side analyses and `sdefs`.",
        "",
        "| Language | Output | Pardefs | Main entries | Skipped empty lemmas | Sdefs | XML | Non-Hindi sdefs |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |",
    ]
    for result in results:
        lines.append(
            "| "
            f"{result.language} | `{result.output.name}` | {result.inventory.pardefs} | "
            f"{result.inventory.main_entries} | {result.skipped_empty_lemma_entries} | "
            f"{len(result.inventory.sdefs)} | "
            f"{'OK' if result.xml_valid else 'FAILED'} | {len(result.non_hindi_sdefs)} |"
        )
    lines.append("")
    lines.append("Non-Hindi project-extension tags are dropped by default.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Build Hindi monodix-compatible BMM Apertium dictionaries."
    )
    parser.add_argument("--feature-source", type=Path, default=Path("../ApertiumDataCreator"))
    parser.add_argument("--output-dir", type=Path, default=Path("output/hindi-compatible"))
    parser.add_argument(
        "--mapping",
        type=Path,
        default=Path("mappings/CustomToHindiMonodix.toml"),
        help="Custom AF-style to Hindi monodix mapping.",
    )
    parser.add_argument(
        "--hindi-dix",
        type=Path,
        default=Path("input/hindi/apertium-hin.hin.dix"),
        help="Reference Hindi monodix dictionary used for tag compatibility.",
    )
    parser.add_argument(
        "--language",
        action="append",
        choices=["Bhojpuri", "Maithili", "Magahi"],
        help="Language to build. Repeat to select multiple languages.",
    )
    parser.add_argument(
        "--keep-project-extensions",
        action="store_true",
        help="Keep project-extension tags even when absent from the Hindi reference tagset.",
    )
    args = parser.parse_args(argv)

    results = build_hindi_compatible_monodix(
        feature_source=args.feature_source,
        output_dir=args.output_dir,
        mapping_path=args.mapping,
        hindi_dix=args.hindi_dix,
        keep_project_extensions=args.keep_project_extensions,
        languages=tuple(args.language or ["Bhojpuri", "Maithili", "Magahi"]),
    )
    for result in results:
        print(
            f"{result.language}: {result.output} "
            f"({result.inventory.pardefs} pardefs, {result.inventory.main_entries} entries)"
        )


if __name__ == "__main__":
    main()
