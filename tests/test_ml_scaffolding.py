from __future__ import annotations

import json

import pytest

from bhaashik.morph.fst import MonodixAnalysisResult, MonodixGenerationResult
from bhaashik.morph.fst import MonodixRuntime
from bhaashik.morph.ml import (
    AlignedLocalMorphReader,
    CandidateGroup,
    CandidateSerializer,
    JsonlSentenceReader,
    DataConfig,
    DEFAULT_LANGUAGE_REGISTRY,
    LanguageConfig,
    LanguageRegistry,
    LocalMorphGoldAligner,
    LocalMorphGoldRecord,
    LocalMorphDatasetBuilder,
    LocalWordGroupBuilder,
    LocalWordGroupHint,
    ModelConfig,
    MonodixCandidateBuilder,
    MorphCandidate,
    MorphDatasetExample,
    MorphDisambiguationDataset,
    MorphDisambiguationPipeline,
    MorphProjectConfig,
    RankingInputBuilder,
    RankingInputCollator,
    RankingInputDataset,
    IndicBERTCandidateRanker,
    SingleTokenTrainingInstance,
    TrainingInstanceBuilder,
    TargetMarkerConfig,
    TrainingConfig,
    TrainingInstanceReader,
    build_default_language_registry,
    collect_gold_records,
)
from bhaashik.morph.ml.trainer import (
    GroupedCandidateTrainer,
    compute_grouped_negative_log_likelihood,
    predict_grouped_indices,
)


def test_ml_package_exports_scaffolding_types() -> None:
    config = MorphProjectConfig(
        data=DataConfig(language="hin", script="Deva", unimorph_path="input/hindi/unimorph.tsv"),
        model=ModelConfig(),
        training=TrainingConfig(),
        markers=TargetMarkerConfig(),
    )

    assert config.data.language == "hin"
    assert str(config.data.unimorph_path) == "input/hindi/unimorph.tsv"
    assert config.model.model_name == "ai4bharat/IndicBERTv2-MLM-only"


def test_default_language_registry_has_current_repo_languages() -> None:
    registry = build_default_language_registry()

    assert registry.list_codes() == ("bho", "hin", "mag", "mai")
    assert DEFAULT_LANGUAGE_REGISTRY.get("hin").language_tag == "hin_Deva"


def test_language_registry_accepts_new_language() -> None:
    registry = LanguageRegistry()
    registry.register(LanguageConfig(code="san", display_name="Sanskrit", script="Deva"))

    assert registry.has("san")
    assert registry.get("san").display_name == "Sanskrit"


def test_candidate_adapter_from_monodix_analysis_preserves_fields() -> None:
    result = MonodixAnalysisResult(
        surface="खाना",
        lemma="खा",
        tags=("v", "perf"),
        pardef_name="vblex",
        section="main",
    )

    candidate = MorphCandidate.from_monodix_analysis(result, language="hin", script="Deva")

    assert candidate.language_tag == "hin_Deva"
    assert candidate.surface == "खाना"
    assert candidate.paradigm == "vblex"
    assert candidate.source == "monodix-analysis"


def test_candidate_adapter_from_monodix_generation_preserves_fields() -> None:
    result = MonodixGenerationResult(
        lemma="घर",
        surface="घरों",
        tags=("n", "pl"),
        pardef_name="noun",
        section="main",
    )

    candidate = MorphCandidate.from_monodix_generation(result, language="hin", script="Deva")

    assert candidate.lemma == "घर"
    assert candidate.surface == "घरों"
    assert candidate.tag_bundle == "n|pl"
    assert candidate.source == "monodix-generation"


def test_candidate_serializer_marks_target_and_renders_deterministically() -> None:
    serializer = CandidateSerializer()
    candidate = MorphCandidate(
        language="hin",
        script="Deva",
        surface="खाना",
        lemma="खा",
        tags=("v", "perf"),
        paradigm="vblex",
        section="main",
        source="monodix-analysis",
    )
    group = CandidateGroup(
        sentence_tokens=("राम", "ने", "खाना", "खाया"),
        target_index=2,
        candidates=(candidate,),
        gold_index=0,
    )

    serialized = serializer.serialize_example(group, candidate)

    assert serialized.sentence_text == "राम ने <t> खाना </t> खाया"
    assert (
        serialized.candidate_text
        == "lang=hin_Deva | lemma=खा | surface=खाना | tags=v|perf | pardef=vblex | section=main"
    )
    assert serialized.model_input_text.endswith(serialized.candidate_text)


