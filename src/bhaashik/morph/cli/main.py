from __future__ import annotations

from pathlib import Path
from typing import Optional
import csv
import json
import tomllib

import typer
from rich import print as rprint

from bhaashik.morph.io import (
    ApertiumMonodixWriter,
    CategoryTemplatePardefNaming,
    CSVLexiconReader,
    DotPFormatParadigmReader,
    MarkdownFeatureStructureReader,
    PardefStrategy,
    VibhaktiHandling,
)
from bhaashik.morph.deploy import DesktopBuildConfig, build_pyinstaller_command, run_pyinstaller_build
from bhaashik.morph.fst import MonodixRuntime
from bhaashik.morph.ml import (
    DEFAULT_LANGUAGE_REGISTRY,
    JsonlSentenceReader,
    LocalMorphCorpusBuilder,
    LocalMorphGoldAligner,
    MorphProjectConfig,
    RankingInputBuilder,
    RankingInputCollator,
    RankingInputReader,
    collect_gold_records,
    GroupedCandidateTrainer,
    IndicBERTCandidateRanker,
    TrainingInstanceBuilder,
)
from bhaashik.morph.notation import (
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
from bhaashik.morph.reports.function_suffix_mapping import summarize_function_suffix_mapping
from bhaashik.morph.reports.verb_lemma_mapping import summarize_verb_lemma_mapping
from bhaashik.morph.util.mappings import (
    DEFAULT_MAPPINGS_DIR,
    coverage_report,
    extract_af_records,
    format_feature_bundle,
    load_mapping,
    map_features,
    parse_af_values_from_file,
)
from bhaashik.morph.util.monodix_script_converter import (
    MonodixScriptConverter,
    MonodixScriptConverterStreaming,
)
from bhaashik.morph.util.tam import TAMMapper
from bhaashik.morph.util.validation import CombinedValidator
from bhaashik.morph.util.dix_semantics import compare_dix_files, normalize_dix_file
from bhaashik.morph.workflows.desktop_release import package_desktop_release
from bhaashik.morph.workflows.desktop_publish import publish_desktop_release
from bhaashik.morph.workflows.desktop_release_pipeline import run_release_pipeline, DesktopReleasePipelinePaths
from bhaashik.morph.workflows.unimorph_export import export_unimorph
from bhaashik.morph.val import run_conversion_validation_suite


app = typer.Typer(
    name="bhaashik-morph",
    help="Bhaashik Morphologician CLI — morphological data tools for Indic languages.",
    no_args_is_help=True,
)


def main() -> None:
    app()


# ---------------------------------------------------------------------------
# Local morphology dataset building
# ---------------------------------------------------------------------------


@app.command("build-local-morph-dataset")
def cmd_build_local_morph_dataset(
    input: Path = typer.Argument(..., help="JSONL file with sentence_tokens and optional local_group_hints"),
    output: Path = typer.Argument(..., help="Output JSONL dataset path"),
    audit_output: Path = typer.Option(..., "--audit-output", help="Output text audit report path"),
    alignment_output: Optional[Path] = typer.Option(
        None,
        "--alignment-output",
        help="Optional text report path for gold alignment, if gold_local_groups are present",
    ),
    aligned_output: Optional[Path] = typer.Option(
        None,
        "--aligned-output",
        help="Optional JSONL path for exact-match aligned examples, if gold_local_groups are present",
    ),
    language: str = typer.Option("hin", "--language", help="Language code from the local registry"),
    monodix: Path = typer.Option(..., "--monodix", help="Monodix .dix file used for candidate generation"),
    drop_missing_candidates: bool = typer.Option(
        True,
        "--drop-missing-candidates/--keep-missing-candidates",
        help="Drop local groups whose token-level monodix candidates are missing",
    ),
) -> None:
    """Build a local-word-group morphology dataset and audit report from a JSONL corpus."""
    run_build_local_morph_dataset(
        input,
        output,
        audit_output,
        alignment_output,
        aligned_output,
        language,
        monodix,
        drop_missing_candidates,
    )


# ---------------------------------------------------------------------------
# ML runner
# ---------------------------------------------------------------------------


@app.command("build-ranking-input")
def cmd_build_ranking_input(
    input: Path = typer.Argument(..., help="Training-instance JSONL file"),
    output: Path = typer.Argument(..., help="Output ranking-input JSONL file"),
) -> None:
    """Convert training instances into grouped ranking input examples."""
    ranking_dataset = RankingInputBuilder().build_from_jsonl(input)
    ranking_dataset.write_jsonl(output)
    rprint(f"[bold green]Wrote ranking input:[/bold green] {output.resolve()}")


@app.command("build-ranking-input-from-aligned")
def cmd_build_ranking_input_from_aligned(
    input: Path = typer.Argument(..., help="Aligned local-morph JSONL file"),
    output: Path = typer.Argument(..., help="Output ranking-input JSONL file"),
) -> None:
    """Convert aligned local-morph examples directly into grouped ranking input examples."""
    instances = TrainingInstanceBuilder().build_from_jsonl(input)
    ranking_dataset = RankingInputBuilder().build_from_training_instances(instances)
    ranking_dataset.write_jsonl(output)
    rprint(f"[bold green]Wrote ranking input:[/bold green] {output.resolve()}")


@app.command("build-training-instances")
def cmd_build_training_instances(
    input: Path = typer.Argument(..., help="Aligned local-morph JSONL file"),
    output: Path = typer.Argument(..., help="Output training-instance JSONL file"),
) -> None:
    """Convert aligned local-morph examples into training instances."""
    instances = TrainingInstanceBuilder().build_from_jsonl(input)
    instances.write_jsonl(output)
    rprint(f"[bold green]Wrote training instances:[/bold green] {output.resolve()}")


@app.command("summarize-training-instances")
def cmd_summarize_training_instances(
    input: Path = typer.Argument(..., help="Aligned local-morph JSONL file"),
    report_output: Optional[Path] = typer.Option(
        None,
        "--report-output",
        help="Optional JSON report path for the summary statistics",
    ),
) -> None:
    """Summarize the training instances derived from aligned examples."""
    instances = TrainingInstanceBuilder().build_from_jsonl(input)
    report = _training_instance_summary(instances)
    if report_output:
        report_output.parent.mkdir(parents=True, exist_ok=True)
        report_output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rprint(json.dumps(report, indent=2, ensure_ascii=False))


@app.command("train-morph-ranker")
def cmd_train_morph_ranker(
    input: Path = typer.Argument(..., help="Ranking-input JSONL file"),
    checkpoint_output: Path = typer.Option(
        Path("build/morph-ranker/checkpoint"),
        "--checkpoint-output",
        help="Directory where the trained checkpoint should be written",
    ),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Optional TOML config file matching configs/morph-train.template.toml",
    ),
    report_output: Optional[Path] = typer.Option(
        None,
        "--report-output",
        help="Optional JSON report path for the final training metrics",
    ),
) -> None:
    """Train the ranking model and save a checkpoint directory."""
    project_config = load_morph_project_config(config)
    ranker = IndicBERTCandidateRanker(project_config.model)
    trainer = GroupedCandidateTrainer(ranker=ranker, config=project_config.training)
    dataset = RankingInputReader().read(input)
    metrics = trainer.train(dataset)
    ranker.save_checkpoint(checkpoint_output)

    report = {
        "loss": metrics.loss,
        "accuracy": metrics.accuracy,
        "example_count": metrics.example_count,
        "checkpoint_output": str(checkpoint_output),
    }
    if report_output:
        report_output.parent.mkdir(parents=True, exist_ok=True)
        report_output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rprint(json.dumps(report, indent=2, ensure_ascii=False))


