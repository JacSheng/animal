"""Conservation-risk queries behind the analysis endpoints."""

from django.db.models import Case, Count, F, IntegerField, Q, Value, When

from ..models import Animal

THREATENED = ["VU", "EN", "CR"]
UNASSESSED = ["DD", "NE"]  # data deficient, not evaluated
# how much each threatened status adds to a biome's risk score
SEVERITY_WEIGHTS = {
    "critically_endangered": 3,
    "endangered": 2,
    "vulnerable": 1,
}
STATUS_SCORES = {"LC": 1, "NT": 2, "VU": 3, "EN": 4, "CR": 5}
TREND_SCORES = {"Decreasing": 2, "Stable": 1, "Increasing": 0}
GROUP_FIELDS = {
    "biome": "biomes__name",
    "trait": "traits__name",
    "family": "genus__family__name",
    "class": "genus__family__order__animal_class__name",
}


def _percentage(part, total):
    return round(100 * part / total, 1) if total else 0.0


def risk_by_group(group_by, min_count=1, continent=None):
    """Percentage of VU/EN/CR animals in each biome, trait, family or class."""
    field = GROUP_FIELDS[group_by]
    animals = Animal.objects.all()
    if continent:
        animals = animals.filter(continents__name__iexact=continent)
    rows = (
        animals.filter(**{f"{field}__isnull": False})
        .values(group=F(field))
        .annotate(
            total=Count("id"),
            threatened=Count("id", filter=Q(status__code__in=THREATENED)),
        )
        .filter(total__gte=min_count)
        .order_by()
    )
    results = [
        dict(
            row,
            threatened_percentage=_percentage(row["threatened"], row["total"]),
        )
        for row in rows
    ]
    return sorted(
        results, key=lambda r: (-r["threatened_percentage"], r["group"])
    )


def dangerous_biomes(top=5, min_count=30):
    """Rank biomes by how severe the threat to their species is.

    risk_score (0-100) = (3*CR + 2*EN + 1*VU) / (3 * assessed) * 100
    Data deficient and not evaluated species are not counted, and biomes
    with fewer than min_count assessed species are left out.
    """
    rows = (
        Animal.objects.exclude(status__code__in=UNASSESSED)
        .filter(biomes__isnull=False)
        .values(biome=F("biomes__name"))
        .annotate(
            assessed=Count("id"),
            critically_endangered=Count("id", filter=Q(status__code="CR")),
            endangered=Count("id", filter=Q(status__code="EN")),
            vulnerable=Count("id", filter=Q(status__code="VU")),
            decreasing=Count("id", filter=Q(population_trend="Decreasing")),
        )
        .filter(assessed__gte=min_count)
        .order_by()
    )
    results = [_biome_risk(row) for row in rows]
    results.sort(key=lambda r: (-r["risk_score"], r["biome"]))
    return [dict(rank=i, **row) for i, row in enumerate(results[:top], 1)]


def _biome_risk(row):
    """Turn the counts of one biome into its score and percentages."""
    weighted = sum(row[field] * w for field, w in SEVERITY_WEIGHTS.items())
    threatened = sum(row[field] for field in SEVERITY_WEIGHTS)
    highest = max(SEVERITY_WEIGHTS.values()) * row["assessed"]
    decreasing = row.pop("decreasing")
    return dict(
        row,
        risk_score=_percentage(weighted, highest),
        threatened_percentage=_percentage(threatened, row["assessed"]),
        decreasing_percentage=_percentage(decreasing, row["assessed"]),
    )


def _score_case(field, scores):
    return Case(
        *[
            When(**{field: key}, then=Value(score))
            for key, score in scores.items()
        ],
        default=Value(0),
        output_field=IntegerField(),
    )


def with_priority_score(queryset):
    """Add priority_score = status score + trend score (others count 0)."""
    return queryset.annotate(
        priority_score=_score_case("status__code", STATUS_SCORES)
        + _score_case("population_trend", TREND_SCORES)
    )


def risk_profile(animal):
    """Compare one animal with its biomes, family, class and all data."""
    total = Animal.objects.count()
    threatened = Animal.objects.filter(status__code__in=THREATENED).count()
    biome_names = set(animal.biomes.values_list("name", flat=True))
    family = animal.genus.family
    class_name = family.order.animal_class.name

    def pick(group_by, wanted):
        rows = risk_by_group(group_by)
        return [row for row in rows if row["group"] in wanted]

    return {
        "is_threatened": animal.status.code in THREATENED,
        "dataset": {
            "total": total,
            "threatened": threatened,
            "threatened_percentage": _percentage(threatened, total),
        },
        "biomes": pick("biome", biome_names),
        "family": next(iter(pick("family", {family.name})), None),
        "class": next(iter(pick("class", {class_name})), None),
    }