def test_candidate_serializer_marks_target_span_and_serializes_candidate_path() -> None:
    serializer = CandidateSerializer()
    token_groups = (
        CandidateGroup(
            sentence_tokens=("वह", "देख", "रहा", "है"),
            target_index=1,
            candidates=(
                MorphCandidate(
                    language="hin",
                    script="Deva",
                    surface="देख",
                    lemma="देख",
                    tags=("vblex", "prs"),
                    paradigm="verb",
                    section="main",
                    source="monodix-analysis",
                ),
            ),
        ),
        CandidateGroup(
            sentence_tokens=("वह", "देख", "रहा", "है"),
            target_index=2,
            candidates=(
                MorphCandidate(
                    language="hin",
                    script="Deva",
                    surface="रहा",
                    lemma="रह",
                    tags=("vaux", "pres"),
                    paradigm="aux",
                    section="main",
                    source="monodix-analysis",
                ),
            ),
        ),
        CandidateGroup(
            sentence_tokens=("वह", "देख", "रहा", "है"),
            target_index=3,
            candidates=(
                MorphCandidate(
                    language="hin",
                    script="Deva",
                    surface="है",
                    lemma="है",
                    tags=("vbser",),
                    paradigm="aux",
                    section="main",
                    source="monodix-analysis",
                ),
            ),
        ),
    )

    sentence_text = serializer.mark_target_span(("वह", "देख", "रहा", "है"), 1, 4)
    candidate_text = serializer.serialize_candidate_path(token_groups, (0, 0, 0))

    assert sentence_text == "वह <t> देख रहा है </t>"
    assert "unit_surface=देख रहा है" in candidate_text
    assert "path=0,0,0" in candidate_text
    assert "t1: lang=hin_Deva" in candidate_text


def test_dataset_scaffolding_preserves_example_roundtrip() -> None:
    candidate = MorphCandidate(
        language="hin",
        script="Deva",
        surface="घर",
        lemma="घर",
        tags=("n", "sg"),
        paradigm="noun",
        section="main",
        source="monodix-analysis",
    )
    example = MorphDatasetExample(
        example_id="ex-1",
        sentence_tokens=("यह", "घर", "है"),
        target_index=1,
        candidates=(candidate,),
        gold_index=0,
        source_name="gold-ud",
    )
    dataset = MorphDisambiguationDataset([example])

    roundtrip = dataset[0].to_candidate_group()

    assert len(dataset) == 1
    assert roundtrip.example_id == "ex-1"
    assert roundtrip.candidates[0].surface == "घर"


def test_monodix_candidate_builder_builds_group_from_runtime() -> None:
    runtime = MonodixRuntime.from_monodix("tests/fixtures/sample_runtime.dix")
    builder = MonodixCandidateBuilder(
        runtime=runtime,
        language=LanguageConfig(code="eng", display_name="English", script="Latn"),
    )

    group = builder.build_analysis_group(
        ("these", "houses", "exist"),
        1,
        source_name="fixture",
        example_id="fixture-1",
    )

    assert group.example_id == "fixture-1"
    assert group.source_name == "fixture"
    assert len(group.candidates) == 1
    assert group.candidates[0].language_tag == "eng_Latn"
    assert group.candidates[0].lemma == "house"


def test_local_word_group_builder_defaults_to_single_token_groups() -> None:
    runtime = MonodixRuntime.from_monodix("tests/fixtures/sample_runtime.dix")
    builder = MonodixCandidateBuilder(
        runtime=runtime,
        language=LanguageConfig(code="eng", display_name="English", script="Latn"),
    )

    groups = builder.build_local_analysis_groups(
        ("these", "houses", "exist"),
        source_name="fixture",
        example_prefix="g-",
    )

    assert len(groups) == 3
    assert groups[1].unit.surface_form == "houses"
    assert groups[1].token_groups[0].example_id == "g-1"
    assert groups[1].token_groups[0].candidates[0].lemma == "house"