@app.command("predict-morph-ranker")
def cmd_predict_morph_ranker(
    input: Path = typer.Argument(..., help="Ranking-input JSONL file"),
    output: Path = typer.Argument(..., help="Output JSONL prediction file"),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Optional TOML config file matching configs/morph-infer.template.toml",
    ),
    checkpoint: Optional[Path] = typer.Option(
        None,
        "--checkpoint",
        help="Optional checkpoint directory. Defaults to the checkpoint in the config file.",
    ),
) -> None:
    """Run inference over grouped ranking inputs and write the predicted indices."""
    project_config = load_morph_project_config(config)
    checkpoint_path = checkpoint or project_config.inference.checkpoint_path
    if checkpoint_path is None:
        raise typer.BadParameter("A checkpoint path must be provided through --checkpoint or the config file")

    ranker = IndicBERTCandidateRanker.load_checkpoint(checkpoint_path)
    dataset = RankingInputReader().read(input)
    predictions = _predict_ranking_dataset(
        ranker,
        dataset,
        batch_size=project_config.inference.batch_size,
        return_all_scores=project_config.inference.return_all_scores,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in predictions) + ("\n" if predictions else ""),
        encoding="utf-8",
    )
    rprint(f"[bold green]Wrote predictions:[/bold green] {output.resolve()}")


@app.command("report-morph-ranker")
def cmd_report_morph_ranker(
    input: Path = typer.Argument(..., help="Ranking-input JSONL file"),
    output: Path = typer.Argument(..., help="Output JSONL report file"),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Optional TOML config file matching configs/morph-infer.template.toml",
    ),
    checkpoint: Optional[Path] = typer.Option(
        None,
        "--checkpoint",
        help="Optional checkpoint directory. Defaults to the checkpoint in the config file.",
    ),
    include_scores: bool = typer.Option(
        False,
        "--include-scores",
        help="Include the full candidate score list in each report row",
    ),
) -> None:
    """Write a compact per-example report with gold and predicted candidate details."""
    project_config = load_morph_project_config(config)
    checkpoint_path = checkpoint or project_config.inference.checkpoint_path
    if checkpoint_path is None:
        raise typer.BadParameter("A checkpoint path must be provided through --checkpoint or the config file")

    ranker = IndicBERTCandidateRanker.load_checkpoint(checkpoint_path)
    dataset = RankingInputReader().read(input)
    rows = _rank_ranking_dataset(
        ranker,
        dataset,
        batch_size=project_config.inference.batch_size,
        include_scores=include_scores,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + ("\n" if rows else ""),
        encoding="utf-8",
    )
    rprint(f"[bold green]Wrote report:[/bold green] {output.resolve()}")


@app.command("export-morph-ranker-csv")
def cmd_export_morph_ranker_csv(
    input: Path = typer.Argument(..., help="Ranking-input JSONL file"),
    output: Path = typer.Argument(..., help="Output CSV file"),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Optional TOML config file matching configs/morph-infer.template.toml",
    ),
    checkpoint: Optional[Path] = typer.Option(
        None,
        "--checkpoint",
        help="Optional checkpoint directory. Defaults to the checkpoint in the config file.",
    ),
    include_scores: bool = typer.Option(
        False,
        "--include-scores",
        help="Include the raw candidate list and score list in JSON-encoded CSV columns",
    ),
) -> None:
    """Export per-example ranker outcomes to CSV for spreadsheet review."""
    project_config = load_morph_project_config(config)
    checkpoint_path = checkpoint or project_config.inference.checkpoint_path
    if checkpoint_path is None:
        raise typer.BadParameter("A checkpoint path must be provided through --checkpoint or the config file")

    ranker = IndicBERTCandidateRanker.load_checkpoint(checkpoint_path)
    dataset = RankingInputReader().read(input)
    rows = _rank_ranking_dataset(
        ranker,
        dataset,
        batch_size=project_config.inference.batch_size,
        include_scores=include_scores,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    _write_ranker_csv(output, rows, include_scores=include_scores)
    rprint(f"[bold green]Wrote CSV:[/bold green] {output.resolve()}")


@app.command("batch-report-morph-ranker")
def cmd_batch_report_morph_ranker(
    input: Path = typer.Argument(..., help="Ranking-input JSONL file"),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Optional TOML config file matching configs/morph-infer.template.toml",
    ),
    checkpoint: Optional[Path] = typer.Option(
        None,
        "--checkpoint",
        help="Optional checkpoint directory. Defaults to the checkpoint in the config file.",
    ),
    report_output: Optional[Path] = typer.Option(
        None,
        "--report-output",
        help="Optional JSON report path for the batch summary",
    ),
) -> None:
    """Aggregate ranker outcomes across a ranking-input file."""
    project_config = load_morph_project_config(config)
    checkpoint_path = checkpoint or project_config.inference.checkpoint_path
    if checkpoint_path is None:
        raise typer.BadParameter("A checkpoint path must be provided through --checkpoint or the config file")

    ranker = IndicBERTCandidateRanker.load_checkpoint(checkpoint_path)
    dataset = RankingInputReader().read(input)
    rows = _rank_ranking_dataset(
        ranker,
        dataset,
        batch_size=project_config.inference.batch_size,
        include_scores=False,
    )
    report = _aggregate_ranker_batch(rows)
    if report_output:
        report_output.parent.mkdir(parents=True, exist_ok=True)
        report_output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rprint(json.dumps(report, indent=2, ensure_ascii=False))


@app.command("evaluate-morph-ranker")
def cmd_evaluate_morph_ranker(
    input: Path = typer.Argument(..., help="Ranking-input JSONL file"),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Optional TOML config file matching configs/morph-infer.template.toml",
    ),
    checkpoint: Optional[Path] = typer.Option(
        None,
        "--checkpoint",
        help="Optional checkpoint directory. Defaults to the checkpoint in the config file.",
    ),
    report_output: Optional[Path] = typer.Option(
        None,
        "--report-output",
        help="Optional JSON report path for the evaluation metrics",
    ),
) -> None:
    """Evaluate a trained ranker on grouped ranking inputs."""
    project_config = load_morph_project_config(config)
    checkpoint_path = checkpoint or project_config.inference.checkpoint_path
    if checkpoint_path is None:
        raise typer.BadParameter("A checkpoint path must be provided through --checkpoint or the config file")

    ranker = IndicBERTCandidateRanker.load_checkpoint(checkpoint_path)
    dataset = RankingInputReader().read(input)
    trainer = GroupedCandidateTrainer(ranker=ranker, config=project_config.training)
    metrics = trainer.evaluate(dataset)
    report = {
        "loss": metrics.loss,
        "accuracy": metrics.accuracy,
        "example_count": metrics.example_count,
        "checkpoint_path": str(checkpoint_path),
    }
    if report_output:
        report_output.parent.mkdir(parents=True, exist_ok=True)
        report_output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rprint(json.dumps(report, indent=2, ensure_ascii=False))


