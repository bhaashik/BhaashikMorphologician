from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from bhaashik.morph.model.features import (
    FeatureStructure,
    FeatureStructureEntry,
    ParadigmFeatureMap,
    ParadigmFeatureSet,
)
from bhaashik.morph.model.paradigm import Lemma


FS_PATTERN = re.compile(r"<fs\s+af='([^']*)'([^>]*)>")
ATTR_PATTERN = re.compile(r"(\w+)='([^']*)'")
CATEGORY_PATTERN = re.compile(
    r"(?:\[\[([A-Za-z][A-Za-z0-9_]*)\]\]|(?:^|[>\s])([A-Z][A-Za-z0-9_]+)(?=<fs|[\n\s]))"
)


class FeatureStructureReader(Protocol):
    def read_feature_structures(self, source: Path) -> ParadigmFeatureMap:
        ...


class MarkdownFeatureStructureReader:
    def read_feature_structures(self, source: Path) -> ParadigmFeatureMap:
        feature_map = ParadigmFeatureMap()

        if source.is_dir():
            structured_file = (
                source / "input" / "B_M_M_Word-generation-ver-1.9.0.formatted-structured-for-csv-for-dix-generation.md"
            )
            formatted_file = source / "B_M_M_Word-generation-ver-1.9.0.formatted.txt"

            if structured_file.exists():
                self._read_structured_markdown_file(structured_file, feature_map)
            elif formatted_file.exists():
                self._read_single_file(formatted_file, feature_map)
            else:
                for index in range(1, 14):
                    part_file = source / f"ApertiumDataCreator-part-{index}.md"
                    if part_file.exists():
                        self._read_single_file(part_file, feature_map)
        elif source.is_file():
            source_text = source.read_text(encoding="utf-8")
            if r"\[\[" in source_text or r"\<fs" in source_text:
                self._read_structured_markdown_file(source, feature_map)
            else:
                self._read_single_file(source, feature_map)
        else:
            raise FileNotFoundError(f"Source not found: {source}")

        return feature_map

    def _read_structured_markdown_file(
        self, file_path: Path, feature_map: ParadigmFeatureMap
    ) -> None:
        current_category_name: str | None = None
        current_feature_set: ParadigmFeatureSet | None = None
        pending_feature_structure: FeatureStructure | None = None

        for line in file_path.read_text(encoding="utf-8").splitlines():
            trimmed = line.strip()
            if not trimmed or trimmed.startswith("#") or "[[[TAM Dict" in trimmed:
                continue

            if trimmed.startswith(r"\[\[") and trimmed.endswith(r"\]\]"):
                if (
                    current_category_name is not None
                    and current_feature_set is not None
                    and current_feature_set.feature_structure_set_size > 0
                ):
                    feature_map.add_paradigm_category(current_category_name, current_feature_set)

                current_category_name = trimmed[4:-4].replace(r"\_", "_")
                current_feature_set = ParadigmFeatureSet()
                pending_feature_structure = None
                continue

            if trimmed.startswith(r"\<fs") and current_feature_set is not None:
                unescaped = trimmed.replace(r"\<", "<").replace(r"\>", ">").replace(r"\_", "_")
                pending_feature_structure = self.parse_feature_structure(unescaped)
                continue

            if (
                trimmed.startswith(r"\>\>")
                and pending_feature_structure is not None
                and current_feature_set is not None
            ):
                surface_form = trimmed[4:].replace(r"\_", "_")
                current_feature_set.add_entry(
                    FeatureStructureEntry(
                        pending_feature_structure,
                        pending_feature_structure.lemma,
                        surface_form,
                    )
                )
                pending_feature_structure = None

        if (
            current_category_name is not None
            and current_feature_set is not None
            and current_feature_set.feature_structure_set_size > 0
        ):
            feature_map.add_paradigm_category(current_category_name, current_feature_set)

    def _read_single_file(self, file_path: Path, feature_map: ParadigmFeatureMap) -> None:
        content = file_path.read_text(encoding="utf-8")

        current_category_name: str | None = None
        current_start = 0
        last_end = 0

        for match in CATEGORY_PATTERN.finditer(content):
            category_name = match.group(1) or match.group(2)
            if category_name is None or self._is_explanation_text(category_name):
                continue

            if current_category_name is not None:
                category_content = content[current_start : match.start()]
                self._process_category(current_category_name, category_content, feature_map)

            current_category_name = category_name
            current_start = match.end()
            last_end = match.end()

        if current_category_name is not None and last_end < len(content):
            self._process_category(current_category_name, content[current_start:], feature_map)

    @staticmethod
    def _is_explanation_text(text: str) -> bool:
        return bool(
            re.search(
                r"\b(Root|Step|Direct|Word|Generation|Through|Inverted|Morph|Add|Seperate|Feature|Analyser)\b",
                text,
            )
        )

    def _process_category(
        self, category_name: str, content: str, feature_map: ParadigmFeatureMap
    ) -> None:
        feature_set = ParadigmFeatureSet()

        for match in FS_PATTERN.finditer(content):
            feature_structure = self.parse_feature_structure(match.group(0))
            if feature_structure is None:
                continue
            feature_set.add_entry(
                FeatureStructureEntry(feature_structure, feature_structure.lemma, "")
            )

        if feature_set.feature_structure_set_size > 0:
            feature_map.add_paradigm_category(category_name, feature_set)

    @staticmethod
    def parse_feature_structure(line: str) -> FeatureStructure | None:
        feature_match = FS_PATTERN.search(line)
        if feature_match is None:
            return None

        af_value = feature_match.group(1)
        rest_attributes = feature_match.group(2)

        parts = af_value.split(",")
        if len(parts) < 8:
            parts.extend([""] * (8 - len(parts)))

        additional_features: dict[str, str] = {}
        if rest_attributes.strip():
            for attribute_match in ATTR_PATTERN.finditer(rest_attributes):
                additional_features[attribute_match.group(1)] = attribute_match.group(2)

        return FeatureStructure(
            lemma=Lemma(parts[0]),
            category=parts[1],
            gender=parts[2],
            number=parts[3],
            person=parts[4],
            grammatical_case=parts[5],
            vibhakti=parts[6],
            tam=parts[7],
            additional_features=additional_features,
        )

    @staticmethod
    def get_format_name() -> str:
        return "Markdown Feature Structure Format"
