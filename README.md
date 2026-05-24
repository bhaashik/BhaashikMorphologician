# BhaashikMorphologician
A project for creation and use of linguistic morphological data and its use for morphological analysis and generation

## Current status

This repository now contains the initial Python project scaffold and a concrete porting plan for the sibling Java project `../ApertiumDataCreator`.

See [docs/ROOT-CLASSIFICATION.md](docs/ROOT-CLASSIFICATION.md) for the
current root classification and current/transitional/local-only split.

See [PORTING_PLAN.md](PORTING_PLAN.md) for:

- the target package layout,
- the phased migration plan,

- the Java-to-Python module mapping,
- the recommended implementation order.

## Editable mappings

Morph feature mappings are stored as plain TOML files under [mappings/](mappings/).

- edit existing mapping files directly in a text editor,
- add new mapping files without changing Python code,
- use the CLI with `--mapping <path>` to apply any mapping file,
- use the coverage command after edits to inspect unmapped values.

Notation mappings now also include:

- [CustomToHindiMonodix.toml](mappings/CustomToHindiMonodix.toml)
- [UDToHindiMonodix.toml](mappings/UDToHindiMonodix.toml)
- [CPGToHindiMonodix.toml](mappings/CPGToHindiMonodix.toml)
- [HindiMonodixToCPG.toml](mappings/HindiMonodixToCPG.toml)
- [HindiMonodixToUD.toml](mappings/HindiMonodixToUD.toml)

These are intended to keep Hindi monodix notation as the central notation layer:

- custom AF-style notation -> Hindi monodix notation
- UD notation -> Hindi monodix notation
- CPG notation -> Hindi monodix notation
- Hindi monodix notation -> UD notation
- Hindi monodix notation -> CPG notation

The UD mapping is allowed to carry extra project information when useful, so not every
output key is restricted to core UD features. This is intentional for distinctions such as
inclusive/exclusive emphasis, transitivity, objective-case marking, and similar information
that would otherwise be lost.

## Build CLI

The Apertium build pipeline can also be configured from a text editor.

- use CLI flags directly, or
- create a TOML config based on [apertium-build.template.toml](configs/apertium-build.template.toml)
- choose the `pardef_strategy` and, for `CATEGORY_TEMPLATE`, the `category_template_pardef_naming` mode

The naming mode matters because the sibling Java project contains multiple output styles:

- `STEM_SUFFIX` matches outputs such as Bhojpuri `bhojpuri-monodix.dix`
- `CATEGORY_NAME` matches outputs such as Magahi and Maithili `*-wx.dix`

Example:

```bash
bhaashik-morph build-monodix --config configs/my-build.toml
```

## UniMorph Export

The same loaded morphology bundle can also be exported as UniMorph TSV:

```bash
uv run python scripts/export_unimorph.py --output output/unimorph.tsv --feature-mapping mappings/HindiUniMorph.toml
```

This uses the same feature structures, paradigms, and lexicon inputs as the monodix builder,
but writes a tab-separated UniMorph diagnostic export instead of a `.dix` file.
The `--feature-mapping` file lets you replace the default pass-through labels with a
schema-specific UniMorph label map. `mappings/HindiUniMorph.toml` is the ready-to-use Hindi
preset; `mappings/UniMorph.template.toml` remains the editable starting point for new schemas.
For now, the Python script wrapper is the preferred way to run this workflow. The installed
`bhaashik-morph` executable remains a later packaging target once the library surface is stable.

## Conversion Validation

The repo now includes a dedicated round-trip validation module at `bhaashik.morph.val`, a
CLI command that writes validation artifacts into `conversion-validation/`, and a tracked
archive location for future validation runs:

```bash
uv run python scripts/validate_conversions.py \
  --custom-source tests/fixtures/sample_af_input.txt \
  --hindi-dix input/hindi/apertium-hin.hin.dix \
  --output-dir conversion-validation/latest
```

The validation suite covers these chains:

1. custom monodix -> Hindi monodix -> custom monodix
2. Hindi monodix -> custom monodix -> Hindi monodix
3. Hindi monodix -> UD/UniMorph -> Hindi monodix
4. UD/UniMorph -> Hindi monodix -> UD/UniMorph
5. custom monodix -> UD/UniMorph -> custom monodix

