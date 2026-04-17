# ApertiumDataCreator Python Port Plan

## Goal

Port the sibling Java project `../ApertiumDataCreator` to Python in a way that:

- preserves the current Apertium-oriented data flow and output behavior,
- stays close enough to the Java structure for traceability,
- uses Pythonic conventions for packaging, typing, and testing,
- leaves room for later extension to UniMorph, UD-oriented workflows, and morphological disambiguation.

## Source Project Scope

The initial port covers the implemented Java path:

1. Feature-structure ingestion from legacy markdown-like sources
2. Paradigm ingestion from `.p` files
3. Lexicon ingestion from CSV-like files
4. TAM mapping and script/notation conversion
5. Apertium monodix generation
6. AF-to-UD / AF-to-CPG feature mapping currently represented by Python scripts and TOML tables in the sibling project

## Target Python Layout

```text
src/
  bhaashik_morph/
    __init__.py
    cli/
      __init__.py
      main.py
    model/
      __init__.py
      analysis.py
      dictionary.py
      features.py
      lexicon.py
      paradigm.py
    io/
      __init__.py
      feature_structures.py
      lexicon.py
      paradigms.py
      monodix.py
    algorithms/
      __init__.py
      stem_extraction.py
    encoding/
      __init__.py
      wx.py
    util/
      __init__.py
      tam.py
      mappings.py
      validation.py
tests/
  fixtures/
  test_model.py
  test_paradigms.py
  test_feature_structures.py
  test_lexicon.py
  test_stem_extraction.py
  test_tam.py
  test_monodix.py
  test_mapping_ud.py
```

## Design Rules

- Use `dataclasses` for the model layer unless mutability is clearly required.
- Use `pathlib.Path` throughout.
- Keep parsers and writers separate from model objects.
- Use `Protocol` or small ABCs only where multiple implementations are expected.
- Prefer direct attributes and computed properties over Java-style getters/setters.
- Make parsing and mapping functions deterministic and easy to test with fixtures.
- Keep the internal representation format-neutral where feasible, but do not delay Apertium parity in pursuit of abstraction.

## Proposed Python Class Mapping

### Model layer

| Java | Python target | Notes |
|---|---|---|
| `Lemma` | `model.paradigm.Lemma` | Small dataclass wrapper retained for traceability |
| `WordForm` | `model.paradigm.WordForm` | Keep variant support |
| `SpecificParadigm` | `model.paradigm.SpecificParadigm` | Preserve lemma + ordered word forms |
| `ParadigmCategory` | `model.paradigm.ParadigmCategory` | Preserve category name + paradigms |
| `FeatureStructure` | `model.features.FeatureStructure` | Dataclass with core AF slots + extras |
| `FeatureStructureEntry` | `model.features.FeatureStructureEntry` | Pairing of feature bundle and generated form |
| `ParCatFeatureStructures` | `model.features.ParadigmFeatureSet` | Rename to clearer Python name |
| `ParadigmCategoryToFSSetMap` | `model.features.ParadigmFeatureMap` | Thin wrapper over ordered mapping |
| `LexiconEntry` | `model.lexicon.LexiconEntry` | Keep computed stem/suffix fields |
| `MorphologicalUnit` | `model.analysis.MorphologicalUnit` | Preserve multi-word support |
| `MorphologicalAnalysis` | `model.analysis.MorphologicalAnalysis` | Preserve optional probability/frequency |
| `MonolingualDictionary` | `model.dictionary.MonolingualDictionary` | Keep ambiguity support |
| `PardefInfo` | `io.monodix.PardefInfo` or `model.lexicon.PardefInfo` | Final location depends on exporter usage |

### I/O layer

| Java | Python target | Notes |
|---|---|---|
| `MarkdownFeatureStructureReader` | `io.feature_structures.MarkdownFeatureStructureReader` | First parser to port |
| `DotPFormatParadigmReader` | `io.paradigms.DotPFormatParadigmReader` | Preserve form-count-driven parsing |
| `CSVLexiconReader` | `io.lexicon.CSVLexiconReader` | Use Python `csv` instead of string splitting |
| `ApertiumMonodixWriter` | `io.monodix.ApertiumMonodixWriter` | Highest-risk parity component |
| `DictionaryWriter` | `io.monodix.DictionaryWriter` protocol | Only if multiple writers are real |
| `ParadigmReader` | `io.paradigms.ParadigmReader` protocol | Keep interface if useful |
| `FeatureStructureReader` | `io.feature_structures.FeatureStructureReader` protocol | Keep interface if useful |
| `LexiconReader` | `io.lexicon.LexiconReader` protocol | Keep interface if useful |

### Utilities and algorithms

| Java | Python target | Notes |
|---|---|---|
| `StemExtractionStrategy` | `algorithms.stem_extraction.StemExtractionStrategy` | Protocol or ABC |
| `LongestCommonPrefixStrategy` | `algorithms.stem_extraction.LongestCommonPrefixStrategy` | Port first |
| `LongestCommonSubsequenceStrategy` | `algorithms.stem_extraction.LongestCommonSubsequenceStrategy` | Port after LCP |
| `TAMMapper` | `util.tam.TAMMapper` | Preserve file-driven and default mappings |
| `WXConverter` | `encoding.wx.WXConverter` | Back with Python transliteration library |
| `DixValidator` | `util.validation.DixValidator` | Port after exporter |
| `CombinedValidator` | `util.validation.CombinedValidator` | Optional after basic validation |
| `MonodixScriptConverter*` | `encoding` or `util` modules | Fold into general script conversion API |

