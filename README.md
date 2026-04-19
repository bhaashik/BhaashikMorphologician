# BhaashikMorphologician
A project for creation and use of linguistic morphological data and its use for morphological analysis and generation

## Current status

This repository now contains the initial Python project scaffold and a concrete porting plan for the sibling Java project `../ApertiumDataCreator`.

See [docs/ROOT-CLASSIFICATION.md](docs/ROOT-CLASSIFICATION.md) for the
current root classification and current/transitional/local-only split.

See [PORTING_PLAN.md](/data/projects/Bhaashik/BhaashikMorphologician/PORTING_PLAN.md) for:

- the target package layout,
- the phased migration plan,

- the Java-to-Python module mapping,
- the recommended implementation order.

## Editable mappings

Morph feature mappings are stored as plain TOML files under [mappings/](/data/projects/Bhaashik/BhaashikMorphologician/mappings).

- edit existing mapping files directly in a text editor,
- add new mapping files without changing Python code,
- use the CLI with `--mapping <path>` to apply any mapping file,
- use the coverage command after edits to inspect unmapped values.

Notation mappings now also include:

- [CustomToHindiMonodix.toml](/data/projects/Bhaashik/BhaashikMorphologician/mappings/CustomToHindiMonodix.toml)
- [UDToHindiMonodix.toml](/data/projects/Bhaashik/BhaashikMorphologician/mappings/UDToHindiMonodix.toml)
- [CPGToHindiMonodix.toml](/data/projects/Bhaashik/BhaashikMorphologician/mappings/CPGToHindiMonodix.toml)
- [HindiMonodixToCPG.toml](/data/projects/Bhaashik/BhaashikMorphologician/mappings/HindiMonodixToCPG.toml)
- [HindiMonodixToUD.toml](/data/projects/Bhaashik/BhaashikMorphologician/mappings/HindiMonodixToUD.toml)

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
- create a TOML config based on [apertium-build.template.toml](/data/projects/Bhaashik/BhaashikMorphologician/configs/apertium-build.template.toml)
- choose the `pardef_strategy` and, for `CATEGORY_TEMPLATE`, the `category_template_pardef_naming` mode

The naming mode matters because the sibling Java project contains multiple output styles:

- `STEM_SUFFIX` matches outputs such as Bhojpuri `bhojpuri-monodix.dix`
- `CATEGORY_NAME` matches outputs such as Magahi and Maithili `*-wx.dix`

Example:

```bash
bhaashik-morph build-monodix --config configs/my-build.toml
```

## Hindi Notation Tools

Verified Hindi/Apertium tag inventory is available in:

- [apertium-hin.hin.dix](/data/projects/Bhaashik/BhaashikMorphologician/input/hindi/apertium-hin.hin.dix)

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
analysis, and can optionally build an exact-form PyFoma transducer.

Useful commands:

```bash
bhaashik-morph analyze-monodix input/hindi/apertium-hin.hin.dix भारत
bhaashik-morph generate-monodix input/hindi/apertium-hin.hin.dix भारत --tags np|top|sg
bhaashik-morph analyze-monodix input/hindi/apertium-hin.hin.dix भारत --pyfoma
bhaashik-morph generate-monodix input/hindi/apertium-hin.hin.dix भारत --tags np|top|sg --pyfoma
```

The plain runtime returns tabular results with surface, lemma, tag bundle, `pardef`, and
section. The `--pyfoma` mode returns exact transducer results for the exact-form inventory
compiled from the monodix.

## Desktop UI

A PySide6 desktop client is now available through:

```bash
bhaashik-morph-ui
```

The UI currently supports:

- loading a monodix file,
- runtime analysis of a surface form,
- runtime generation from a lemma and optional tag bundle,
- optional loading with the PyFoma exact transducer backend.

## Django Host Integration

The project now also includes a lightweight Django plugin bridge for
`DjangoCoreExtensibleProject`:

- app: `bhaashik.morph.django_bridge`
- urls: `bhaashik.morph.django_bridge.urls`
- docs: `Django/README.md`

This keeps generic multi-app web hosting in Django while leaving standalone
desktop packaging to `BhaashikPyClient`.

## UV And Packaging

This project is set up so that `uv` can manage separate extras for finite-state and desktop use.

Suggested setup:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv sync --extra fst --extra desktop --extra bundle --extra dev
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph --help
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph-ui
```

Current extras:

- `fst`: installs `pyfoma`
- `desktop`: installs `PySide6`
- `bundle`: installs `PyInstaller`
- `dev`: installs `pytest`, `ruff`, and development tooling

For desktop distribution, the project now has the correct script entry points and dependency
separation for a portable client build workflow.

Native bundle build:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv sync --extra fst --extra desktop --extra bundle
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph build-desktop-client --dry-run
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph build-desktop-client
UV_CACHE_DIR=/tmp/uv-cache uv run bhaashik-morph package-desktop-release
```

The desktop bundling path uses PyInstaller and includes `input/`, `mappings/`, and `reports/`
inside the packaged client. Build on each target OS separately; this is a native-bundle workflow,
not cross-compilation.

Release-facing desktop metadata now lives under:

- [assets/icon.svg](/data/projects/Bhaashik/BhaashikMorphologician/assets/icon.svg)
- [bhaashik-morphologician.desktop](/data/projects/Bhaashik/BhaashikMorphologician/packaging/linux/bhaashik-morphologician.desktop)
- [org.bhaashik.Morphologician.appdata.xml](/data/projects/Bhaashik/BhaashikMorphologician/packaging/linux/org.bhaashik.Morphologician.appdata.xml)

The release packager assembles a Linux release tree with:

- the native PyInstaller bundle,
- a launcher script,
- the desktop entry,
- AppStream metadata,
- the scalable SVG icon.
