from django.urls import path

from . import views

app_name = "blog"

urlpatterns = [
    path("blog/", views.post_list, name="list"),
    path("blog/rss.xml", views.rss, name="rss"),
    path("blog/tag/<slug:slug>/", views.tag_detail, name="tag"),
    path("blog/posmatranja/", views.observation_list, name="observations"),
    path("blog/<slug:slug>/", views.post_detail, name="detail"),
]
