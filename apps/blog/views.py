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

from .feeds import LatestPostsFeed
from .models import Post, Tag
from .services import tags_with_posts, visible_posts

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
    }
    return render(request, "blog/list.html", context)


def tag_detail(request: HttpRequest, slug: str) -> HttpResponse:
    """Visible posts with one tag."""
    tag = get_object_or_404(Tag, slug=slug)
    posts = visible_posts(timezone.now()).filter(tags=tag)
    page_obj = paginate(request, posts, PAGE_SIZE)
    context = {"tag": tag, "page_obj": page_obj, "posts": list(page_obj.object_list)}
    return render(request, "blog/tag.html", context)


def _post_jsonld(request: HttpRequest, post: Post, url: str) -> dict[str, Any]:
    site_settings = site_settings_for(request)
    organization = {
        "@type": "Organization",
        "name": str(site_settings.society_name),
        "url": absolute_url(request, "/"),
    }
    author_name = str(post.author_name or "")
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": SCHEMA_TYPE[Post.Kind(post.kind)],
        "headline": str(post.title),
        "description": post.excerpt_text,
        "datePublished": post.published_at.astimezone(BELGRADE).isoformat(),
        "dateModified": post.updated_at.astimezone(BELGRADE).isoformat(),
        "author": {"@type": "Person", "name": author_name} if author_name else organization,
        "publisher": organization,
        "inLanguage": IN_LANGUAGE[current_language()],
        "url": url,
        "mainEntityOfPage": url,
    }
    if post.cover:
        data["image"] = absolute_url(request, post.cover.url)
    return data


def post_detail(request: HttpRequest, slug: str) -> HttpResponse:
    """A single visible post."""
    post = get_object_or_404(visible_posts(timezone.now()).prefetch_related("tags"), slug=slug)
    url = absolute_url(request, post.get_absolute_url())
    context = {
        "post": post,
        "page_jsonld": jsonld_payload(_post_jsonld(request, post, url)),
        "og_image_url": absolute_url(request, post.cover.url) if post.cover else "",
        "meta_description": Truncator(post.excerpt_text or str(LIST_DESCRIPTION)).chars(
            META_DESCRIPTION_LENGTH
        ),
    }
    return render(request, "blog/detail.html", context)


def rss(request: HttpRequest) -> HttpResponse:
    """RSS feed of the 20 latest visible posts."""
    return LatestPostsFeed(request)(request)
