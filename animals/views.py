import platform
from importlib import metadata

import django
from django.conf import settings
from django.urls import reverse
from django.views.generic import DetailView, ListView, TemplateView

from .models import Animal


class AnimalListView(ListView):
    model = Animal
    template_name = "animals/animal_list.html"
    context_object_name = "animals"
    paginate_by = 20  # 20 animals per page

    def get_queryset(self):
        # load related tables up front to avoid extra queries
        return (
            Animal.objects.select_related(
                "genus__family__order__animal_class", "status"
            )
            .prefetch_related("continents")
            .order_by("name")
        )


class AnimalDetailView(DetailView):
    model = Animal
    template_name = "animals/animal_detail.html"
    context_object_name = "animal"

    def get_queryset(self):
        return Animal.objects.select_related(
            "genus__family__order__animal_class", "status"
        ).prefetch_related("continents", "biomes", "traits")


# ---------------------------------------------------------------------------
# API home page: lists every endpoint as a hyperlink plus run information
# ---------------------------------------------------------------------------
PACKAGES = [
    "Django",
    "djangorestframework",
    "drf-spectacular",
    "asgiref",
    "sqlparse",
]


def endpoint_list():
    """Describe each REST endpoint: method, pattern, purpose, example link."""
    first = Animal.objects.order_by("pk").first()
    detail_url = reverse("api_animal_detail", args=[first.pk if first else 1])
    return [
        {
            "method": "POST",
            "pattern": "/api/animals/",
            "text": (
                "add a new animal (validated by a serializer; the page has a "
                "form at the bottom)"
            ),
            "url": reverse("api_animal_list"),
        },
        {
            "method": "GET",
            "pattern": "/api/animals/[ID]/",
            "text": (
                "full record of one animal (PUT, PATCH and DELETE on the same "
                "URL update or remove it)"
            ),
            "url": detail_url,
        },
        {
            "method": "GET",
            "pattern": "/api/stats/risk/?group_by=",
            "text": "risk by biome, trait or class (use the Filters button)",
            "url": reverse("api_group_risk"),
        },
        {
            "method": "GET",
            "pattern": "/api/stats/dangerous-biomes/?top=",
            "text": (
                "top N most dangerous biomes (type a number with Filters)"
            ),
            "url": reverse("api_dangerous_biomes"),
        },
        {
            "method": "GET",
            "pattern": "/api/animals/[ID]/risk-profile/",
            "text": (
                "compare one animal with the risk of its biomes, family and "
                "class"
            ),
            "url": reverse(
                "api_risk_profile", args=[first.pk if first else 1]
            ),
        },
        {
            "method": "GET",
            "pattern": "/api/animals/search/",
            "text": (
                "search animals; Filters button, rank by conservation priority"
            ),
            "url": reverse("api_animal_search"),
        },
    ]


class ApiHomeView(TemplateView):
    """GET / - main page required by the coursework brief (C7)."""

    template_name = "animals/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "endpoints": endpoint_list(),
                "python_version": platform.python_version(),
                "django_version": django.get_version(),
                "operating_system": platform.platform(),
                "packages": [
                    (name, metadata.version(name)) for name in PACKAGES
                ],
                "admin_username": settings.DEMO_ADMIN_USERNAME,
                "admin_password": settings.DEMO_ADMIN_PASSWORD,
            }
        )
        return context
