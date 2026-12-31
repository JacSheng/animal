"""Query-building helpers for the REST API (keeps views thin)."""

from .api.calculators import with_priority_score
from .models import Animal


def animals_with_relations():
    """Base queryset: pre-loads every related table in a few queries."""
    return (
        Animal.objects.select_related(
            "genus__family__order__animal_class", "status"
        )
        .prefetch_related("continents", "biomes", "traits")
        .order_by("name")
    )


def search_animals(params):
    """Apply validated search parameters (a dict) to the animal queryset.

    Each .filter() call on a many-to-many field adds its own join, so
    repeating a trait/biome means the animal must have ALL of them (AND).
    """
    queryset = animals_with_relations()

    if "status" in params:
        queryset = queryset.filter(status__code=params["status"])
    if "trend" in params:
        queryset = queryset.filter(population_trend=params["trend"])
    if "animal_class" in params:
        queryset = queryset.filter(
            genus__family__order__animal_class__name__iexact=params[
                "animal_class"
            ]
        )
    if "continent" in params:
        queryset = queryset.filter(
            continents__name__iexact=params["continent"]
        )
    if "name" in params:
        queryset = queryset.filter(name__icontains=params["name"])

    for biome in params.get("biome", []):
        queryset = queryset.filter(biomes__name__iexact=biome)
    for trait in params.get("trait", []):
        queryset = queryset.filter(traits__name__iexact=trait)

    if params.get("ordering") == "priority":
        queryset = with_priority_score(queryset).order_by(
            "-priority_score", "name"
        )
    return queryset
