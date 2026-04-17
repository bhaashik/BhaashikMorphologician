from __future__ import annotations

import argparse
from pathlib import Path
import tomllib

from bhaashik_morph.io import (
    ApertiumMonodixWriter,
    CategoryTemplatePardefNaming,
    CSVLexiconReader,
    DotPFormatParadigmReader,
    MarkdownFeatureStructureReader,
    PardefStrategy,
    VibhaktiHandling,
)
from bhaashik_morph.deploy import DesktopBuildConfig, build_pyinstaller_command, run_pyinstaller_build
from bhaashik_morph.fst import MonodixRuntime
from bhaashik_morph.notation import (
    convert_custom_record_to_hindi_monodix,
    convert_feature_record_to_hindi_monodix,
    convert_hindi_monodix_tags_to_features,
    extract_custom_records,
    extract_hindi_monodix_bundles,
    extract_hindi_monodix_tagset,
    format_feature_bundle as format_notation_feature_bundle,
    format_tag_bundle,
    load_notation_mapping,
    parse_feature_bundle,
    parse_tag_bundle,
)
from bhaashik_morph.util.mappings import (
    DEFAULT_MAPPINGS_DIR,
    coverage_report,
    extract_af_records,
    format_feature_bundle,
    load_mapping,
    map_features,
    parse_af_values_from_file,
)
from bhaashik_morph.util.monodix_script_converter import (
    MonodixScriptConverter,
    MonodixScriptConverterStreaming,
)
from bhaashik_morph.util.tam import TAMMapper
from bhaashik_morph.util.validation import CombinedValidator
from bhaashik_morph.util.dix_semantics import compare_dix_files, normalize_dix_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bhaashik Morphologician CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser_cmd = subparsers.add_parser(
        "build-monodix",
        help="Build an Apertium monodix from paradigms, lexicon, and feature structures.",
    )
    build_parser_cmd.add_argument("--config", type=Path, help="Optional TOML config file")
    build_parser_cmd.add_argument("--language", type=str, help="Language name for reporting")
    build_parser_cmd.add_argument("--paradigm-dir", type=Path, help="Directory containing .p files")
    build_parser_cmd.add_argument("--lexicon-file", type=Path, help="Lexicon CSV/TXT file")
    build_parser_cmd.add_argument(
        "--feature-source",
        type=Path,
        help="Feature structure source file or project directory",
    )
    build_parser_cmd.add_argument(
        "--fallback-paradigm-dir",
        type=Path,
        action="append",
        help="Additional paradigm directories searched for missing categories",
    )
    build_parser_cmd.add_argument("--output", type=Path, help="Output .dix path")
    build_parser_cmd.add_argument("--tam-mapping", type=Path, help="Optional TAM mapping TSV/MD file")
    build_parser_cmd.add_argument("--script", type=str, help="Script name for alphabet generation")
    build_parser_cmd.add_argument(
        "--pardef-strategy",
        type=str,
        choices=[strategy.value for strategy in PardefStrategy],
        help="Pardef grouping strategy",
    )
    build_parser_cmd.add_argument(
        "--category-template-pardef-naming",
        type=str,
        choices=[mode.value for mode in CategoryTemplatePardefNaming],
        help="Naming scheme for CATEGORY_TEMPLATE pardefs",
    )
    build_parser_cmd.add_argument(
        "--vibhakti-mode",
        type=str,
        choices=[mode.value for mode in VibhaktiHandling],
        help="Vibhakti handling mode",
    )
    build_parser_cmd.add_argument(
        "--include-alphabet",
        dest="include_alphabet",
        action="store_true",
        help="Include alphabet block in output",
    )
    build_parser_cmd.add_argument(
        "--no-include-alphabet",
        dest="include_alphabet",
        action="store_false",
        help="Omit alphabet block in output",
    )
    build_parser_cmd.set_defaults(include_alphabet=None)

    validate_parser = subparsers.add_parser(
        "validate-dix",
        help="Validate a .dix file structurally and optionally with lt-comp.",
    )
    validate_parser.add_argument("input", type=Path, help="Path to the .dix file")
    validate_parser.add_argument(
        "--lt-comp",
        action="store_true",
        help="Also run lt-comp validation if lt-comp is installed",
    )

    convert_parser = subparsers.add_parser(
        "convert-monodix-script",
        help="Convert a WX monodix file to a target script.",
    )
    convert_parser.add_argument("input", type=Path, help="Input WX .dix file")
    convert_parser.add_argument("output", type=Path, help="Output converted .dix file")
    convert_parser.add_argument("target_script", type=str, help="Target script name")
    convert_parser.add_argument(
        "--streaming",
        action="store_true",
        help="Use line-by-line streaming conversion",
    )

    compare_parser = subparsers.add_parser(
        "compare-dix",
        help="Compare two .dix files semantically after normalization.",
    )
    compare_parser.add_argument("left", type=Path, help="First .dix file")
    compare_parser.add_argument("right", type=Path, help="Second .dix file")

    normalize_parser = subparsers.add_parser(
        "normalize-dix",
        help="Write a normalized .dix file with sorted semantic structure.",
    )
    normalize_parser.add_argument("input", type=Path, help="Input .dix file")
    normalize_parser.add_argument("output", type=Path, help="Output normalized .dix file")

    analyze_monodix_parser = subparsers.add_parser(
        "analyze-monodix",
        help="Analyze a surface form against a monodix file.",
    )
    analyze_monodix_parser.add_argument("dix", type=Path, help="Monodix .dix file")
    analyze_monodix_parser.add_argument("surface", type=str, help="Surface form to analyze")
    analyze_monodix_parser.add_argument(
        "--pyfoma",
        action="store_true",
        help="Use the pyfoma exact transducer where available",
    )

    generate_monodix_parser = subparsers.add_parser(
        "generate-monodix",
        help="Generate forms from a lemma and optional tag bundle against a monodix file.",
    )
    generate_monodix_parser.add_argument("dix", type=Path, help="Monodix .dix file")
    generate_monodix_parser.add_argument("lemma", type=str, help="Lemma to generate from")
    generate_monodix_parser.add_argument(
        "--tags",
        type=str,
        help="Optional tag bundle such as n|m|sg",
    )
    generate_monodix_parser.add_argument(
        "--pyfoma",
        action="store_true",
        help="Use the pyfoma exact transducer where available",
    )

    build_desktop_parser = subparsers.add_parser(
        "build-desktop-client",
        help="Build a standalone desktop client bundle with PyInstaller.",
    )
    build_desktop_parser.add_argument(
        "--name",
        type=str,
        default="BhaashikMorphologician",
        help="Application name for the native bundle",
    )
    build_desktop_parser.add_argument(
        "--script",
        type=Path,
        default=Path("src/bhaashik_morph/ui/app.py"),
        help="UI entry script to package",
    )
    build_desktop_parser.add_argument(
        "--dist-dir",
        type=Path,
        default=Path("dist"),
        help="Output directory for packaged artifacts",
    )
    build_desktop_parser.add_argument(
        "--work-dir",
        type=Path,
        default=Path("build/pyinstaller"),
        help="PyInstaller work directory",
    )
    build_desktop_parser.add_argument(
        "--spec-dir",
        type=Path,
        default=Path("build/pyinstaller-spec"),
        help="PyInstaller spec output directory",
    )
    build_desktop_parser.add_argument("--icon", type=Path, help="Optional application icon")
    build_desktop_parser.add_argument(
        "--onefile",
        action="store_true",
        help="Build a single-file executable instead of an onedir bundle",
    )
    build_desktop_parser.add_argument(
        "--console",
        action="store_true",
        help="Keep a console window instead of windowed mode",
    )
    build_desktop_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the PyInstaller command without executing it",
    )

    package_desktop_parser = subparsers.add_parser(
        "package-desktop-release",
        help="Assemble a release directory around a built native desktop bundle.",
    )
    package_desktop_parser.add_argument(
        "--bundle-dir",
        type=Path,
        default=Path("dist/BhaashikMorphologician"),
        help="Native bundle directory produced by PyInstaller",
    )
    package_desktop_parser.add_argument(
        "--release-dir",
        type=Path,
        default=Path("release/linux/BhaashikMorphologician"),
        help="Output release directory",
    )

    map_parser = subparsers.add_parser(
        "map-af",
        help="Map AF bundles using a TOML mapping file editable in a text editor.",
    )
    map_parser.add_argument("input", type=Path, help="Input file containing af='...' entries")
    map_parser.add_argument(
        "--mapping",
        type=Path,
        required=True,
        help="Path to the TOML mapping file to apply",
    )
    map_parser.add_argument("--output", type=Path, help="Optional output TSV path")

    coverage_parser = subparsers.add_parser(
        "mapping-coverage",
        help="Report mapped vs unmapped values for a TOML mapping file.",
    )
    coverage_parser.add_argument("input", type=Path, help="Input file containing af='...' entries")
    coverage_parser.add_argument(
        "--mapping",
        type=Path,
        required=True,
        help="Path to the TOML mapping file to inspect",
    )

    list_parser = subparsers.add_parser(
        "list-mappings",
        help="List available mapping files in the repo mappings directory.",
    )
    list_parser.add_argument(
        "--mapping-dir",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR,
        help="Directory containing editable TOML mapping files",
    )

    hindi_tagset_parser = subparsers.add_parser(
        "list-hindi-monodix-tags",
        help="List the verified Hindi monodix tags from a .dix file.",
    )
    hindi_tagset_parser.add_argument("input", type=Path, help="Hindi monodix .dix file")

    notation_audit_parser = subparsers.add_parser(
        "audit-hindi-notation",
        help="Audit Hindi monodix <-> UD/CPG mappings against a verified Hindi .dix file.",
    )
    notation_audit_parser.add_argument(
        "--dix",
        type=Path,
        default=Path("input/hindi/apertium-hin.hin.dix"),
        help="Verified Hindi monodix .dix file",
    )
    notation_audit_parser.add_argument(
        "--hindi-to-ud",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "HindiMonodixToUD.toml",
        help="Hindi monodix to UD mapping",
    )
    notation_audit_parser.add_argument(
        "--ud-to-hindi",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "UDToHindiMonodix.toml",
        help="UD to Hindi monodix mapping",
    )
    notation_audit_parser.add_argument(
        "--hindi-to-cpg",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "HindiMonodixToCPG.toml",
        help="Hindi monodix to CPG mapping",
    )
    notation_audit_parser.add_argument(
        "--cpg-to-hindi",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "CPGToHindiMonodix.toml",
        help="CPG to Hindi monodix mapping",
    )
    notation_audit_parser.add_argument("--output", type=Path, help="Optional output report path")

    custom_to_hindi_parser = subparsers.add_parser(
        "custom-to-hindi-monodix",
        help="Convert custom AF-style notation to Hindi monodix tag bundles.",
    )
    custom_to_hindi_parser.add_argument("input", type=Path, help="Input file containing af='...' records")
    custom_to_hindi_parser.add_argument(
        "--mapping",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "CustomToHindiMonodix.toml",
        help="Editable TOML mapping file",
    )
    custom_to_hindi_parser.add_argument(
        "--tagset",
        type=Path,
        default=Path("input/hindi/apertium-hin.hin.dix"),
        help="Hindi monodix .dix used for tag validation",
    )
    custom_to_hindi_parser.add_argument("--output", type=Path, help="Optional output path")

    hindi_to_cpg_parser = subparsers.add_parser(
        "hindi-monodix-to-cpg",
        help="Convert Hindi monodix tag bundles to CPG-style feature bundles.",
    )
    hindi_to_cpg_parser.add_argument("input", type=Path, help="Input file with one tag bundle per line")
    hindi_to_cpg_parser.add_argument(
        "--mapping",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "HindiMonodixToCPG.toml",
        help="Editable TOML mapping file",
    )
    hindi_to_cpg_parser.add_argument("--output", type=Path, help="Optional output path")

    hindi_to_ud_parser = subparsers.add_parser(
        "hindi-monodix-to-ud",
        help="Convert Hindi monodix tag bundles to UD-style UPOS/FEATS bundles.",
    )
    hindi_to_ud_parser.add_argument("input", type=Path, help="Input file with one tag bundle per line")
    hindi_to_ud_parser.add_argument(
        "--mapping",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "HindiMonodixToUD.toml",
        help="Editable TOML mapping file",
    )
    hindi_to_ud_parser.add_argument("--output", type=Path, help="Optional output path")

    ud_to_hindi_parser = subparsers.add_parser(
        "ud-to-hindi-monodix",
        help="Convert UD-style UPOS/FEATS bundles to Hindi monodix tag bundles.",
    )
    ud_to_hindi_parser.add_argument("input", type=Path, help="Input file with one feature bundle per line")
    ud_to_hindi_parser.add_argument(
        "--mapping",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "UDToHindiMonodix.toml",
        help="Editable TOML mapping file",
    )
    ud_to_hindi_parser.add_argument(
        "--tagset",
        type=Path,
        default=Path("input/hindi/apertium-hin.hin.dix"),
        help="Hindi monodix .dix used for tag validation",
    )
    ud_to_hindi_parser.add_argument("--output", type=Path, help="Optional output path")

    cpg_to_hindi_parser = subparsers.add_parser(
        "cpg-to-hindi-monodix",
        help="Convert CPG-style feature bundles to Hindi monodix tag bundles.",
    )
    cpg_to_hindi_parser.add_argument("input", type=Path, help="Input file with one feature bundle per line")
    cpg_to_hindi_parser.add_argument(
        "--mapping",
        type=Path,
        default=DEFAULT_MAPPINGS_DIR / "CPGToHindiMonodix.toml",
        help="Editable TOML mapping file",
    )
    cpg_to_hindi_parser.add_argument(
        "--tagset",
        type=Path,
        default=Path("input/hindi/apertium-hin.hin.dix"),
        help="Hindi monodix .dix used for tag validation",
    )
    cpg_to_hindi_parser.add_argument("--output", type=Path, help="Optional output path")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "build-monodix":
        run_build_monodix(args)
        return
    if args.command == "validate-dix":
        run_validate_dix(args.input, args.lt_comp)
        return
    if args.command == "convert-monodix-script":
        run_convert_monodix_script(args.input, args.output, args.target_script, args.streaming)
        return
    if args.command == "compare-dix":
        run_compare_dix(args.left, args.right)
        return
    if args.command == "normalize-dix":
        run_normalize_dix(args.input, args.output)
        return
    if args.command == "analyze-monodix":
        run_analyze_monodix(args.dix, args.surface, args.pyfoma)
        return
    if args.command == "generate-monodix":
        run_generate_monodix(args.dix, args.lemma, args.tags, args.pyfoma)
        return
    if args.command == "build-desktop-client":
        run_build_desktop_client(args)
        return
    if args.command == "package-desktop-release":
        run_package_desktop_release(args.bundle_dir, args.release_dir)
        return
    if args.command == "map-af":
        run_map_af(args.input, args.mapping, args.output)
        return
    if args.command == "mapping-coverage":
        run_mapping_coverage(args.input, args.mapping)
        return
    if args.command == "list-mappings":
        run_list_mappings(args.mapping_dir)
        return
    if args.command == "list-hindi-monodix-tags":
        run_list_hindi_monodix_tags(args.input)
        return
    if args.command == "audit-hindi-notation":
        run_audit_hindi_notation(
            args.dix,
            args.hindi_to_ud,
            args.ud_to_hindi,
            args.hindi_to_cpg,
            args.cpg_to_hindi,
            args.output,
        )
        return
    if args.command == "custom-to-hindi-monodix":
        run_custom_to_hindi_monodix(args.input, args.mapping, args.tagset, args.output)
        return
    if args.command == "hindi-monodix-to-cpg":
        run_hindi_monodix_to_cpg(args.input, args.mapping, args.output)
        return
    if args.command == "hindi-monodix-to-ud":
        run_hindi_monodix_to_ud(args.input, args.mapping, args.output)
        return
    if args.command == "ud-to-hindi-monodix":
        run_feature_bundles_to_hindi_monodix(args.input, args.mapping, args.tagset, args.output)
        return
    if args.command == "cpg-to-hindi-monodix":
        run_feature_bundles_to_hindi_monodix(args.input, args.mapping, args.tagset, args.output)
        return

    parser.error(f"Unknown command: {args.command}")


