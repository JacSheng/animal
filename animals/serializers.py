"""Serializers: convert Animal objects to/from JSON."""

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.utils.encoding import smart_str
from rest_framework import serializers

from .models import (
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


class AnimalSerializer(serializers.ModelSerializer):
    """Full animal record: taxonomy flattened, many-to-many shown as lists."""

    # Taxonomy: follow the foreign keys Genus -> Family -> Order -> Class
    animal_class = serializers.CharField(
        source="genus.family.order.animal_class.name", read_only=True
    )
    order = serializers.CharField(
        source="genus.family.order.name", read_only=True
    )
    family = serializers.CharField(source="genus.family.name", read_only=True)
    genus = serializers.CharField(source="genus.name", read_only=True)
    status = serializers.CharField(source="status.name", read_only=True)

    # Multi-value fields: output as a list of names, e.g. ["Asia", "Europe"]
    continents = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field="name"
    )
    biomes = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field="name"
    )
    traits = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field="name"
    )

    # Links so every animal in a list leads to its own pages
    url = serializers.HyperlinkedIdentityField(view_name="api_animal_detail")
    risk_profile_url = serializers.HyperlinkedIdentityField(
        view_name="api_risk_profile"
    )

    class Meta:
        model = Animal
        fields = [
            "id",
            "url",
            "risk_profile_url",
            "name",
            "animal_class",
            "order",
            "family",
            "genus",
            "status",
            "population_trend",
            "continents",
            "biomes",
            "traits",
        ]


def validate_continent_name(value):
    """Shared validator: the continent must exist (any letter case)."""
    if not Continent.objects.filter(name__iexact=value).exists():
        raise serializers.ValidationError(f"Unknown continent '{value}'.")
    return value


def find_status(value):
    """Find a ConservationStatus by code (EN) or full name, any letter case."""
    return (
        ConservationStatus.objects.filter(code__iexact=value).first()
        or ConservationStatus.objects.filter(name__iexact=value).first()
    )


def resolve_names(model, values, label):
    """Turn a list of names into model objects (any case, no duplicates).

    Raises a validation error that lists every unknown name.
    """
    by_lower_name = {obj.name.lower(): obj for obj in model.objects.all()}
    unknown = [v for v in values if v.lower() not in by_lower_name]
    if unknown:
        raise serializers.ValidationError(
            f"Unknown {label}(s): {', '.join(unknown)}."
        )
    unique = {
        by_lower_name[v.lower()].pk: by_lower_name[v.lower()] for v in values
    }
    return list(unique.values())


class NameField(serializers.SlugRelatedField):
    """An existing record chosen by name (any letter case).

    With many=True the browsable API shows it as a multiple-select box, so the
    HTML form needs no JSON.
    """

    default_error_messages = {
        "does_not_exist": "Unknown name: {value}.",
        "invalid": "Invalid value.",
    }

    def __init__(self, model, **kwargs):
        super().__init__(
            queryset=model.objects.order_by("name"),
            slug_field="name",
            **kwargs,
        )

    def to_internal_value(self, data):
        try:
            return self.get_queryset().get(name__iexact=data)
        except ObjectDoesNotExist:
            self.fail("does_not_exist", value=smart_str(data))
        except (TypeError, ValueError):
            self.fail("invalid")


def get_or_create_by_name(model, name, **parent):
    """Find a taxonomy record ignoring letter case, or create it."""
    existing = model.objects.filter(name__iexact=name, **parent).first()
    return existing or model.objects.create(name=name, **parent)


class AnimalSearchParamsSerializer(serializers.Serializer):
    """Validates the query-string parameters of /api/animals/search/.

    Every parameter is optional. biome and trait may be repeated
    (?trait=Nocturnal&trait=Carnivore) and then ALL of them must match.
    """

    status = serializers.CharField(required=False)
    trend = serializers.ChoiceField(
        choices=Animal.TREND_CHOICES, required=False
    )
    animal_class = serializers.CharField(required=False)
    continent = serializers.CharField(required=False)
    biome = serializers.ListField(
        child=serializers.CharField(), required=False
    )
    trait = serializers.ListField(
        child=serializers.CharField(), required=False
    )
    name = serializers.CharField(required=False)  # partial name match
    ordering = serializers.ChoiceField(
        choices=["name", "priority"], default="name"
    )

    def validate_status(self, value):
        """Accept a status code (EN) or full name (Endangered), any case."""
        match = find_status(value)
        if match is None:
            codes = ", ".join(
                ConservationStatus.objects.values_list("code", flat=True)
            )
            raise serializers.ValidationError(
                f"Unknown status. Valid codes: {codes}."
            )
        return match.code

    def validate_continent(self, value):
        return validate_continent_name(value)

    def validate_biome(self, values):
        resolve_names(Biome, values, "biome")  # raises if any name is unknown
        return values

    def validate_trait(self, values):
        resolve_names(Trait, values, "trait")
        return values


