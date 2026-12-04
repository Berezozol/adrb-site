from __future__ import annotations

from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.text import Truncator
from django.utils.translation import gettext_lazy as _

from apps.core.context_processors import site_settings_for
from apps.core.dates import BELGRADE
from apps.core.language import current_language
from apps.core.pagination import paginate
from apps.core.seo import absolute_url, jsonld_payload
from apps.sky.archive import night_archive

from .feeds import LatestPostsFeed
from .models import ObservationPhoto, Post, Tag
from .services import observation_posts, post_author, tags_with_posts, visible_posts

PAGE_SIZE = 10
META_DESCRIPTION_LENGTH = 160
# Same msgid as the description of blog/list.html; used when a post has no text.
LIST_DESCRIPTION = _("News of the society and texts by our members about observing the sky.")
IN_LANGUAGE = {"sr": "sr-Cyrl", "sr-latn": "sr-Latn", "en": "en"}
SCHEMA_TYPE = {Post.Kind.NEWS: "NewsArticle", Post.Kind.BLOG: "BlogPosting"}


def post_list(request: HttpRequest) -> HttpResponse:
    """All visible posts (news and blog together), 10 per page, with the list of tags."""
    now = timezone.now()
    page_obj = paginate(request, visible_posts(now), PAGE_SIZE)
    context = {
        "page_obj": page_obj,
        "posts": list(page_obj.object_list),
        "tags": list(tags_with_posts(now)),
        "active_filter": "all",
    }
    return render(request, "blog/list.html", context)


def observation_list(request: HttpRequest) -> HttpResponse:
    """Visible posts about an observing, the latest observing night first, 10 per page."""
    now = timezone.now()
    page_obj = paginate(request, observation_posts(now), PAGE_SIZE)
    context = {
        "page_obj": page_obj,
        "posts": list(page_obj.object_list),
        "tags": list(tags_with_posts(now)),
        "active_filter": "observations",
    }
    return render(request, "blog/list.html", context)


def tag_detail(request: HttpRequest, slug: str) -> HttpResponse:
    """Visible posts with one tag."""
    tag = get_object_or_404(Tag, slug=slug)
    posts = visible_posts(timezone.now()).filter(tags=tag)
    page_obj = paginate(request, posts, PAGE_SIZE)
    context = {"tag": tag, "page_obj": page_obj, "posts": list(page_obj.object_list)}
    return render(request, "blog/tag.html", context)


def _primary_image(
    post: Post, photos: list[ObservationPhoto]
) -> tuple[str, int | None, int | None]:
    """Image of a post for previews: the cover, else the first photo, else nothing."""
    if post.cover:
        return post.cover.url, post.cover_width, post.cover_height
    if photos:
        first = photos[0]
        return first.image.url, first.image_width, first.image_height
    return "", None, None


def _post_jsonld(request: HttpRequest, post: Post, url: str, image_url: str = "") -> dict[str, Any]:
    site_settings = site_settings_for(request)
    organization = {
        "@type": "Organization",
        "name": str(site_settings.society_name),
        "url": absolute_url(request, "/"),
    }
    author = post_author(post)
    person: dict[str, Any] | None = None
    if author is not None:
        person = {"@type": "Person", "name": author.name}
        if author.role:
            person["jobTitle"] = author.role
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": SCHEMA_TYPE[Post.Kind(post.kind)],
        "headline": str(post.title),
        "description": post.excerpt_text,
        "datePublished": post.published_at.astimezone(BELGRADE).isoformat(),
        "dateModified": post.updated_at.astimezone(BELGRADE).isoformat(),
        "author": person if person is not None else organization,
        "publisher": organization,
        "inLanguage": IN_LANGUAGE[current_language()],
        "url": url,
        "mainEntityOfPage": url,
    }
    if image_url:
        data["image"] = absolute_url(request, image_url)
    return data


def post_detail(request: HttpRequest, slug: str) -> HttpResponse:
    """A single visible post."""
    now = timezone.now()
    post = get_object_or_404(
        visible_posts(now).prefetch_related("tags", "observation_photos"), slug=slug
    )
    url = absolute_url(request, post.get_absolute_url())
    photos = list(post.observation_photos.all())
    image_url, image_width, image_height = _primary_image(post, photos)
    context = {
        "post": post,
        "author": post_author(post),
        "photos": photos,
        "observation": (
            night_archive(post.observed_night, now) if post.observed_night is not None else None
        ),
        "page_jsonld": jsonld_payload(_post_jsonld(request, post, url, image_url)),
        "og_image_url": absolute_url(request, image_url) if image_url else "",
        "og_image_width": image_width,
        "og_image_height": image_height,
        "meta_description": Truncator(post.excerpt_text or str(LIST_DESCRIPTION)).chars(
            META_DESCRIPTION_LENGTH
        ),
    }
    return render(request, "blog/detail.html", context)


def rss(request: HttpRequest) -> HttpResponse:
    """RSS feed of the 20 latest visible posts."""
    return LatestPostsFeed(request)(request)
