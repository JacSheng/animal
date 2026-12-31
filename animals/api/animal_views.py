"""Animal endpoints: list, add, read, update, delete and search."""

from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics

from ..filter_backends import SearchFilterBackend
from ..filters import animals_with_relations, search_animals
from ..serializers import (
    AnimalSearchParamsSerializer,
    AnimalSerializer,
    AnimalWriteSerializer,
    PriorityAnimalSerializer,
)
from .params import without_empty


@extend_schema_view(
    post=extend_schema(
        request=AnimalWriteSerializer, responses={201: AnimalSerializer}
    )
)
class AnimalListCreateAPI(generics.ListCreateAPIView):
    """GET  /api/animals/ - paginated list of every animal.
    POST /api/animals/ - add a new animal (validated by AnimalWriteSerializer).
    """

    queryset = animals_with_relations()

    def get_serializer_class(self):
        # one URL, two serializers: one to read data, one to validate new data
        if self.request.method == "POST":
            return AnimalWriteSerializer
        return AnimalSerializer


@extend_schema_view(
    put=extend_schema(
        request=AnimalWriteSerializer, responses=AnimalSerializer
    ),
    patch=extend_schema(
        request=AnimalWriteSerializer(partial=True),
        responses=AnimalSerializer,
    ),
)
class AnimalDetailAPI(generics.RetrieveUpdateDestroyAPIView):
    """One animal.

    GET    /api/animals/<id>/ - full record
    PUT    /api/animals/<id>/ - replace the record (all fields required)
    PATCH  /api/animals/<id>/ - change only the fields that are sent
    DELETE /api/animals/<id>/ - remove the animal (204 No Content)
    """

    queryset = animals_with_relations()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return AnimalWriteSerializer
        return AnimalSerializer


@extend_schema_view(
    get=extend_schema(parameters=[AnimalSearchParamsSerializer])
)
class AnimalSearchAPI(generics.ListAPIView):
    """GET /api/animals/search/ - combine any filters, e.g.
    ?status=EN&continent=Asia&trait=Nocturnal&trait=Carnivore
    Add ?ordering=priority to rank the results by conservation priority.
    """

    serializer_class = AnimalSerializer
    filter_backends = [SearchFilterBackend]

    def get_serializer_class(self):
        if self.request.query_params.get("ordering") == "priority":
            return PriorityAnimalSerializer  # adds priority_score
        return AnimalSerializer

    def get_queryset(self):
        params = AnimalSearchParamsSerializer(
            data=without_empty(self.request.query_params)
        )
        params.is_valid(raise_exception=True)  # invalid input -> HTTP 400
        return search_animals(params.validated_data)
