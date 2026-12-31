from django.urls import path

from . import animal_views, stats_views

urlpatterns = [
    path(
        "animals/",
        animal_views.AnimalListCreateAPI.as_view(),
        name="api_animal_list",
    ),
    path(
        "animals/search/",
        animal_views.AnimalSearchAPI.as_view(),
        name="api_animal_search",
    ),
    path(
        "animals/<int:pk>/",
        animal_views.AnimalDetailAPI.as_view(),
        name="api_animal_detail",
    ),
    path(
        "animals/<int:pk>/risk-profile/",
        stats_views.AnimalRiskProfileAPI.as_view(),
        name="api_risk_profile",
    ),
    path(
        "stats/risk/",
        stats_views.GroupRiskAPI.as_view(),
        name="api_group_risk",
    ),
    path(
        "stats/dangerous-biomes/",
        stats_views.DangerousBiomesAPI.as_view(),
        name="api_dangerous_biomes",
    ),
]
