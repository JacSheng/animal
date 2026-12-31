from django.urls import reverse

from animals.models import ConservationStatus

from .base import ZooTestCase, make_animal


class RiskStatsTests(ZooTestCase):
    def get(self, name, query=""):
        return self.client.get(reverse(name) + query)

    def test_biome_risk_is_ranked(self):
        data = self.get("api_group_risk", "?group_by=biome&min_count=1").data
        self.assertEqual(
            [row["group"] for row in data], ["Wetlands", "Forest"]
        )
        self.assertEqual(data[1]["threatened_percentage"], 50.0)

    def test_min_count_hides_small_groups(self):
        data = self.get("api_group_risk", "?group_by=biome&min_count=2").data
        self.assertEqual([row["group"] for row in data], ["Forest"])

    def test_default_group_is_biome(self):
        data = self.get("api_group_risk", "?min_count=1").data
        self.assertEqual(
            {row["group"] for row in data}, {"Forest", "Wetlands"}
        )

    def test_group_by_class(self):
        data = self.get("api_group_risk", "?group_by=class&min_count=1").data
        self.assertEqual(data[0]["group"], "Amphibia")

    def test_invalid_parameters_return_400(self):
        for query in (
            "?group_by=colour",
            "?min_count=0",
            "?continent=Atlantis",
        ):
            self.assertEqual(
                self.get("api_group_risk", query).status_code, 400
            )

    def test_dangerous_biomes_are_ranked_by_severity(self):
        data = self.get("api_dangerous_biomes", "?min_count=1").data
        # Wetlands: one VU of 1 = 33.3; Forest: one EN, one VU of 4 = 25.0
        self.assertEqual([r["biome"] for r in data], ["Wetlands", "Forest"])
        self.assertEqual([r["rank"] for r in data], [1, 2])
        self.assertEqual([r["risk_score"] for r in data], [33.3, 25.0])

    def test_dangerous_biomes_top_limits_the_results(self):
        data = self.get("api_dangerous_biomes", "?min_count=1&top=1").data
        self.assertEqual(len(data), 1)

    def test_dangerous_biomes_ignore_data_deficient_species(self):
        ConservationStatus.objects.create(code="DD", name="Data deficient")
        make_animal(
            "Newt",
            "Amphibia",
            "Urodela",
            "Salamandridae",
            "Triturus",
            "DD",
            "Stable",
            ["Europe"],
            ["Wetlands"],
        )
        data = self.get("api_dangerous_biomes", "?min_count=1&top=1").data
        self.assertEqual(data[0]["assessed"], 1)

    def test_dangerous_biomes_skip_small_samples_by_default(self):
        self.assertEqual(self.get("api_dangerous_biomes").data, [])

    def test_dangerous_biomes_reject_a_bad_top(self):
        for bad in ("0", "51", "abc"):
            with self.subTest(top=bad):
                response = self.client.get(
                    reverse("api_dangerous_biomes") + f"?top={bad}"
                )
                self.assertEqual(response.status_code, 400)


class SearchPriorityTests(ZooTestCase):
    def search(self, query):
        return self.client.get(reverse("api_animal_search") + query)

    def test_priority_ordering_and_score(self):
        results = self.search("?ordering=priority").data["results"]
        self.assertEqual(
            [r["name"] for r in results], ["Tiger", "Toad", "Wolf", "Deer"]
        )
        self.assertEqual(results[0]["priority_score"], 6)

    def test_priority_combines_with_filters(self):
        results = self.search("?ordering=priority&trend=Decreasing").data[
            "results"
        ]
        self.assertEqual([r["name"] for r in results], ["Tiger", "Toad"])

    def test_default_ordering_has_no_score(self):
        self.assertNotIn("priority_score", self.search("").data["results"][0])

    def test_bad_ordering_returns_400(self):
        self.assertEqual(self.search("?ordering=size").status_code, 400)


class RiskProfileTests(ZooTestCase):
    def profile(self, pk):
        return self.client.get(reverse("api_risk_profile", args=[pk]))

    def test_profile_compares_animal_with_groups(self):
        data = self.profile(self.tiger.pk).data
        self.assertEqual(data["animal"]["name"], "Tiger")
        self.assertTrue(data["is_threatened"])
        self.assertEqual(data["dataset"]["threatened_percentage"], 50.0)
        self.assertEqual(data["biomes"][0]["group"], "Forest")
        self.assertEqual(data["family"]["threatened_percentage"], 100.0)
        self.assertEqual(data["class"]["threatened_percentage"], 33.3)

    def test_safe_animal_is_not_threatened(self):
        self.assertFalse(self.profile(self.deer.pk).data["is_threatened"])

    def test_unknown_animal_returns_404(self):
        self.assertEqual(self.profile(99999).status_code, 404)


class FilterFormTests(ZooTestCase):
    def test_endpoint_pages_have_filter_forms(self):
        for name, field in (
            ("api_group_risk", "min_count"),
            ("api_animal_search", "ordering"),
        ):
            response = self.client.get(reverse(name), HTTP_ACCEPT="text/html")
            self.assertContains(response, "Filters")
            self.assertContains(response, f'name="{field}"')

    def test_empty_search_options_are_ignored(self):
        query = (
            "?status=&trend=&animal_class=&continent="
            "&biome=&trait=&name=&ordering="
        )
        response = self.client.get(reverse("api_animal_search") + query)
        self.assertEqual(response.data["count"], 4)

    def test_empty_risk_options_are_ignored(self):
        url = (
            reverse("api_group_risk")
            + "?group_by=class&continent=&min_count=1"
        )
        self.assertEqual(self.client.get(url).status_code, 200)


class ApiPageLayoutTests(ZooTestCase):
    def test_endpoint_pages_have_home_button_and_site_nav(self):
        home = reverse("home")
        for name in (
            "api_group_risk",
            "api_dangerous_biomes",
            "api_animal_search",
            "api_animal_list",
        ):
            response = self.client.get(reverse(name), HTTP_ACCEPT="text/html")
            self.assertContains(response, 'class="site-nav"')
            self.assertContains(response, f'class="home-button" href="{home}"')
            self.assertNotContains(response, "django-rest-framework.org")

    def test_menu_links_to_the_modify_page(self):
        response = self.client.get(
            reverse("api_animal_list"), HTTP_ACCEPT="text/html"
        )
        self.assertContains(response, reverse("api_animal_detail", args=[1]))


class AnimalLinkTests(ZooTestCase):
    def test_every_result_links_to_its_pages(self):
        for name in ("api_animal_list", "api_animal_search"):
            first = self.client.get(reverse(name)).data["results"][0]
            self.assertTrue(
                first["url"].endswith(f"/api/animals/{first['id']}/")
            )
            self.assertTrue(
                first["risk_profile_url"].endswith(
                    f"/api/animals/{first['id']}/risk-profile/"
                )
            )

    def test_links_work_in_detail_and_risk_profile(self):
        detail = self.client.get(
            reverse("api_animal_detail", args=[self.tiger.pk])
        )
        self.assertIn("risk-profile", detail.data["risk_profile_url"])
        profile = self.client.get(
            reverse("api_risk_profile", args=[self.tiger.pk])
        )
        self.assertIn(
            f"/api/animals/{self.tiger.pk}/", profile.data["animal"]["url"]
        )
