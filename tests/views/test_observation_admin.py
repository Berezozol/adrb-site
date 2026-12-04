"""Admin of observation posts: the photo inline, its limits, the author field, the filter and the
profile of a user (stage R4: AC-5, AC-7, AC-8, AC-11, AC-21, AC-24)."""

import os

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.blog.models import ObservationPhoto, Post
from tests.blog_factories import make_post
from tests.group_helpers import BOARD_GROUP, EDITOR_GROUP
from tests.html_helpers import parse
from tests.observation_factories import (
    NIGHT,
    PHOTO_PREFIX,
    make_member,
    make_observation,
    make_photo,
    management_form,
    photo_form,
    png_bytes,
    post_payload,
)

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_observation_now"),
]

ADD = "admin:blog_post_add"
MAX_BYTES = 5 * 1024 * 1024


def staff_in(group_name: str, username: str = "urednik-test", **kwargs):
    user = make_member(username, is_staff=True, **kwargs)
    user.groups.add(Group.objects.get(name=group_name))
    return user


@pytest.fixture
def editor(client):
    user = staff_in(EDITOR_GROUP)
    client.force_login(user)
    return user


def photo_errors(response) -> list[list[str]]:
    """Error codes of the image field of every photo form of the inline."""
    assert response.status_code == 200, "the form must be shown again with errors"
    formset = response.context["inline_admin_formsets"][0].formset
    return [
        [e.code for e in form.errors.as_data().get("image", [])] for form in formset.forms
    ]  # fmt: skip


def formset_codes(response) -> list[str]:
    assert response.status_code == 200
    formset = response.context["inline_admin_formsets"][0].formset
    return [e.code for e in formset.non_form_errors().as_data()]


def nothing_saved() -> bool:
    return Post.objects.count() == 0 and ObservationPhoto.objects.count() == 0


# --- AC-5: upload errors ------------------------------------------------------------------------


def _noisy_jpeg() -> bytes:
    import io

    buffer = io.BytesIO()
    Image.frombytes("RGB", (64, 64), os.urandom(64 * 64 * 3)).save(buffer, format="JPEG")
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("filename", "content", "code"),
    [
        ("big.png", png_bytes() + b"\0" * (MAX_BYTES + 1), "photo_too_large"),
        ("fake.jpg", png_bytes(), "image_format_mismatch"),
        ("cut.jpg", _noisy_jpeg()[:1500], "invalid_image"),
        ("notes.png", b"plain text, not an image", "invalid_image"),
    ],
    ids=["over-5mb", "png-named-jpg", "truncated-jpeg", "text-named-png"],
)
def test_admin_photo_with_a_bad_file_shows_the_form_again_and_saves_nothing(
    admin_client, filename, content, code
):
    form = photo_form(0, image=SimpleUploadedFile(filename, content))
    payload = post_payload([form], observed_night="2026-11-28")
    response = admin_client.post(reverse(ADD), payload)
    assert photo_errors(response)[0] == [code]
    assert nothing_saved()


def test_admin_photo_of_exactly_5_mb_is_accepted_by_the_size_check(admin_client):
    # Padding after the end of a PNG is dropped on re-encoding; only the size limit is probed.
    content = png_bytes()
    padded = content + b"\0" * (MAX_BYTES - len(content))
    assert len(padded) == MAX_BYTES
    form = photo_form(0, image=SimpleUploadedFile("edge.png", padded))
    response = admin_client.post(reverse(ADD), post_payload([form], observed_night="2026-11-28"))
    assert response.status_code == 302
    assert ObservationPhoto.objects.count() == 1


@pytest.mark.parametrize("field", ["alt_sr", "credit_sr"])
def test_admin_photo_without_alt_or_credit_is_a_form_error_and_saves_nothing(admin_client, field):
    payload = post_payload([photo_form(0, **{field: ""})], observed_night="2026-11-28")
    response = admin_client.post(reverse(ADD), payload)
    assert response.status_code == 200
    formset = response.context["inline_admin_formsets"][0].formset
    assert field in formset.forms[0].errors
    assert nothing_saved()


def test_admin_photo_without_a_caption_is_saved(admin_client):
    payload = post_payload([photo_form(0, caption_sr="")], observed_night="2026-11-28")
    assert admin_client.post(reverse(ADD), payload).status_code == 302
    assert not ObservationPhoto.objects.get().caption_sr


def test_admin_post_with_two_photos_saves_them_in_the_given_order(admin_client):
    forms = [
        photo_form(0, alt_sr="Друга", sort_order="2"),
        photo_form(1, alt_sr="Прва", sort_order="1"),
    ]
    payload = post_payload(forms, observed_night="2026-11-28")
    assert admin_client.post(reverse(ADD), payload).status_code == 302
    post = Post.objects.get()
    assert [p.alt_sr for p in post.observation_photos.all()] == ["Прва", "Друга"]
    assert post.observed_night == NIGHT


