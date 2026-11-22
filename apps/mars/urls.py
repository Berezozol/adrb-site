from django.urls import path

from . import views

app_name = "mars"

urlpatterns = [
    path("mars/", views.today, name="today"),
]