def test_local_word_group_builder_merges_unimorph_span_hint() -> None:
    token_groups = (
        CandidateGroup(sentence_tokens=("वह", "देख", "रहा", "है"), target_index=0, candidates=()),
        CandidateGroup(sentence_tokens=("वह", "देख", "रहा", "है"), target_index=1, candidates=()),
        CandidateGroup(sentence_tokens=("वह", "देख", "रहा", "है"), target_index=2, candidates=()),
        CandidateGroup(sentence_tokens=("वह", "देख", "रहा", "है"), target_index=3, candidates=()),
    )

    local_groups = LocalWordGroupBuilder().build(
        ("वह", "देख", "रहा", "है"),
        token_groups,
        hints=(LocalWordGroupHint(1, 4, ("V", "PROG"), "unimorph"),),
    )

    assert len(local_groups) == 2
    assert local_groups[0].unit.surface_form == "वह"
    assert local_groups[1].unit.surface_form == "देख रहा है"
    assert local_groups[1].is_multi_word
    assert local_groups[1].hints[0].features == ("V", "PROG")


def test_local_morph_dataset_builder_keeps_ok_groups_and_audits_missing_ones(tmp_path) -> None:
    token_groups = (
        CandidateGroup(
            sentence_tokens=("these", "houses", "exist"),
            target_index=0,
            candidates=(),
            source_name="fixture",
        ),
        CandidateGroup(
            sentence_tokens=("these", "houses", "exist"),
            target_index=1,
            candidates=(
                MorphCandidate(
                    language="eng",
                    script="Latn",
                    surface="houses",
                    lemma="house",
                    tags=("n", "pl"),
                    paradigm="noun",
                    section="main",
                    source="monodix-analysis",
                ),
            ),
            source_name="fixture",
        ),
        CandidateGroup(
            sentence_tokens=("these", "houses", "exist"),
            target_index=2,
            candidates=(),
            source_name="fixture",
        ),
    )
    local_groups = LocalWordGroupBuilder().build(
        ("these", "houses", "exist"),
        token_groups,
    )

    result = LocalMorphDatasetBuilder().build(local_groups, example_prefix="audit-")

    assert len(result.dataset) == 1
    assert result.dataset[0].surface_form == "houses"
    assert result.audit_report.total_groups == 3
    assert result.audit_report.ok_groups == 1
    assert result.audit_report.missing_candidate_groups == 2
    assert result.audit_report.dropped_groups == 2
    assert result.audit_report.records[0].status == "missing-candidates"
    assert result.audit_report.records[1].status == "ok"

    output_path = tmp_path / "local-morph.jsonl"
    result.dataset.write_jsonl(output_path)
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["surface_form"] == "houses"
    assert rows[0]["token_candidate_counts"] == [1]


