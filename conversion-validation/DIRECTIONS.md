# Conversion Validation Directions

This document describes the round-trip validation paths used by
`uv run python scripts/validate_conversions.py`.
The goal is to check that the notation converters preserve the intended information when
they are composed in both directions.

Validation runs are written under `conversion-validation/`, with `latest/` reserved for the
most recent run and sibling directories used for archived runs.
The installed executable is intentionally treated as a later distribution target.

## 1. Custom Monodix -> Hindi Monodix -> Custom Monodix

Path:

- custom AF-style records
- Hindi monodix tags via `CustomToHindiMonodix.toml`
- back to custom AF-style records via the reverse mapping derived from the same table

Purpose:

- confirm that the custom-to-Hindi mapping is internally reversible for the supported slots
- catch mismatched slot names, value aliases, and extra feature handling

Expected fidelity:

- intended to be exact for supported records
- any mismatch is a sign that a slot or alias is not round-tripping correctly

## 2. Hindi Monodix -> Custom Monodix -> Hindi Monodix

Path:

- verified Hindi monodix tags from `apertium-hin.hin.dix`
- custom AF-style records via the reverse mapping
- back to Hindi monodix tags via `CustomToHindiMonodix.toml`

Purpose:

- verify that the custom mapping can reconstruct the Hindi tag inventory that it supports
- expose information that is present in Hindi but absent from the custom AF schema

Expected fidelity:

- intended to be exact for the subset shared by both notations
- mismatches are useful because they show the custom notation is missing a Hindi-only distinction

## 3. Hindi Monodix -> UD/UniMorph -> Hindi Monodix

Path:

- Hindi monodix tags
- UD and UniMorph feature bundles via `HindiMonodixToUD.toml` and `HindiUniMorph.toml`
- back to Hindi monodix tags via `UDToHindiMonodix.toml`

Purpose:

- verify the exported UD/UniMorph representation is sufficient to recover the Hindi tags that it preserves
- measure where the conversion is intentionally lossy

Expected fidelity:

- lossy by design
- Hindi monodix carries more detail than the UD/UniMorph layer can preserve

## 4. UD/UniMorph -> Hindi Monodix -> UD/UniMorph

Path:

- UD or UniMorph-style feature bundles
- Hindi monodix tags via `UDToHindiMonodix.toml`
- back to UD/UniMorph bundles via `HindiMonodixToUD.toml` and `HindiUniMorph.toml`

Purpose:

- verify the Hindi bridge is stable when the source already fits the supported UD/UniMorph subset
- check that supported UD/UniMorph features survive a round trip through Hindi monodix notation

Expected fidelity:

- intended to be exact for the supported subset
- this direction is the main sanity check that the Hindi bridge does not introduce extra drift

## 5. Custom Monodix -> UD/UniMorph -> Custom Monodix

Path:

- custom AF-style records
- Hindi monodix tags via `CustomToHindiMonodix.toml`
- UD/UniMorph bundles via the Hindi mappings and UniMorph preset
- back to custom AF-style records via the reverse custom mapping

Purpose:

- verify the end-to-end path from the custom schema into the shared interchange layer and back
- expose information loss from the custom schema to the more compact interchange layer

Expected fidelity:

- lossy by design
- useful for tracking what the custom schema can no longer recover after conversion through UD/UniMorph

## What the suite writes

Each run should produce:

- `summary.json`
- `summary.md`
- one JSON summary per validation chain
- one JSONL row dump per validation chain

Keep the generated outputs alongside the corresponding run directory so future changes can be
compared against an older archive.