## Execution Plan

### Phase 0: Repository bootstrap

Deliverables:

- `pyproject.toml`
- `src/` package layout
- `tests/` layout
- baseline tooling (`pytest`, `ruff`, type checking target)

Exit criteria:

- package imports cleanly
- `pytest` runs even if only placeholder tests exist

### Phase 1: Core model parity

Deliverables:

- dataclass implementations for paradigm, feature, lexicon, and analysis models
- minimal constructor validation
- unit tests for variant handling, multi-word handling, and feature access

Exit criteria:

- Python model tests cover the behavior already tested in Java

### Phase 2: Parsing parity

Deliverables:

- feature-structure parser for structured markdown and fallback formats
- `.p` paradigm parser
- lexicon parser
- test fixtures copied or derived from sibling project input samples

Exit criteria:

- parsed counts match the Java project for representative inputs
- parser behavior is fixture-driven rather than path-hardcoded

### Phase 3: Utility parity

Deliverables:

- stem extraction algorithms
- TAM mapping loader/default map
- transliteration abstraction for WX and Indic scripts

Exit criteria:

- algorithm and TAM tests pass
- transliteration dependency is pinned and exercised in tests

### Phase 4: Apertium exporter parity

Deliverables:

- monodix writer
- alphabet collection
- symbol-definition extraction
- pardef generation
- main section generation
- structural validation helpers

Exit criteria:

- generated XML is well-formed
- generated dictionary is structurally comparable to Java output on selected fixtures

### Phase 5: CLI and workflow integration

Deliverables:

- `build-monodix` CLI
- argument handling corresponding to Java `ApertiumCreatorMain`
- configuration of default project-relative inputs without hardcoding sibling paths into core logic

Exit criteria:

- a single command can build a monodix from fixture inputs

### Phase 6: Notation and feature mapping integration

Deliverables:

- migrate sibling Python mapping scripts into package modules
- normalize TOML mapping loading into reusable APIs
- expose CLI commands such as `map-af-to-ud` and `map-af-to-cpg`

Exit criteria:

- UD and CPG mapping runs through package code, not loose scripts

### Phase 7: Generalization for future scope

Deliverables:

- isolate Apertium-specific tag/rendering logic from internal feature representation
- define extension points for UniMorph export/import
- define where later disambiguation models plug into the same analysis structures

Exit criteria:

- Apertium remains stable while the internal model supports additional output schemas

## Recommended Port Order by File

### First batch

- `src/bhaashik/morph/model/Lemma.java`
- `src/bhaashik/morph/model/WordForm.java`
- `src/bhaashik/morph/model/SpecificParadigm.java`
- `src/bhaashik/morph/model/ParadigmCategory.java`
- `src/bhaashik/morph/model/FeatureStructure.java`
- `src/bhaashik/morph/model/FeatureStructureEntry.java`
- `src/bhaashik/morph/model/ParCatFeatureStructures.java`
- `src/bhaashik/morph/model/ParadigmCategoryToFSSetMap.java`
- `src/bhaashik/morph/model/LexiconEntry.java`

### Second batch

- `src/bhaashik/morph/io/MarkdownFeatureStructureReader.java`
- `src/bhaashik/morph/io/DotPFormatParadigmReader.java`
- `src/bhaashik/morph/io/CSVLexiconReader.java`

### Third batch

- `src/bhaashik/morph/algorithm/StemExtractionStrategy.java`
- `src/bhaashik/morph/algorithm/LongestCommonPrefixStrategy.java`
- `src/bhaashik/morph/algorithm/LongestCommonSubsequenceStrategy.java`
- `src/bhaashik/morph/util/TAMMapper.java`
- `src/bhaashik/morph/encoding/WXConverter.java`

### Fourth batch

- `src/bhaashik/morph/io/ApertiumMonodixWriter.java`
- `src/bhaashik/morph/util/DixValidator.java`
- `src/bhaashik/morph/util/CombinedValidator.java`
- `src/bhaashik/morph/ApertiumCreatorMain.java`

### Fifth batch

- sibling Python scripts in `../ApertiumDataCreator/scripts/`
- TOML tables in `../ApertiumDataCreator/mappings/`

## Testing Strategy

- Recreate the existing Java unit tests in `pytest`.
- Add fixture-based parser tests using small controlled samples.
- Add golden-file tests for generated monodix XML.
- Add regression tests for variant forms separated by `/`.
- Add coverage checks for UD/CPG mapping tables.
- Add at least one end-to-end test from feature structures + paradigms + lexicon to monodix.

## Risks and Constraints

- The feature-structure input format is irregular and partially escaped, so parser fixtures are mandatory.
- The Java CSV lexicon reader is simplistic; the Python port should use `csv` and verify it still matches the real data.
- The exporter contains the most logic and should not be refactored aggressively until parity is demonstrated.
- Script conversion depends on choosing a Python transliteration library with behavior close enough to Sanscript.
- The current Java project mixes reusable code with project-root assumptions; the Python port should move those assumptions into CLI/config only.

## Immediate Next Step

Start with Phase 0 and Phase 1 together:

1. add `pyproject.toml`
2. create the package skeleton under `src/bhaashik_morph/`
3. implement the model dataclasses
4. port the existing Java unit tests that target models and algorithms

This yields a stable base before parser and exporter work starts.