def run_build_monodix(args: argparse.Namespace) -> None:
    config = load_config(args.config) if args.config else {}

    language = resolve_setting(args.language, config, "language", "Bhojpuri")
    paradigm_dir = Path(
        resolve_setting(
            args.paradigm_dir,
            config,
            "paradigm_dir",
            "input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/paradigms",
        )
    )
    lexicon_file = Path(
        resolve_setting(
            args.lexicon_file,
            config,
            "lexicon_file",
            "input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/lexicon.txt",
        )
    )
    feature_source = Path(resolve_setting(args.feature_source, config, "feature_source", "."))
    fallback_paradigm_dirs = resolve_setting(
        args.fallback_paradigm_dir,
        config,
        "fallback_paradigm_dirs",
        [],
    )
    output = Path(resolve_setting(args.output, config, "output", "output/bhojpuri-monodix.dix"))
    script_name = resolve_setting(args.script, config, "script", "WX")
    pardef_strategy = resolve_setting(
        args.pardef_strategy,
        config,
        "pardef_strategy",
        "LEXICON_STEM_SUFFIX",
    )
    vibhakti_mode = resolve_setting(args.vibhakti_mode, config, "vibhakti_mode", "ATTACHED")
    category_template_pardef_naming = resolve_setting(
        args.category_template_pardef_naming,
        config,
        "category_template_pardef_naming",
        "STEM_SUFFIX",
    )
    include_alphabet = resolve_setting(args.include_alphabet, config, "include_alphabet", True)
    tam_mapping_path = resolve_setting(args.tam_mapping, config, "tam_mapping", None)

    fs_reader = MarkdownFeatureStructureReader()
    paradigm_reader = DotPFormatParadigmReader()
    lexicon_reader = CSVLexiconReader()

    fs_map = fs_reader.read_feature_structures(feature_source)
    form_count_provider = FormCountProvider(fs_map)
    categories = paradigm_reader.load_paradigms_with_fallback(
        paradigm_dir,
        form_count_provider,
        [Path(path) for path in normalize_path_list(fallback_paradigm_dirs)],
    )
    lexicon = lexicon_reader.read_lexicon(lexicon_file)

    if tam_mapping_path:
        tam_mapper = TAMMapper("BMM", "Hindi")
        tam_mapper.load_mappings_from_file(Path(tam_mapping_path))
    else:
        tam_mapper = TAMMapper.create_default_bmm_to_hindi_mapper()

    writer = ApertiumMonodixWriter(
        tam_mapper=tam_mapper,
        script_name=str(script_name),
        pardef_strategy=PardefStrategy[str(pardef_strategy)],
        category_template_pardef_naming=CategoryTemplatePardefNaming[
            str(category_template_pardef_naming)
        ],
        vibhakti_handling=VibhaktiHandling[str(vibhakti_mode)],
        include_alphabet=bool(include_alphabet),
    )
    writer.write_dictionary(output, categories, fs_map, lexicon)

    print("=== Generation Summary ===")
    print(f"Language: {language}")
    print(f"Paradigm categories: {len(categories)}")
    print(f"Lexicon entries: {len(lexicon)}")
    print(f"Output: {output.resolve()}")


