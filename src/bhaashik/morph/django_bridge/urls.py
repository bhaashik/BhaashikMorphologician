from django.urls import path

from bhaashik.morph.django_bridge import views

urlpatterns = [
    path("", views.bridge_dashboard, name="bhaashik-morph-bridge-dashboard"),
    path("overview.json", views.bridge_overview, name="bhaashik-morph-bridge-overview"),
    path("runtime-preview/", views.runtime_preview, name="bhaashik-morph-runtime-preview"),
    path("hindi-tagset/", views.hindi_tagset, name="bhaashik-morph-hindi-tagset"),
]

