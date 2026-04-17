# Apertium Bhojpuri Comparison Report

Date: 2026-04-09

## Summary

The Python port can now build a Bhojpuri monodix from the sibling project data with the same primary structural coverage as the Java project, provided that:

- `pardef_strategy = "CATEGORY_TEMPLATE"`
- a fallback paradigm directory is supplied:
  `../ApertiumDataCreator/input/bhojpuri/morphological-paradigms-and-lexicon/paradigms`

With that setup, the generated Python output matches the Java output on:

- number of `pardef` entries
- number of main lexicon `<e lm=...>` entries
- number of `sdef` entries
- set of `pardef` names

The generated file is also structurally valid according to the internal XML validator.

## Commands Used

Python build without fallback:

```bash
PYTHONPATH=src /home/bhaashik/miniconda3/envs/BhaashikMorphologician/bin/python \
  -m bhaashik_morph.cli.main build-monodix \
  --language Bhojpuri \
  --paradigm-dir ../ApertiumDataCreator/input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/paradigms \
  --lexicon-file ../ApertiumDataCreator/input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/lexicon.txt \
  --feature-source ../ApertiumDataCreator \
  --output /tmp/bhaashik_bhojpuri_python_category_template.dix \
  --tam-mapping ../ApertiumDataCreator/TAM-Mapping.md \
  --script WX \
  --pardef-strategy CATEGORY_TEMPLATE \
  --vibhakti-mode ATTACHED
```

Python build with fallback:

```bash
PYTHONPATH=src /home/bhaashik/miniconda3/envs/BhaashikMorphologician/bin/python \
  -m bhaashik_morph.cli.main build-monodix \
  --language Bhojpuri \
  --paradigm-dir ../ApertiumDataCreator/input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/paradigms \
  --fallback-paradigm-dir ../ApertiumDataCreator/input/bhojpuri/morphological-paradigms-and-lexicon/paradigms \
  --lexicon-file ../ApertiumDataCreator/input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/lexicon.txt \
  --feature-source ../ApertiumDataCreator \
  --output /tmp/bhaashik_bhojpuri_python_fallback.dix \
  --tam-mapping ../ApertiumDataCreator/TAM-Mapping.md \
  --script WX \
  --pardef-strategy CATEGORY_TEMPLATE \
  --vibhakti-mode ATTACHED
```

Validation:

```bash
PYTHONPATH=src /home/bhaashik/miniconda3/envs/BhaashikMorphologician/bin/python \
  -m bhaashik_morph.cli.main validate-dix /tmp/bhaashik_bhojpuri_python_fallback.dix
```

## Results

### Before fallback

File compared:

- Python: `/tmp/bhaashik_bhojpuri_python_category_template.dix`
- Java: `../ApertiumDataCreator/output/bhojpuri-monodix.dix`

Counts:

- `pardef`: Python `108`, Java `111`
- main lexicon entries: Python `473268`, Java `487311`
- `sdef`: Python `63`, Java `63`

Missing Java pardefs at that stage:

- `PstPerf_Plus_Aux_yale1`
- `PstPerf_Plus_Aux_e1_yale`
- `PstPerf_Plus_Aux_e_yale`

These categories existed in the feature-structure map and lexicon, but no matching `.p` files were present in the selected primary Bhojpuri paradigm directory.

### After fallback and category-template stem fix

File compared:

- Python: `/tmp/bhaashik_bhojpuri_python_fallback_v2.dix`
- Java: `../ApertiumDataCreator/output/bhojpuri-monodix.dix`

Counts:

- `pardef`: Python `111`, Java `111`
- main lexicon entries: Python `487311`, Java `487311`
- `sdef`: Python `63`, Java `63`

Pardef-name comparison:

- only in Python: none
- only in Java: none

Structural validation:

- Python output: `OK`

## Missing Paradigms Recovered Through Fallback

Recovered from:

- `../ApertiumDataCreator/input/bhojpuri/morphological-paradigms-and-lexicon/paradigms`

Recovered categories:

- `PstPerf_Plus_Aux_yale1`
- `PstPerf_Plus_Aux_e1_yale`
- `PstPerf_Plus_Aux_e_yale`

## Remaining Difference

The files are still not byte-identical.

Sizes:

- Python fallback v2 file: `35,458,170` bytes
- Java file: `35,568,030` bytes

Observations:

- structural counts match
- `pardef` names match
- sampled matched `pardef` bodies match
- sampled main-section entries that previously diverged now match
- the first remaining difference appears in the `<alphabet>` content ordering
- the difference is therefore now concentrated in serialization/order details rather than paradigm coverage or main-section stem logic

The first byte difference occurs at the `<alphabet>` element. This strongly suggests that the current remaining gap is due to character collection/order policy and possibly other ordering/serialization details later in the file.

## Recommended Current Build Settings

For Bhojpuri Apertium-style generation, the current best-fit settings are:

```toml
language = "Bhojpuri"
paradigm_dir = "../ApertiumDataCreator/input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/paradigms"
fallback_paradigm_dirs = [
  "../ApertiumDataCreator/input/bhojpuri/morphological-paradigms-and-lexicon/paradigms"
]
lexicon_file = "../ApertiumDataCreator/input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/lexicon.txt"
feature_source = "../ApertiumDataCreator"
output = "/tmp/bhaashik_bhojpuri_python_fallback.dix"
tam_mapping = "../ApertiumDataCreator/TAM-Mapping.md"
script = "WX"
pardef_strategy = "CATEGORY_TEMPLATE"
vibhakti_mode = "ATTACHED"
include_alphabet = true
```

## Next Work Item

The next fidelity step should focus on deterministic ordering and serialization.

Priority:

1. align `<alphabet>` generation order with the Java output
2. inspect whether any later differences remain after alphabet alignment
3. decide whether exact Java-output emulation is desired, or whether structural equivalence is sufficient

## Final Parity Update

A later refinement matched the remaining Java ordering behavior for additional boolean
features in `pardef` bodies by emulating Java `HashMap` bucket iteration order during tag
emission.

Final rebuilt Python output:

- `/tmp/bhaashik_bhojpuri_python_fallback_v7.dix`

Final comparison against:

- `../ApertiumDataCreator/output/bhojpuri-monodix.dix`

Results:

- differing `pardef` bodies: `0`
- main-section entry set difference: `0`
- file size: Python `35,568,030`, Java `35,568,030`

The remaining broad parity issues identified earlier are resolved for this Bhojpuri build
configuration. The current Python port reproduces the sibling Java output for the checked
structural units and final file size using:

- `pardef_strategy = "CATEGORY_TEMPLATE"`
- fallback paradigms enabled
- `script = "WX"`
- `vibhakti_mode = "ATTACHED"`