def run_validate_dix(input_path: Path, run_lt_comp: bool) -> None:
    xml_report, lt_report = CombinedValidator().validate(input_path, run_lt_comp=run_lt_comp)
    print("=== XML Validation ===")
    if xml_report.ok:
        print("OK")
    else:
        for issue in xml_report.issues:
            print(f"{issue.severity.upper()}: {issue.message}")

    if lt_report is not None:
        print("=== lt-comp Validation ===")
        if lt_report.ok:
            print("OK")
        else:
            for issue in lt_report.issues:
                print(f"{issue.severity.upper()}: {issue.message}")
            if lt_report.lt_comp_output:
                print(lt_report.lt_comp_output)


def run_convert_monodix_script(
    input_path: Path, output_path: Path, target_script: str, streaming: bool
) -> None:
    if streaming:
        MonodixScriptConverterStreaming().convert_file(input_path, output_path, target_script)
    else:
        MonodixScriptConverter().convert_file(input_path, output_path, target_script)


def run_compare_dix(left_path: Path, right_path: Path) -> None:
    report = compare_dix_files(left_path, right_path)
    if report.equivalent:
        print("SEMANTICALLY_EQUIVALENT")
        return
    print("SEMANTICALLY_DIFFERENT")
    for diff in report.differences:
        print(f"{diff.section}: {diff.message}")


