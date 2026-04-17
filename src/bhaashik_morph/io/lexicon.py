from __future__ import annotations

import csv
from pathlib import Path
from typing import Protocol

from bhaashik_morph.model.lexicon import LexiconEntry


class LexiconReader(Protocol):
    def read_lexicon(self, file_path: Path) -> list[LexiconEntry]:
        ...


class CSVLexiconReader:
    def read_lexicon(self, file_path: Path) -> list[LexiconEntry]:
        entries: list[LexiconEntry] = []

        with file_path.open(encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            for row in reader:
                if len(row) < 4:
                    continue
                lemma = row[0].strip()
                specific_paradigm = row[2].strip()
                paradigm_category = row[3].strip()
                entries.append(LexiconEntry(lemma, specific_paradigm, paradigm_category))

        return entries

    @staticmethod
    def get_format_name() -> str:
        return "CSV Lexicon Format"
