from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import re
import xml.etree.ElementTree as ET


@dataclass(frozen=True, slots=True)
class MonodixAnalysisResult:
    surface: str
    lemma: str
    tags: tuple[str, ...]
    pardef_name: str
    section: str

    @property
    def analysis_string(self) -> str:
        if self.tags:
            return f"{self.lemma}<{'><'.join(self.tags)}>"
        return self.lemma

    @property
    def tag_bundle(self) -> str:
        return "|".join(self.tags)


@dataclass(frozen=True, slots=True)
class MonodixGenerationResult:
    lemma: str
    surface: str
    tags: tuple[str, ...]
    pardef_name: str
    section: str

    @property
    def analysis_string(self) -> str:
        if self.tags:
            return f"{self.lemma}<{'><'.join(self.tags)}>"
        return self.lemma

    @property
    def tag_bundle(self) -> str:
        return "|".join(self.tags)


@dataclass(frozen=True, slots=True)
class MonodixRule:
    surface_suffix: str
    lemma_suffix: str
    tags: tuple[str, ...]
    regex_pattern: str | None = None

    @property
    def has_regex(self) -> bool:
        return self.regex_pattern is not None


@dataclass(frozen=True, slots=True)
class MonodixLexiconEntry:
    lemma: str
    pardef_name: str
    section: str


@dataclass(slots=True)
class MonodixExactIndex:
    surface_acceptor: object | None
    analysis_acceptor: object | None
    exact_transducer: object | None = None
    inverse_transducer: object | None = None
    backend: str = ""

    @property
    def available(self) -> bool:
        return (
            self.surface_acceptor is not None
            and self.analysis_acceptor is not None
            and self.exact_transducer is not None
        )