def run_normalize_dix(input_path: Path, output_path: Path) -> None:
    normalize_dix_file(input_path, output_path)


def run_analyze_monodix(dix_path: Path, surface: str, use_pyfoma: bool) -> None:
    runtime = MonodixRuntime.from_monodix(dix_path, build_pyfoma_index=use_pyfoma)
    if use_pyfoma:
        for analysis in runtime.analyze_with_pyfoma(surface):
            print(analysis)
        return
    for analysis in runtime.analyze(surface):
        print(
            "\t".join(
                [
                    analysis.surface,
                    analysis.lemma,
                    analysis.tag_bundle,
                    analysis.pardef_name,
                    analysis.section,
                ]
            )
        )


def run_generate_monodix(
    dix_path: Path,
    lemma: str,
    tags: str | None,
    use_pyfoma: bool,
) -> None:
    runtime = MonodixRuntime.from_monodix(dix_path, build_pyfoma_index=use_pyfoma)
    if use_pyfoma:
        analysis_string = lemma if not tags else f"{lemma}<{'><'.join(tags.split('|'))}>"
        for surface in runtime.generate_with_pyfoma(analysis_string):
            print(surface)
        return
    for generation in runtime.generate(lemma, tags):
        print(
            "\t".join(
                [
                    generation.surface,
                    generation.lemma,
                    generation.tag_bundle,
                    generation.pardef_name,
                    generation.section,
                ]
            )
        )