# --- AC-7: photos only with a night -------------------------------------------------------------


def test_admin_new_post_with_a_photo_and_without_a_night_is_a_formset_error(admin_client):
    response = admin_client.post(reverse(ADD), post_payload([photo_form(0)], observed_night=""))
    assert "photos_need_night" in formset_codes(response)
    assert nothing_saved()


def test_admin_clearing_the_night_of_a_post_with_photos_is_a_formset_error(admin_client):
    post = make_observation()
    photo = make_photo(post)
    payload = post_payload(slug=post.slug, observed_night="")
    payload.update(management_form(1, initial=1))
    payload.update(
        {
            f"{PHOTO_PREFIX}-0-id": str(photo.pk),
            f"{PHOTO_PREFIX}-0-post": str(post.pk),
            f"{PHOTO_PREFIX}-0-alt_sr": photo.alt_sr,
            f"{PHOTO_PREFIX}-0-credit_sr": photo.credit_sr,
            f"{PHOTO_PREFIX}-0-sort_order": "0",
        }
    )
    response = admin_client.post(reverse("admin:blog_post_change", args=[post.pk]), payload)
    assert "photos_need_night" in formset_codes(response)
    post.refresh_from_db()
    assert post.observed_night == NIGHT
    assert post.observation_photos.count() == 1


def test_admin_post_without_photos_and_without_a_night_is_saved(admin_client):
    assert admin_client.post(reverse(ADD), post_payload()).status_code == 302
    assert Post.objects.get().observed_night is None


def test_admin_post_with_a_night_and_without_photos_is_saved(admin_client):
    response = admin_client.post(reverse(ADD), post_payload(observed_night="2026-11-28"))
    assert response.status_code == 302
    assert Post.objects.get().observed_night == NIGHT


def test_admin_future_night_is_a_field_error_and_saves_nothing(admin_client):
    response = admin_client.post(reverse(ADD), post_payload(observed_night="2026-12-06"))
    assert response.status_code == 200
    errors = response.context["adminform"].form.errors.as_data()
    assert [e.code for e in errors["observed_night"]] == ["observed_night_future"]
    assert nothing_saved()


def test_admin_author_and_guest_name_together_are_rejected(admin_client):
    member = make_member("petar2", is_staff=True)
    payload = post_payload(author=str(member.pk), author_name_sr="Бранко Миловановић")
    response = admin_client.post(reverse(ADD), payload)
    assert response.status_code == 200
    errors = response.context["adminform"].form.errors.as_data()
    assert "author_conflict" in [e.code for found in errors.values() for e in found]
    assert Post.objects.count() == 0


def test_admin_reserved_slug_is_a_field_error(admin_client):
    response = admin_client.post(reverse(ADD), post_payload(slug="posmatranja"))
    assert response.status_code == 200
    errors = response.context["adminform"].form.errors.as_data()
    assert [e.code for e in errors["slug"]] == ["slug_reserved"]


# --- AC-8: at most 12 photos --------------------------------------------------------------------


def test_admin_twelve_photos_are_saved(admin_client):
    forms = [photo_form(n) for n in range(12)]
    response = admin_client.post(reverse(ADD), post_payload(forms, observed_night="2026-11-28"))
    assert response.status_code == 302
    assert ObservationPhoto.objects.count() == 12


def test_admin_thirteen_filled_photo_forms_are_a_formset_error_and_nothing_is_saved(admin_client):
    forms = [photo_form(n) for n in range(13)]
    payload = post_payload(forms, observed_night="2026-11-28")
    payload[f"{PHOTO_PREFIX}-MAX_NUM_FORMS"] = "1000"  # a forged management form
    response = admin_client.post(reverse(ADD), payload)
    assert "too_many_forms" in formset_codes(response)
    assert nothing_saved()


# --- AC-11: the form and the list ---------------------------------------------------------------


def test_editor_add_form_has_the_photo_inline_and_the_night_field(client, editor):
    response = client.get(reverse(ADD))
    assert response.status_code == 200
    root = parse(response.content.decode())
    names = {n.get("name") for n in root.descendants() if n.tag in {"input", "select", "textarea"}}
    assert {f"{PHOTO_PREFIX}-TOTAL_FORMS", "observed_night", "author"} <= names
    assert f"{PHOTO_PREFIX}-0-image" in names
    assert {f"{PHOTO_PREFIX}-0-alt_sr", f"{PHOTO_PREFIX}-0-credit_sr"} <= names
    assert {f"{PHOTO_PREFIX}-0-caption_en", f"{PHOTO_PREFIX}-0-credit_en"} <= names


def test_editor_add_form_inline_allows_twelve_photos(client, editor):
    response = client.get(reverse(ADD))
    inline = response.context["inline_admin_formsets"][0].formset
    assert inline.max_num == 12


