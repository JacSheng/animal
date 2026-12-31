"""Tests for POST, PUT, PATCH and DELETE (validation + saving)."""

from django.urls import reverse

from animals.models import AnimalClass, Animal, Genus

from .base import ZooTestCase

NEW_ANIMAL = {
    "name": "Snow Leopard",
    "animal_class": "Mammalia",
    "order": "Carnivora",
    "family": "Felidae",
    "genus": "Panthera",
    "status": "EN",
    "population_trend": "Decreasing",
    "continents": ["Asia"],
    "biomes": ["Forest"],
    "traits": ["Nocturnal", "Carnivore"],
}


class CreateAnimalTests(ZooTestCase):
    def post(self, data):
        return self.client.post(
            reverse("api_animal_list"), data, format="json"
        )

    def test_valid_post_creates_animal_and_links(self):
        response = self.post(NEW_ANIMAL)
        self.assertEqual(response.status_code, 201)
        animal = Animal.objects.get(name="Snow Leopard")
        self.assertEqual(animal.status.code, "EN")
        self.assertEqual(
            list(animal.continents.values_list("name", flat=True)), ["Asia"]
        )
        self.assertEqual(animal.traits.count(), 2)

    def test_response_contains_full_record(self):
        response = self.post(NEW_ANIMAL)
        self.assertEqual(response.data["genus"], "Panthera")
        self.assertEqual(response.data["status"], "Endangered")
        self.assertIn("id", response.data)

    def test_existing_taxonomy_is_reused_ignoring_letter_case(self):
        genera_before = Genus.objects.count()
        classes_before = AnimalClass.objects.count()
        self.post(dict(NEW_ANIMAL, animal_class="mammalia", genus="panthera"))
        self.assertEqual(Genus.objects.count(), genera_before)
        self.assertEqual(AnimalClass.objects.count(), classes_before)

    def test_new_taxonomy_names_are_created(self):
        genera_before = Genus.objects.count()
        response = self.post(
            dict(NEW_ANIMAL, genus="Neofelis", family="Felidae")
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Genus.objects.count(), genera_before + 1)

    def test_status_may_be_given_as_full_name(self):
        response = self.post(dict(NEW_ANIMAL, status="endangered"))
        self.assertEqual(response.status_code, 201)

    def test_biomes_and_traits_are_optional(self):
        data = {
            k: v
            for k, v in NEW_ANIMAL.items()
            if k not in ("biomes", "traits")
        }
        self.assertEqual(self.post(data).status_code, 201)

    def test_duplicate_name_is_rejected_ignoring_letter_case(self):
        response = self.post(dict(NEW_ANIMAL, name="tiger"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.data)

    def test_missing_required_fields_are_reported_together(self):
        response = self.post({})
        self.assertEqual(response.status_code, 400)
        for field in (
            "name",
            "animal_class",
            "order",
            "family",
            "genus",
            "status",
            "population_trend",
            "continents",
        ):
            self.assertIn(field, response.data)

    def test_invalid_values_are_rejected(self):
        bad_values = {
            "status": "ZZ",
            "population_trend": "Wobbly",
            "continents": ["Atlantis"],
            "biomes": ["Swamp of Doom"],
            "traits": ["Flying pig"],
        }
        for field, value in bad_values.items():
            with self.subTest(field=field):
                response = self.post(dict(NEW_ANIMAL, **{field: value}))
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)

    def test_empty_continent_list_is_rejected(self):
        self.assertEqual(
            self.post(dict(NEW_ANIMAL, continents=[])).status_code, 400
        )

    def test_failed_post_saves_nothing(self):
        animals_before = Animal.objects.count()
        genera_before = Genus.objects.count()
        self.post(dict(NEW_ANIMAL, genus="Neofelis", traits=["Flying pig"]))
        self.assertEqual(Animal.objects.count(), animals_before)
        self.assertEqual(Genus.objects.count(), genera_before)


class UpdateAnimalTests(ZooTestCase):
    def url(self, animal):
        return reverse("api_animal_detail", args=[animal.pk])

    def test_patch_changes_only_the_fields_sent(self):
        response = self.client.patch(
            self.url(self.tiger), {"status": "VU"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.tiger.refresh_from_db()
        self.assertEqual(self.tiger.status.code, "VU")
        self.assertEqual(self.tiger.name, "Tiger")  # untouched
        self.assertEqual(self.tiger.continents.count(), 1)  # untouched

    def test_patch_replaces_a_many_to_many_list(self):
        self.client.patch(
            self.url(self.tiger),
            {"continents": ["Europe", "Asia"]},
            format="json",
        )
        self.assertEqual(self.tiger.continents.count(), 2)

    def test_patch_genus_keeps_the_rest_of_the_taxonomy(self):
        response = self.client.patch(
            self.url(self.tiger), {"genus": "Neofelis"}, format="json"
        )
        self.assertEqual(response.data["genus"], "Neofelis")
        self.assertEqual(response.data["family"], "Felidae")
        self.assertEqual(response.data["animal_class"], "Mammalia")

    def test_patch_cannot_take_another_animals_name(self):
        response = self.client.patch(
            self.url(self.tiger), {"name": "Wolf"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_patch_may_keep_the_animals_own_name(self):
        response = self.client.patch(
            self.url(self.tiger), {"name": "Tiger"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

    def test_patch_with_invalid_value_changes_nothing(self):
        response = self.client.patch(
            self.url(self.tiger), {"status": "ZZ"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.tiger.refresh_from_db()
        self.assertEqual(self.tiger.status.code, "EN")

    def test_put_replaces_the_whole_record(self):
        response = self.client.put(
            self.url(self.tiger),
            dict(NEW_ANIMAL, name="Tiger", traits=["Herbivore"]),
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["traits"], ["Herbivore"])

    def test_put_with_missing_fields_is_rejected(self):
        response = self.client.put(
            self.url(self.tiger), {"name": "Tiger"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_update_of_unknown_animal_returns_404(self):
        response = self.client.patch(
            reverse("api_animal_detail", args=[99999]),
            {"status": "VU"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)


class DeleteAnimalTests(ZooTestCase):
    def test_delete_removes_the_animal(self):
        url = reverse("api_animal_detail", args=[self.toad.pk])
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Animal.objects.filter(pk=self.toad.pk).exists())
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_delete_unknown_animal_returns_404(self):
        response = self.client.delete(
            reverse("api_animal_detail", args=[99999])
        )
        self.assertEqual(response.status_code, 404)


class HtmlFormTests(ZooTestCase):
    def test_form_shows_multiple_select_boxes(self):
        response = self.client.get(
            reverse("api_animal_list"), HTTP_ACCEPT="text/html"
        )
        self.assertNotContains(response, "Lists are not currently supported")
        self.assertContains(response, "multiple")

    def test_html_form_post_creates_animal(self):
        data = dict(
            NEW_ANIMAL, continents=["Asia", "Europe"], biomes=["Forest"]
        )
        response = self.client.post(
            reverse("api_animal_list"), data
        )  # form-encoded
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["continents"], ["Asia", "Europe"])

    def test_names_are_matched_ignoring_letter_case(self):
        response = self.client.post(
            reverse("api_animal_list"),
            dict(NEW_ANIMAL, continents=["asia"]),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