def run_build_desktop_client(args: argparse.Namespace) -> None:
    config = DesktopBuildConfig(
        name=args.name,
        script_path=args.script,
        dist_dir=args.dist_dir,
        work_dir=args.work_dir,
        spec_dir=args.spec_dir,
        onefile=bool(args.onefile),
        windowed=not bool(args.console),
        icon_path=args.icon,
        add_data=[
            (Path("mappings"), "mappings"),
            (Path("input"), "input"),
            (Path("reports"), "reports"),
        ],
        hidden_imports=[
            "bhaashik_morph.ui.window",
            "bhaashik_morph.ui.app",
            "PySide6.QtCore",
            "PySide6.QtGui",
            "PySide6.QtWidgets",
        ],
        collect_submodules=["bhaashik_morph"],
    )

    command = build_pyinstaller_command(config)
    if args.dry_run:
        print(" ".join(str(part) for part in command))
        return

    result = run_pyinstaller_build(config)
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)


def run_package_desktop_release(bundle_dir: Path, release_dir: Path) -> None:
    import shutil

    bundle_dir = bundle_dir.resolve()
    release_dir = release_dir.resolve()

    if not bundle_dir.exists():
        raise RuntimeError(f"Bundle directory not found: {bundle_dir}")

    if release_dir.exists():
        shutil.rmtree(release_dir)
    release_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(bundle_dir, release_dir / bundle_dir.name)

    packaging_root = Path("packaging/linux").resolve()
    applications_dir = release_dir / "share" / "applications"
    metainfo_dir = release_dir / "share" / "metainfo"
    icons_dir = release_dir / "share" / "icons" / "hicolor" / "scalable" / "apps"
    applications_dir.mkdir(parents=True, exist_ok=True)
    metainfo_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(
        packaging_root / "bhaashik-morphologician.desktop",
        applications_dir / "bhaashik-morphologician.desktop",
    )
    shutil.copy2(
        packaging_root / "org.bhaashik.Morphologician.appdata.xml",
        metainfo_dir / "org.bhaashik.Morphologician.appdata.xml",
    )
    shutil.copy2(Path("assets/icon.svg").resolve(), icons_dir / "bhaashik-morphologician.svg")

    launcher = release_dir / "run-bhaashik-morphologician.sh"
    launcher.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        'exec "$SCRIPT_DIR/BhaashikMorphologician/BhaashikMorphologician" "$@"\n',
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    print(release_dir)


