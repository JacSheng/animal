"""Project-level URL configuration."""

from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from animals.views import ApiHomeView

urlpatterns = [
    path("", ApiHomeView.as_view(), name="home"),  # API home page
    path("admin/", admin.site.urls),
    path("animals/", include("animals.urls")),  # Lab: HTML pages
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger_ui",
    ),
    path("api/", include("animals.api.urls")),  # Coursework: REST API (JSON)
]