def test_local_morph_dataset_builder_preserves_multiword_hint_metadata() -> None:
    token_groups = (
        CandidateGroup(sentence_tokens=("वह", "देख", "रहा", "है"), target_index=0, candidates=()),
        CandidateGroup(
            sentence_tokens=("वह", "देख", "रहा", "है"),
            target_index=1,
            candidates=(
                MorphCandidate(
                    language="hin",
                    script="Deva",
                    surface="देख",
                    lemma="देख",
                    tags=("v",),
                    paradigm="verb",
                    section="main",
                    source="monodix-analysis",
                ),
            ),
        ),
        CandidateGroup(
            sentence_tokens=("वह", "देख", "रहा", "है"),
            target_index=2,
            candidates=(
                MorphCandidate(
                    language="hin",
                    script="Deva",
                    surface="रहा",
                    lemma="रह",
                    tags=("aux",),
                    paradigm="aux",
                    section="main",
                    source="monodix-analysis",
                ),
            ),
        ),
        CandidateGroup(
            sentence_tokens=("वह", "देख", "रहा", "है"),
            target_index=3,
            candidates=(
                MorphCandidate(
                    language="hin",
                    script="Deva",
                    surface="है",
                    lemma="है",
                    tags=("aux",),
                    paradigm="aux",
                    section="main",
                    source="monodix-analysis",
                ),
            ),
        ),
    )
    local_groups = LocalWordGroupBuilder().build(
        ("वह", "देख", "रहा", "है"),
        token_groups,
        hints=(LocalWordGroupHint(1, 4, ("V", "PROG"), "unimorph"),),
    )

    result = LocalMorphDatasetBuilder().build(local_groups)

    assert len(result.dataset) == 1
    assert result.dataset[0].surface_form == "देख रहा है"
    assert result.dataset[0].is_multi_word
    assert result.dataset[0].hint_sources == ("unimorph",)
    assert result.dataset[0].hint_features == ("V", "PROG")
    assert result.audit_report.multi_word_groups == 1
    assert result.audit_report.hinted_groups == 1


def test_jsonl_sentence_reader_parses_optional_gold_local_groups(tmp_path) -> None:
    input_path = tmp_path / "sentences.jsonl"
    input_path.write_text(
        json.dumps(
            {
                "example_id": "ex1",
                "sentence_tokens": ["घर", "हैं"],
                "gold_local_groups": [
                    {
                        "start_index": 0,
                        "end_index": 1,
                        "features": {"UPOS": "NOUN", "Number": "Plur"},
                        "schema": "ud",
                    }
                ],
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    records = JsonlSentenceReader().read(input_path)
    gold_records = collect_gold_records(records)

    assert len(records) == 1
    assert len(gold_records) == 1
    assert gold_records[0].features["UPOS"] == "NOUN"
    assert gold_records[0].schema == "ud"


def test_jsonl_sentence_reader_rejects_non_object_rows(tmp_path) -> None:
    input_path = tmp_path / "sentences.jsonl"
    input_path.write_text("[1, 2, 3]\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Line 1: each JSONL row must be an object"):
        JsonlSentenceReader().read(input_path)


def test_jsonl_sentence_reader_rejects_out_of_range_spans(tmp_path) -> None:
    input_path = tmp_path / "sentences.jsonl"
    input_path.write_text(
        json.dumps(
            {
                "sentence_tokens": ["घर"],
                "local_group_hints": [
                    {
                        "start_index": 0,
                        "end_index": 2,
                        "features": ["N"],
                    }
                ],
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=r"Line 1: local_group_hints\[0\] span is out of range"):
        JsonlSentenceReader().read(input_path)


def test_local_morph_gold_aligner_finds_exact_single_token_match() -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("घरों",),
            (
                CandidateGroup(
                    sentence_tokens=("घरों",),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="घरों",
                            lemma="घर",
                            tags=("n", "pl"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
        )
    ).dataset

    result = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("घरों",),
                start_index=0,
                end_index=1,
                features={"UPOS": "NOUN", "Number": "Plur"},
                schema="ud",
            )
        ],
    )

    assert len(result.aligned_examples) == 1
    assert result.report.exact_matches == 1
    assert result.report.records[0].matched_candidate_indices == (0,)


def test_local_morph_alignment_result_writes_aligned_jsonl(tmp_path) -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("घरों",),
            (
                CandidateGroup(
                    sentence_tokens=("घरों",),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="घरों",
                            lemma="घर",
                            tags=("n", "pl"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
        )
    ).dataset
    alignment = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("घरों",),
                start_index=0,
                end_index=1,
                features={"UPOS": "NOUN", "Number": "Plur"},
                schema="ud",
            )
        ],
    )

    output_path = tmp_path / "aligned.jsonl"
    alignment.write_aligned_jsonl(output_path)
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]

    assert len(rows) == 1
    assert rows[0]["gold"]["features"]["UPOS"] == "NOUN"
    assert rows[0]["alignment"]["status"] == "exact-match"
    assert rows[0]["alignment"]["matched_candidate_paths"] == [[0]]