# ---------------------------------------------------------------------------
# Monodix building
# ---------------------------------------------------------------------------


@app.command("build-monodix")
def cmd_build_monodix(
    config: Optional[Path] = typer.Option(None, help="Optional TOML config file"),
    language: Optional[str] = typer.Option(None, help="Language name for reporting"),
    paradigm_dir: Optional[Path] = typer.Option(None, help="Directory containing .p files"),
    lexicon_file: Optional[Path] = typer.Option(None, help="Lexicon CSV/TXT file"),
    feature_source: Optional[Path] = typer.Option(
        None, help="Feature structure source file or project directory"
    ),
    fallback_paradigm_dir: Optional[list[Path]] = typer.Option(
        None, help="Additional paradigm directories searched for missing categories"
    ),
    output: Optional[Path] = typer.Option(None, help="Output .dix path"),
    tam_mapping: Optional[Path] = typer.Option(None, help="Optional TAM mapping TSV/MD file"),
    script: Optional[str] = typer.Option(None, help="Script name for alphabet generation"),
    pardef_strategy: Optional[str] = typer.Option(
        None,
        help=f"Pardef grouping strategy. Choices: {[s.value for s in PardefStrategy]}",
    ),
    category_template_pardef_naming: Optional[str] = typer.Option(
        None,
        help=f"Naming scheme for CATEGORY_TEMPLATE pardefs. Choices: {[m.value for m in CategoryTemplatePardefNaming]}",
    ),
    vibhakti_mode: Optional[str] = typer.Option(
        None,
        help=f"Vibhakti handling mode. Choices: {[m.value for m in VibhaktiHandling]}",
    ),
    include_alphabet: Optional[bool] = typer.Option(
        None, "--include-alphabet/--no-include-alphabet", help="Include alphabet block in output"
    ),
) -> None:
    """Build an Apertium monodix from paradigms, lexicon, and feature structures."""
    cfg = load_config(config) if config else {}

    _language = resolve_setting(language, cfg, "language", "Bhojpuri")
    _paradigm_dir = Path(
        resolve_setting(
            paradigm_dir,
            cfg,
            "paradigm_dir",
            "input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/paradigms",
        )
    )
    _lexicon_file = Path(
        resolve_setting(
            lexicon_file,
            cfg,
            "lexicon_file",
            "input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/lexicon.txt",
        )
    )
    _feature_source = Path(resolve_setting(feature_source, cfg, "feature_source", "."))
    _fallback_paradigm_dirs = resolve_setting(
        fallback_paradigm_dir,
        cfg,
        "fallback_paradigm_dirs",
        [],
    )
    _output = Path(resolve_setting(output, cfg, "output", "output/bhojpuri-monodix.dix"))
    _script_name = resolve_setting(script, cfg, "script", "WX")
    _pardef_strategy = resolve_setting(pardef_strategy, cfg, "pardef_strategy", "LEXICON_STEM_SUFFIX")
    _vibhakti_mode = resolve_setting(vibhakti_mode, cfg, "vibhakti_mode", "ATTACHED")
    _category_template_pardef_naming = resolve_setting(
        category_template_pardef_naming,
        cfg,
        "category_template_pardef_naming",
        "STEM_SUFFIX",
    )
    _include_alphabet = resolve_setting(include_alphabet, cfg, "include_alphabet", True)
    _tam_mapping_path = resolve_setting(tam_mapping, cfg, "tam_mapping", None)

    fs_reader = MarkdownFeatureStructureReader()
    paradigm_reader = DotPFormatParadigmReader()
    lexicon_reader = CSVLexiconReader()

    fs_map = fs_reader.read_feature_structures(_feature_source)
    form_count_provider = FormCountProvider(fs_map)
    categories = paradigm_reader.load_paradigms_with_fallback(
        _paradigm_dir,
        form_count_provider,
        [Path(p) for p in normalize_path_list(_fallback_paradigm_dirs)],
    )
    lexicon = lexicon_reader.read_lexicon(_lexicon_file)

    if _tam_mapping_path:
        tam_mapper = TAMMapper("BMM", "Hindi")
        tam_mapper.load_mappings_from_file(Path(_tam_mapping_path))
    else:
        tam_mapper = TAMMapper.create_default_bmm_to_hindi_mapper()

    writer = ApertiumMonodixWriter(
        tam_mapper=tam_mapper,
        script_name=str(_script_name),
        pardef_strategy=PardefStrategy[str(_pardef_strategy)],
        category_template_pardef_naming=CategoryTemplatePardefNaming[
            str(_category_template_pardef_naming)
        ],
        vibhakti_handling=VibhaktiHandling[str(_vibhakti_mode)],
        include_alphabet=bool(_include_alphabet),
    )
    writer.write_dictionary(_output, categories, fs_map, lexicon)

    rprint("[bold green]=== Generation Summary ===[/bold green]")
    rprint(f"Language: {_language}")
    rprint(f"Paradigm categories: {len(categories)}")
    rprint(f"Lexicon entries: {len(lexicon)}")
    rprint(f"Output: {_output.resolve()}")


@app.command("export-unimorph")
def cmd_export_unimorph(
    config: Optional[Path] = typer.Option(None, help="Optional TOML config file"),
    feature_source: Optional[Path] = typer.Option(
        None, help="Feature structure source file or project directory"
    ),
    paradigm_dir: Optional[Path] = typer.Option(None, help="Directory containing .p files"),
    lexicon_file: Optional[Path] = typer.Option(None, help="Lexicon CSV/TXT file"),
    output: Optional[Path] = typer.Option(None, help="Output UniMorph TSV path"),
    feature_mapping: Optional[Path] = typer.Option(
        None, "--feature-mapping", help="Optional TOML file defining UniMorph labels"
    ),
) -> None:
    """Export the loaded morphology data as UniMorph TSV."""
    cfg = load_config(config) if config else {}

    _feature_source = Path(resolve_setting(feature_source, cfg, "feature_source", "."))
    _paradigm_dir = Path(
        resolve_setting(
            paradigm_dir,
            cfg,
            "paradigm_dir",
            "input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/paradigms",
        )
    )
    _lexicon_file = Path(
        resolve_setting(
            lexicon_file,
            cfg,
            "lexicon_file",
            "input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/lexicon.txt",
        )
    )
    _output = Path(resolve_setting(output, cfg, "output", "output/unimorph.tsv"))
    _feature_mapping_value = resolve_setting(feature_mapping, cfg, "feature_mapping", None)
    _feature_mapping = Path(_feature_mapping_value) if _feature_mapping_value else None

    output_path = export_unimorph(
        _feature_source,
        _paradigm_dir,
        _lexicon_file,
        _output,
        feature_mapping=_feature_mapping,
    )

    rprint("[bold green]=== UniMorph Export Summary ===[/bold green]")
    rprint(f"Output: {output_path}")


