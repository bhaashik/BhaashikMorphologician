# Conversion Validation

This directory stores round-trip validation outputs for conversion workflows.

Use the Python script wrapper to write a fresh run into a subdirectory, usually:

```bash
uv run python scripts/validate_conversions.py --output-dir conversion-validation/latest
```

Expected contents for each run:

- `summary.json`
- `summary.md`
- one JSON summary per validation chain
- one JSONL row dump per validation chain

The current validation suite covers these round trips:

1. custom monodix -> Hindi monodix -> custom monodix
2. Hindi monodix -> custom monodix -> Hindi monodix
3. Hindi monodix -> UD/UniMorph -> Hindi monodix
4. UD/UniMorph -> Hindi monodix -> UD/UniMorph
5. custom monodix -> UD/UniMorph -> custom monodix

See [DIRECTIONS.md](DIRECTIONS.md) for the detailed purpose and fidelity expectations for each
validation path.

Treat `latest/` as the most recent run and keep older runs in sibling directories when you need
to compare conversion behavior over time. The installed executable remains a later packaging
target; these docs intentionally prefer the Python script entry point.
