"""Risk endpoints. The calculations themselves are in calculators.py."""

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from ..filter_backends import DangerFilterBackend, GroupRiskFilterBackend
from ..filters import animals_with_relations
from ..serializers import (
    AnimalSerializer,
    DangerParamsSerializer,
    RiskParamsSerializer,
)
from . import calculators
from .params import validated


class GroupRiskAPI(generics.GenericAPIView):
    """GET /api/stats/risk/?group_by=biome|trait|class"""

    filter_backends = [GroupRiskFilterBackend]

    def get_queryset(self):
        return []  # DRF needs this to show the Filters button

    @extend_schema(
        parameters=[RiskParamsSerializer], responses=OpenApiTypes.OBJECT
    )
    def get(self, request):
        params = validated(RiskParamsSerializer, request)
        return Response(
            calculators.risk_by_group(
                params["group_by"],
                params["min_count"],
                params.get("continent"),
            )
        )


class DangerousBiomesAPI(generics.GenericAPIView):
    """GET /api/stats/dangerous-biomes/?top=10 - most dangerous biomes."""

    filter_backends = [DangerFilterBackend]

    def get_queryset(self):
        return []  # DRF needs this to show the Filters button

    @extend_schema(
        parameters=[DangerParamsSerializer], responses=OpenApiTypes.OBJECT
    )
    def get(self, request):
        params = validated(DangerParamsSerializer, request)
        return Response(
            calculators.dangerous_biomes(params["top"], params["min_count"])
        )


class AnimalRiskProfileAPI(APIView):
    """GET /api/animals/<id>/risk-profile/ - how risky is this animal's world?

    Returns the animal plus the threatened percentage of each of its biomes,
    its family, its class and the whole dataset, so they can be compared.
    """

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, pk):
        animal = get_object_or_404(animals_with_relations(), pk=pk)
        profile = calculators.risk_profile(animal)
        profile["animal"] = AnimalSerializer(
            animal, context={"request": request}
        ).data
        return Response(profile)
