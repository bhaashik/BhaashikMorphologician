from __future__ import annotations

from pathlib import Path

from bhaashik.morph.io.feature_structures import MarkdownFeatureStructureReader
from bhaashik.morph.io.lexicon import CSVLexiconReader
from bhaashik.morph.io.paradigms import DotPFormatParadigmReader
from bhaashik.morph.model.features import ParadigmFeatureMap
from bhaashik.morph.model.lexicon import LexiconEntry
from bhaashik.morph.model.paradigm import ParadigmCategory


class MarkdownDataLoader:
    """Concrete :class:`~bhaashik.morph.api.DataLoader` for the standard Bhaashik source format.

    Composes :class:`MarkdownFeatureStructureReader`,
    :class:`DotPFormatParadigmReader`, and :class:`CSVLexiconReader` into a
    single orchestrating loader, mirroring Java's ``MarkdownDataLoader``.

    Paradigm loading requires the feature-structure map so it can derive the
    expected word-form count per category — call
    :meth:`load_feature_structures` first, then pass the result to
    :meth:`load_paradigms`.
    """

    def __init__(self) -> None:
        self._fs_reader = MarkdownFeatureStructureReader()
        self._paradigm_reader = DotPFormatParadigmReader()
        self._lexicon_reader = CSVLexiconReader()

    # ------------------------------------------------------------------
    # DataLoader interface
    # ------------------------------------------------------------------

    def load_feature_structures(self, source: Path) -> ParadigmFeatureMap:
        return self._fs_reader.read_feature_structures(source)

    def load_paradigms(
        self, directory: Path, fs_map: ParadigmFeatureMap
    ) -> list[ParadigmCategory]:
        return self._paradigm_reader.read_all_paradigms(
            directory, fs_map.get_word_form_count
        )

    def load_lexicon(self, lexicon_file: Path) -> list[LexiconEntry]:
        return self._lexicon_reader.read_lexicon(lexicon_file)

    @property
    def format_name(self) -> str:
        return "Markdown Feature Structure Format"

    # ------------------------------------------------------------------
    # Convenience: load all three sources in one call
    # ------------------------------------------------------------------

    def load_all(
        self,
        feature_source: Path,
        paradigm_dir: Path,
        lexicon_file: Path,
    ) -> tuple[ParadigmFeatureMap, list[ParadigmCategory], list[LexiconEntry]]:
        """Load feature structures, paradigms, and lexicon in the correct order.

        Returns ``(fs_map, categories, lexicon)`` ready to pass to an exporter.
        """
        fs_map = self.load_feature_structures(feature_source)
        categories = self.load_paradigms(paradigm_dir, fs_map)
        lexicon = self.load_lexicon(lexicon_file)
        return fs_map, categories, lexicon
