"""Admin in the Unfold theme (spec 2026-11-21-admin-unfold, AC-1, AC-2, AC-7, AC-8, AC-9).

Written from the spec, not from the implementation. Time is frozen where a page depends on it.
"""

from __future__ import annotations

import re
import warnings

import pytest
from django.contrib import admin
from django.contrib.auth.models import Group, User
from django.urls import reverse
from modeltranslation.admin import TabbedTranslationAdmin
from modeltranslation.translator import translator
from modeltranslation.utils import build_css_class
from unfold.admin import ModelAdmin as UnfoldModelAdmin

from apps.blog.models import ObservationPhoto, Post, Tag
from apps.core.models import SiteSettings, UserProfile
from apps.events.models import Event
from apps.society.models import HistorySection, Meeting, OpeningHours, Person, PriceItem, Telescope
from tests.blog_factories import make_post, make_tag
from tests.events_factories import make_event
from tests.html_helpers import link_tags, page_title, parse
from tests.society_factories import make_person

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now"),
]

PROJECT_MODELS = [
    SiteSettings,
    HistorySection,
    Person,
    Telescope,
    PriceItem,
    OpeningHours,
    Meeting,
    Event,
    Post,
    Tag,
]
TABS_SCRIPT = "modeltranslation/js/tabbed_translation_fields.js"
JQUERY_UI = "vendor/jquery-ui/jquery-ui.min.js"
ADMIN_CSS = "/static/css/admin.css"


def _label(model) -> str:
    return model._meta.label_lower


def _url(model, action: str) -> str:
    meta = model._meta
    name = f"admin:{meta.app_label}_{meta.model_name}_{action}"
    return reverse(name, args=[1]) if action == "change" else reverse(name)


@pytest.fixture
def seeded():
    """One person, event, post and tag, so that changelists and change forms have rows."""
    make_person()
    make_event()
    make_post(tags=[make_tag()])


# --- AC-1: pages of every model are rendered by Unfold -----------------------------------------


@pytest.mark.parametrize("model", PROJECT_MODELS, ids=_label)
def test_project_model_admin_is_unfold_and_tabbed_translation_admin(model):
    model_admin = admin.site._registry[model]
    assert isinstance(model_admin, UnfoldModelAdmin)
    assert isinstance(model_admin, TabbedTranslationAdmin)


@pytest.mark.parametrize("model", [User, Group], ids=_label)
def test_auth_model_admin_is_unfold_model_admin(model):
    assert isinstance(admin.site._registry[model], UnfoldModelAdmin)


def _from_unfold(response, template_name: str) -> bool:
    origins = [
        (t.origin.name or "").replace("\\", "/")
        for t in response.templates
        if t.name == template_name
    ]
    return bool(origins) and all("/unfold/" in o for o in origins)


@pytest.mark.parametrize(
    "model", [m for m in PROJECT_MODELS if m is not SiteSettings] + [User, Group], ids=_label
)
def test_changelist_and_add_form_return_200_rendered_by_unfold_templates(
    admin_client, seeded, model
):
    changelist = admin_client.get(_url(model, "changelist"))
    assert changelist.status_code == 200
    assert _from_unfold(changelist, "admin/change_list.html")
    add = admin_client.get(_url(model, "add"))
    assert add.status_code == 200
    assert _from_unfold(add, "admin/change_form.html")


def test_site_settings_changelist_redirects_to_form_of_pk_1_and_form_is_unfold(admin_client):
    response = admin_client.get(_url(SiteSettings, "changelist"))
    assert response.status_code == 302
    assert response["Location"] == _url(SiteSettings, "change")
    change = admin_client.get(_url(SiteSettings, "change"))
    assert change.status_code == 200
    assert _from_unfold(change, "admin/change_form.html")


def test_site_settings_add_with_existing_record_is_forbidden(admin_client):
    assert admin_client.get(_url(SiteSettings, "add")).status_code == 403


def test_admin_index_returns_200_rendered_by_unfold_template(admin_client):
    response = admin_client.get("/admin/")
    assert response.status_code == 200
    assert any("/unfold/" in (t.origin.name or "").replace("\\", "/") for t in response.templates)


# --- AC-2: language tabs, required _sr, own assets only ----------------------------------------

