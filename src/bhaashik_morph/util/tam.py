from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class TAMMapper:
    source_lang: str
    target_lang: str
    source_to_target_map: dict[str, str] = field(default_factory=dict)

    def load_mappings_from_file(self, mapping_file: Path) -> None:
        header_skipped = False
        for raw_line in mapping_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if not header_skipped:
                header_skipped = True
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            self.source_to_target_map[parts[0].strip()] = parts[1].strip()

    def add_mapping(self, source_tam: str, target_tam: str) -> None:
        self.source_to_target_map[source_tam] = target_tam

    def map(self, source_tam: str) -> str:
        return self.source_to_target_map.get(source_tam, source_tam)

    def has_mapping(self, source_tam: str) -> bool:
        return source_tam in self.source_to_target_map

    def get_all_mappings(self) -> dict[str, str]:
        return dict(self.source_to_target_map)

    @classmethod
    def create_default_bmm_to_hindi_mapper(cls) -> "TAMMapper":
        mapper = cls("BMM", "Hindi")
        defaults = {
            "gA": "gA",
            "e": "e",
            "kara": "kara",
            "ba": "nA",
            "yeke": "nA",
            "ilA": "wA_hE",
            "wa": "rahA",
            "wa1": "wA_huA",
            "wai": "we_hI",
            "wai1": "wA_huA",
            "ala": "yA_asp",
            "yala1": "yA1_huA",
            "yala": "yA_huA",
            "A": "hE",
            "ila": "yA",
            "ila1": "yA1",
            "yale": "yA",
            "yale1": "yA1",
            "WA": "WA",
            "hE": "hE",
            "kA": "kA",
            "ko": "ko",
            "se": "se",
            "meM": "meM",
            "para": "para",
        }
        for source, target in defaults.items():
            mapper.add_mapping(source, target)
        return mapper