def test_changelist_has_the_night_and_the_author_columns(admin_client):
    shown = admin_client.get(reverse("admin:blog_post_changelist")).context["cl"].list_display
    assert "observed_night" in shown
    assert [c for c in shown if "author" in c and c != "author_name"]  # the name differs


def titles(response) -> list[str]:
    return [p.title_sr for p in response.context["cl"].result_list]


def test_changelist_filter_observation_yes_and_no_select_the_right_posts(admin_client):
    make_post(title_sr="Обична")
    make_observation(title_sr="Посматрање")
    url = reverse("admin:blog_post_changelist")
    assert titles(admin_client.get(url, {"observation": "yes"})) == ["Посматрање"]
    assert titles(admin_client.get(url, {"observation": "no"})) == ["Обична"]
    assert sorted(titles(admin_client.get(url))) == ["Обична", "Посматрање"]


# --- AC-21: the author field --------------------------------------------------------------------


def test_add_form_prefills_the_author_with_the_current_user(client, editor):
    form = client.get(reverse(ADD)).context["adminform"].form
    assert str(form["author"].value()) == str(editor.pk)


def test_add_form_author_choices_are_active_staff_only(client, editor):
    other = make_member("kolega", is_staff=True)
    make_member("inactive-staff", is_staff=True, is_active=False)
    make_member("visitor")  # active, but not staff
    form = client.get(reverse(ADD)).context["adminform"].form
    assert set(form.fields["author"].queryset.values_list("pk", flat=True)) == {editor.pk, other.pk}


def test_add_form_author_label_is_the_full_name_or_the_login_when_there_is_no_name(client, editor):
    nameless = make_member("bez-imena", first_name="", last_name="", role_sr="", role_en="")
    nameless.is_staff = True
    nameless.save()
    field = client.get(reverse(ADD)).context["adminform"].form.fields["author"]
    assert field.label_from_instance(editor) == "Петар Петровић"
    assert field.label_from_instance(nameless) == "bez-imena"


def test_change_form_of_an_existing_post_shows_the_stored_author_not_the_current_user(
    client, editor
):
    other = make_member("kolega", is_staff=True)
    post = make_post(author=other)
    form = client.get(reverse("admin:blog_post_change", args=[post.pk])).context["adminform"].form
    assert str(form["author"].value()) == str(other.pk)


def test_change_form_of_a_post_without_author_is_not_prefilled(client, editor):
    post = make_post()
    form = client.get(reverse("admin:blog_post_change", args=[post.pk])).context["adminform"].form
    assert not form["author"].value()


def test_change_form_keeps_a_former_author_who_is_no_longer_staff_among_the_choices(client, editor):
    former = make_member("bivsi")  # not staff any more
    post = make_post(author=former)
    form = client.get(reverse("admin:blog_post_change", args=[post.pk])).context["adminform"].form
    assert former.pk in set(form.fields["author"].queryset.values_list("pk", flat=True))


def test_editor_can_save_a_post_with_the_prefilled_author(client, editor):
    payload = post_payload(author=str(editor.pk))
    assert client.post(reverse(ADD), payload).status_code == 302
    assert Post.objects.get().author == editor


# --- AC-24: the profile of a user is edited by the superuser only -------------------------------


def test_superuser_user_form_has_the_profile_role_in_both_languages(admin_client):
    member = make_member()
    response = admin_client.get(reverse("admin:auth_user_change", args=[member.pk]))
    assert response.status_code == 200
    root = parse(response.content.decode())
    names = {n.get("name") for n in root.descendants() if n.tag in {"input", "textarea"}}
    assert {n for n in names if n and n.endswith("role_sr")}
    assert {n for n in names if n and n.endswith("role_en")}
    role_sr = next(n for n in root.descendants() if (n.get("name") or "").endswith("role_sr"))
    assert role_sr.get("value") == "члан друштва"


@pytest.mark.parametrize("group", [EDITOR_GROUP, BOARD_GROUP], ids=["editor", "board"])
def test_volunteer_groups_cannot_open_the_user_form(client, group):
    volunteer = staff_in(group, "volonter")
    member = make_member("neko")
    client.force_login(volunteer)
    assert client.get(reverse("admin:auth_user_change", args=[member.pk])).status_code == 403


def test_changelist_author_column_never_shows_the_login_of_an_author_without_a_name(admin_client):
    named = make_member("imenovani")
    nameless = make_member("tajni-login", first_name="", last_name="", role_sr="", role_en="")
    make_post(title_sr="А", author=named)
    make_post(title_sr="Б", author=nameless)
    html = admin_client.get(reverse("admin:blog_post_changelist")).content.decode()
    assert "Петар Петровић" in html
    assert "tajni-login" not in html
