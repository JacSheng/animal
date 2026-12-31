"""Adds a "Filters" button to endpoint pages of the DRF browsable API."""

from django.utils.html import format_html
from rest_framework.filters import BaseFilterBackend

from .forms import DangerFilterForm, GroupRiskFilterForm, SearchFilterForm


class FormFilterBackend(BaseFilterBackend):
    """Draws the form; the view's serializer validates the parameters."""

    form_class = None

    def filter_queryset(self, request, queryset, view):
        return queryset

    def to_html(self, request, queryset, view):
        # pre-fill the form with the current choices
        form = self.form_class(initial=request.query_params.dict())
        return format_html(
            '<form method="get">{}'
            '<button type="submit" class="btn btn-primary">'
            "Apply</button></form>",
            form.as_p(),
        )


class GroupRiskFilterBackend(FormFilterBackend):
    form_class = GroupRiskFilterForm


class DangerFilterBackend(FormFilterBackend):
    form_class = DangerFilterForm


class SearchFilterBackend(FormFilterBackend):
    form_class = SearchFilterForm
