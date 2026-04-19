from __future__ import annotations

from pathlib import Path

from bhaashik.morph.fst import MonodixRuntime
from bhaashik.morph.notation import extract_hindi_monodix_tagset

_REPO_ROOT = Path(__file__).resolve().parents[4]
_SAMPLE_RUNTIME = _REPO_ROOT / "tests" / "fixtures" / "sample_runtime.dix"
_VERIFIED_HINDI = _REPO_ROOT / "input" / "hindi" / "apertium-hin.hin.dix"
_README = _REPO_ROOT / "README.md"
_BRIDGE_MANIFEST = _REPO_ROOT / "Django" / "web-host-bridge.toml"


def build_bridge_home_payload() -> dict[str, object]:
    return {
        "bridge": "bhaashik.morph.django_bridge",
        "web_host_role": "DjangoCoreExtensibleProject",
        "desktop_wrapper_owner": "BhaashikPyClient",
        "sample_assets": {
            "sample_runtime": str(_SAMPLE_RUNTIME),
            "verified_hindi_dix": str(_VERIFIED_HINDI),
            "readme": str(_README),
            "bridge_manifest": str(_BRIDGE_MANIFEST),
        },
    }


def build_runtime_preview_payload() -> dict[str, object]:
    runtime = MonodixRuntime.from_monodix(_SAMPLE_RUNTIME)
    analyses = runtime.analyze("houses")
    generations = runtime.generate("house", "n|pl")
    return {
        "sample_runtime_path": str(_SAMPLE_RUNTIME),
        "analysis_count": len(analyses),
        "generation_count": len(generations),
        "analyses": [
                {
                    "surface": item.surface,
                    "lemma": item.lemma,
                    "tags": list(item.tags),
                    "pardef": item.pardef_name,
                    "section": item.section,
                }
            for item in analyses
        ],
        "generations": [
                {
                    "surface": item.surface,
                    "lemma": item.lemma,
                    "tags": list(item.tags),
                    "pardef": item.pardef_name,
                    "section": item.section,
                }
            for item in generations
        ],
    }


def build_hindi_tagset_payload() -> dict[str, object]:
    tagset = extract_hindi_monodix_tagset(_VERIFIED_HINDI)
    tags = sorted(tagset.tags)
    return {
        "verified_hindi_dix": str(_VERIFIED_HINDI),
        "tag_count": len(tags),
        "tags_preview": tags[:20],
        "contains_core_nominal_tags": all(tag in tags for tag in ["n", "m", "sg"]),
    }


def build_bridge_page_context(
    *,
    max_tags: int = 20,
) -> dict[str, object]:
    overview = build_bridge_home_payload()
    runtime_preview = build_runtime_preview_payload()
    hindi_tagset = build_hindi_tagset_payload()
    return {
        "bridge": overview,
        "runtime_preview": runtime_preview,
        "hindi_tagset": {
            **hindi_tagset,
            "tags_preview": list(hindi_tagset["tags_preview"])[:max_tags],
        },
        "routes": {
            "overview_json": "overview.json",
            "runtime_preview_json": "runtime-preview/",
            "hindi_tagset_json": "hindi-tagset/",
        },
    }