Cases 3 and 5 are expected to be lossy because Hindi Apertium monodix carries more information than
the UD/UniMorph stage preserves. Case 4 is expected to round-trip cleanly for the supported
UD/UniMorph subset. The command writes a summary JSON, a markdown summary, and per-case JSON/JSONL
artifacts into `conversion-validation/latest/` by default. Future validation runs should be stored in
sibling subdirectories under `conversion-validation/`, with a short README and the generated summary
artifacts preserved alongside each run. The validation command uses the Hindi UniMorph preset by
default, so the round-trip checks line up with the Hindi-specific export mapping. The Python script
wrapper is the primary documented entry point; the installed executable stays secondary for later
distribution.

Detailed notes for each validation direction live in
[conversion-validation/DIRECTIONS.md](conversion-validation/DIRECTIONS.md).

## Morphology Summary

For a linguist-facing summary of the tracked Bhojpuri, Maithili, and Magahi custom morphology,
use the Python script wrapper:

```bash
uv run python scripts/summarize_custom_morphology.py \
  --input-root input \
  --output-dir reports/morphology-summary/custom/latest

uv run python scripts/summarize_custom_morphology.py \
  --summary-source paradigms \
  --input-root input/paradigms \
  --output-dir reports/morphology-summary/paradigms/latest
```

The generated report stays in `reports/morphology-summary/`, with the detailed archive guidance
documented in [reports/morphology-summary/README.md](reports/morphology-summary/README.md).
The summary starts with the custom AF-style notation, adds a corpus-wide comparison across the
three languages, and is organized so later notations such as Hindi monodix and UD can reuse the
same reporting shape. Use `--aggregate-only` when you want only the corpus-wide comparison section
without the per-language detail blocks and files.
The corpus-wide comparison now also surfaces the observed token POS tags and chunk labels, which
is where verbs, auxiliaries, adpositions, pronouns, conjunctions, and other function-word classes
show up in these corpora.
Use `--summary-source paradigms` when you want the `.p` paradigm inventory instead of the AF
corpus view. That mode covers the non-`Noun*` paradigm templates, including `hE.p`, `hE_e.p`,
`hE_e1.p`, and the rest of the verbal, auxiliary, pronoun, and function-word template files.

## Aligned Mapping Reports

The aligned-word corpora under
`/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikLowsResLangTrans/output/final-cleaned/word-aligned`
can be turned into report-style mapping tables with the new CLI commands.

Quickstart:

```bash
bhaashik-morph extract-verb-lemma-mapping --config configs/verb-lemma-mapping.template.toml
bhaashik-morph extract-function-suffix-mapping --config configs/function-suffix-mapping.template.toml
```

The verb-lemma report writes a combined summary under `reports/verb-lemma-mapping/latest/` and
per-pair outputs under `reports/aligned-mappings/{bho-hin,mai-hin,mag-hin}/`.

Common usage scenario:

1. Run `extract-verb-lemma-mapping` first when you want inflectional evidence from the aligned
   corpora, with bidirectional confidence values for source-to-target and target-to-source pairs.
2. Inspect the pair-specific `summary.md` files in `reports/aligned-mappings/` to review the
   highest-support verb-lemma correspondences.
3. Run `extract-function-suffix-mapping` when you want the Morfessor-based Hindi function-word
   and suffix report for the same aligned corpus family.

The detailed walkthrough lives in [docs/aligned-mappings.md](docs/aligned-mappings.md), and the
pair-report archive instructions live in
[reports/aligned-mappings/README.md](reports/aligned-mappings/README.md).
If you are setting up a fresh environment for the Morfessor-backed report, install the aligned
mapping extra with `uv sync --extra aligned-mapping`.

Detailed command help is available from:

```bash
bhaashik-morph extract-verb-lemma-mapping --help
bhaashik-morph extract-function-suffix-mapping --help
```

## Hindi Notation Tools

Verified Hindi/Apertium tag inventory is available in:

- [apertium-hin.hin.dix](input/hindi/apertium-hin.hin.dix)

To build Bhojpuri, Maithili, and Magahi monodix files whose analysis tags are compatible with the
Hindi monodix tag inventory, use:

```bash
uv run python scripts/build_hindi_compatible_monodix.py \
  --feature-source ../ApertiumDataCreator \
  --output-dir output/hindi-compatible
```

The workflow writes one `.dix` per language plus `summary.md` and `summary.json`. Project-extension
tags that are absent from the Hindi reference tagset are dropped by default so the generated `sdefs`
stay inside the Hindi inventory. Empty-lemma lexicon rows are skipped because Apertium `lt-comp`
rejects entries whose compiled left side is empty.

To create a Devanagari copy of one generated WX dictionary, run:

```bash
uv run bhaashik-morph convert-monodix-script \
  output/hindi-compatible/bhojpuri-hindi-compatible.dix \
  output/hindi-compatible/bhojpuri-hindi-compatible-deva.dix \
  Devanagari
```

Repeat with `maithili` or `magahi` in the file names for the other dictionaries.

Useful commands:

```bash
bhaashik-morph list-hindi-monodix-tags input/hindi/apertium-hin.hin.dix
bhaashik-morph custom-to-hindi-monodix input/custom.txt
bhaashik-morph ud-to-hindi-monodix input/ud-feats.txt
bhaashik-morph cpg-to-hindi-monodix input/cpg-feats.txt
bhaashik-morph hindi-monodix-to-ud input/hindi-tags.txt
bhaashik-morph hindi-monodix-to-cpg input/hindi-tags.txt
bhaashik-morph audit-hindi-notation --output reports/hindi-notation-audit.txt
```

## Monodix Runtime

The repository now includes a monodix runtime module for direct analysis and generation from
an Apertium `.dix` file, independent of script/notation. The runtime parses `pardef`s and
main/final sections, expands exact lexical entries, keeps regex-based final entries for
analysis, and can optionally build an exact-form FST transducer. The packaged `fst`
extra installs Pynini; legacy PyFoma-backed exact indexes are still accepted when PyFoma
is already present in the environment.

Useful commands:

```bash
bhaashik-morph analyze-monodix input/hindi/apertium-hin.hin.dix भारत
bhaashik-morph generate-monodix input/hindi/apertium-hin.hin.dix भारत --tags np|top|sg
bhaashik-morph analyze-monodix input/hindi/apertium-hin.hin.dix भारत --exact-fst
bhaashik-morph generate-monodix input/hindi/apertium-hin.hin.dix भारत --tags np|top|sg --exact-fst
```

The plain runtime returns tabular results with surface, lemma, tag bundle, `pardef`, and
section. The `--exact-fst` mode returns exact transducer results for the exact-form inventory
compiled from the monodix. `--pyfoma` remains available as a compatibility alias.

## Local Morphology Datasets

The `ml` package scaffolds local-word-group morphology datasets for candidate ranking and
disambiguation. It starts from JSONL sentence records, expands token-level candidates through
a monodix runtime, optionally merges local group hints, and writes both a dataset JSONL and
an audit report.

Example input row:

```json
{"example_id":"ex1","sentence_tokens":["these","houses","exist"],"local_group_hints":[{"start_index":1,"end_index":2,"features":["N","PL"],"source":"unimorph"}]}
```

Useful command:

```bash
bhaashik-morph build-local-morph-dataset sentences.jsonl reports/local-morph.jsonl \
  --audit-output reports/local-morph-audit.txt \
  --language hin \
  --monodix input/hindi/apertium-hin.hin.dix
```

If input rows include `gold_local_groups`, the same command can also write alignment and
exact-match training data with `--alignment-output` and `--aligned-output`.

Build the training-instance JSONL directly from aligned output with:

```bash
bhaashik-morph build-training-instances reports/morph-aligned.jsonl reports/morph-train-instances.jsonl
```

Or skip the intermediate file and generate ranking input directly:

```bash
bhaashik-morph build-ranking-input-from-aligned reports/morph-aligned.jsonl reports/morph-ranking.jsonl
```

Inspect the derived training-instance mix with:

```bash
bhaashik-morph summarize-training-instances reports/morph-aligned.jsonl --report-output reports/morph-train-summary.json
```

Write a compact per-example ranking report with:

```bash
bhaashik-morph report-morph-ranker reports/morph-ranking.jsonl reports/morph-report.jsonl --config configs/morph-infer.template.toml
```