# ---------------------------------------------------------------------------
# Aligned mapping reports
# ---------------------------------------------------------------------------


@app.command("extract-function-suffix-mapping")
def cmd_extract_function_suffix_mapping(
    config: Optional[Path] = typer.Option(None, "--config", help="Optional TOML config file"),
    data_root: Optional[Path] = typer.Option(
        None,
        help="Root directory containing final-cleaned word-aligned subdirectories.",
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        help="Directory where the combined Morfessor mapping report will be written.",
    ),
    aligner_src: Optional[Path] = typer.Option(
        None,
        help="Path to BhaashikPyAlign/src so the .A3.final reader API can be imported.",
    ),
    roots: list[str] | None = typer.Option(
        None,
        "--roots",
        help="Aligned-data roots to scan under the data root.",
    ),
    max_epochs: int | None = typer.Option(None, help="Maximum Morfessor training epochs per language."),
    max_suffix_graphemes: int | None = typer.Option(
        None,
        help="Maximum grapheme length for a Morfessor suffix candidate.",
    ),
    min_function_freq: int | None = typer.Option(
        None,
        help="Minimum Hindi token frequency before short tokens are treated as function-word candidates.",
    ),
    max_workers: int | None = typer.Option(
        None,
        help="Maximum worker processes used while parsing alignment files.",
    ),
    chunk_size: int | None = typer.Option(
        None,
        help="Number of alignment files assigned to each worker chunk.",
    ),
) -> None:
    """Train Morfessor on aligned corpora and extract Hindi function-word/suffix mappings."""
    cfg = load_config(config) if config else {}
    _data_root = Path(
        resolve_setting(
            data_root,
            cfg,
            "data_root",
            "/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/"
            "BhaashikLowsResLangTrans/output/final-cleaned/word-aligned",
        )
    )
    _output_dir = Path(resolve_setting(output_dir, cfg, "output_dir", "reports/morfessor-function-suffix/latest"))
    _aligner_src = Path(
        resolve_setting(
            aligner_src,
            cfg,
            "aligner_src",
            "/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikPyAlign/src",
        )
    )
    _roots = tuple(
        resolve_setting(
            roots,
            cfg,
            "roots",
            ["6-scheduled-all-pairs", "8-lowres-langs-to-hin", "hin-to-8-lowres-langs"],
        )
    )
    _max_epochs = int(resolve_setting(max_epochs, cfg, "max_epochs", 1))
    _max_suffix_graphemes = int(resolve_setting(max_suffix_graphemes, cfg, "max_suffix_graphemes", 4))
    _min_function_freq = int(resolve_setting(min_function_freq, cfg, "min_function_freq", 25))
    _max_workers = int(resolve_setting(max_workers, cfg, "max_workers", 8))
    _chunk_size = int(resolve_setting(chunk_size, cfg, "chunk_size", 48))

    report = summarize_function_suffix_mapping(
        data_root=_data_root,
        output_dir=_output_dir,
        aligner_src=_aligner_src,
        roots=_roots,
        max_epochs=_max_epochs,
        max_suffix_graphemes=_max_suffix_graphemes,
        min_function_freq=_min_function_freq,
        max_workers=_max_workers,
        chunk_size=_chunk_size,
    )
    report.write()
    rprint(json.dumps(report.to_summary_dict(), indent=2, ensure_ascii=False))


@app.command("extract-verb-lemma-mapping")
def cmd_extract_verb_lemma_mapping(
    config: Optional[Path] = typer.Option(None, "--config", help="Optional TOML config file"),
    data_root: Optional[Path] = typer.Option(
        None,
        help="Root directory containing final-cleaned word-aligned subdirectories.",
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        help="Directory where the combined verb-lemma report will be written.",
    ),
    aligned_mappings_dir: Optional[Path] = typer.Option(
        None,
        help="Base directory where per-language-pair report folders will be written.",
    ),
    aligner_src: Optional[Path] = typer.Option(
        None,
        help="Path to BhaashikPyAlign/src so the .A3.final reader API can be imported.",
    ),
    roots: list[str] | None = typer.Option(
        None,
        "--roots",
        help="Aligned-data roots to scan under the data root.",
    ),
    lowres_langs: list[str] | None = typer.Option(
        None,
        "--lowres-langs",
        help="Lowres languages to include in the extraction.",
    ),
    max_workers: int | None = typer.Option(
        None,
        help="Maximum worker processes used while parsing alignment files.",
    ),
    chunk_size: int | None = typer.Option(
        None,
        help="Number of alignment files assigned to each worker chunk.",
    ),
) -> None:
    """Extract bidirectional verb-lemma correspondences from aligned evidence corpora."""
    cfg = load_config(config) if config else {}
    _data_root = Path(
        resolve_setting(
            data_root,
            cfg,
            "data_root",
            "/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/"
            "BhaashikLowsResLangTrans/output/final-cleaned/word-aligned",
        )
    )
    _output_dir = Path(resolve_setting(output_dir, cfg, "output_dir", "reports/verb-lemma-mapping/latest"))
    _aligned_mappings_dir = Path(resolve_setting(aligned_mappings_dir, cfg, "aligned_mappings_dir", "reports/aligned-mappings"))
    _aligner_src = Path(
        resolve_setting(
            aligner_src,
            cfg,
            "aligner_src",
            "/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikPyAlign/src",
        )
    )
    _roots = tuple(
        resolve_setting(
            roots,
            cfg,
            "roots",
            ["6-scheduled-all-pairs", "8-lowres-langs-to-hin", "hin-to-8-lowres-langs"],
        )
    )
    _lowres_langs = tuple(resolve_setting(lowres_langs, cfg, "lowres_langs", ["bho", "mai", "mag"]))
    _max_workers = int(resolve_setting(max_workers, cfg, "max_workers", 8))
    _chunk_size = int(resolve_setting(chunk_size, cfg, "chunk_size", 48))

    report = summarize_verb_lemma_mapping(
        data_root=_data_root,
        output_dir=_output_dir,
        aligner_src=_aligner_src,
        roots=_roots,
        lowres_langs=_lowres_langs if _lowres_langs else None,
        max_workers=_max_workers,
        chunk_size=_chunk_size,
    )
    report.write()
    report.write_split_reports(_aligned_mappings_dir)
    rprint(json.dumps(report.to_summary_dict(), indent=2, ensure_ascii=False))


# ---------------------------------------------------------------------------
# Monodix validation & normalization
# ---------------------------------------------------------------------------


