"""Shared test data: a tiny, hand-made zoo so results are easy to check.

Taxonomy / continents:
    Tiger      Mammalia  EN  Decreasing  Asia
    Wolf       Mammalia  LC  Stable      Asia, Europe, North America
    Toad       Amphibia  VU  Decreasing  Europe
    Deer       Mammalia  LC  Increasing  Europe, North America
"""

from rest_framework.test import APITestCase

from animals.models import (
    Animal,
    AnimalClass,
    Biome,
    ConservationStatus,
    Continent,
    Family,
    Genus,
    Order,
    Trait,
)


def make_animal(
    name,
    animal_class,
    order,
    family,
    genus,
    status_code,
    trend,
    continents,
    biomes=(),
    traits=(),
):
    """Create one animal together with its taxonomy chain and m2m links."""
    cls, _ = AnimalClass.objects.get_or_create(name=animal_class)
    ordr, _ = Order.objects.get_or_create(name=order, animal_class=cls)
    fam, _ = Family.objects.get_or_create(name=family, order=ordr)
    gen, _ = Genus.objects.get_or_create(name=genus, family=fam)
    status = ConservationStatus.objects.get(code=status_code)

    animal = Animal.objects.create(
        name=name, genus=gen, status=status, population_trend=trend
    )
    animal.continents.set(Continent.objects.filter(name__in=continents))
    animal.biomes.set(Biome.objects.filter(name__in=biomes))
    animal.traits.set(Trait.objects.filter(name__in=traits))
    return animal


class ZooTestCase(APITestCase):
    """Base class: builds the small test zoo once for the whole test class."""

    @classmethod
    def setUpTestData(cls):
        for code, name in [
            ("EN", "Endangered"),
            ("LC", "Least concern"),
            ("VU", "Vulnerable"),
        ]:
            ConservationStatus.objects.create(code=code, name=name)
        for name in ["Asia", "Europe", "North America"]:
            Continent.objects.create(name=name)
        for name in ["Forest", "Wetlands"]:
            Biome.objects.create(name=name)
        for name in ["Nocturnal", "Carnivore", "Herbivore"]:
            Trait.objects.create(name=name)

        cls.tiger = make_animal(
            "Tiger",
            "Mammalia",
            "Carnivora",
            "Felidae",
            "Panthera",
            "EN",
            "Decreasing",
            ["Asia"],
            ["Forest"],
            ["Nocturnal", "Carnivore"],
        )
        cls.wolf = make_animal(
            "Wolf",
            "Mammalia",
            "Carnivora",
            "Canidae",
            "Canis",
            "LC",
            "Stable",
            ["Asia", "Europe", "North America"],
            ["Forest"],
            ["Carnivore"],
        )
        cls.toad = make_animal(
            "Toad",
            "Amphibia",
            "Anura",
            "Bufonidae",
            "Bufo",
            "VU",
            "Decreasing",
            ["Europe"],
            ["Wetlands", "Forest"],
            ["Nocturnal"],
        )
        cls.deer = make_animal(
            "Deer",
            "Mammalia",
            "Artiodactyla",
            "Cervidae",
            "Cervus",
            "LC",
            "Increasing",
            ["Europe", "North America"],
            ["Forest"],
            ["Herbivore"],
        )

    @staticmethod
    def names(response):
        """Animal names in a paginated list response."""
        return sorted(item["name"] for item in response.data["results"])