def run_map_af(input_path: Path, mapping_path: Path, output_path: Path | None) -> None:
    mapping = load_mapping(mapping_path)
    text = input_path.read_text(encoding="utf-8", errors="ignore")
    rows: list[str] = []

    for record in extract_af_records(text):
        raw_af = ",".join(record.get(slot, "") for slot in ["lemma", "pos", "gend", "num", "per", "vib", "tam", "tam2"]).rstrip(",")
        result = map_features(record, mapping)
        rows.append(f"{raw_af}\t{format_feature_bundle(result.features)}")

    output_text = "\n".join(rows)
    if output_path:
        output_path.write_text(output_text + "\n", encoding="utf-8")
    else:
        print(output_text)


def run_mapping_coverage(input_path: Path, mapping_path: Path) -> None:
    mapping = load_mapping(mapping_path)
    report = coverage_report(parse_af_values_from_file(input_path), mapping)
    print(f"=== Coverage for {mapping_path.name} ===")
    for slot, data in report.items():
        total = data["total"]
        known = data["known"]
        unknown = total - known
        print(f"{slot}: mapped {known}/{total} ({unknown} unmapped)")
        unknown_top = data["unknown_top"]
        if unknown_top:
            summary = ", ".join(f"{value}({count})" for value, count in unknown_top)
            print(f"  top unknown: {summary}")


def run_list_mappings(mapping_dir: Path) -> None:
    if not mapping_dir.exists():
        return
    for path in sorted(mapping_dir.glob("*.toml")):
        print(path)


def run_list_hindi_monodix_tags(input_path: Path) -> None:
    tagset = extract_hindi_monodix_tagset(input_path)
    for tag in sorted(tagset.tags):
        print(tag)


