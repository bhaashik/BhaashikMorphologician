# BhaashikMorphologician Project Status

Last reviewed: 2026-05-24

This file is a living status summary for the Python port of the sibling Java project
`../ApertiumDataCreator`. Update it when the port-closure assessment, verification baseline,
supported workflows, or next work changes.

## Snapshot

The Python project is now well past the initial Java-port scaffold. The documented Java path is
implemented in the canonical `bhaashik.morph` package, with tests around the model layer, parsers,
stem extraction, TAM mapping, script conversion, Apertium monodix writing, and CLI integration.
The repo has also grown new functionality around Hindi monodix notation, UD/CPG/UniMorph mapping,
conversion validation, monodix runtime analysis/generation, morphology reports, ML ranking,
desktop packaging, and a Django bridge.

The current practical assessment is:

- The original Java-port scope appears functionally implemented for the documented pipeline.
- Formal port closure should still include a focused parity pass against Java-generated outputs for
  Bhojpuri, Maithili, and Magahi.
- Phase 7-style generalization work is already in progress, especially UniMorph export,
  conversion validation, reporting, and disambiguation/ranker scaffolding.
- Aligned-mapping reporting is now exposed as CLI commands that write per-pair verb-lemma
  outputs under `reports/aligned-mappings/` and Morfessor-based function/suffix summaries under
  `reports/morfessor-function-suffix/`. The workflows now have dedicated quickstart docs and TOML
  templates under `docs/aligned-mappings.md` and `configs/`.

## Verification Baseline

Observed on 2026-05-22:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run pytest -q -rs
```

Result: `202 passed in 8.71s`.

`indic-transliteration` is available in the project `.venv`, so the real WX-to-script conversion
test is active rather than skipped.

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests scripts
```

Result: `All checks passed!`

The sibling Java project was inspected for source/component layout during this pass, but it was not
compiled or executed.

## Existing Status Sources

This status file complements these existing files:

- `README.md`: user-facing capabilities, commands, and setup.
- `PORTING_PLAN.md`: original phased port plan and Java-to-Python mapping.
- `CHANGELOG.md`: release-facing change log, including current unreleased work.
- `TODO.md`: short current next-step list.
- `docs/ROOT-CLASSIFICATION.md`: root-directory classification and cleanup direction.
- `conversion-validation/README.md` and `conversion-validation/DIRECTIONS.md`: validation archive
  and expected round-trip behavior.
- `reports/morphology-summary/README.md`: morphology-summary archive and report shape.
- `CLAUDE.md`: local development and architecture guidance.

## Java Port Coverage

The sibling Java source currently includes the expected `bhaashik.morph` model, I/O, algorithm,
encoding, utility, API, loader, parser, and exporter packages. The Python package has corresponding
or superseding implementations:

| Java area | Python status |
| --- | --- |
| `model/*` | Ported into immutable dataclasses under `src/bhaashik/morph/model/`. |
| `io/MarkdownFeatureStructureReader`, `DotPFormatParadigmReader`, `CSVLexiconReader` | Ported under `src/bhaashik/morph/io/` with fixture tests. |
| `io/ApertiumMonodixWriter` | Ported as `ApertiumMonodixWriter`; this remains the highest-risk parity component. |
| `algorithm/*` | Ported under `src/bhaashik/morph/algorithms/`, with LCP, LCS, and grapheme-aware support. |
| `encoding/WXConverter` | Ported under `src/bhaashik/morph/encoding/`; the real transliteration test is active when `indic-transliteration` is installed. |
| `util/TAMMapper`, validators, script converters, grapheme utilities | Ported or expanded under `src/bhaashik/morph/util/`. |
| `ApertiumCreatorMain` and shell/batch generation scripts | Replaced by Typer CLI commands, TOML build configs, and Python script wrappers. |
| Java mapping scripts and TOML tables | Integrated and expanded under `mappings/`, `notation/`, and CLI mapping commands. |
| Java `api/*` interfaces | Represented by Python protocols in `src/bhaashik/morph/api/protocols.py`. |
| Java `loader/`, `model/parser/`, and `model/exporter/` helper classes | Functionality appears covered by Python `io/loader.py`, `io/monodix.py`, and related workflows, but these should be explicitly checked during final port closure because they are not one-to-one module ports. |

## Current Python Surface

Core package areas:

- `model/`: format-neutral morphology model objects.
- `io/`: feature structure, `.p` paradigm, lexicon, Apertium monodix, and UniMorph I/O.
- `algorithms/`: stem and affix extraction.
- `encoding/` and `util/`: WX/script conversion, TAM mapping, validation, DIX comparison, mappings.
- `notation/`: Hindi monodix, UD, CPG, and custom notation conversion.
- `fst/`: direct monodix runtime for analysis and generation, with optional exact-FST support.
- `ml/`: local morphology dataset, supervision, ranking input, training, inference, and evaluation.
- `reports/`: custom morphology and paradigm inventory summaries.
- `val/`: conversion round-trip validation suite.
- `workflows/`: UniMorph export, ML ranker workflow, release notes, desktop packaging/publishing.
- `ui/`: PySide6 desktop client.
- `django_bridge/`: lightweight Django host integration.

The CLI now exposes more than thirty commands across these groups:

- monodix build, validation, normalization, comparison, analysis, generation, and script conversion
- AF, Hindi monodix, UD, CPG, and UniMorph mapping/inspection
- conversion validation
- local morphology dataset generation and ranker workflows
- UniMorph export
- desktop client build, release packaging, publishing, and one-command release automation

## Data And Artifacts

Supported project roots are documented in `docs/ROOT-CLASSIFICATION.md`. Important current roots:

- `input/`: tracked product data for Hindi, Bhojpuri, Maithili, and Magahi.
- `mappings/`: editable TOML mapping tables.
- `configs/`: build, desktop, training, and inference templates.
- `scripts/`: Python wrappers for major workflows.
- `reports/`: current audit/comparison output and morphology-summary archives.
- `conversion-validation/`: expected home for conversion-validation run outputs.

Generated build and release directories such as `build/`, `dist/`, and `release/` are not the
canonical runtime surface.

## Current In-Progress Work

The current unreleased changes focus on:

- custom morphology summaries for Bhojpuri, Maithili, and Magahi
- `.p` paradigm inventory summaries for non-`Noun*` templates such as `hE.p`, `hE_e.p`, and
  `hE_e1.p`
- Hindi-specific UniMorph mapping
- conversion-validation suite and archive docs
- Hindi-compatible Bhojpuri, Maithili, and Magahi monodix generation under
  `output/hindi-compatible/`; both WX and Devanagari dictionaries pass XML validation and `lt-comp`
- ML ranker reporting/export workflows
- desktop release automation

At the time of this snapshot, the worktree already contained in-progress modifications and
untracked files in these areas. Preserve them unless the owner explicitly asks for cleanup.

## Port-Closure Checklist

Before declaring the Java port complete, run a focused closure pass:

1. Build Python monodix outputs for Bhojpuri, Maithili, and Magahi from the current tracked inputs.
2. Compare those outputs against the sibling Java outputs after DIX normalization, using
   `compare-dix` and targeted manual review for differences.
3. If Apertium tools are installed, compile representative outputs with `lt-comp` or document why
   that check was skipped.
4. Confirm whether the Java `model/parser/*`, `model/exporter/*`, and `loader/*` helpers are fully
   superseded by Python modules or whether any behavior still needs an explicit port.
5. Run and archive `validate_conversions.py` under `conversion-validation/latest`.
6. Regenerate or update the morphology summaries under `reports/morphology-summary/` when the input
   data or report logic changes.
7. Re-run `pytest` and `ruff` and record the new baseline here.

## Near-Term Next Work

The current next steps from the existing TODO/status docs are:

- generalize the corpus-wide morphology-summary report to Hindi monodix and UD notation
- extend the paradigm summary toward Hindi and UD-aligned reports after the current Bhojpuri,
  Maithili, and Magahi non-noun inventory stabilizes
- continue using Hindi monodix as the central bridge notation for custom, UD, CPG, and UniMorph
  conversion paths
- keep optional transliteration, desktop, FST, bundle, and ML extras isolated from the base package
  so the core project remains lightweight

## Known Risks

- `src/bhaashik/morph/io/monodix.py` carries the highest parity risk because it determines actual
  Apertium dictionary behavior.
- Some conversion paths are intentionally lossy, especially through UD/UniMorph; validation reports
  should distinguish expected loss from regressions.
- Optional extras are not fully exercised by the base verification command unless the relevant
  packages and external tools are installed.
- Generated reports and archives can become stale quickly; update their summaries when logic or
  input data changes.
