from django.urls import path

from . import views

app_name = "sky"

urlpatterns = [
    path("prognoza/", views.forecast, name="forecast"),
    path("nebo/", views.tonight, name="tonight"),
]