# Stage R4: translated models that are edited only inside another form (an inline).
INLINE_ONLY_MODELS = [ObservationPhoto, UserProfile]
REGISTERED_TRANSLATED = sorted(translator.get_registered_models(), key=_label)
TRANSLATED_MODELS = [m for m in REGISTERED_TRANSLATED if m not in INLINE_ONLY_MODELS]
REQUIRED_SR = {
    Event: ["title_sr"],
    Post: ["title_sr", "body_sr"],
    Tag: ["name_sr"],
    Person: ["name_sr"],
    Telescope: ["name_sr"],
    PriceItem: ["name_sr"],
    HistorySection: ["title_sr", "body_sr"],
    Meeting: ["name_sr"],
}


def _form_url(model) -> str:
    return _url(model, "change" if model is SiteSettings else "add")


def _controls(root):
    return {
        n.get("name"): n for n in root.descendants() if n.tag in {"input", "textarea", "select"}
    }


def test_translated_models_registry_covers_the_ten_project_models_and_the_two_inline_ones():
    assert set(TRANSLATED_MODELS) == set(PROJECT_MODELS)
    assert set(REGISTERED_TRANSLATED) == set(PROJECT_MODELS) | set(INLINE_ONLY_MODELS)


@pytest.mark.parametrize("model", TRANSLATED_MODELS, ids=_label)
def test_form_has_tab_classes_for_every_translated_field(admin_client, model):
    response = admin_client.get(_form_url(model))
    assert response.status_code == 200
    controls = _controls(parse(response.content.decode()))
    fields = translator.get_options_for_model(model).fields
    assert fields
    for field in fields:
        for lang in ("sr", "en"):
            node = controls[f"{field}_{lang}"]
            classes = set((node.get("class") or "").split())
            assert {"mt", build_css_class(f"{field}_{lang}", "mt-field")} <= classes
            assert ("mt-default" in classes) is (lang == "sr"), f"{field}_{lang}"


@pytest.mark.parametrize("model", list(REQUIRED_SR), ids=_label)
def test_add_form_without_serbian_values_is_form_error_and_creates_nothing(admin_client, model):
    response = admin_client.post(_url(model, "add"), {})
    assert response.status_code == 200
    errors = response.context["adminform"].form.errors
    for name in REQUIRED_SR[model]:
        assert name in errors, name
    assert model.objects.count() == 0


def test_site_settings_form_without_serbian_society_name_is_form_error(admin_client):
    response = admin_client.post(_url(SiteSettings, "change"), {"society_name_sr": ""})
    assert response.status_code == 200
    assert "society_name_sr" in response.context["adminform"].form.errors
    assert SiteSettings.objects.get().society_name_sr != ""


@pytest.mark.parametrize("model", [Event, Person], ids=_label)
def test_form_media_has_own_tab_scripts_and_no_cdn(admin_client, model):
    response = admin_client.get(_form_url(model))
    media = str(response.context["media"])
    assert JQUERY_UI in media
    assert TABS_SCRIPT in media
    for host in ("ajax.googleapis.com", "code.jquery.com", "cdn"):
        assert host not in media


def _external_assets(html: str) -> list[str]:
    root = parse(html)
    urls = [n.get("src") or "" for n in root.find_all(tag="script")]
    urls += [n.get("href") or "" for n in root.find_all(tag="link")]
    return [u for u in urls if re.match(r"^(https?:)?//", u)]


@pytest.mark.parametrize("model", TRANSLATED_MODELS, ids=_label)
def test_form_page_loads_no_script_or_stylesheet_from_another_host(admin_client, model):
    html = admin_client.get(_form_url(model)).content.decode()
    assert _external_assets(html) == []


def _admin_css_links(html: str) -> list[str]:
    return [
        n.get("href") or ""
        for n in link_tags(parse(html), "stylesheet")
        if (n.get("href") or "").endswith("/css/admin.css")
    ]


@pytest.mark.parametrize(
    "target",
    ["login", "index", "event_add", "user_add"],
)
def test_page_links_project_admin_stylesheet_once(admin_client, client, target):
    urls = {
        "login": ("/admin/login/", client),
        "index": ("/admin/", admin_client),
        "event_add": (_url(Event, "add"), admin_client),
        "user_add": (reverse("admin:auth_user_add"), admin_client),
    }
    path, who = urls[target]
    response = who.get(path)
    assert response.status_code == 200
    assert _admin_css_links(response.content.decode()) == [ADMIN_CSS]


