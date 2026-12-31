"""Bulk-load animal.csv into the database.

Each table is written with bulk_create, parents before children, so the
number of queries does not grow with every row of the CSV file.
Running the command again updates existing animals without duplicating them.
"""

import csv

from django.core.management.base import BaseCommand
from django.db import transaction

from animals.models import (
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

STATUS_NAMES = {
    "CR": "Critically endangered",
    "DD": "Data deficient",
    "EN": "Endangered",
    "LC": "Least concern",
    "NE": "Not evaluated",
    "NT": "Near threatened",
    "VU": "Vulnerable",
}

# (CSV column, model) for the columns that hold several '|' separated values
MULTI_VALUE_COLUMNS = [
    ("Continents", Continent),
    ("Biomes", Biome),
    ("Traits", Trait),
]


def split(cell):
    """'Asia|Europe' -> ['Asia', 'Europe']"""
    return [x.strip() for x in cell.split("|") if x.strip()]


def load_names(model, names):
    """Insert any missing names and return a {name: object} lookup."""
    model.objects.bulk_create(
        [model(name=name) for name in sorted(set(names))],
        ignore_conflicts=True,
    )
    return {obj.name: obj for obj in model.objects.all()}


def load_children(model, parent_field, pairs):
    """Insert missing (name, parent) pairs; return a lookup keyed by them."""
    parent_id = f"{parent_field}_id"
    model.objects.bulk_create(
        [
            model(name=name, **{parent_field: parent})
            for name, parent in dict.fromkeys(pairs)
        ],
        ignore_conflicts=True,
    )
    return {
        (obj.name, getattr(obj, parent_id)): obj for obj in model.objects.all()
    }


def load_taxonomy(rows):
    """Load Class -> Order -> Family -> Genus; return the genus of each row."""
    classes = load_names(AnimalClass, [row["Class"] for row in rows])
    parents = [classes[row["Class"]] for row in rows]

    levels = [
        (Order, "animal_class", "Order"),
        (Family, "order", "Family"),
        (Genus, "family", "Genus"),
    ]
    for model, parent_field, column in levels:
        pairs = [(row[column], parent) for row, parent in zip(rows, parents)]
        lookup = load_children(model, parent_field, pairs)
        # these objects become the parents of the next level down
        parents = [lookup[name, parent.pk] for name, parent in pairs]
    return parents


def load_statuses(rows):
    """Insert missing conservation statuses; return a {code: object} lookup."""
    codes = sorted({row["Status_Code"] for row in rows})
    ConservationStatus.objects.bulk_create(
        [
            ConservationStatus(code=code, name=STATUS_NAMES[code])
            for code in codes
        ],
        ignore_conflicts=True,
    )
    return {status.code: status for status in ConservationStatus.objects.all()}


def load_animals(rows):
    """Insert or update the animals; return a {name: object} lookup."""
    genera = load_taxonomy(rows)
    statuses = load_statuses(rows)
    animals = [
        Animal(
            name=row["Name"],
            genus=genus,
            status=statuses[row["Status_Code"]],
            population_trend=row["Population_Trend"],
        )
        for row, genus in zip(rows, genera)
    ]
    Animal.objects.bulk_create(
        animals,
        update_conflicts=True,
        unique_fields=["name"],
        update_fields=["genus", "status", "population_trend"],
    )
    return {animal.name: animal for animal in Animal.objects.all()}


def load_links(rows, animals, column, model):
    """Replace one many-to-many relation for every animal in the file."""
    values = load_names(model, [v for row in rows for v in split(row[column])])
    field = Animal._meta.get_field(column.lower())
    through = field.remote_field.through
    target = field.m2m_reverse_field_name()

    ids = [animals[row["Name"]].pk for row in rows]
    through.objects.filter(animal_id__in=ids).delete()
    through.objects.bulk_create(
        [
            through(animal=animals[row["Name"]], **{target: values[value]})
            for row in rows
            for value in set(split(row[column]))
        ]
    )


class Command(BaseCommand):
    help = "Import animal.csv into the database"

    def add_arguments(self, parser):
        parser.add_argument("csv_file", nargs="?", default="animal.csv")

    @transaction.atomic
    def handle(self, *args, **options):
        with open(options["csv_file"], encoding="utf-8", newline="") as f:
            # keyed by name: if a name is repeated, the last row wins
            by_name = {row["Name"]: row for row in csv.DictReader(f)}
            rows = list(by_name.values())

        before = Animal.objects.count()
        animals = load_animals(rows)
        for column, model in MULTI_VALUE_COLUMNS:
            load_links(rows, animals, column, model)

        created = Animal.objects.count() - before
        self.stdout.write(
            self.style.SUCCESS(f"Done. {created} new animals imported.")
        )
        for model in (
            Animal,
            AnimalClass,
            Order,
            Family,
            Genus,
            ConservationStatus,
            Continent,
            Biome,
            Trait,
        ):
            self.stdout.write(f"  {model.__name__}: {model.objects.count()}")