@app.command("validate-dix")
def cmd_validate_dix(
    input: Path = typer.Argument(..., help="Path to the .dix file"),
    lt_comp: bool = typer.Option(False, "--lt-comp", help="Also run lt-comp validation if installed"),
) -> None:
    """Validate a .dix file structurally and optionally with lt-comp."""
    run_validate_dix(input, lt_comp)


@app.command("normalize-dix")
def cmd_normalize_dix(
    input: Path = typer.Argument(..., help="Input .dix file"),
    output: Path = typer.Argument(..., help="Output normalized .dix file"),
) -> None:
    """Write a normalized .dix file with sorted semantic structure."""
    run_normalize_dix(input, output)


@app.command("compare-dix")
def cmd_compare_dix(
    left: Path = typer.Argument(..., help="First .dix file"),
    right: Path = typer.Argument(..., help="Second .dix file"),
) -> None:
    """Compare two .dix files semantically after normalization."""
    run_compare_dix(left, right)


# ---------------------------------------------------------------------------
# Monodix runtime: analyze & generate
# ---------------------------------------------------------------------------


@app.command("analyze-monodix")
def cmd_analyze_monodix(
    dix: Path = typer.Argument(..., help="Monodix .dix file"),
    surface: str = typer.Argument(..., help="Surface form to analyze"),
    exact_fst: bool = typer.Option(
        False,
        "--exact-fst",
        "--pyfoma",
        help="Use the exact FST backend where available",
    ),
) -> None:
    """Analyze a surface form against a monodix file."""
    run_analyze_monodix(dix, surface, exact_fst)


@app.command("generate-monodix")
def cmd_generate_monodix(
    dix: Path = typer.Argument(..., help="Monodix .dix file"),
    lemma: str = typer.Argument(..., help="Lemma to generate from"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Optional tag bundle such as n|m|sg"),
    exact_fst: bool = typer.Option(
        False,
        "--exact-fst",
        "--pyfoma",
        help="Use the exact FST backend where available",
    ),
) -> None:
    """Generate forms from a lemma and optional tag bundle against a monodix file."""
    run_generate_monodix(dix, lemma, tags, exact_fst)


# ---------------------------------------------------------------------------
# Script conversion
# ---------------------------------------------------------------------------


@app.command("convert-monodix-script")
def cmd_convert_monodix_script(
    input: Path = typer.Argument(..., help="Input WX .dix file"),
    output: Path = typer.Argument(..., help="Output converted .dix file"),
    target_script: str = typer.Argument(..., help="Target script name"),
    streaming: bool = typer.Option(False, "--streaming", help="Use line-by-line streaming conversion"),
) -> None:
    """Convert a WX monodix file to a target script."""
    run_convert_monodix_script(input, output, target_script, streaming)


# ---------------------------------------------------------------------------
# Notation and feature mapping
# ---------------------------------------------------------------------------


@app.command("custom-to-hindi-monodix")
def cmd_custom_to_hindi_monodix(
    input: Path = typer.Argument(..., help="Input file containing af='...' records"),
    mapping: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "CustomToHindiMonodix.toml", help="Editable TOML mapping file"
    ),
    tagset: Path = typer.Option(
        Path("input/hindi/apertium-hin.hin.dix"), help="Hindi monodix .dix used for tag validation"
    ),
    output: Optional[Path] = typer.Option(None, help="Optional output path"),
) -> None:
    """Convert custom AF-style notation to Hindi monodix tag bundles."""
    run_custom_to_hindi_monodix(input, mapping, tagset, output)


@app.command("hindi-monodix-to-cpg")
def cmd_hindi_monodix_to_cpg(
    input: Path = typer.Argument(..., help="Input file with one tag bundle per line"),
    mapping: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "HindiMonodixToCPG.toml", help="Editable TOML mapping file"
    ),
    output: Optional[Path] = typer.Option(None, help="Optional output path"),
) -> None:
    """Convert Hindi monodix tag bundles to CPG-style feature bundles."""
    run_hindi_monodix_to_cpg(input, mapping, output)


@app.command("hindi-monodix-to-ud")
def cmd_hindi_monodix_to_ud(
    input: Path = typer.Argument(..., help="Input file with one tag bundle per line"),
    mapping: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "HindiMonodixToUD.toml", help="Editable TOML mapping file"
    ),
    output: Optional[Path] = typer.Option(None, help="Optional output path"),
) -> None:
    """Convert Hindi monodix tag bundles to UD-style UPOS/FEATS bundles."""
    run_hindi_monodix_to_ud(input, mapping, output)


@app.command("ud-to-hindi-monodix")
def cmd_ud_to_hindi_monodix(
    input: Path = typer.Argument(..., help="Input file with one feature bundle per line"),
    mapping: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "UDToHindiMonodix.toml", help="Editable TOML mapping file"
    ),
    tagset: Path = typer.Option(
        Path("input/hindi/apertium-hin.hin.dix"), help="Hindi monodix .dix used for tag validation"
    ),
    output: Optional[Path] = typer.Option(None, help="Optional output path"),
) -> None:
    """Convert UD-style UPOS/FEATS bundles to Hindi monodix tag bundles."""
    run_feature_bundles_to_hindi_monodix(input, mapping, tagset, output)


@app.command("cpg-to-hindi-monodix")
def cmd_cpg_to_hindi_monodix(
    input: Path = typer.Argument(..., help="Input file with one feature bundle per line"),
    mapping: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "CPGToHindiMonodix.toml", help="Editable TOML mapping file"
    ),
    tagset: Path = typer.Option(
        Path("input/hindi/apertium-hin.hin.dix"), help="Hindi monodix .dix used for tag validation"
    ),
    output: Optional[Path] = typer.Option(None, help="Optional output path"),
) -> None:
    """Convert CPG-style feature bundles to Hindi monodix tag bundles."""
    run_feature_bundles_to_hindi_monodix(input, mapping, tagset, output)


@app.command("map-af")
def cmd_map_af(
    input: Path = typer.Argument(..., help="Input file containing af='...' entries"),
    mapping: Path = typer.Option(..., help="Path to the TOML mapping file to apply"),
    output: Optional[Path] = typer.Option(None, help="Optional output TSV path"),
) -> None:
    """Map AF bundles using a TOML mapping file editable in a text editor."""
    run_map_af(input, mapping, output)


# ---------------------------------------------------------------------------
# Mapping inspection & coverage
# ---------------------------------------------------------------------------


@app.command("list-mappings")
def cmd_list_mappings(
    mapping_dir: Path = typer.Option(DEFAULT_MAPPINGS_DIR, help="Directory containing TOML mapping files"),
) -> None:
    """List available mapping files in the repo mappings directory."""
    run_list_mappings(mapping_dir)


@app.command("list-hindi-monodix-tags")
def cmd_list_hindi_monodix_tags(
    input: Path = typer.Argument(..., help="Hindi monodix .dix file"),
) -> None:
    """List the verified Hindi monodix tags from a .dix file."""
    run_list_hindi_monodix_tags(input)