# --- AC-7: administration title ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("headers", "title"),
    [({}, "Администрација АДРБ"), ({"HTTP_ACCEPT_LANGUAGE": "en"}, "ADRB administration")],
    ids=["sr", "en"],
)
def test_admin_index_title_and_header_use_site_name_in_the_page_language(
    admin_client, headers, title
):
    html = admin_client.get("/admin/", **headers).content.decode()
    assert page_title(html).endswith(title)
    body = next(n for n in parse(html).descendants() if n.tag == "body")
    assert title in body.text
    assert "Django administration" not in html
    assert "Django site admin" not in html


@pytest.mark.parametrize(
    ("headers", "title"),
    [({}, "Администрација АДРБ"), ({"HTTP_ACCEPT_LANGUAGE": "en"}, "ADRB administration")],
    ids=["sr", "en"],
)
def test_login_page_title_has_site_name_not_none(client, headers, title):
    html = client.get("/admin/login/", **headers).content.decode()
    assert title in page_title(html)
    assert "None" not in page_title(html)


# --- AC-8: login and `next` --------------------------------------------------------------------

PASSWORD = "volunteer-pass-2026"  # noqa: S105
LOGIN_URL = "/admin/login/"


@pytest.fixture
def volunteer(django_user_model):
    return django_user_model.objects.create_superuser("volunteer", "v@adrb.test", PASSWORD)


def _login(client, *, next_in=None, next_value=None, password=PASSWORD):
    data = {"username": "volunteer", "password": password}
    url = LOGIN_URL
    if next_value is not None and next_in == "post":
        data["next"] = next_value
    if next_value is not None and next_in == "get":
        url = f"{LOGIN_URL}?next={next_value}"
    return client.post(url, data)


def test_login_without_next_redirects_to_admin_index(client, volunteer):
    response = _login(client)
    assert response.status_code == 302
    assert response["Location"] == "/admin/"


@pytest.mark.parametrize("next_in", ["get", "post"])
def test_login_with_next_inside_admin_redirects_there(client, volunteer, next_in):
    response = _login(client, next_in=next_in, next_value="/admin/blog/post/")
    assert response.status_code == 302
    assert response["Location"] == "/admin/blog/post/"


@pytest.mark.parametrize("next_in", ["get", "post"])
@pytest.mark.parametrize("evil", ["https://evil.example/", "//evil.example/"], ids=["https", "//"])
def test_login_with_foreign_next_redirects_to_admin_index(client, volunteer, next_in, evil):
    response = _login(client, next_in=next_in, next_value=evil)
    assert response.status_code == 302
    assert response["Location"] == "/admin/"


def test_login_with_wrong_password_shows_form_error_and_does_not_log_in(client, volunteer):
    response = _login(client, password="not-the-password")
    assert response.status_code == 200
    assert response.context["form"].errors
    assert "_auth_user_id" not in client.session


def test_login_success_opens_admin_session(client, volunteer):
    _login(client)
    assert client.get("/admin/").status_code == 200


def test_unauthenticated_admin_page_redirects_to_login_with_next(client):
    response = client.get("/admin/events/event/")
    assert response.status_code == 302
    assert response["Location"] == "/admin/login/?next=/admin/events/event/"


# --- AC-9: deprecation warnings come only from the unfold package ------------------------------


def _deprecations_while_rendering(admin_client, urls):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for url in urls:
            assert admin_client.get(url).status_code == 200
    return [
        w for w in caught if issubclass(w.category, (DeprecationWarning, PendingDeprecationWarning))
    ]


@pytest.fixture
def pages(seeded):
    event = Event.objects.get()
    person = Person.objects.get()
    return [
        reverse("admin:events_event_changelist"),
        reverse("admin:events_event_change", args=[event.pk]),
        reverse("admin:society_person_changelist"),
        reverse("admin:society_person_change", args=[person.pk]),
    ]


def _where(w) -> str:
    return f"{w.filename}:{w.lineno} {w.category.__name__}: {w.message}"


def test_rendering_list_and_form_of_event_and_person_raises_deprecations_only_from_unfold(
    admin_client, pages
):
    found = _deprecations_while_rendering(admin_client, pages)
    # Guard: the capture works (the known unfold/admin.py:217 warning is seen).
    assert any("/unfold/" in w.filename.replace("\\", "/") for w in found)
    foreign = [_where(w) for w in found if "/unfold/" not in w.filename.replace("\\", "/")]
    assert foreign == []
