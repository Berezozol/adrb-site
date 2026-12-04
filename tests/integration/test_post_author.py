"""The author of a post: `post_author` rules, user deletion, `create_volunteer` flags
(stage R4: AC-13 .. AC-17, AC-22, AC-23; table 6.6).

These are database tests: `post_author` reads the one-to-one profile of a real user.
"""

from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import translation

from apps.blog.models import Post
from apps.blog.services import post_author
from apps.core.models import UserProfile
from tests.blog_factories import make_post
from tests.observation_factories import make_member

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def author_of(post: Post, lang: str = "sr"):
    with translation.override(lang):
        return post_author(Post.objects.select_related("author__profile").get(pk=post.pk))


# --- AC-13, AC-14: name and role by language -----------------------------------------------------


def test_author_in_serbian_has_name_role_and_label_with_the_role_in_brackets():
    result = author_of(make_post(author=make_member()))
    assert (result.name, result.role, result.label) == (
        "Петар Петровић",
        "члан друштва",
        "Петар Петровић (члан друштва)",
    )


def test_author_in_serbian_latin_is_the_serbian_cyrillic_text_which_the_response_transliterates():
    result = author_of(make_post(author=make_member()), "sr-latn")
    assert result.label == "Петар Петровић (члан друштва)"


def test_author_in_english_has_the_name_in_latin_and_the_english_role():
    result = author_of(make_post(author=make_member()), "en")
    assert (result.name, result.role, result.label) == (
        "Petar Petrović",
        "society member",
        "Petar Petrović (society member)",
    )


def test_author_in_english_without_an_english_role_has_no_brackets_and_no_serbian_role():
    result = author_of(make_post(author=make_member(role_en="")), "en")
    assert (result.role, result.label) == ("", "Petar Petrović")


def test_author_in_english_with_a_name_already_in_latin_is_unchanged():
    member = make_member(first_name="Petar", last_name="Petrović")
    assert author_of(make_post(author=member), "en").name == "Petar Petrović"


def test_author_label_is_stripped_of_surrounding_spaces_in_the_name():
    member = make_member(first_name=" Петар ", last_name=" Петровић ")
    assert author_of(make_post(author=member)).name == "Петар Петровић"


# --- AC-15: no role, no name ---------------------------------------------------------------------


def test_author_without_a_profile_is_just_the_name():
    member = make_member(role_sr="", role_en="")
    assert not UserProfile.objects.filter(user=member).exists()
    result = author_of(make_post(author=member))
    assert (result.name, result.role, result.label) == ("Петар Петровић", "", "Петар Петровић")


def test_author_with_an_empty_role_is_just_the_name():
    member = make_member(role_sr="", role_en="")
    UserProfile.objects.create(user=member, role_sr="", role_en="")
    assert author_of(make_post(author=member)).label == "Петар Петровић"


@pytest.mark.parametrize(
    ("first", "last"),
    [("", "Петровић"), ("Петар", ""), ("Петар", "   "), ("  ", "Петровић"), ("", "")],
    ids=["no-first", "no-last", "spaces-last", "spaces-first", "no-name"],
)
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_author_with_an_incomplete_name_is_none_and_the_login_is_never_used(first, last, lang):
    member = make_member(username="login-secret", first_name=first, last_name=last)
    assert author_of(make_post(author=member), lang) is None


# --- AC-16: guest author ------------------------------------------------------------------------


def test_guest_author_name_is_shown_as_is_without_a_role():
    result = author_of(make_post(author_name_sr="Бранко Миловановић"))
    assert (result.name, result.role, result.label) == (
        "Бранко Миловановић",
        "",
        "Бранко Миловановић",
    )


def test_guest_author_in_english_uses_the_english_name_when_there_is_one():
    post = make_post(author_name_sr="Бранко Миловановић", author_name_en="Branko Milovanović")
    assert author_of(post, "en").label == "Branko Milovanović"


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_post_without_author_and_guest_name_has_no_author(lang):
    assert author_of(make_post(author_name_sr="", author_name_en=""), lang) is None


def test_row_with_both_author_and_guest_name_shows_the_registered_author_only():
    # A row that bypasses the model check (AC-17) still shows one author, the registered one.
    post = make_post(author=make_member())
    Post.objects.filter(pk=post.pk).update(author_name_sr="Бранко Миловановић")
    assert author_of(post).label == "Петар Петровић (члан друштва)"


# --- AC-17 on a saved row -----------------------------------------------------------------------


def test_full_clean_with_a_saved_author_and_a_guest_name_is_rejected():
    from django.core.exceptions import ValidationError

    post = make_post(author=make_member())
    post.author_name_sr = "Бранко Миловановић"
    with pytest.raises(ValidationError) as caught:
        post.full_clean()
    codes = [e.code for errs in caught.value.error_dict.values() for e in errs]
    assert "author_conflict" in codes


# --- AC-22: deleting the user -------------------------------------------------------------------


def test_deleting_the_author_keeps_the_post_and_clears_the_link():
    member = make_member()
    post = make_post(slug="clanak", author=member)
    member.delete()
    post.refresh_from_db()
    assert post.author_id is None
    assert Post.objects.filter(pk=post.pk).exists()
    assert not UserProfile.objects.exists()
    assert author_of(post) is None


def test_deleting_the_author_removes_the_name_from_the_public_page(client):
    from tests.html_helpers import parse

    member = make_member()
    make_post(slug="clanak", author=member)
    member.delete()
    response = client.get("/sr/blog/clanak/")
    assert response.status_code == 200
    assert parse(response.content.decode()).find_all("post-author") == []


def test_blog_posts_is_the_reverse_name_of_the_author_link():
    member = make_member()
    post = make_post(author=member)
    assert list(member.blog_posts.all()) == [post]


# --- AC-23: create_volunteer --------------------------------------------------------------------


def run(*args: str):
    out = StringIO()
    call_command("create_volunteer", *args, stdout=out, stderr=StringIO())
    return out.getvalue()


def test_create_volunteer_with_name_and_role_flags_fills_user_and_profile(tmp_path):
    run(
        "petar", "--group", "editor", "--password-file", str(tmp_path / "v.txt"),
        "--first-name", "Петар", "--last-name", "Петровић",
        "--role-sr", "члан друштва", "--role-en", "society member",
    )  # fmt: skip
    user = get_user_model().objects.get(username="petar")
    assert (user.first_name, user.last_name) == ("Петар", "Петровић")
    assert (user.profile.role_sr, user.profile.role_en) == ("члан друштва", "society member")
    assert user.is_staff and not user.is_superuser


def test_create_volunteer_second_run_with_another_role_updates_the_profile(tmp_path):
    path = str(tmp_path / "v.txt")
    base = ("petar", "--group", "editor", "--password-file", path)
    run(*base, "--first-name", "Петар", "--last-name", "Петровић", "--role-sr", "члан друштва")
    run(*base, "--role-sr", "асистент", "--role-en", "assistant")
    user = get_user_model().objects.get(username="petar")
    assert UserProfile.objects.filter(user=user).count() == 1
    assert (user.profile.role_sr, user.profile.role_en) == ("асистент", "assistant")
    assert (user.first_name, user.last_name) == ("Петар", "Петровић")


def test_create_volunteer_without_the_new_flags_does_not_create_a_profile(tmp_path):
    run("ana", "--group", "editor", "--password-file", str(tmp_path / "v.txt"))
    user = get_user_model().objects.get(username="ana")
    assert (user.first_name, user.last_name) == ("", "")
    assert not UserProfile.objects.filter(user=user).exists()
