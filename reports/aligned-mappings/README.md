# Aligned Mapping Reports

This directory stores the per-language-pair mapping reports generated from the aligned word
corpora under:

`/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikLowsResLangTrans/output/final-cleaned/word-aligned`

The current aligned-mapping workflow has two entry points, with detailed quickstart and config
examples in [docs/aligned-mappings.md](../../docs/aligned-mappings.md):

```bash
bhaashik-morph extract-verb-lemma-mapping \
  --config configs/verb-lemma-mapping.template.toml
```

```bash
bhaashik-morph extract-function-suffix-mapping \
  --config configs/function-suffix-mapping.template.toml
```

Quickstart:

1. Run the verb-lemma extractor when you want inflectional correspondence tables from the
   aligned evidence files.
2. Inspect `reports/aligned-mappings/bho-hin/summary.md`,
   `reports/aligned-mappings/mai-hin/summary.md`, and
   `reports/aligned-mappings/mag-hin/summary.md` for the pair-specific summaries.
3. Use the Morfessor report when you want Hindi function-word and suffix evidence from the same
   aligned corpus family.

Common usage scenario:

- Use the verb-lemma report to inspect source/target lexical correspondences with bidirectional
  confidence values.
- Use the Morfessor report to inspect Hindi function-word candidates and suffix candidates after
  the aligned-token counts are stable.
- Keep `latest/` as the current run and archive older runs in sibling directories if you want to
  compare coverage over time.

The verb-lemma extractor writes a combined summary under
`reports/verb-lemma-mapping/latest/` and per-pair outputs under the subdirectories in this
folder. Each pair directory currently contains:

- `summary.json`
- `summary.md`
- `source-to-target.tsv`
- `target-to-source.tsv`
- `pair-summaries.tsv`

Use `bhaashik-morph extract-verb-lemma-mapping --help` and
`bhaashik-morph extract-function-suffix-mapping --help` for the full CLI option lists.
