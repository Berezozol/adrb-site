"""What each volunteer group can open in the admin (stage R2, AC-4, AC-5).

The users are staff members, not superusers: only the permissions of their group count.
"""

import pytest
from django.contrib.auth.models import Group

from tests.group_helpers import BOARD_GROUP, EDITOR_GROUP

pytestmark = [pytest.mark.views, pytest.mark.django_db]

EDITOR_OPEN = [
    "/admin/events/event/add/",
    "/admin/blog/post/add/",
    "/admin/blog/tag/add/",
]
EDITOR_CLOSED = [
    "/admin/society/priceitem/",
    "/admin/core/sitesettings/",
    "/admin/auth/user/",
]
BOARD_ONLY = [
    "/admin/society/priceitem/",
    "/admin/society/openinghours/",
    "/admin/society/meeting/",
    "/admin/society/telescope/",
    "/admin/society/person/",
    "/admin/core/sitesettings/",
]


def _staff_in(group_name: str, django_user_model, username: str):
    user = django_user_model.objects.create_user(
        username, f"{username}@adrb.test", "pw-for-tests-only", is_staff=True
    )
    user.groups.add(Group.objects.get(name=group_name))
    assert user.is_staff and not user.is_superuser
    return user


@pytest.fixture
def editor_client(client, django_user_model):
    client.force_login(_staff_in(EDITOR_GROUP, django_user_model, "editor"))
    return client


@pytest.fixture
def board_client(client, django_user_model):
    client.force_login(_staff_in(BOARD_GROUP, django_user_model, "board"))
    return client


def _status(client, url: str) -> int:
    return client.get(url).status_code


def _assert_opens_in_place(client, url: str) -> None:
    """The section itself answers 200: no detour through the login form."""
    response = client.get(url, follow=True)
    assert response.status_code == 200
    final = response.request["PATH_INFO"]
    assert not final.startswith("/admin/login/"), (url, response.redirect_chain)
    if url == "/admin/core/sitesettings/":
        # The list redirects to the only record's change form, and nowhere else.
        assert len(response.redirect_chain) == 1, response.redirect_chain
        assert final.startswith("/admin/core/sitesettings/")
    else:
        assert response.redirect_chain == []
        assert final == url


@pytest.mark.parametrize("url", EDITOR_OPEN)
def test_editor_group_opens_event_and_blog_forms(editor_client, url):
    _assert_opens_in_place(editor_client, url)


@pytest.mark.parametrize("url", EDITOR_CLOSED)
def test_editor_group_gets_403_for_prices_site_settings_and_users(editor_client, url):
    assert _status(editor_client, url) == 403


@pytest.mark.parametrize("url", BOARD_ONLY[:-1])
def test_editor_group_gets_403_for_every_society_section(editor_client, url):
    assert _status(editor_client, url) == 403


@pytest.mark.parametrize("url", EDITOR_OPEN + BOARD_ONLY)
def test_board_group_opens_everything_of_the_editor_plus_society_and_settings(board_client, url):
    _assert_opens_in_place(board_client, url)


@pytest.mark.parametrize("url", ["/admin/auth/user/", "/admin/auth/group/"])
def test_board_group_gets_403_for_users_and_groups(board_client, url):
    assert _status(board_client, url) == 403


def test_editor_admin_index_lists_events_and_blog_but_not_prices_or_users(editor_client):
    html = editor_client.get("/admin/").content.decode()
    assert "/admin/events/event/" in html
    assert "/admin/blog/post/" in html
    assert "/admin/society/priceitem/" not in html
    assert "/admin/auth/user/" not in html


def test_board_admin_index_lists_prices_but_not_users(board_client):
    html = board_client.get("/admin/").content.decode()
    assert "/admin/society/priceitem/" in html
    assert "/admin/society/openinghours/" in html
    assert "/admin/auth/user/" not in html
