"""Django admin: a searchable Animal list and plain pages for the rest."""

from django.contrib import admin
from .models import (
    Animal,
    AnimalClass,
    Order,
    Family,
    Genus,
    ConservationStatus,
    Continent,
    Biome,
    Trait,
)


# Animal gets a customised page because it is the main table
@admin.register(Animal)
class AnimalAdmin(admin.ModelAdmin):
    list_display = ("name", "genus", "status", "population_trend")
    list_filter = ("status", "population_trend", "continents")
    search_fields = ("name", "genus__name")
    filter_horizontal = ("continents", "biomes", "traits")
    list_per_page = 50


# the other tables only need the default admin pages
for model in (
    AnimalClass,
    Order,
    Family,
    Genus,
    ConservationStatus,
    Continent,
    Biome,
    Trait,
):
    admin.site.register(model)