def test_training_instance_builder_builds_single_token_instance_from_aligned_jsonl(tmp_path) -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("घरों",),
            (
                CandidateGroup(
                    sentence_tokens=("घरों",),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="घरों",
                            lemma="घर",
                            tags=("n", "pl"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
        )
    ).dataset
    alignment = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("घरों",),
                start_index=0,
                end_index=1,
                features={"UPOS": "NOUN", "Number": "Plur"},
                schema="ud",
            )
        ],
    )
    aligned_path = tmp_path / "aligned.jsonl"
    alignment.write_aligned_jsonl(aligned_path)

    examples = AlignedLocalMorphReader().read(aligned_path)
    result = TrainingInstanceBuilder().build_from_examples(examples)

    assert len(result.single_token_instances) == 1
    instance = result.single_token_instances[0]
    assert instance.gold_index == 0
    assert instance.target_index == 0
    assert instance.candidates[0].lemma == "घर"
    assert instance.to_candidate_group().sentence_tokens == ("घरों",)


def test_training_instance_builder_builds_multiword_instance_from_aligned_jsonl(tmp_path) -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("देख", "रहा", "है"),
            (
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="देख",
                            lemma="देख",
                            tags=("vblex", "prs"),
                            paradigm="verb",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=1,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="रहा",
                            lemma="रह",
                            tags=("vaux", "pres"),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=2,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="है",
                            lemma="है",
                            tags=("vbser",),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
            hints=(LocalWordGroupHint(0, 3, ("V", "PROG"), "unimorph"),),
        )
    ).dataset
    alignment = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("देख", "रहा", "है"),
                start_index=0,
                end_index=3,
                features={"UPOS": "VERB", "Aspect": "Prog", "Tense": "Pres"},
                schema="ud",
            )
        ],
    )
    aligned_path = tmp_path / "aligned-multi.jsonl"
    alignment.write_aligned_jsonl(aligned_path)

    examples = AlignedLocalMorphReader().read(aligned_path)
    result = TrainingInstanceBuilder().build_from_examples(examples)

    assert len(result.multi_word_instances) == 1
    instance = result.multi_word_instances[0]
    assert instance.gold_candidate_path == (0, 0, 0)
    assert instance.gold_path_index == 0
    assert instance.candidate_paths == ((0, 0, 0),)


def test_training_instance_builder_writes_mixed_jsonl(tmp_path) -> None:
    single_aligned_path = tmp_path / "aligned.jsonl"
    single_aligned_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "example_id": "single-1",
                        "sentence_tokens": ["houses"],
                        "start_index": 0,
                        "end_index": 1,
                        "surface_form": "houses",
                        "is_multi_word": False,
                        "token_indices": [0],
                        "token_candidate_counts": [1],
                        "hint_sources": [],
                        "hint_features": [],
                        "gold": {
                            "schema": "ud",
                            "source_name": "",
                            "features": {"UPOS": "NOUN", "Number": "Plur"},
                            "lemma": "",
                            "surface_form": "houses",
                            "weight": 1.0,
                        },
                        "alignment": {
                            "status": "exact-match",
                            "matched_candidate_indices": [0],
                            "matched_candidate_paths": [[0]],
                            "notes": [],
                        },
                        "token_groups": [
                            {
                                "target_index": 0,
                                "candidate_count": 1,
                                "candidates": [
                                    {
                                        "language": "eng",
                                        "script": "Latn",
                                        "surface": "houses",
                                        "lemma": "house",
                                        "tags": ["n", "pl"],
                                        "paradigm": "noun",
                                        "section": "main",
                                        "source": "monodix-analysis",
                                    }
                                ],
                            }
                        ],
                    },
                    ensure_ascii=False,
                )
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    result = TrainingInstanceBuilder().build_from_jsonl(single_aligned_path)
    output_path = tmp_path / "training.jsonl"
    result.write_jsonl(output_path)
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]

    assert len(rows) == 1
    assert rows[0]["type"] == "single-token"
    assert rows[0]["gold_index"] == 0


