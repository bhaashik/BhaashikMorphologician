# Apertium Multi-Language Comparison 2026-04-09

## Scope

This report extends the earlier Bhojpuri parity work to the other sibling-project
languages and output styles found in `../ApertiumDataCreator/output`.

The sibling project currently contains at least two distinct output conventions:

- Bhojpuri `bhojpuri-monodix.dix`
  - category-template generation with stem/suffix-style pardef names
- Magahi and Maithili `*-wx.dix`
  - category-template generation with plain category-name pardefs

The Python port now supports both styles through:

- `pardef_strategy = "CATEGORY_TEMPLATE"`
- `category_template_pardef_naming = "STEM_SUFFIX"` or `"CATEGORY_NAME"`

## Code Changes

Added configurable naming for category-template pardefs:

- `STEM_SUFFIX`
- `CATEGORY_NAME`

Relevant files:

- `src/bhaashik_morph/io/monodix.py`
- `src/bhaashik_morph/cli/main.py`
- `configs/apertium-build.template.toml`
- `tests/test_monodix_category_template.py`
- `tests/test_cli_build.py`

## Bhojpuri

Reference output:

- `../ApertiumDataCreator/output/bhojpuri-monodix.dix`

Best Python configuration:

```toml
pardef_strategy = "CATEGORY_TEMPLATE"
category_template_pardef_naming = "STEM_SUFFIX"
fallback_paradigm_dirs = [
  "../ApertiumDataCreator/input/bhojpuri/morphological-paradigms-and-lexicon/paradigms"
]
```

Result:

- exact checked structural parity on pardef bodies
- exact checked main-section entry-set parity
- identical file size: `35,568,030`

## Magahi

Reference outputs inspected:

- `../ApertiumDataCreator/output/magahi-monodix.dix`
- `../ApertiumDataCreator/output/magahi-wx.dix`

Findings:

- `magahi-monodix.dix` is not the right parity target for the current Python pipeline shape
  and current sibling inputs. It is much smaller and reflects a different generation state.
- `magahi-wx.dix` is the relevant target for the current full WX-style output.

Best Python configuration found in this round:

```toml
pardef_strategy = "CATEGORY_TEMPLATE"
category_template_pardef_naming = "CATEGORY_NAME"
script = "WX"
vibhakti_mode = "ATTACHED"
feature_source = "../ApertiumDataCreator"
```

Current result against `magahi-wx.dix`:

- `pardef` count matches: `110` vs `110`
- `pardef` names match
- main-section entries do not yet match:
  - Python: `392,437`
  - Java: `488,783`

Root cause identified:

- `96,346` Magahi lexicon entries belong to `13` paradigm categories whose `.p` files
  are present but whose feature-structure form counts are `0` in the currently available
  shared feature source.
- Because form counts are `0`, those categories are skipped during paradigm loading, and
  their lexicon entries never make it into the main section.

Missing-category profile:

- `Adj_All`
- `Adj_All_e1`
- `Adj_All_e`
- `Adv_Time_e1_wai`
- `Pst_Perf_Prtcpl_yal`
- `Conjctn`
- `Intrjctn`
- `Post_ptn`
- `Pst_Perf_Prtcpl_yala`
- `Parsarg`
- `Noun_sh`
- `hE_neg`
- `PstPerf_Minus_Aux_ila1`

Important note:

- This looks like an input-source coverage mismatch, not a monodix writer bug.

## Maithili

Reference outputs inspected:

- `../ApertiumDataCreator/output/maithili-monodix.dix`
- `../ApertiumDataCreator/output/maithili-wx.dix`

Best Python configuration found in this round:

```toml
pardef_strategy = "CATEGORY_TEMPLATE"
category_template_pardef_naming = "CATEGORY_NAME"
script = "WX"
vibhakti_mode = "ATTACHED"
feature_source = "../ApertiumDataCreator"
```

Current result against `maithili-wx.dix`:

- `pardef` count matches: `110` vs `110`
- `pardef` names match
- main-section entries do not yet match:
  - Python: `499,563`
  - Java: `625,668`

Root cause identified:

- `126,105` Maithili lexicon entries belong to `15` categories whose paradigms are not
  loaded from the currently available feature-count source.

Largest missing categories:

- `Adj_All`
- `Adj_All_e1`
- `Adj_All_e`
- `Adv_Time_e1_wai`
- `PstPerf_Plus_Aux_e1_yale`
- `Pst_Perf_Prtcpl_yal`
- `Noun_f_e_rednt`

Additional small missing categories also exist, including:

- `Intrjctn`
- `Conjctn`
- `Post_ptn`
- `Parsarg`
- `Noun_sh`
- `Meaning`
- `PstPerf_Minus_Aux_ila1`

Again, this points to feature-structure coverage/input mismatch rather than a confirmed
exporter defect.

## Conclusion

Current state by language:

- Bhojpuri:
  parity achieved for the checked target
- Magahi:
  pardef naming and pardef-count alignment achieved for `magahi-wx.dix`;
  remaining gap is missing feature-count coverage for some categories
- Maithili:
  pardef naming and pardef-count alignment achieved for `maithili-wx.dix`;
  remaining gap is missing feature-count coverage for some categories

## Next Work Item

To close Magahi and Maithili fully, the next step is not more monodix serialization work.
It is to locate or reconstruct the feature-structure source that provides non-zero form
counts for the missing categories used by those WX outputs.
