from django.urls import path

from . import views

app_name = "events"

urlpatterns = [
    path("dogadjaji/", views.event_list, name="list"),
    path("dogadjaji.ics", views.calendar_feed, name="calendar"),
    # "arhiva" is a reserved slug (see Event.slug validators).
    path("dogadjaji/arhiva/", views.event_archive, name="archive"),
    path("dogadjaji/<slug:slug>.ics", views.event_ics, name="event_ics"),
    path("dogadjaji/<slug:slug>/", views.event_detail, name="detail"),
]
