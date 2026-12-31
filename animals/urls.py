"""Routes of the HTML pages (the REST routes are in api/urls.py)."""

from django.urls import path

from . import views

app_name = "animals"

urlpatterns = [
    path("", views.AnimalListView.as_view(), name="animal_list"),
    path("<int:pk>/", views.AnimalDetailView.as_view(), name="animal_detail"),
]
