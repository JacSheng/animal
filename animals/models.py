"""Database design.

Taxonomy is a chain of tables (Class > Order > Family > Genus) so each name
is stored once. Status, continents, biomes and traits are lookup tables, and
the many-valued columns of the CSV become many-to-many relations of Animal.
"""

from django.db import models


# ---------- Taxonomy: Class -> Order -> Family -> Genus ----------
class AnimalClass(models.Model):
    """Top taxonomy level, e.g. Mammalia."""

    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Order(models.Model):
    """An order belongs to one class; the name is unique inside it."""

    name = models.CharField(max_length=100)
    animal_class = models.ForeignKey(
        AnimalClass, on_delete=models.CASCADE, related_name="orders"
    )

    class Meta:
        unique_together = ("name", "animal_class")

    def __str__(self):
        return self.name


class Family(models.Model):
    """A family belongs to one order; the name is unique inside it."""

    name = models.CharField(max_length=100)
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="families"
    )

    class Meta:
        unique_together = ("name", "order")
        verbose_name_plural = "families"

    def __str__(self):
        return self.name


class Genus(models.Model):
    """A genus belongs to one family; each animal belongs to one genus."""

    name = models.CharField(max_length=100)
    family = models.ForeignKey(
        Family, on_delete=models.CASCADE, related_name="genera"
    )

    class Meta:
        unique_together = ("name", "family")
        verbose_name_plural = "genera"

    def __str__(self):
        return self.name


# ---------- Protection Status ----------
class ConservationStatus(models.Model):
    """IUCN Red List category, e.g. EN = Endangered."""

    code = models.CharField(max_length=2, unique=True)  # LC, VU, EN...
    name = models.CharField(max_length=50)  # Least concern...

    class Meta:
        verbose_name_plural = "conservation statuses"

    def __str__(self):
        return f"{self.name} ({self.code})"


# ---------- Multi-valued columns: one lookup table for each ----------
class Continent(models.Model):
    """Where an animal lives; an animal can live on several."""

    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Biome(models.Model):
    """Habitat type, e.g. Forest or Wetlands."""

    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Trait(models.Model):
    """Behaviour or lifestyle, e.g. Terrestrial or Migrant."""

    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


# ---------- Main Table ----------
class Animal(models.Model):
    """One species, with its taxonomy, status, trend and habitats."""

    TREND_CHOICES = [
        ("Increasing", "Increasing"),
        ("Stable", "Stable"),
        ("Decreasing", "Decreasing"),
    ]

    name = models.CharField(max_length=200, unique=True)
    genus = models.ForeignKey(
        Genus, on_delete=models.CASCADE, related_name="animals"
    )
    # PROTECT: a status in use cannot be deleted by accident
    status = models.ForeignKey(
        ConservationStatus, on_delete=models.PROTECT, related_name="animals"
    )
    population_trend = models.CharField(max_length=20, choices=TREND_CHOICES)

    # blank=True: biomes and traits can be unknown; a continent is required
    continents = models.ManyToManyField(Continent, related_name="animals")
    biomes = models.ManyToManyField(Biome, related_name="animals", blank=True)
    traits = models.ManyToManyField(Trait, related_name="animals", blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
