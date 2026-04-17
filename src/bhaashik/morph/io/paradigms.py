from __future__ import annotations

from pathlib import Path
from typing import Callable, Protocol

from bhaashik.morph.model.paradigm import Lemma, ParadigmCategory, SpecificParadigm, WordForm


class ParadigmReader(Protocol):
    def read_paradigm_category(self, file_path: Path, num_forms: int) -> ParadigmCategory:
        ...

    def read_all_paradigms(
        self, directory: Path, form_count_provider: Callable[[str], int]
    ) -> list[ParadigmCategory]:
        ...


class DotPFormatParadigmReader:
    def read_paradigm_category(self, file_path: Path, num_forms: int) -> ParadigmCategory:
        lines = file_path.read_text(encoding="utf-8").splitlines()
        if not lines or not lines[0].strip():
            raise ValueError(f"Empty or malformed paradigm file: {file_path.name}")

        category = ParadigmCategory(lines[0].strip())
        payload_lines = [line.strip() for line in lines[1:] if line.strip()]

        index = 0
        while index < len(payload_lines):
            lemma_string = payload_lines[index]
            index += 1

            paradigm = SpecificParadigm(Lemma(lemma_string))
            for _ in range(num_forms):
                if index >= len(payload_lines):
                    break
                paradigm.add_word_form(WordForm.from_text(payload_lines[index]))
                index += 1

            category.add_specific_paradigm(paradigm)

        return category

    def read_all_paradigms(
        self, directory: Path, form_count_provider: Callable[[str], int]
    ) -> list[ParadigmCategory]:
        if not directory.is_dir():
            raise ValueError(f"Not a directory: {directory}")

        categories: list[ParadigmCategory] = []
        p_files = sorted(path for path in directory.iterdir() if path.suffix == ".p")
        if not p_files:
            raise FileNotFoundError(f"No .p files found in: {directory}")

        for p_file in p_files:
            paradigm_category_name = p_file.stem
            num_forms = form_count_provider(paradigm_category_name)
            if num_forms <= 0:
                continue
            categories.append(self.read_paradigm_category(p_file, num_forms))

        return categories

    def load_paradigms_with_fallback(
        self,
        directory: Path,
        form_count_provider: Callable[[str], int],
        fallback_directories: list[Path] | None = None,
    ) -> list[ParadigmCategory]:
        categories = self.read_all_paradigms(directory, form_count_provider)
        if not fallback_directories:
            return categories

        loaded_names = {category.category_name for category in categories}
        candidate_names = [
            category_name
            for category_name in getattr(form_count_provider, "category_names", [])
            if category_name not in loaded_names and form_count_provider(category_name) > 0
        ]

        for category_name in candidate_names:
            for fallback_directory in fallback_directories:
                file_path = fallback_directory / f"{category_name}.p"
                if not file_path.exists():
                    continue
                categories.append(
                    self.read_paradigm_category(file_path, form_count_provider(category_name))
                )
                loaded_names.add(category_name)
                break

        return categories

    @staticmethod
    def get_format_name() -> str:
        return ".p format (Paradigm files)"