@dataclass(slots=True)
class MonodixRuntime:
    monodix_path: Path
    rules_by_pardef: dict[str, list[MonodixRule]]
    lexicon_entries: list[MonodixLexiconEntry]
    surface_to_analyses: dict[str, list[MonodixAnalysisResult]]
    lemma_to_generations: dict[str, list[MonodixGenerationResult]]
    regex_entries: list[tuple[re.Pattern[str], MonodixAnalysisResult]]
    sdefs: frozenset[str] = field(default_factory=frozenset)
    exact_index: MonodixExactIndex = field(
        default_factory=lambda: MonodixExactIndex(None, None)
    )

    @classmethod
    def from_monodix(
        cls,
        monodix_path: Path,
        *,
        build_exact_index: bool = False,
        build_pyfoma_index: bool | None = None,
    ) -> MonodixRuntime:
        if build_pyfoma_index:
            build_exact_index = True
        root = ET.parse(monodix_path).getroot()
        sdefs = frozenset(
            sdef.attrib["n"] for sdef in root.findall("./sdefs/sdef") if "n" in sdef.attrib
        )
        rules_by_pardef = cls._parse_pardefs(root)
        lexicon_entries = cls._parse_sections(root)
        surface_to_analyses: dict[str, list[MonodixAnalysisResult]] = defaultdict(list)
        lemma_to_generations: dict[str, list[MonodixGenerationResult]] = defaultdict(list)
        regex_entries: list[tuple[re.Pattern[str], MonodixAnalysisResult]] = []

        for entry in lexicon_entries:
            for rule in rules_by_pardef.get(entry.pardef_name, []):
                if rule.has_regex:
                    regex_entries.append(
                        (
                            re.compile(rule.regex_pattern or ""),
                            MonodixAnalysisResult(
                                surface=rule.regex_pattern or "",
                                lemma=entry.lemma + rule.lemma_suffix,
                                tags=rule.tags,
                                pardef_name=entry.pardef_name,
                                section=entry.section,
                            ),
                        )
                    )
                    continue

                surface = entry.lemma + rule.surface_suffix
                lemma = entry.lemma + rule.lemma_suffix
                analysis = MonodixAnalysisResult(
                    surface=surface,
                    lemma=lemma,
                    tags=rule.tags,
                    pardef_name=entry.pardef_name,
                    section=entry.section,
                )
                generation = MonodixGenerationResult(
                    lemma=lemma,
                    surface=surface,
                    tags=rule.tags,
                    pardef_name=entry.pardef_name,
                    section=entry.section,
                )
                surface_to_analyses[surface].append(analysis)
                lemma_to_generations[lemma].append(generation)

        runtime = cls(
            monodix_path=monodix_path,
            rules_by_pardef=rules_by_pardef,
            lexicon_entries=lexicon_entries,
            surface_to_analyses=surface_to_analyses,
            lemma_to_generations=lemma_to_generations,
            regex_entries=regex_entries,
            sdefs=sdefs,
        )

        if build_exact_index:
            runtime.exact_index = runtime.build_exact_index()

        return runtime

    @staticmethod
    def _parse_pardefs(root: ET.Element) -> dict[str, list[MonodixRule]]:
        rules_by_pardef: dict[str, list[MonodixRule]] = defaultdict(list)
        for pardef in root.findall(".//pardef"):
            pardef_name = pardef.attrib.get("n")
            if not pardef_name:
                continue
            for entry in pardef.findall("e"):
                p_node = entry.find("p")
                if p_node is None:
                    continue
                left_node = p_node.find("l")
                right_node = p_node.find("r")
                if right_node is None:
                    continue
                surface_suffix = _extract_monodix_text(left_node) if left_node is not None else ""
                lemma_suffix = _extract_monodix_inline_text(right_node)
                tags = tuple(s.attrib["n"] for s in right_node.findall("s") if "n" in s.attrib)
                re_node = entry.find("re")
                regex_pattern = _extract_monodix_text(re_node) if re_node is not None else None
                rules_by_pardef[pardef_name].append(
                    MonodixRule(
                        surface_suffix=surface_suffix,
                        lemma_suffix=lemma_suffix,
                        tags=tags,
                        regex_pattern=regex_pattern,
                    )
                )
        return dict(rules_by_pardef)

    @staticmethod
    def _parse_sections(root: ET.Element) -> list[MonodixLexiconEntry]:
        entries: list[MonodixLexiconEntry] = []
        for section in root.findall("./section"):
            section_id = section.attrib.get("id", "")
            for entry in section.findall("e"):
                par = entry.find("par")
                if par is None or "n" not in par.attrib:
                    continue
                i_node = entry.find("i")
                lemma = _extract_monodix_text(i_node) if i_node is not None else ""
                entries.append(
                    MonodixLexiconEntry(
                        lemma=lemma,
                        pardef_name=par.attrib["n"],
                        section=section_id,
                    )
                )
        return entries

    @property
    def surface_count(self) -> int:
        return len(self.surface_to_analyses)

    @property
    def lemma_count(self) -> int:
        return len(self.lemma_to_generations)

    def analyze(self, surface: str) -> list[MonodixAnalysisResult]:
        analyses = list(self.surface_to_analyses.get(surface, []))
        for pattern, template in self.regex_entries:
            if pattern.fullmatch(surface):
                analyses.append(
                    MonodixAnalysisResult(
                        surface=surface,
                        lemma=surface if not template.lemma else template.lemma,
                        tags=template.tags,
                        pardef_name=template.pardef_name,
                        section=template.section,
                    )
                )
        return analyses

    def generate(
        self,
        lemma: str,
        tags: str | list[str] | tuple[str, ...] | None = None,
        *,
        match_all_tags: bool = True,
    ) -> list[MonodixGenerationResult]:
        requested_tags = _normalize_tags(tags)
        candidates = list(self.lemma_to_generations.get(lemma, []))
        if not requested_tags:
            return candidates
        if match_all_tags:
            return [
                candidate
                for candidate in candidates
                if all(tag in candidate.tags for tag in requested_tags)
            ]
        return [
            candidate
            for candidate in candidates
            if any(tag in candidate.tags for tag in requested_tags)
        ]

    def generate_from_analysis_string(self, analysis: str) -> list[MonodixGenerationResult]:
        if "<" not in analysis:
            return self.generate(analysis)
        lemma, _, rest = analysis.partition("<")
        tags = [part.rstrip(">") for part in rest.split("><") if part]
        return self.generate(lemma, tags)

    def build_exact_index(self) -> MonodixExactIndex:
        exact_pairs = sorted(
            {
                (analysis.surface, analysis.analysis_string)
                for analyses in self.surface_to_analyses.values()
                for analysis in analyses
            }
        )
        if not exact_pairs:
            return MonodixExactIndex(None, None, None)

        try:
            import pynini
        except ImportError:
            pynini = None

        if pynini is not None:
            exact_transducer = pynini.string_map(exact_pairs).optimize()
            inverse_transducer = pynini.invert(pynini.string_map(exact_pairs)).optimize()
            surface_acceptor = pynini.union(*sorted(self.surface_to_analyses.keys())).optimize()
            analysis_acceptor = pynini.union(
                *sorted(
                    {
                        analysis.analysis_string
                        for analyses in self.surface_to_analyses.values()
                        for analysis in analyses
                    }
                )
            ).optimize()
            return MonodixExactIndex(
                surface_acceptor=surface_acceptor,
                analysis_acceptor=analysis_acceptor,
                exact_transducer=exact_transducer,
                inverse_transducer=inverse_transducer,
                backend="pynini",
            )

        try:
            from pyfoma import FST
        except ImportError:
            return MonodixExactIndex(None, None, None)

        regex_expression = " | ".join(
            f"{_quote_exact_token(surface)}:{_quote_exact_token(analysis)}"
            for surface, analysis in exact_pairs
        )
        exact_transducer = FST.re(regex_expression)

        surface_acceptor = FST.from_strings(sorted(self.surface_to_analyses.keys()))
        analysis_acceptor = FST.from_strings(
            sorted(
                {
                    analysis.analysis_string
                    for analyses in self.surface_to_analyses.values()
                    for analysis in analyses
                }
            )
        )
        return MonodixExactIndex(
            surface_acceptor=surface_acceptor,
            analysis_acceptor=analysis_acceptor,
            exact_transducer=exact_transducer,
            backend="pyfoma",
        )

    def save_exact_index(self, output_dir: Path) -> None:
        index = self.exact_index if self.exact_index.available else self.build_exact_index()
        if not index.available:
            raise RuntimeError("No exact FST backend is available in the current Python environment")
        output_dir.mkdir(parents=True, exist_ok=True)
        _save_exact_object(index.surface_acceptor, output_dir / "surface_acceptor.fst")
        _save_exact_object(index.analysis_acceptor, output_dir / "analysis_acceptor.fst")
        _save_exact_object(index.exact_transducer, output_dir / "exact_transducer.fst")
        self.exact_index = index

    def analyze_with_exact_index(self, surface: str) -> list[str]:
        index = self.exact_index if self.exact_index.available else self.build_exact_index()
        if not index.available:
            raise RuntimeError("No exact FST backend is available in the current Python environment")
        self.exact_index = index
        analyses = _run_exact_generate(index, surface)
        for pattern, template in self.regex_entries:
            if pattern.fullmatch(surface):
                analyses.append(template.analysis_string if template.lemma else surface)
        return analyses

    def generate_with_exact_index(self, analysis: str) -> list[str]:
        index = self.exact_index if self.exact_index.available else self.build_exact_index()
        if not index.available:
            raise RuntimeError("No exact FST backend is available in the current Python environment")
        self.exact_index = index
        return _run_exact_analyze(index, analysis)

    @property
    def pyfoma_index(self) -> MonodixExactIndex:
        return self.exact_index

    @pyfoma_index.setter
    def pyfoma_index(self, value: MonodixExactIndex) -> None:
        self.exact_index = value

    def build_pyfoma_index(self) -> MonodixExactIndex:
        return self.build_exact_index()

    def save_pyfoma_index(self, output_dir: Path) -> None:
        self.save_exact_index(output_dir)

    def analyze_with_pyfoma(self, surface: str) -> list[str]:
        return self.analyze_with_exact_index(surface)

    def generate_with_pyfoma(self, analysis: str) -> list[str]:
        return self.generate_with_exact_index(analysis)


