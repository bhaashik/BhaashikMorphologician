from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class WXConverter:
    """Thin transliteration wrapper.

    Uses `indic_transliteration` if available. If the dependency is absent,
    same-encoding conversions still work and other conversions raise a clear error.
    """

    def convert(self, text: str, source_encoding: str, target_encoding: str) -> str:
        if not text or source_encoding.lower() == target_encoding.lower():
            return text

        try:
            from indic_transliteration import sanscript
            from indic_transliteration.sanscript import transliterate
        except ImportError as exc:
            raise RuntimeError(
                "WX/script conversion requires the optional dependency "
                "`indic-transliteration`."
            ) from exc

        source = self._normalize_encoding_name(source_encoding, sanscript)
        target = self._normalize_encoding_name(target_encoding, sanscript)
        if source is None or target is None:
            raise ValueError(
                f"Conversion from {source_encoding} to {target_encoding} is not supported"
            )
        return transliterate(text, source, target)

    def wx_to_devanagari(self, wx_text: str) -> str:
        return self.convert(wx_text, "WX", "Devanagari")

    def devanagari_to_wx(self, devanagari_text: str) -> str:
        return self.convert(devanagari_text, "Devanagari", "WX")

    def supports_encoding(self, encoding: str) -> bool:
        try:
            from indic_transliteration import sanscript
        except ImportError:
            return encoding.lower() in {
                "wx",
                "devanagari",
                "bengali",
                "gujarati",
                "gurmukhi",
                "kannada",
                "malayalam",
                "oriya",
                "odia",
                "tamil",
                "telugu",
                "iast",
                "itrans",
                "hk",
                "harvard-kyoto",
                "slp1",
                "velthuis",
            }
        return self._normalize_encoding_name(encoding, sanscript) is not None

    def get_supported_encodings(self) -> list[str]:
        return [
            "WX",
            "Devanagari",
            "Bengali",
            "Gujarati",
            "Gurmukhi",
            "Kannada",
            "Malayalam",
            "Oriya",
            "Tamil",
            "Telugu",
            "IAST",
            "ITRANS",
            "HK",
            "SLP1",
            "Velthuis",
        ]

    @staticmethod
    def _normalize_encoding_name(encoding: str, sanscript_module: object) -> str | None:
        normalized = encoding.lower()
        mapping = {
            "wx": getattr(sanscript_module, "WX", None),
            "devanagari": getattr(sanscript_module, "DEVANAGARI", None),
            "bengali": getattr(sanscript_module, "BENGALI", None),
            "gujarati": getattr(sanscript_module, "GUJARATI", None),
            "gurmukhi": getattr(sanscript_module, "GURMUKHI", None),
            "punjabi": getattr(sanscript_module, "GURMUKHI", None),
            "kannada": getattr(sanscript_module, "KANNADA", None),
            "malayalam": getattr(sanscript_module, "MALAYALAM", None),
            "oriya": getattr(sanscript_module, "ORIYA", None),
            "odia": getattr(sanscript_module, "ORIYA", None),
            "tamil": getattr(sanscript_module, "TAMIL", None),
            "telugu": getattr(sanscript_module, "TELUGU", None),
            "iast": getattr(sanscript_module, "IAST", None),
            "itrans": getattr(sanscript_module, "ITRANS", None),
            "hk": getattr(sanscript_module, "HK", None),
            "harvard-kyoto": getattr(sanscript_module, "HK", None),
            "slp1": getattr(sanscript_module, "SLP1", None),
            "velthuis": getattr(sanscript_module, "VELTHUIS", None),
        }
        return mapping.get(normalized)
