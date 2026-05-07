# Changelog

## Unreleased

- Added `build-training-instances`, `summarize-training-instances`, and `build-ranking-input-from-aligned` CLI commands.
- Added a direct aligned-to-ranking workflow to remove the intermediate training-instance step when it is not needed.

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