def run_audit_hindi_notation(
    dix_path: Path,
    hindi_to_ud_path: Path,
    ud_to_hindi_path: Path,
    hindi_to_cpg_path: Path,
    cpg_to_hindi_path: Path,
    output_path: Path | None,
) -> None:
    tagset = extract_hindi_monodix_tagset(dix_path)
    bundles = extract_hindi_monodix_bundles(dix_path)
    unique_bundles = _stable_unique_bundles(bundles)

    hindi_to_ud = load_notation_mapping(hindi_to_ud_path)
    ud_to_hindi = load_notation_mapping(ud_to_hindi_path)
    hindi_to_cpg = load_notation_mapping(hindi_to_cpg_path)
    cpg_to_hindi = load_notation_mapping(cpg_to_hindi_path)

    lines = [
        f"dix: {dix_path}",
        f"verified_tags: {len(tagset.tags)}",
        f"bundle_count: {len(bundles)}",
        f"unique_bundles: {len(unique_bundles)}",
        "",
    ]
    lines.extend(
        _audit_mapping_direction(
            name="Hindi monodix -> UD",
            bundles=unique_bundles,
            forward_mapping=hindi_to_ud,
            reverse_mapping=ud_to_hindi,
            tagset=tagset,
        )
    )
    lines.append("")
    lines.extend(
        _audit_mapping_direction(
            name="Hindi monodix -> CPG",
            bundles=unique_bundles,
            forward_mapping=hindi_to_cpg,
            reverse_mapping=cpg_to_hindi,
            tagset=tagset,
        )
    )

    output_text = "\n".join(lines)
    if output_path:
        output_path.write_text(output_text + "\n", encoding="utf-8")
    else:
        print(output_text)


def run_custom_to_hindi_monodix(
    input_path: Path,
    mapping_path: Path,
    tagset_path: Path,
    output_path: Path | None,
) -> None:
    text = input_path.read_text(encoding="utf-8", errors="ignore")
    mapping = load_notation_mapping(mapping_path)
    tagset = extract_hindi_monodix_tagset(tagset_path)
    rows: list[str] = []

    for record in extract_custom_records(text):
        raw_af = ",".join(
            record.get(slot, "")
            for slot in ["lemma", "pos", "gender", "number", "person", "case", "vib", "tam"]
        ).rstrip(",")
        result = convert_custom_record_to_hindi_monodix(record, mapping, tagset=tagset)
        bundle = format_tag_bundle(result.tags)
        notes: list[str] = []
        if result.unknown:
            notes.append(
                "unknown="
                + ",".join(f"{slot}:{value}" for slot, value in result.unknown)
            )
        if result.invalid_tags:
            notes.append("invalid=" + ",".join(result.invalid_tags))
        row = "\t".join(part for part in [raw_af, bundle, ";".join(notes)] if part != "")
        rows.append(row)

    output_text = "\n".join(rows)
    if output_path:
        output_path.write_text(output_text + "\n", encoding="utf-8")
    else:
        print(output_text)


def run_hindi_monodix_to_cpg(
    input_path: Path,
    mapping_path: Path,
    output_path: Path | None,
) -> None:
    mapping = load_notation_mapping(mapping_path)
    rows: list[str] = []

    for raw_line in input_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        bundle = line.split("\t")[-1]
        tags = parse_tag_bundle(bundle)
        result = convert_hindi_monodix_tags_to_features(tags, mapping)
        notes = ""
        if result.unknown:
            notes = "unknown=" + ",".join(value for _, value in result.unknown)
        row = "\t".join(
            part
            for part in [bundle, format_notation_feature_bundle(result.features), notes]
            if part != ""
        )
        rows.append(row)

    output_text = "\n".join(rows)
    if output_path:
        output_path.write_text(output_text + "\n", encoding="utf-8")
    else:
        print(output_text)


def run_hindi_monodix_to_ud(
    input_path: Path,
    mapping_path: Path,
    output_path: Path | None,
) -> None:
    mapping = load_notation_mapping(mapping_path)
    rows: list[str] = []

    for raw_line in input_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        bundle = line.split("\t")[-1]
        tags = parse_tag_bundle(bundle)
        result = convert_hindi_monodix_tags_to_features(tags, mapping)
        notes = ""
        if result.unknown:
            notes = "unknown=" + ",".join(value for _, value in result.unknown)
        row = "\t".join(
            part
            for part in [bundle, format_notation_feature_bundle(result.features), notes]
            if part != ""
        )
        rows.append(row)

    output_text = "\n".join(rows)
    if output_path:
        output_path.write_text(output_text + "\n", encoding="utf-8")
    else:
        print(output_text)


