# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**BhaashikMorphologician** is a Python port of the Java `ApertiumDataCreator` project. It handles morphological data for Indic languages (Hindi, Bhojpuri, Maithili, Magahi) and generates Apertium monolingual dictionary (`.dix`) files.

## Build & Development Commands

**Package manager:** `uv` (not pip). Always use `uv run` to execute scripts.

```bash
# Install all extras
UV_CACHE_DIR=/tmp/uv-cache uv sync --extra fst --extra desktop --extra bundle --extra dev

# Run tests
pytest tests/
pytest tests/test_model.py -v        # single test file

# Lint / format
ruff check src/ tests/
ruff format src/ tests/

# Run CLI
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph --help

# Launch desktop UI
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph-ui
```

**Line length:** 100 chars (`ruff.toml` at project root — separate from `pyproject.toml` per BhaashikKit convention).

## Architecture

```
src/bhaashik/morph/
├── cli/main.py          # All ~20 CLI commands via Typer+Rich
├── model/               # Frozen dataclasses (the internal representation)
│   ├── paradigm.py      # Lemma, WordForm, SpecificParadigm, ParadigmCategory
│   ├── features.py      # FeatureStructure (AF slots), ParadigmFeatureMap/Set
│   ├── lexicon.py       # LexiconEntry (computed stem/suffix), PardefInfo
│   ├── analysis.py      # MorphologicalUnit, MorphologicalAnalysis
│   └── dictionary.py    # MonolingualDictionary (with ambiguity support)
├── io/                  # Parsers and writers — separate from model
│   ├── feature_structures.py  # MarkdownFeatureStructureReader
│   ├── paradigms.py           # DotPFormatParadigmReader (.p files)
│   ├── lexicon.py             # CSVLexiconReader
│   └── monodix.py             # ApertiumMonodixWriter (highest-risk parity)
├── algorithms/
│   └── stem_extraction.py     # LongestCommonPrefixStrategy (primary)
├── encoding/wx.py             # WXConverter (script transliteration)
├── util/                # Deterministic utilities with tests
│   ├── tam.py                 # TAMMapper (TAM mapping between languages)
│   ├── mappings.py            # TOML mapping load, coverage, AF extraction
│   ├── monodix_script_converter.py
│   ├── validation.py          # CombinedValidator (XML + optional lt-comp)
│   └── dix_semantics.py       # DIX comparison and normalization
├── notation/hindi_monodix.py  # Conversion between Hindi Monodix, UD, CPG tags
├── fst/monodix_runtime.py     # MonodixRuntime — analysis/generation, optional exact FST
├── ml/                  # Local morphology dataset, ranking, inference scaffolding
├── ui/                  # PySide6 desktop app (requires `desktop` extra)
└── deploy/desktop.py    # PyInstaller bundling (requires `bundle` extra)
```

### Key design rules
- **Model objects are immutable** (`frozen=True` dataclasses). No setters.
- **Parsers and writers are separate** from model objects — never add I/O to `model/`.
- **`pathlib.Path` everywhere** — no raw string paths.
- **Format-neutral internal representation** — the model is not Apertium-specific; only `io/monodix.py` and `notation/hindi_monodix.py` are Apertium-aware.
- **Mappings are TOML files** in `mappings/` — editable without code changes.

### `io/monodix.py` is the critical parity component
`ApertiumMonodixWriter` has three important enums that control output:
- `PardefStrategy` — `LEXICON_STEM_SUFFIX` (default) vs `CATEGORY_TEMPLATE`
- `VibhaktiHandling` — `ATTACHED`, `SEPARATE`, `AUTO`
- `CategoryTemplatePardefNaming` — `STEM_SUFFIX` vs `CATEGORY_NAME`

### Notation / tag system
The project maps between four notations:
- **AF** (custom, slot-based: gender/number/person/case/vibhakti/tam)
- **Hindi Monodix** (Apertium symbol tags)
- **UD** (Universal Dependencies UPOS+FEATS)
- **CPG** (Constraint Grammar bundles)

All inter-notation mappings live in `mappings/*.toml` and are loaded by `util/mappings.py`.

## Input Data Layout

```
input/
├── hindi/      # Verified reference: apertium-hin.hin.dix
├── bhojpuri/   # paradigms (.p files) + lexicon.txt
├── maithili/   # paradigms + lexicon + POS-tagged + chunked data
└── magahi/     # paradigms + lexicon
```

Each language's paradigm/lexicon files are under `morphological-paradigms-and-lexicon/`.

## Configuration

Build configs use TOML (see `configs/apertium-build.template.toml`). Key fields:
`language`, `paradigm_dir`, `lexicon_file`, `feature_source`, `output`, `pardef_strategy`, `vibhakti_mode`, `category_template_naming`, `include_alphabet`.

Training instances can be generated directly from aligned JSONL with:

```bash
bhaashik-morph build-training-instances reports/morph-aligned.jsonl reports/morph-train-instances.jsonl
```