class RiskParamsSerializer(serializers.Serializer):
    """Validates the parameters of the risk statistics endpoints."""

    group_by = serializers.ChoiceField(
        choices=["biome", "trait", "class"], default="biome"
    )
    min_count = serializers.IntegerField(min_value=1, default=5)
    continent = serializers.CharField(
        required=False, validators=[validate_continent_name]
    )


class DangerParamsSerializer(serializers.Serializer):
    """Validates ?top= and ?min_count= of the dangerous biomes endpoint."""

    top = serializers.IntegerField(min_value=1, max_value=50, default=5)
    min_count = serializers.IntegerField(min_value=1, default=30)


class PriorityAnimalSerializer(AnimalSerializer):
    """Animal plus its priority score (used when ordering=priority)."""

    priority_score = serializers.IntegerField(read_only=True)

    class Meta(AnimalSerializer.Meta):
        fields = AnimalSerializer.Meta.fields + ["priority_score"]


class AnimalWriteSerializer(serializers.Serializer):
    """Validates and saves an animal from POST (new), PUT or PATCH (update).

    Taxonomy names are created if they do not exist yet. Status, continents,
    biomes and traits must already exist (they are fixed lookup tables).
    """

    TAXONOMY_FIELDS = ("animal_class", "order", "family", "genus")

    name = serializers.CharField(max_length=200)
    animal_class = serializers.CharField(max_length=100)
    order = serializers.CharField(max_length=100)
    family = serializers.CharField(max_length=100)
    genus = serializers.CharField(max_length=100)
    status = serializers.CharField()
    population_trend = serializers.ChoiceField(choices=Animal.TREND_CHOICES)
    continents = NameField(Continent, many=True, allow_empty=False)
    biomes = NameField(Biome, many=True, required=False)
    traits = NameField(Trait, many=True, required=False)

    # ---- field-level validation: each method checks ONE field ----
    def validate_name(self, value):
        duplicates = Animal.objects.filter(name__iexact=value)
        if self.instance:  # updating: ignore the animal itself
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError(
                "An animal with this name already exists."
            )
        return value

    def validate_status(self, value):
        match = find_status(value)
        if match is None:
            codes = ", ".join(
                ConservationStatus.objects.values_list("code", flat=True)
            )
            raise serializers.ValidationError(
                f"Unknown status. Valid codes: {codes}."
            )
        return match  # replace the text by the object

    # ---- saving ----
    @staticmethod
    def _get_or_create_genus(names):
        """Create the chain Class -> Order -> Family -> Genus when missing."""
        animal_class = get_or_create_by_name(
            AnimalClass, names["animal_class"]
        )
        order = get_or_create_by_name(
            Order, names["order"], animal_class=animal_class
        )
        family = get_or_create_by_name(Family, names["family"], order=order)
        return get_or_create_by_name(Genus, names["genus"], family=family)

    @transaction.atomic
    def create(self, validated_data):
        """POST: save a new animal and its many-to-many links."""
        animal = Animal.objects.create(
            name=validated_data["name"],
            genus=self._get_or_create_genus(validated_data),
            status=validated_data["status"],
            population_trend=validated_data["population_trend"],
        )
        animal.continents.set(validated_data["continents"])
        animal.biomes.set(validated_data.get("biomes", []))
        animal.traits.set(validated_data.get("traits", []))
        return animal

    @transaction.atomic
    def update(self, instance, validated_data):
        """PUT / PATCH: change only the fields that were sent."""
        if any(key in validated_data for key in self.TAXONOMY_FIELDS):
            # a PATCH may send just "genus": keep the rest as it is now
            current = {
                "animal_class": instance.genus.family.order.animal_class.name,
                "order": instance.genus.family.order.name,
                "family": instance.genus.family.name,
                "genus": instance.genus.name,
            }
            names = {
                key: validated_data.get(key, current[key]) for key in current
            }
            instance.genus = self._get_or_create_genus(names)

        for field in ("name", "status", "population_trend"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        instance.save()

        for field in ("continents", "biomes", "traits"):
            if field in validated_data:
                getattr(instance, field).set(validated_data[field])
        return instance

    def to_representation(self, instance):
        """Answer with the full record (same shape as the GET detail)."""
        return AnimalSerializer(instance, context=self.context).data
