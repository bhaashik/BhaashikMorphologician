from __future__ import annotations

from pathlib import Path
from typing import Callable

from bhaashik.morph.model.features import FeatureStructureEntry, ParadigmFeatureMap
from bhaashik.morph.model.lexicon import LexiconEntry
from bhaashik.morph.model.paradigm import ParadigmCategory


# Type alias: maps an (AF-slot, value) pair to a UniMorph dimension string.
UniMorphMapper = Callable[[str, str], str | None]


def _default_mapper(slot: str, value: str) -> str | None:
    """Pass-through: emit ``slot=value`` for slots without an explicit mapping."""
    if not value:
        return None
    return f"{slot}={value}"


class UniMorphExporter:
    """Exports morphological data in `UniMorph <https://unimorph.github.io/>`_ TSV format.

    Each output row is::

        lemma \\t surface_form \\t feature_bundle

    where *feature_bundle* is a semicolon-separated list of UniMorph dimension
    strings (e.g. ``N;SG;MASC;NOM``).

    A custom *feature_mapper* callable can be supplied to translate AF slot/value
    pairs into UniMorph schema strings.  When none is given the exporter falls
    back to a ``slot=value`` pass-through so the output is still useful as a
    diagnostic starting point for building a real mapping.

    This class implements the :class:`~bhaashik.morph.api.MorphologyExporter`
    protocol.
    """

    def __init__(self, feature_mapper: UniMorphMapper | None = None) -> None:
        self._mapper: UniMorphMapper = feature_mapper or _default_mapper

    # ------------------------------------------------------------------
    # MorphologyExporter protocol
    # ------------------------------------------------------------------

    @property
    def format_name(self) -> str:
        return "UniMorph"

    @property
    def file_extension(self) -> str:
        return ".tsv"

    def export(
        self,
        output_file: Path,
        categories: list[ParadigmCategory],
        fs_map: ParadigmFeatureMap,
        lexicon: list[LexiconEntry],
    ) -> None:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        rows = self._generate_rows(categories, fs_map, lexicon)
        output_file.write_text(
            "\n".join("\t".join(row) for row in rows) + "\n",
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # Core generation
    # ------------------------------------------------------------------

    def _generate_rows(
        self,
        categories: list[ParadigmCategory],
        fs_map: ParadigmFeatureMap,
        lexicon: list[LexiconEntry],
    ) -> list[tuple[str, str, str]]:
        """Return ``(lemma, surface_form, feature_bundle)`` triples."""
        rows: list[tuple[str, str, str]] = []

        for category in categories:
            feat_set = fs_map.get_paradigm_category_fs_set(category.category_name)
            if feat_set is None or not feat_set.entries:
                continue

            for paradigm in category.paradigms:
                lemma_str = paradigm.lemma.lemma_string
                word_forms = paradigm.word_forms

                for i, fs_entry in enumerate(feat_set.entries):
                    if i >= len(word_forms):
                        break
                    surface = word_forms[i].form
                    bundle = self._feature_bundle(fs_entry)
                    rows.append((lemma_str, surface, bundle))

        return rows

    def _feature_bundle(self, fs_entry: FeatureStructureEntry) -> str:
        fs = fs_entry.feature_structure
        parts: list[str] = []

        for slot, value in [
            ("pos", fs.category),
            ("gender", fs.gender),
            ("number", fs.number),
            ("person", fs.person),
            ("case", fs.grammatical_case),
            ("vib", fs.vibhakti),
            ("tam", fs.tam),
        ]:
            if value:
                mapped = self._mapper(slot, value)
                if mapped:
                    parts.append(mapped)

        for slot, value in fs.additional_features.items():
            if value:
                mapped = self._mapper(slot, value)
                if mapped:
                    parts.append(mapped)

        return ";".join(parts) if parts else "_"