@app.command("mapping-coverage")
def cmd_mapping_coverage(
    input: Path = typer.Argument(..., help="Input file containing af='...' entries"),
    mapping: Path = typer.Option(..., help="Path to the TOML mapping file to inspect"),
) -> None:
    """Report mapped vs unmapped values for a TOML mapping file."""
    run_mapping_coverage(input, mapping)


@app.command("audit-hindi-notation")
def cmd_audit_hindi_notation(
    dix: Path = typer.Option(
        Path("input/hindi/apertium-hin.hin.dix"), help="Verified Hindi monodix .dix file"
    ),
    hindi_to_ud: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "HindiMonodixToUD.toml", help="Hindi monodix to UD mapping"
    ),
    ud_to_hindi: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "UDToHindiMonodix.toml", help="UD to Hindi monodix mapping"
    ),
    hindi_to_cpg: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "HindiMonodixToCPG.toml", help="Hindi monodix to CPG mapping"
    ),
    cpg_to_hindi: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "CPGToHindiMonodix.toml", help="CPG to Hindi monodix mapping"
    ),
    output: Optional[Path] = typer.Option(None, help="Optional output report path"),
) -> None:
    """Audit Hindi monodix <-> UD/CPG mappings against a verified Hindi .dix file."""
    run_audit_hindi_notation(dix, hindi_to_ud, ud_to_hindi, hindi_to_cpg, cpg_to_hindi, output)


@app.command("validate-conversions")
def cmd_validate_conversions(
    custom_source: Path = typer.Option(
        Path("tests/fixtures/sample_af_input.txt"), help="Custom AF-style source file"
    ),
    hindi_dix: Path = typer.Option(
        Path("input/hindi/apertium-hin.hin.dix"), help="Verified Hindi monodix .dix file"
    ),
    custom_to_hindi: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "CustomToHindiMonodix.toml", help="Custom to Hindi monodix mapping"
    ),
    hindi_to_ud: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "HindiMonodixToUD.toml", help="Hindi monodix to UD mapping"
    ),
    ud_to_hindi: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "UDToHindiMonodix.toml", help="UD to Hindi monodix mapping"
    ),
    unimorph_mapping: Path = typer.Option(
        DEFAULT_MAPPINGS_DIR / "HindiUniMorph.toml", help="Hindi-specific UniMorph label preset"
    ),
    output_dir: Path = typer.Option(
        Path("conversion-validation/latest"), help="Directory where validation reports are written"
    ),
    sample_limit: int = typer.Option(
        10, help="Maximum number of mismatch samples to write per validation case"
    ),
) -> None:
    """Run round-trip validation chains across custom, Hindi, UD, and UniMorph conversions."""
    suite = run_conversion_validation_suite(
        custom_source=custom_source,
        hindi_dix=hindi_dix,
        custom_to_hindi_mapping=custom_to_hindi,
        hindi_to_ud_mapping=hindi_to_ud,
        ud_to_hindi_mapping=ud_to_hindi,
        unimorph_mapping=unimorph_mapping,
        output_dir=output_dir,
        sample_limit=sample_limit,
    )
    rprint(json.dumps(suite.to_summary_dict(), indent=2, ensure_ascii=False))


# ---------------------------------------------------------------------------
# Desktop packaging
# ---------------------------------------------------------------------------


