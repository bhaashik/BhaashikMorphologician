# Aligned Mappings

This document covers the two aligned-corpus extraction workflows added for the Bhojpuri,
Maithili, and Magahi data under:

`/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikLowsResLangTrans/output/final-cleaned/word-aligned`

The workflows are designed for the three current root groups:

- `6-scheduled-all-pairs`
- `8-lowres-langs-to-hin`
- `hin-to-8-lowres-langs`

## Quickstart

Run the verb-lemma extractor first:

```bash
bhaashik-morph extract-verb-lemma-mapping \
  --config configs/verb-lemma-mapping.template.toml
```

That writes a combined summary to `reports/verb-lemma-mapping/latest/` and also writes
per-language-pair folders to `reports/aligned-mappings/`.

Then run the Morfessor-backed function-word/suffix extractor:

```bash
bhaashik-morph extract-function-suffix-mapping \
  --config configs/function-suffix-mapping.template.toml
```

This writes a combined summary to `reports/morfessor-function-suffix/latest/`.

## Common Usage

Use the verb-lemma report when you want inflectional evidence from aligned data and need
confidence values in both directions:

- `P(target|source)`
- `P(source|target)`

The per-pair directories in `reports/aligned-mappings/` contain:

- `summary.json`
- `summary.md`
- `source-to-target.tsv`
- `target-to-source.tsv`
- `pair-summaries.tsv`

Use the Morfessor report when you want Hindi function-word candidates and suffix candidates from
the same aligned corpora. That workflow depends on `morfessor` in the active environment.
If you are setting up a fresh environment, install the optional extra:

```bash
uv sync --extra aligned-mapping
```

## Config Files

The repo now includes two TOML templates:

- [configs/verb-lemma-mapping.template.toml](../configs/verb-lemma-mapping.template.toml)
- [configs/function-suffix-mapping.template.toml](../configs/function-suffix-mapping.template.toml)

Both templates use the sibling `BhaashikPyAlign/src` tree as the A3.final reader source.

## CLI Help

Detailed help is available directly from the CLI:

```bash
bhaashik-morph extract-verb-lemma-mapping --help
bhaashik-morph extract-function-suffix-mapping --help
```

## Notes

- The verb-lemma extractor can be restricted with `--lowres-langs bho mai mag`.
- The function-word/suffix extractor trains Morfessor independently for each bridge language and
  keeps only Hindi function-word candidates paired with the final Morfessor suffix segment on the
  other side.
- If you are archiving runs, keep newer results in `latest/` and older results in sibling dated
  directories.
