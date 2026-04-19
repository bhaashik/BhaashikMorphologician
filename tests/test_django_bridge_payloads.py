from bhaashik.morph.django_bridge.payloads import (
    build_bridge_home_payload,
    build_bridge_page_context,
    build_hindi_tagset_payload,
    build_runtime_preview_payload,
)


def test_morph_django_bridge_home_payload_exposes_bridge_metadata() -> None:
    payload = build_bridge_home_payload()

    assert payload["bridge"] == "bhaashik.morph.django_bridge"
    assert payload["web_host_role"] == "DjangoCoreExtensibleProject"
    assert payload["desktop_wrapper_owner"] == "BhaashikPyClient"
    assert "sample_assets" in payload


def test_morph_django_bridge_runtime_preview_payload_is_structured() -> None:
    payload = build_runtime_preview_payload()

    assert payload["analysis_count"] == 1
    assert payload["generations"][0]["surface"] == "houses"


def test_morph_django_bridge_hindi_tagset_payload_is_structured() -> None:
    payload = build_hindi_tagset_payload()

    assert payload["tag_count"] > 0
    assert payload["contains_core_nominal_tags"] is True


def test_morph_django_bridge_page_context_is_structured() -> None:
    context = build_bridge_page_context()

    assert context["bridge"]["bridge"] == "bhaashik.morph.django_bridge"
    assert "runtime_preview" in context
    assert "hindi_tagset" in context
    assert "routes" in context