@app.command("build-desktop-client")
def cmd_build_desktop_client(
    name: str = typer.Option("BhaashikMorphologician", help="Application name for the native bundle"),
    script: Path = typer.Option(
        Path("src/bhaashik/morph/ui/app.py"), help="UI entry script to package"
    ),
    dist_dir: Path = typer.Option(Path("dist"), help="Output directory for packaged artifacts"),
    work_dir: Path = typer.Option(Path("build/pyinstaller"), help="PyInstaller work directory"),
    spec_dir: Path = typer.Option(
        Path("build/pyinstaller-spec"), help="PyInstaller spec output directory"
    ),
    icon: Optional[Path] = typer.Option(None, help="Optional application icon"),
    onefile: bool = typer.Option(False, "--onefile", help="Build a single-file executable"),
    console: bool = typer.Option(False, "--console", help="Keep a console window instead of windowed mode"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the PyInstaller command without executing"),
) -> None:
    """Build a standalone desktop client bundle with PyInstaller."""
    config = DesktopBuildConfig(
        name=name,
        script_path=script,
        dist_dir=dist_dir,
        work_dir=work_dir,
        spec_dir=spec_dir,
        onefile=onefile,
        windowed=not console,
        icon_path=icon,
        add_data=[
            (Path("mappings"), "mappings"),
            (Path("input"), "input"),
            (Path("reports"), "reports"),
        ],
        hidden_imports=[
            "bhaashik.morph.ui.window",
            "bhaashik.morph.ui.app",
            "PySide6.QtCore",
            "PySide6.QtGui",
            "PySide6.QtWidgets",
        ],
        collect_submodules=["bhaashik.morph"],
    )

    command = build_pyinstaller_command(config)
    if dry_run:
        rprint(" ".join(str(part) for part in command))
        return

    result = run_pyinstaller_build(config)
    if result.stdout:
        rprint(result.stdout)
    if result.stderr:
        rprint(result.stderr)


@app.command("package-desktop-release")
def cmd_package_desktop_release(
    bundle_dir: Path = typer.Option(
        Path("dist/BhaashikMorphologician"), help="Native bundle directory produced by PyInstaller"
    ),
    release_dir: Path = typer.Option(
        Path("release/linux/BhaashikMorphologician"), help="Output release directory"
    ),
    repo_root: Path = typer.Option(
        Path("."), help="Repository root used to generate release notes from git tags"
    ),
    latest_tag: Optional[str] = typer.Option(
        None, help="Optional tag name to summarize instead of the latest tag"
    ),
) -> None:
    """Assemble a release directory around a built native desktop bundle."""
    result = package_desktop_release(bundle_dir, release_dir, repo_root=repo_root, latest_tag=latest_tag)
    rprint(str(result.release_dir))


@app.command("publish-desktop-release")
def cmd_publish_desktop_release(
    release_dir: Path = typer.Option(
        Path("release/linux/BhaashikMorphologician"), help="Prepared desktop release directory"
    ),
    publish_root: Path = typer.Option(
        Path("publish/linux"), help="Base directory for published release trees"
    ),
    release_tag: Optional[str] = typer.Option(
        None, help="Optional release tag to use instead of reading RELEASE_NOTES.md"
    ),
) -> None:
    """Promote a prepared release tree into a versioned publish directory."""
    result = publish_desktop_release(release_dir, publish_root, release_tag=release_tag)
    rprint(str(result.published_dir))


@app.command("release-desktop")
def cmd_release_desktop(
    bundle_dir: Path = typer.Option(
        Path("dist/BhaashikMorphologician"), help="Native bundle directory produced by PyInstaller"
    ),
    release_dir: Path = typer.Option(
        Path("release/linux/BhaashikMorphologician"), help="Output release directory"
    ),
    publish_root: Path = typer.Option(
        Path("publish/linux"), help="Base directory for published release trees"
    ),
    repo_root: Path = typer.Option(
        Path("."), help="Repository root used to generate release notes from git tags"
    ),
    latest_tag: Optional[str] = typer.Option(
        None, help="Optional tag name to summarize instead of the latest tag"
    ),
    release_tag: Optional[str] = typer.Option(
        None, help="Optional release tag to use instead of the latest git tag"
    ),
) -> None:
    """Package and publish a desktop release in one command."""
    result = run_release_pipeline(
        DesktopReleasePipelinePaths(
            bundle_dir=bundle_dir,
            release_dir=release_dir,
            publish_root=publish_root,
            repo_root=repo_root,
            latest_tag=latest_tag,
            release_tag=release_tag,
        )
    )
    rprint(str(result.publication.published_dir))


# ---------------------------------------------------------------------------
# Business logic (run_* functions — unchanged from argparse version)
# ---------------------------------------------------------------------------


def run_validate_dix(input_path: Path, run_lt_comp: bool) -> None:
    xml_report, lt_report = CombinedValidator().validate(input_path, run_lt_comp=run_lt_comp)
    rprint("[bold]=== XML Validation ===[/bold]")
    if xml_report.ok:
        rprint("[green]OK[/green]")
    else:
        for issue in xml_report.issues:
            rprint(f"{issue.severity.upper()}: {issue.message}")

    if lt_report is not None:
        rprint("[bold]=== lt-comp Validation ===[/bold]")
        if lt_report.ok:
            rprint("[green]OK[/green]")
        else:
            for issue in lt_report.issues:
                rprint(f"{issue.severity.upper()}: {issue.message}")
            if lt_report.lt_comp_output:
                rprint(lt_report.lt_comp_output)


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
        rprint("[green]SEMANTICALLY_EQUIVALENT[/green]")
        return
    rprint("[yellow]SEMANTICALLY_DIFFERENT[/yellow]")
    for diff in report.differences:
        rprint(f"{diff.section}: {diff.message}")


def run_normalize_dix(input_path: Path, output_path: Path) -> None:
    normalize_dix_file(input_path, output_path)


def run_analyze_monodix(dix_path: Path, surface: str, use_exact_fst: bool) -> None:
    runtime = MonodixRuntime.from_monodix(dix_path, build_exact_index=use_exact_fst)
    if use_exact_fst:
        for analysis in runtime.analyze_with_exact_index(surface):
            rprint(analysis)
        return
    for analysis in runtime.analyze(surface):
        rprint(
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
    use_exact_fst: bool,
) -> None:
    runtime = MonodixRuntime.from_monodix(dix_path, build_exact_index=use_exact_fst)
    if use_exact_fst:
        analysis_string = lemma if not tags else f"{lemma}<{'><'.join(tags.split('|'))}>"
        for surface in runtime.generate_with_exact_index(analysis_string):
            rprint(surface)
        return
    for generation in runtime.generate(lemma, tags):
        rprint(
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


def run_build_local_morph_dataset(
    input_path: Path,
    output_path: Path,
    audit_output_path: Path,
    alignment_output_path: Path | None,
    aligned_output_path: Path | None,
    language_code: str,
    monodix_path: Path,
    drop_missing_candidates: bool,
) -> None:
    if not DEFAULT_LANGUAGE_REGISTRY.has(language_code):
        raise typer.BadParameter(f"Unknown language code: {language_code}")
    language = DEFAULT_LANGUAGE_REGISTRY.get(language_code)
    runtime = MonodixRuntime.from_monodix(monodix_path)
    builder = LocalMorphCorpusBuilder(
        runtime=runtime,
        language=language,
        drop_missing_candidates=drop_missing_candidates,
    )
    records = JsonlSentenceReader().read(input_path)
    result = builder.build_from_records(records)
    gold_records = collect_gold_records(records)
    result.dataset.write_jsonl(output_path)
    audit_output_path.parent.mkdir(parents=True, exist_ok=True)
    audit_output_path.write_text(result.audit_report.to_text() + "\n", encoding="utf-8")
    alignment_summary: dict[str, object] = {
        "gold_records": len(gold_records),
    }
    if gold_records:
        alignment = LocalMorphGoldAligner(language).align_dataset(result.dataset, gold_records)
        alignment_summary.update(
            {
                "exact_matches": alignment.report.exact_matches,
                "ambiguous_matches": alignment.report.ambiguous_matches,
                "no_candidate_match": alignment.report.no_candidate_match,
                "missing_gold": alignment.report.missing_gold,
                "combination_search_skipped": alignment.report.combination_search_skipped,
            }
        )
        if alignment_output_path is not None:
            alignment_output_path.parent.mkdir(parents=True, exist_ok=True)
            alignment_output_path.write_text(alignment.report.to_text() + "\n", encoding="utf-8")
            alignment_summary["alignment_output"] = str(alignment_output_path)
        if aligned_output_path is not None:
            alignment.write_aligned_jsonl(aligned_output_path)
            alignment_summary["aligned_output"] = str(aligned_output_path)

    rprint(
        json.dumps(
            {
                "input_records": len(records),
                "dataset_examples": len(result.dataset),
                "audit_total_groups": result.audit_report.total_groups,
                "audit_dropped_groups": result.audit_report.dropped_groups,
                "output": str(output_path),
                "audit_output": str(audit_output_path),
                **alignment_summary,
            },
            ensure_ascii=False,
        )
    )


def run_map_af(input_path: Path, mapping_path: Path, output_path: Path | None) -> None:
    mapping = load_mapping(mapping_path)
    text = input_path.read_text(encoding="utf-8", errors="ignore")
    rows: list[str] = []

    for record in extract_af_records(text):
        raw_af = ",".join(
            record.get(slot, "")
            for slot in ["lemma", "pos", "gend", "num", "per", "vib", "tam", "tam2"]
        ).rstrip(",")
        result = map_features(record, mapping)
        rows.append(f"{raw_af}\t{format_feature_bundle(result.features)}")

    output_text = "\n".join(rows)
    if output_path:
        output_path.write_text(output_text + "\n", encoding="utf-8")
    else:
        rprint(output_text)


def run_mapping_coverage(input_path: Path, mapping_path: Path) -> None:
    mapping = load_mapping(mapping_path)
    report = coverage_report(parse_af_values_from_file(input_path), mapping)
    rprint(f"[bold]=== Coverage for {mapping_path.name} ===[/bold]")
    for slot, data in report.items():
        total = data["total"]
        known = data["known"]
        unknown = total - known
        rprint(f"{slot}: mapped {known}/{total} ({unknown} unmapped)")
        unknown_top = data["unknown_top"]
        if unknown_top:
            summary = ", ".join(f"{value}({count})" for value, count in unknown_top)
            rprint(f"  top unknown: {summary}")


def run_list_mappings(mapping_dir: Path) -> None:
    if not mapping_dir.exists():
        return
    for path in sorted(mapping_dir.glob("*.toml")):
        rprint(str(path))


def run_list_hindi_monodix_tags(input_path: Path) -> None:
    tagset = extract_hindi_monodix_tagset(input_path)
    for tag in sorted(tagset.tags):
        rprint(tag)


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
        rprint(output_text)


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
        rprint(output_text)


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
        rprint(output_text)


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
        rprint(output_text)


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
        rprint(output_text)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def load_config(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def load_morph_project_config(path: Path | None) -> MorphProjectConfig:
    if path is None:
        return MorphProjectConfig.from_mapping(
            {"language": "hin", "script": "Deva"},
            base_dir=Path("."),
        )
    return MorphProjectConfig.from_toml(path)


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


def _predict_ranking_dataset(
    ranker: IndicBERTCandidateRanker,
    dataset,
    *,
    batch_size: int,
    return_all_scores: bool,
    ) -> list[dict[str, object]]:
    rows = _rank_ranking_dataset(
        ranker,
        dataset,
        batch_size=batch_size,
        include_scores=return_all_scores,
    )
    return [
        {
            "example_id": row["example_id"],
            "input_type": row["input_type"],
            "predicted_index": row["predicted_index"],
            "predicted_candidate_text": row["predicted_candidate_text"],
            **({"scores": row["scores"], "candidate_texts": row["candidate_texts"]} if return_all_scores else {}),
        }
        for row in rows
    ]


def _training_instance_summary(instances) -> dict[str, object]:
    single_token_instances = list(instances.single_token_instances)
    multi_word_instances = list(instances.multi_word_instances)
    candidate_counts = [len(instance.candidates) for instance in single_token_instances]
    candidate_counts.extend(len(instance.candidate_paths) for instance in multi_word_instances)
    multi_word_candidate_path_counts = [len(instance.candidate_paths) for instance in multi_word_instances]

    def _stats(values: list[int]) -> dict[str, float | int]:
        if not values:
            return {"min": 0, "max": 0, "mean": 0.0}
        return {
            "min": min(values),
            "max": max(values),
            "mean": sum(values) / len(values),
        }

    return {
        "total_instances": instances.total_instances,
        "single_token_instances": len(single_token_instances),
        "multi_word_instances": len(multi_word_instances),
        "candidate_count": _stats(candidate_counts),
        "multi_word_candidate_path_count": _stats(multi_word_candidate_path_counts),
    }


def _aggregate_ranker_batch(rows: list[dict[str, object]]) -> dict[str, object]:
    if not rows:
        return {
            "example_count": 0,
            "correct_count": 0,
            "incorrect_count": 0,
            "accuracy": 0.0,
            "mean_margin": 0.0,
            "mean_absolute_margin": 0.0,
            "mean_candidate_count": 0.0,
        }

    example_count = len(rows)
    correct_count = sum(1 for row in rows if bool(row.get("is_correct")))
    margins = [float(row.get("score_margin", 0.0)) for row in rows]
    candidate_counts = [int(row.get("score_count", 0)) for row in rows]
    return {
        "example_count": example_count,
        "correct_count": correct_count,
        "incorrect_count": example_count - correct_count,
        "accuracy": correct_count / example_count,
        "mean_margin": sum(margins) / example_count,
        "mean_absolute_margin": sum(abs(value) for value in margins) / example_count,
        "mean_candidate_count": sum(candidate_counts) / example_count,
    }


def _write_ranker_csv(output: Path, rows: list[dict[str, object]], *, include_scores: bool) -> None:
    fieldnames = [
        "example_id",
        "input_type",
        "gold_index",
        "predicted_index",
        "is_correct",
        "score_margin",
        "score_count",
        "gold_candidate_text",
        "predicted_candidate_text",
    ]
    if include_scores:
        fieldnames.extend(["candidate_texts", "scores"])

    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            csv_row = {key: row.get(key, "") for key in fieldnames}
            if include_scores:
                csv_row["candidate_texts"] = json.dumps(row.get("candidate_texts", []), ensure_ascii=False)
                csv_row["scores"] = json.dumps(row.get("scores", []), ensure_ascii=False)
            writer.writerow(csv_row)


def _rank_ranking_dataset(
    ranker: IndicBERTCandidateRanker,
    dataset,
    *,
    batch_size: int,
    include_scores: bool,
) -> list[dict[str, object]]:
    examples = dataset.as_list()
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    report_rows: list[dict[str, object]] = []
    for batch_examples in _batch_examples(examples, batch_size):
        batch = RankingInputCollator().collate(batch_examples)
        flat_scores = ranker.score_text_pairs(_to_text_pairs(batch))
        grouped_scores = _group_flat_scores(flat_scores, batch.candidate_counts)
        best_indices = _predict_grouped_indices(grouped_scores)
        score_slices = batch.score_slices()
        for index, example_id in enumerate(batch.example_ids):
            scores = grouped_scores[index]
            best_index = best_indices[index]
            start, end = score_slices[index]
            gold_index = batch.gold_indices[index]
            gold_score = scores[gold_index]
            predicted_score = scores[best_index]
            row: dict[str, object] = {
                "example_id": example_id,
                "input_type": batch.input_types[index],
                "gold_index": gold_index,
                "predicted_index": best_index,
                "gold_candidate_text": batch.candidate_texts[start + gold_index],
                "predicted_candidate_text": batch.candidate_texts[start + best_index],
                "is_correct": best_index == gold_index,
                "score_margin": predicted_score - gold_score,
                "score_count": len(scores),
            }
            if include_scores:
                row["scores"] = scores
                row["candidate_texts"] = list(batch.candidate_texts[start:end])
            report_rows.append(row)
    return report_rows


def _batch_examples(examples: list, batch_size: int) -> list[list]:
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    return [examples[index : index + batch_size] for index in range(0, len(examples), batch_size)]


def _to_text_pairs(batch) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    sentence_index = 0
    candidate_offset = 0
    for count in batch.candidate_counts:
        sentence_text = batch.sentence_texts[sentence_index]
        for _ in range(count):
            pairs.append((sentence_text, batch.candidate_texts[candidate_offset]))
            candidate_offset += 1
        sentence_index += 1
    return pairs


def _predict_grouped_indices(grouped_scores: list[list[float]]) -> list[int]:
    predictions: list[int] = []
    for scores in grouped_scores:
        if not scores:
            raise ValueError("grouped_scores must not contain empty candidate groups")
        predictions.append(max(range(len(scores)), key=lambda index: scores[index]))
    return predictions


def _group_flat_scores(flat_scores: list[float], candidate_counts: tuple[int, ...]) -> list[list[float]]:
    expected = sum(candidate_counts)
    if len(flat_scores) != expected:
        raise ValueError("flat_scores length does not match the total number of candidates")
    grouped_scores: list[list[float]] = []
    offset = 0
    for count in candidate_counts:
        grouped_scores.append(list(flat_scores[offset : offset + count]))
        offset += count
    return grouped_scores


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