Aggregate the file-level ranking outcome with:

```bash
bhaashik-morph batch-report-morph-ranker reports/morph-ranking.jsonl --config configs/morph-infer.template.toml --report-output reports/morph-batch-report.json
```

Export the same results as CSV for spreadsheet review with:

```bash
bhaashik-morph export-morph-ranker-csv reports/morph-ranking.jsonl reports/morph-report.csv --config configs/morph-infer.template.toml
```

For an end-to-end scripted run, use:

```bash
uv run python scripts/ml_ranker_workflow.py --aligned-input reports/morph-aligned.jsonl --output-dir reports/morph-ranker-workflow
```

Generate a changelog stub from the latest git tag with:

```bash
uv run python scripts/release_notes_stub.py --repo-root . --output reports/release-notes.md
```

Ranking and disambiguation commands:

```bash
bhaashik-morph build-ranking-input reports/morph-train-instances.jsonl reports/morph-ranking.jsonl
bhaashik-morph train-morph-ranker reports/morph-ranking.jsonl --config configs/morph-train.template.toml
bhaashik-morph evaluate-morph-ranker reports/morph-ranking.jsonl --config configs/morph-infer.template.toml
bhaashik-morph predict-morph-ranker reports/morph-ranking.jsonl reports/morph-predictions.jsonl --config configs/morph-infer.template.toml
```

Configuration templates for the ranking pipeline live in:

- [morph-train.template.toml](configs/morph-train.template.toml)
- [morph-infer.template.toml](configs/morph-infer.template.toml)

## Desktop UI

A PySide6 desktop client is now available through:

```bash
bhaashik-morph-ui
```

The UI currently supports:

- loading a monodix file,
- runtime analysis of a surface form,
- runtime generation from a lemma and optional tag bundle,
- optional loading with an exact FST backend.
- running the scripted ML workflow from the same window without blocking the UI thread.

## Django Host Integration

The project now also includes a lightweight Django plugin bridge for
`DjangoCoreExtensibleProject`:

- app: `bhaashik.morph.django_bridge`
- urls: `bhaashik.morph.django_bridge.urls`
- docs: `Django/README.md`

This keeps generic multi-app web hosting in Django while leaving standalone
desktop packaging to `BhaashikPyClient`.

## UV And Packaging

This project is set up so that `uv` can manage separate extras for script conversion,
finite-state, and desktop use.

Suggested setup:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv sync --extra fst --extra desktop --extra bundle --extra dev
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph --help
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph-ui
```

Current extras:

- `transliteration`: installs `indic-transliteration` for WX/native-script conversion
- `fst`: installs `pynini` for the exact FST backend
- `desktop`: installs `PySide6`
- `bundle`: installs `PyInstaller`
- `dev`: installs `pytest`, `ruff`, `indic-transliteration`, and development tooling
- `ml`: installs `torch`, `transformers`, `datasets`, and related ranking dependencies

For desktop distribution, the project now has the correct script entry points and dependency
separation for a portable client build workflow.

Native bundle build:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv sync --extra fst --extra desktop --extra bundle
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph build-desktop-client --dry-run
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph build-desktop-client
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph package-desktop-release
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph publish-desktop-release
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph release-desktop
```

The desktop bundling path uses PyInstaller and includes `input/`, `mappings/`, and `reports/`
inside the packaged client. Build on each target OS separately; this is a native-bundle workflow,
not cross-compilation.

`package-desktop-release` now also writes a `RELEASE_NOTES.md` stub into the assembled release
directory based on the latest git tag.

`publish-desktop-release` promotes the prepared release tree into a versioned `publish/`
directory and emits a small JSON manifest for downstream release automation.

`release-desktop` runs packaging and publication in one command.

Release-facing desktop metadata now lives under:

- [assets/icon.svg](assets/icon.svg)
- [bhaashik-morphologician.desktop](packaging/linux/bhaashik-morphologician.desktop)
- [org.bhaashik.Morphologician.appdata.xml](packaging/linux/org.bhaashik.Morphologician.appdata.xml)

The release packager assembles a Linux release tree with:

- the native PyInstaller bundle,
- a launcher script,
- the desktop entry,
- AppStream metadata,
- the scalable SVG icon.
