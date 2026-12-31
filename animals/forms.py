"""Filter forms shown by the "Filters" button on endpoint pages.

They send GET parameters to the API, where the serializers validate them.
"""

from django import forms

from .models import AnimalClass, Biome, Continent, Trait, Animal

STATUS_CHOICES = [
    ("", "Any"),
    ("LC", "Least concern"),
    ("NT", "Near threatened"),
    ("VU", "Vulnerable"),
    ("EN", "Endangered"),
    ("CR", "Critically endangered"),
    ("DD", "Data deficient"),
    ("NE", "Not evaluated"),
]


class GroupRiskFilterForm(forms.Form):
    group_by = forms.ChoiceField(
        choices=[
            ("biome", "Biome (habitat)"),
            ("trait", "Trait"),
            ("class", "Class"),
        ]
    )
    continent = forms.ModelChoiceField(
        queryset=Continent.objects.order_by("name"),
        to_field_name="name",
        required=False,
        empty_label="All",
    )
    min_count = forms.IntegerField(
        min_value=1, initial=5, label="Minimum animals per group"
    )


class DangerFilterForm(forms.Form):
    top = forms.IntegerField(
        min_value=1, max_value=50, initial=5, label="Show the top"
    )
    min_count = forms.IntegerField(
        min_value=1, initial=30, label="Minimum assessed species per biome"
    )


class SearchFilterForm(forms.Form):
    """One choice per field (the URL also accepts repeated biome/trait)."""

    status = forms.ChoiceField(choices=STATUS_CHOICES, required=False)
    trend = forms.ChoiceField(
        choices=[("", "Any")] + Animal.TREND_CHOICES, required=False
    )
    animal_class = forms.ModelChoiceField(
        queryset=AnimalClass.objects.order_by("name"),
        to_field_name="name",
        required=False,
        empty_label="Any",
    )
    continent = forms.ModelChoiceField(
        queryset=Continent.objects.order_by("name"),
        to_field_name="name",
        required=False,
        empty_label="Any",
    )
    biome = forms.ModelChoiceField(
        queryset=Biome.objects.order_by("name"),
        to_field_name="name",
        required=False,
        empty_label="Any",
    )
    trait = forms.ModelChoiceField(
        queryset=Trait.objects.order_by("name"),
        to_field_name="name",
        required=False,
        empty_label="Any",
    )
    name = forms.CharField(required=False, label="Name contains")
    ordering = forms.ChoiceField(
        choices=[
            ("name", "Name (A-Z)"),
            ("priority", "Conservation priority"),
        ],
        required=False,
    )