Ranking input can be generated in one step from aligned JSONL with:

```bash
bhaashik-morph build-ranking-input-from-aligned reports/morph-aligned.jsonl reports/morph-ranking.jsonl
```

You can inspect the resulting mix with:

```bash
bhaashik-morph summarize-training-instances reports/morph-aligned.jsonl --report-output reports/morph-train-summary.json
```

For a compact gold-vs-predicted per-example report, use:

```bash
bhaashik-morph report-morph-ranker reports/morph-ranking.jsonl reports/morph-report.jsonl --config configs/morph-infer.template.toml
```

To summarize the file-level ranking outcome, use:

```bash
bhaashik-morph batch-report-morph-ranker reports/morph-ranking.jsonl --config configs/morph-infer.template.toml --report-output reports/morph-batch-report.json
```

For spreadsheet review, export the same rows to CSV with:

```bash
bhaashik-morph export-morph-ranker-csv reports/morph-ranking.jsonl reports/morph-report.csv --config configs/morph-infer.template.toml
```

UniMorph TSV export is also exposed through:

```bash
uv run python scripts/export_unimorph.py --output output/unimorph.tsv --feature-mapping mappings/HindiUniMorph.toml
```

The `--feature-mapping` file is a TOML label map that lets UniMorph export target a specific schema
instead of the default pass-through bundle labels.
`mappings/HindiUniMorph.toml` is the ready-to-use Hindi preset; `mappings/UniMorph.template.toml`
remains the editable starting point for new schemas.
For now, the Python script wrapper is the primary documented entry point. The installed
`bhaashik-morph` executable is a later packaging target once the library surface is stable.

Conversion validation runs are archived under `conversion-validation/`, with `latest/` reserved for
the most recent output from `validate-conversions`. Detailed path-by-path notes live in
`conversion-validation/DIRECTIONS.md`. The validation docs should prefer
`uv run python scripts/validate_conversions.py` as the primary invocation.

Morphology summary runs are archived under `reports/morphology-summary/`, with the primary
documented invocation being `uv run python scripts/summarize_custom_morphology.py --input-root input
--output-dir reports/morphology-summary/custom/latest`. The current summary starts with the
custom AF-style notation for Bhojpuri, Maithili, and Magahi, then adds a corpus-wide comparison
section across those three languages. The report also includes observed token POS tags and chunk
labels, which is where verbs and function words are visible in this corpus. Use `--aggregate-only`
when you want just the corpus-wide comparison without the per-language blocks. The report shape is
intended to generalize later to Hindi monodix and UD notation.

The same wrapper also accepts `--summary-source paradigms` for the `.p` paradigm inventory under
`input/paradigms/`. That mode is the one to use when you want the non-`Noun*` paradigm templates,
including `hE.p`, `hE_e.p`, `hE_e1.p`, and the rest of the verbal, auxiliary, pronoun, and
other function-word templates rather than the AF corpus view.

A small scripted workflow is available at `scripts/ml_ranker_workflow.py` and can be run as:

```bash
uv run python scripts/ml_ranker_workflow.py --aligned-input reports/morph-aligned.jsonl --output-dir reports/morph-ranker-workflow
```

The desktop UI also exposes the same workflow in-window, using the existing scripted pipeline under the hood, and runs it on a background task so the window stays responsive.

Release-note stubs can be generated from the latest git tag with:

```bash
uv run python scripts/release_notes_stub.py --repo-root . --output reports/release-notes.md
```

The desktop release packager also writes a `RELEASE_NOTES.md` stub into the assembled release
directory so packaging and release note generation stay in one workflow.

The next release step is `publish-desktop-release`, which promotes the prepared release tree into
a versioned `publish/` directory and writes a small manifest for downstream automation.

The one-command release automation is `release-desktop`, which packages the bundle, writes release
notes, and then publishes the resulting release tree.

The ML runner templates are `configs/morph-train.template.toml` and `configs/morph-infer.template.toml`, consumed by:
`build-ranking-input`, `train-morph-ranker`, `evaluate-morph-ranker`, and `predict-morph-ranker`.

## Optional Extras

| Extra | Purpose |
|-------|---------|
| `transliteration` | indic-transliteration for WX/native-script conversion |
| `fst` | Pynini exact-FST backend for `MonodixRuntime` |
| `desktop` | PySide6 UI |
| `bundle` | PyInstaller for standalone desktop client |
| `dev` | pytest + ruff + transliteration test dependency |
| `ml` | Torch/Transformers ranking and disambiguation scaffolding |

Guards in code: `fst/` imports exact-FST backends lazily; `ui/` requires PySide6; skip `test_desktop_build.py` if PyInstaller is absent.

## Porting Status

Phases 0–6 are complete. Phase 7 (UniMorph, disambiguation generalization) is in progress. See `PORTING_PLAN.md` for module-level Java→Python mapping.