def run_feature_bundles_to_hindi_monodix(
    input_path: Path,
    mapping_path: Path,
    tagset_path: Path,
    output_path: Path | None,
) -> None:
    mapping = load_notation_mapping(mapping_path)
    tagset = extract_hindi_monodix_tagset(tagset_path)
    rows: list[str] = []

    for raw_line in input_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        bundle = line.split("\t")[-1]
        features = parse_feature_bundle(bundle)
        result = convert_feature_record_to_hindi_monodix(features, mapping, tagset=tagset)
        notes: list[str] = []
        if result.unknown:
            notes.append(
                "unknown="
                + ",".join(f"{slot}:{value}" for slot, value in result.unknown)
            )
        if result.invalid_tags:
            notes.append("invalid=" + ",".join(result.invalid_tags))
        row = "\t".join(
            part for part in [bundle, format_tag_bundle(result.tags), ";".join(notes)] if part != ""
        )
        rows.append(row)

    output_text = "\n".join(rows)
    if output_path:
        output_path.write_text(output_text + "\n", encoding="utf-8")
    else:
        print(output_text)


def load_config(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def resolve_setting(cli_value, config: dict, key: str, default):
    if cli_value is not None:
        return cli_value
    if key in config:
        return config[key]
    return default


def normalize_path_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    return [str(value)]


def _stable_unique_bundles(bundles: list[list[str]]) -> list[list[str]]:
    seen: set[tuple[str, ...]] = set()
    result: list[list[str]] = []
    for bundle in bundles:
        key = tuple(bundle)
        if key in seen:
            continue
        seen.add(key)
        result.append(bundle)
    return result


def _audit_mapping_direction(
    name: str,
    bundles: list[list[str]],
    forward_mapping: dict,
    reverse_mapping: dict,
    tagset,
) -> list[str]:
    forward_unknown_tags: set[str] = set()
    reverse_unknown_pairs: set[tuple[str, str]] = set()
    reverse_invalid_tags: set[str] = set()
    roundtrip_changed: list[tuple[str, str]] = []
    exact_roundtrip = 0

    for bundle in bundles:
        forward = convert_hindi_monodix_tags_to_features(bundle, forward_mapping)
        for _, value in forward.unknown:
            forward_unknown_tags.add(value)

        reverse = convert_feature_record_to_hindi_monodix(
            forward.features,
            reverse_mapping,
            tagset=tagset,
        )
        for pair in reverse.unknown:
            reverse_unknown_pairs.add(pair)
        for tag in reverse.invalid_tags:
            reverse_invalid_tags.add(tag)

        original = format_tag_bundle(bundle)
        roundtrip = format_tag_bundle(reverse.tags)
        if original == roundtrip:
            exact_roundtrip += 1
        elif len(roundtrip_changed) < 10:
            roundtrip_changed.append((original, roundtrip))

    lines = [
        f"[{name}]",
        f"forward_unknown_tag_count: {len(forward_unknown_tags)}",
        "forward_unknown_tags: "
        + (", ".join(sorted(forward_unknown_tags)) if forward_unknown_tags else "-"),
        f"reverse_unknown_feature_count: {len(reverse_unknown_pairs)}",
        "reverse_unknown_features: "
        + (
            ", ".join(f"{slot}={value}" for slot, value in sorted(reverse_unknown_pairs))
            if reverse_unknown_pairs
            else "-"
        ),
        f"reverse_invalid_tag_count: {len(reverse_invalid_tags)}",
        "reverse_invalid_tags: "
        + (", ".join(sorted(reverse_invalid_tags)) if reverse_invalid_tags else "-"),
        f"exact_roundtrip_bundles: {exact_roundtrip}/{len(bundles)}",
    ]

    if roundtrip_changed:
        lines.append("roundtrip_examples:")
        for original, roundtrip in roundtrip_changed:
            lines.append(f"  {original} -> {roundtrip}")

    return lines


class FormCountProvider:
    def __init__(self, fs_map) -> None:
        self.fs_map = fs_map
        self.category_names = fs_map.paradigm_category_names

    def __call__(self, name: str) -> int:
        return self.fs_map.get_word_form_count(name)


if __name__ == "__main__":
    main()