def _normalize_tags(tags: str | list[str] | tuple[str, ...] | None) -> tuple[str, ...]:
    if tags is None:
        return ()
    if isinstance(tags, str):
        return tuple(part.strip() for part in tags.split("|") if part.strip())
    return tuple(str(tag).strip() for tag in tags if str(tag).strip())


def _extract_monodix_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    parts: list[str] = []
    if node.text:
        parts.append(node.text)
    for child in node:
        if child.tag == "b":
            parts.append(" ")
        elif child.tag in {"j", "a", "g"}:
            pass
        else:
            parts.append(_extract_monodix_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


def _extract_monodix_inline_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    parts: list[str] = []
    if node.text:
        parts.append(node.text)
    for child in node:
        if child.tag == "b":
            parts.append(" ")
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


def _quote_exact_token(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def _run_exact_generate(index: MonodixExactIndex, surface: str) -> list[str]:
    if index.backend == "pynini":
        from pynini.lib import rewrite

        return sorted(set(rewrite.rewrites(surface, index.exact_transducer)))
    return list(index.exact_transducer.generate(surface))


def _run_exact_analyze(index: MonodixExactIndex, analysis: str) -> list[str]:
    if index.backend == "pynini":
        from pynini.lib import rewrite

        if index.inverse_transducer is None:
            raise RuntimeError("The Pynini exact index is missing an inverse transducer")
        return sorted(set(rewrite.rewrites(analysis, index.inverse_transducer)))
    return list(index.exact_transducer.analyze(analysis))


def _save_exact_object(exact_object: object, output_path: Path) -> None:
    if hasattr(exact_object, "save"):
        exact_object.save(str(output_path))
        return
    if hasattr(exact_object, "write"):
        exact_object.write(str(output_path))
        return
    raise RuntimeError(f"Cannot save exact FST object to {output_path}")


MonodixPyfomaIndex = MonodixExactIndex
