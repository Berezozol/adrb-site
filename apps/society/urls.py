from django.urls import path

from . import views

app_name = "society"

urlpatterns = [
    path("o-drustvu/", views.about, name="about"),
    path("teleskopi/", views.telescopes, name="telescopes"),
    path("cene/", views.prices, name="prices"),
    path("raspored/", views.schedule, name="schedule"),
    path("kontakt/", views.contact, name="contact"),
    path("posmatranje.ics", views.visit_ics, name="visit_ics"),
]
