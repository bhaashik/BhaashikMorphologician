from __future__ import annotations

from django.http import JsonResponse
from django.shortcuts import render

from bhaashik.morph.django_bridge.payloads import (
    build_bridge_home_payload,
    build_bridge_page_context,
    build_hindi_tagset_payload,
    build_runtime_preview_payload,
)


def bridge_dashboard(request):
    return render(
        request,
        "bhaashik/morph/django_bridge/dashboard.html",
        build_bridge_page_context(),
    )


def bridge_overview(request):
    return JsonResponse(build_bridge_home_payload())


def runtime_preview(request):
    return JsonResponse(build_runtime_preview_payload())


def hindi_tagset(request):
    return JsonResponse(build_hindi_tagset_payload())