def test_training_instance_reader_roundtrips_single_token_jsonl(tmp_path) -> None:
    input_path = tmp_path / "training.jsonl"
    input_path.write_text(
        json.dumps(
            {
                "type": "single-token",
                "example_id": "single-1",
                "sentence_tokens": ["houses"],
                "target_index": 0,
                "gold_index": 0,
                "gold_features": {"UPOS": "NOUN"},
                "weight": 1.0,
                "candidates": [
                    {
                        "language": "eng",
                        "script": "Latn",
                        "surface": "houses",
                        "lemma": "house",
                        "tags": ["n", "pl"],
                        "paradigm": "noun",
                        "section": "main",
                        "source": "monodix-analysis",
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    result = TrainingInstanceReader().read(input_path)

    assert len(result.single_token_instances) == 1
    assert result.single_token_instances[0].candidates[0].lemma == "house"


def test_ranking_input_builder_builds_single_token_grouped_inputs(tmp_path) -> None:
    aligned_path = tmp_path / "aligned.jsonl"
    aligned_path.write_text(
        json.dumps(
            {
                "example_id": "single-1",
                "sentence_tokens": ["houses"],
                "start_index": 0,
                "end_index": 1,
                "surface_form": "houses",
                "is_multi_word": False,
                "token_indices": [0],
                "token_candidate_counts": [2],
                "hint_sources": [],
                "hint_features": [],
                "gold": {
                    "schema": "ud",
                    "source_name": "",
                    "features": {"UPOS": "NOUN", "Number": "Plur"},
                    "lemma": "",
                    "surface_form": "houses",
                    "weight": 1.0,
                },
                "alignment": {
                    "status": "exact-match",
                    "matched_candidate_indices": [1],
                    "matched_candidate_paths": [[1]],
                    "notes": [],
                },
                "token_groups": [
                    {
                        "target_index": 0,
                        "candidate_count": 2,
                        "candidates": [
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "sg"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "pl"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                        ],
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    instances = TrainingInstanceBuilder().build_from_jsonl(aligned_path)
    ranking_dataset = RankingInputBuilder().build_from_training_instances(instances)

    assert len(ranking_dataset) == 1
    example = ranking_dataset[0]
    assert example.input_type == "single-token"
    assert example.gold_index == 1
    assert example.sentence_text == "<t> houses </t>"
    assert len(example.candidate_texts) == 2
    assert example.model_input_texts[1].endswith(example.candidate_texts[1])


def test_ranking_input_builder_builds_multiword_grouped_inputs(tmp_path) -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("देख", "रहा", "है"),
            (
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="देख",
                            lemma="देख",
                            tags=("vblex", "prs"),
                            paradigm="verb",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=1,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="रहा",
                            lemma="रह",
                            tags=("vaux", "pres"),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=2,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="है",
                            lemma="है",
                            tags=("vbser",),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
            hints=(LocalWordGroupHint(0, 3, ("V", "PROG"), "unimorph"),),
        )
    ).dataset
    alignment = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("देख", "रहा", "है"),
                start_index=0,
                end_index=3,
                features={"UPOS": "VERB", "Aspect": "Prog", "Tense": "Pres"},
                schema="ud",
            )
        ],
    )
    aligned_path = tmp_path / "aligned-multi.jsonl"
    alignment.write_aligned_jsonl(aligned_path)

    instances = TrainingInstanceBuilder().build_from_jsonl(aligned_path)
    ranking_dataset = RankingInputBuilder().build_from_training_instances(instances)

    assert len(ranking_dataset) == 1
    example = ranking_dataset[0]
    assert example.input_type == "multi-word"
    assert example.gold_index == 0
    assert example.sentence_text == "<t> देख रहा है </t>"
    assert example.candidate_count == 1
    assert "unit_surface=देख रहा है" in example.candidate_texts[0]


def test_ranking_input_collator_flattens_grouped_examples() -> None:
    dataset = RankingInputDataset(
        [
            RankingInputBuilder()._build_single_token_example(
                SingleTokenTrainingInstance(
                    example_id="a",
                    sentence_tokens=("houses",),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="eng",
                            script="Latn",
                            surface="houses",
                            lemma="house",
                            tags=("n", "sg"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                        MorphCandidate(
                            language="eng",
                            script="Latn",
                            surface="houses",
                            lemma="house",
                            tags=("n", "pl"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                    gold_index=1,
                    gold_features={},
                )
            ),
            RankingInputBuilder()._build_single_token_example(
                SingleTokenTrainingInstance(
                    example_id="b",
                    sentence_tokens=("home",),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="eng",
                            script="Latn",
                            surface="home",
                            lemma="home",
                            tags=("n", "sg"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                    gold_index=0,
                    gold_features={},
                )
            ),
        ]
    )
    batch = RankingInputCollator().collate(dataset.as_list())

    assert batch.example_ids == ("a", "b")
    assert batch.candidate_counts == (2, 1)
    assert batch.gold_indices == (1, 0)
    assert batch.flat_candidate_count == 3
    assert batch.score_slices() == ((0, 2), (2, 3))


def test_grouped_loss_and_predictions_match_expected_groups() -> None:
    grouped_scores = [[0.1, 1.2], [0.5, -0.5, -1.0]]
    loss = compute_grouped_negative_log_likelihood(grouped_scores, [1, 0], [1.0, 2.0])
    predictions = predict_grouped_indices(grouped_scores)

    assert loss > 0.0
    assert predictions == [1, 0]


def test_grouped_candidate_trainer_evaluates_with_scoring_backend() -> None:
    dataset = RankingInputDataset(
        [
            RankingInputBuilder()._build_single_token_example(
                SingleTokenTrainingInstance(
                    example_id="eval-1",
                    sentence_tokens=("houses",),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="eng",
                            script="Latn",
                            surface="houses",
                            lemma="house",
                            tags=("n", "sg"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                        MorphCandidate(
                            language="eng",
                            script="Latn",
                            surface="houses",
                            lemma="house",
                            tags=("n", "pl"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                    gold_index=1,
                    gold_features={},
                )
            )
        ]
    )
    ranker = IndicBERTCandidateRanker(
        scoring_backend=lambda pairs: [0.2, 1.0],
    )
    metrics = GroupedCandidateTrainer(ranker).evaluate(dataset)

    assert metrics.example_count == 1
    assert metrics.accuracy == 1.0
    assert metrics.loss > 0.0


def test_morph_disambiguation_pipeline_selects_best_candidate_from_scores() -> None:
    group = CandidateGroup(
        sentence_tokens=("these", "houses"),
        target_index=1,
        candidates=(
            MorphCandidate(
                language="eng",
                script="Latn",
                surface="houses",
                lemma="house",
                tags=("n", "sg"),
                paradigm="noun",
                section="main",
                source="monodix-analysis",
            ),
            MorphCandidate(
                language="eng",
                script="Latn",
                surface="houses",
                lemma="house",
                tags=("n", "pl"),
                paradigm="noun",
                section="main",
                source="monodix-analysis",
            ),
        ),
    )
    pipeline = MorphDisambiguationPipeline(
        ranker=IndicBERTCandidateRanker(scoring_backend=lambda pairs: [0.0, 0.8]),
    )

    winner = pipeline.disambiguate(group)

    assert winner.tags == ("n", "pl")



def test_local_morph_gold_aligner_marks_no_candidate_match_when_features_conflict() -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("घर",),
            (
                CandidateGroup(
                    sentence_tokens=("घर",),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="घर",
                            lemma="घर",
                            tags=("n", "sg"),
                            paradigm="noun",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
        )
    ).dataset

    result = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("घर",),
                start_index=0,
                end_index=1,
                features={"UPOS": "NOUN", "Number": "Plur"},
                schema="ud",
            )
        ],
    )

    assert len(result.aligned_examples) == 0
    assert result.report.no_candidate_match == 1
    assert result.report.records[0].status == "no-candidate-match"


def test_local_morph_gold_aligner_finds_exact_multiword_candidate_path() -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("देख", "रहा", "है"),
            (
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="देख",
                            lemma="देख",
                            tags=("vblex", "prs"),
                            paradigm="verb",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=1,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="रहा",
                            lemma="रह",
                            tags=("vaux", "pres"),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा", "है"),
                    target_index=2,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="है",
                            lemma="है",
                            tags=("vbser",),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
            hints=(LocalWordGroupHint(0, 3, ("V", "PROG"), "unimorph"),),
        )
    ).dataset

    result = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("देख", "रहा", "है"),
                start_index=0,
                end_index=3,
                features={"UPOS": "VERB", "Aspect": "Prog", "Tense": "Pres"},
                schema="ud",
            )
        ],
    )

    assert len(result.aligned_examples) == 1
    assert result.report.exact_matches == 1
    assert result.report.records[0].status == "exact-match"
    assert result.report.records[0].matched_candidate_paths == ((0, 0, 0),)


def test_local_morph_gold_aligner_marks_ambiguous_multiword_candidate_paths() -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("देख", "रहा"),
            (
                CandidateGroup(
                    sentence_tokens=("देख", "रहा"),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="देख",
                            lemma="देख",
                            tags=("vblex", "prs"),
                            paradigm="verb",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा"),
                    target_index=1,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="रहा",
                            lemma="रह",
                            tags=("vaux", "pres"),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="रहा",
                            lemma="रह",
                            tags=("vaux", "pres"),
                            paradigm="aux-alt",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
            hints=(LocalWordGroupHint(0, 2, ("V", "PROG"), "unimorph"),),
        )
    ).dataset

    result = LocalMorphGoldAligner(DEFAULT_LANGUAGE_REGISTRY.get("hin")).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("देख", "रहा"),
                start_index=0,
                end_index=2,
                features={"UPOS": "VERB", "Aspect": "Prog", "Tense": "Pres"},
                schema="ud",
            )
        ],
    )

    assert len(result.aligned_examples) == 0
    assert result.report.ambiguous_matches == 1
    assert result.report.records[0].status == "ambiguous-gold-match"
    assert result.report.records[0].matched_candidate_paths == ((0, 0), (0, 1))


def test_local_morph_gold_aligner_skips_multiword_search_when_combination_limit_is_exceeded() -> None:
    dataset = LocalMorphDatasetBuilder(drop_missing_candidates=False).build(
        LocalWordGroupBuilder().build(
            ("देख", "रहा"),
            (
                CandidateGroup(
                    sentence_tokens=("देख", "रहा"),
                    target_index=0,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="देख",
                            lemma="देख",
                            tags=("vblex", "prs"),
                            paradigm="verb",
                            section="main",
                            source="monodix-analysis",
                        ),
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="देख",
                            lemma="देख",
                            tags=("vblex", "prs"),
                            paradigm="verb-alt",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
                CandidateGroup(
                    sentence_tokens=("देख", "रहा"),
                    target_index=1,
                    candidates=(
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="रहा",
                            lemma="रह",
                            tags=("vaux", "pres"),
                            paradigm="aux",
                            section="main",
                            source="monodix-analysis",
                        ),
                        MorphCandidate(
                            language="hin",
                            script="Deva",
                            surface="रहा",
                            lemma="रह",
                            tags=("vaux", "pres"),
                            paradigm="aux-alt",
                            section="main",
                            source="monodix-analysis",
                        ),
                    ),
                ),
            ),
            hints=(LocalWordGroupHint(0, 2, ("V", "PROG"), "unimorph"),),
        )
    ).dataset

    result = LocalMorphGoldAligner(
        DEFAULT_LANGUAGE_REGISTRY.get("hin"),
        max_multiword_combinations=2,
    ).align_dataset(
        dataset,
        [
            LocalMorphGoldRecord(
                sentence_tokens=("देख", "रहा"),
                start_index=0,
                end_index=2,
                features={"UPOS": "VERB", "Aspect": "Prog", "Tense": "Pres"},
                schema="ud",
            )
        ],
    )

    assert len(result.aligned_examples) == 0
    assert result.report.combination_search_skipped == 1
    assert result.report.records[0].status == "combination-search-skipped"
