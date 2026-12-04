"""Template tags of the blog: the latest posts for the home page and the author of a post."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings

from ..models import Post
from ..services import PostAuthor, post_author, visible_posts

register = template.Library()
HOME_POSTS = 3


@register.inclusion_tag("blog/_home_posts.html", takes_context=True)
def latest_posts_block(context: Context) -> dict[str, Any]:
    """Up to three latest visible posts with a link to the blog."""
    found = context.get("site_settings")
    result: dict[str, Any] = {
        "posts": list(visible_posts(timezone.now())[:HOME_POSTS]),
        "blog_url": reverse("blog:list"),
        "site_settings": found if isinstance(found, SiteSettings) else SiteSettings.load(),
    }
    request = context.get("request")
    if request is not None:
        result["request"] = request
    return result


@register.simple_tag(name="post_author")
def post_author_tag(post: Post) -> PostAuthor | None:
    """``{% post_author post as author %}``: the author to show, or None (see ``post_author``)."""
    return post_author(post)
