# Changelog

## Unreleased

- Added a Hindi-compatible BMM monodix build workflow that generates Bhojpuri, Maithili, and Magahi
  `.dix` files with analysis tags constrained to the Hindi monodix tag inventory.
- Added Devanagari Hindi-compatible BMM monodix outputs and preserved XML entities during
  WX-to-Devanagari monodix conversion.
- Added a `transliteration` optional dependency extra and included `indic-transliteration` in the
  `dev` extra so WX/native-script conversion tests run after a fresh `uv sync --extra dev`.
- Added a custom morphology summary script for Bhojpuri, Maithili, and Magahi at
  `scripts/summarize_custom_morphology.py` with a corpus-wide comparison report under
  `reports/morphology-summary/`, plus an `--aggregate-only` mode for corpus-only output and
  surface-POS/chunk inventories for verbs and function words.
- Added a `--summary-source paradigms` mode for `.p` paradigm inventories, focused on verb,
  auxiliary, pronoun, and other non-`Noun*` template files, including `hE.p`, `hE_e.p`, and
  `hE_e1.p`.
- Added a Hindi-specific UniMorph preset at `mappings/HindiUniMorph.toml` and wired the validation
  suite to use it by default.
- Added a `validate-conversions` command and the `bhaashik.morph.val` conversion-validation module.
- Added round-trip validation coverage for custom monodix, Hindi monodix, and UD/UniMorph conversion paths.
- Added a tracked `conversion-validation/` archive location for validation summaries and case reports.
- Added `build-training-instances`, `summarize-training-instances`, `build-ranking-input-from-aligned`, `report-morph-ranker`, `batch-report-morph-ranker`, and `export-morph-ranker-csv` CLI commands.
- Added a direct aligned-to-ranking workflow, a compact per-example ranker report, a batch ranking summary, a CSV export path, a scripted ML workflow, and a desktop UI bridge to the workflow.
- The desktop ML workflow now runs on a background task instead of blocking the UI thread.
- Added a git-based release-notes stub generator for the latest tag.
- The desktop release packager now writes a `RELEASE_NOTES.md` stub alongside the assembled native bundle.
- Added a `publish-desktop-release` command that promotes the prepared release tree into a versioned publish directory.
- Added a `release-desktop` command that packages and publishes the desktop release in one step.
- Added an `export-unimorph` command for TSV export of the loaded morphology bundle.
- Added a configurable UniMorph feature-mapping path and template for schema-specific TSV export.

## v1.1.3

- Added the ML ranker evaluation command.
- Extended the ML runner layer with ranking-input, training, prediction, and checkpoint support.
- Documented the new ML commands in the repo README and CLAUDE notes.

## v1.1.2

- Added the ML runner commands and checkpointing workflow.
- Introduced TOML config loading for the ML pipeline templates.
- Added ranking-input JSONL support and checkpoint roundtrip tests.

## v1.1.1

- Added the local morphology dataset pipeline.
- Added corpus JSONL ingestion, gold alignment, and training-instance scaffolding.
- Added the first ML configuration templates and scaffolding tests.
