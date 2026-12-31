"""Tests for the read-only (GET) endpoints."""

from django.urls import reverse

from .base import ZooTestCase, make_animal


class AnimalDetailTests(ZooTestCase):
    def test_returns_full_record(self):
        response = self.client.get(
            reverse("api_animal_detail", args=[self.tiger.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Tiger")
        self.assertEqual(response.data["animal_class"], "Mammalia")
        self.assertEqual(response.data["family"], "Felidae")
        self.assertEqual(response.data["status"], "Endangered")

    def test_many_to_many_fields_are_lists_not_joined_strings(self):
        response = self.client.get(
            reverse("api_animal_detail", args=[self.wolf.pk])
        )
        self.assertCountEqual(
            response.data["continents"], ["Asia", "Europe", "North America"]
        )
        self.assertEqual(response.data["traits"], ["Carnivore"])

    def test_unknown_id_returns_404(self):
        response = self.client.get(reverse("api_animal_detail", args=[99999]))
        self.assertEqual(response.status_code, 404)


class AnimalListTests(ZooTestCase):
    def test_lists_all_animals(self):
        response = self.client.get(reverse("api_animal_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 4)

    def test_results_are_paginated(self):
        for number in range(25):
            make_animal(
                f"Extra {number:02d}",
                "Mammalia",
                "Carnivora",
                "Felidae",
                "Panthera",
                "LC",
                "Stable",
                ["Asia"],
            )
        response = self.client.get(reverse("api_animal_list"))
        self.assertEqual(response.data["count"], 29)
        self.assertEqual(len(response.data["results"]), 20)  # PAGE_SIZE
        self.assertIsNotNone(response.data["next"])


class AnimalSearchTests(ZooTestCase):
    def search(self, query=""):
        return self.client.get(reverse("api_animal_search") + query)

    def test_no_filters_returns_everything(self):
        self.assertEqual(self.search().data["count"], 4)

    def test_filter_by_status_code_or_full_name(self):
        self.assertEqual(self.names(self.search("?status=EN")), ["Tiger"])
        self.assertEqual(
            self.names(self.search("?status=least concern")), ["Deer", "Wolf"]
        )

    def test_filter_by_trend_class_and_name(self):
        self.assertEqual(
            self.names(self.search("?trend=Decreasing")), ["Tiger", "Toad"]
        )
        self.assertEqual(
            self.names(self.search("?animal_class=amphibia")), ["Toad"]
        )
        self.assertEqual(self.names(self.search("?name=ol")), ["Wolf"])

    def test_repeated_trait_means_all_traits_must_match(self):
        self.assertEqual(
            self.names(self.search("?trait=Nocturnal")), ["Tiger", "Toad"]
        )
        self.assertEqual(
            self.names(self.search("?trait=Nocturnal&trait=Carnivore")),
            ["Tiger"],
        )

    def test_repeated_biome_means_all_biomes_must_match(self):
        self.assertEqual(
            self.names(self.search("?biome=Forest&biome=Wetlands")), ["Toad"]
        )

    def test_filters_can_be_combined(self):
        query = "?continent=Europe&status=LC&trend=Increasing"
        self.assertEqual(self.names(self.search(query)), ["Deer"])

    def test_no_match_returns_empty_list(self):
        response = self.search("?status=EN&continent=Europe")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

    def test_invalid_values_return_400_with_one_error_per_field(self):
        response = self.search(
            "?status=ZZ&trend=Wobbly&trait=Flying%20pig&continent=Narnia"
        )
        self.assertEqual(response.status_code, 400)
        for field in ("status", "trend", "trait", "continent"):
            self.assertIn(field, response.data)
