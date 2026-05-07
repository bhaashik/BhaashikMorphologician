from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class LanguageConfig:
    code: str
    display_name: str
    script: str
    monodix_path: Path | None = None
    unimorph_path: Path | None = None
    ud_to_monodix_mapping: Path | None = None
    monodix_to_ud_mapping: Path | None = None
    tokenizer_normalization: str = "identity"

    @property
    def language_tag(self) -> str:
        return f"{self.code}_{self.script}"


class LanguageRegistry:
    def __init__(self, languages: list[LanguageConfig] | None = None) -> None:
        self._languages: dict[str, LanguageConfig] = {}
        for language in languages or []:
            self.register(language)

    def register(self, language: LanguageConfig) -> None:
        self._languages[language.code] = language

    def has(self, code: str) -> bool:
        return code in self._languages

    def get(self, code: str) -> LanguageConfig:
        try:
            return self._languages[code]
        except KeyError as exc:
            raise KeyError(f"Unknown language code: {code}") from exc

    def list_codes(self) -> tuple[str, ...]:
        return tuple(sorted(self._languages))


def build_default_language_registry() -> LanguageRegistry:
    return LanguageRegistry(
        [
            LanguageConfig(
                code="hin",
                display_name="Hindi",
                script="Deva",
                monodix_path=Path("input/hindi/apertium-hin.hin.dix"),
                ud_to_monodix_mapping=Path("mappings/UDToHindiMonodix.toml"),
                monodix_to_ud_mapping=Path("mappings/HindiMonodixToUD.toml"),
            ),
            LanguageConfig(
                code="bho",
                display_name="Bhojpuri",
                script="Deva",
            ),
            LanguageConfig(
                code="mag",
                display_name="Magahi",
                script="Deva",
            ),
            LanguageConfig(
                code="mai",
                display_name="Maithili",
                script="Deva",
            ),
        ]
    )


DEFAULT_LANGUAGE_REGISTRY = build_default_language_registry()
