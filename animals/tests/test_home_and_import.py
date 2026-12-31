"""Tests for the API home page and the bulk-loading command."""

import os
import tempfile
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from animals.models import Animal, Biome, Continent, Trait

from .base import ZooTestCase


class HomePageTests(ZooTestCase):
    def test_home_page_shows_run_information(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        for text in (
            "Python version",
            "Django version",
            "Admin username",
            "Admin password",
        ):
            self.assertContains(response, text)

    def test_every_endpoint_link_on_the_home_page_works(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(len(response.context["endpoints"]), 6)
        for endpoint in response.context["endpoints"]:
            with self.subTest(endpoint=endpoint["pattern"]):
                self.assertEqual(
                    self.client.get(endpoint["url"]).status_code, 200
                )

    def test_html_pages_from_the_lab_still_work(self):
        self.assertEqual(
            self.client.get(reverse("animals:animal_list")).status_code, 200
        )
        detail = reverse("animals:animal_detail", args=[self.tiger.pk])
        self.assertEqual(self.client.get(detail).status_code, 200)


class ApiDocsTests(ZooTestCase):
    def test_swagger_page_is_linked_from_the_home_page(self):
        docs_url = reverse("swagger_ui")
        self.assertContains(
            self.client.get(reverse("home")), f'href="{docs_url}"'
        )
        self.assertEqual(self.client.get(docs_url).status_code, 200)

    def test_schema_describes_the_post_body_and_search_filters(self):
        response = self.client.get(reverse("schema"), {"format": "json"})
        paths = response.json()["paths"]
        self.assertIn("requestBody", paths["/api/animals/"]["post"])
        search = paths["/api/animals/search/"]["get"]
        names = {parameter["name"] for parameter in search["parameters"]}
        self.assertLessEqual({"status", "continent", "trait"}, names)


CSV_TEXT = (
    "Name,Class,Order,Family,Genus,Traits,Biomes,"
    "Population_Trend,Status_Code,Continents\n"
    "Bay Cat,Mammalia,Carnivora,Felidae,Catopuma,Nocturnal|Carnivore,Forest,"
    "Decreasing,EN,Asia\n"
    "Grey Wolf,Mammalia,Carnivora,Canidae,Canis,Carnivore,Forest|Wetlands,"
    "Stable,LC,Asia|Europe|North America\n"
)


class ImportCommandTests(TestCase):
    """The 'load and store' script: CSV -> database."""

    def setUp(self):
        handle, self.csv_path = tempfile.mkstemp(suffix=".csv")
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as csv_file:
            csv_file.write(CSV_TEXT)
        self.addCleanup(os.remove, self.csv_path)

    def run_import(self):
        call_command("import_animals", self.csv_path, stdout=StringIO())

    def test_rows_become_animals(self):
        self.run_import()
        self.assertEqual(Animal.objects.count(), 2)

    def test_multi_value_cells_are_split_into_separate_records(self):
        self.run_import()
        self.assertEqual(
            set(Continent.objects.values_list("name", flat=True)),
            {"Asia", "Europe", "North America"},
        )
        self.assertEqual(
            set(Biome.objects.values_list("name", flat=True)),
            {"Forest", "Wetlands"},
        )
        self.assertEqual(
            set(Trait.objects.values_list("name", flat=True)),
            {"Nocturnal", "Carnivore"},
        )
        # no record may contain the '|' separator
        self.assertFalse(Continent.objects.filter(name__contains="|").exists())

    def test_animals_are_linked_to_every_value(self):
        self.run_import()
        wolf = Animal.objects.get(name="Grey Wolf")
        self.assertEqual(wolf.continents.count(), 3)
        self.assertEqual(wolf.biomes.count(), 2)

    def test_running_twice_does_not_create_duplicates(self):
        self.run_import()
        self.run_import()
        self.assertEqual(Animal.objects.count(), 2)
        self.assertEqual(Continent.objects.count(), 3)

    def test_running_again_updates_changed_rows(self):
        self.run_import()
        changed = CSV_TEXT.replace(
            "Stable,LC,Asia|Europe|North America", "Decreasing,VU,Europe"
        )
        with open(
            self.csv_path, "w", encoding="utf-8", newline=""
        ) as csv_file:
            csv_file.write(changed)
        self.run_import()

        wolf = Animal.objects.get(name="Grey Wolf")
        self.assertEqual(wolf.status.code, "VU")
        self.assertEqual(wolf.population_trend, "Decreasing")
        self.assertEqual([c.name for c in wolf.continents.all()], ["Europe"])
