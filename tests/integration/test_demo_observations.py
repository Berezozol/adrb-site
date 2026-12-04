"""The demo observation post `content/demo/observations.json` (stage R4: AC-43)."""

from datetime import date
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.blog.models import Post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def load(*args: str) -> str:
    out = StringIO()
    call_command("load_content", *args, "--demo", stdout=out)
    return out.getvalue()


@pytest.fixture
def main_loaded():
    call_command("load_content", stdout=StringIO())


def test_demo_observations_loads_one_example_post_with_a_night_and_no_photos_or_author(
    main_loaded,
):
    assert load("observations").splitlines() == ["observations: 1 objects loaded"]
    post = Post.objects.get(slug__startswith="primer-posmatranje")
    assert "(пример)" in post.title_sr and "(example)" in post.title_en
    assert post.observed_night == date(2026, 11, 28)
    assert post.status == "published" and post.kind == "blog"
    assert post.observation_photos.count() == 0
    assert post.author_id is None and post.author_name_sr == ""
    assert not post.cover
    post.full_clean()


def test_demo_observations_second_run_raises_a_conflict_and_changes_nothing(main_loaded):
    load("observations")
    before = Post.objects.count()
    with pytest.raises(CommandError):
        load("observations")
    assert Post.objects.count() == before


def test_demo_without_names_loads_the_observation_post_too(main_loaded):
    lines = load().splitlines()
    assert lines[-1] == "observations: 1 objects loaded"
    assert Post.objects.filter(observed_night__isnull=False, pk__gte=101).count() == 1


def test_demo_observation_post_is_visible_in_the_observation_filter(client, freeze_observation_now):
    call_command("load_content", stdout=StringIO())
    load("observations")
    response = client.get("/sr/blog/posmatranja/")
    assert response.status_code == 200
    assert "(пример)" in response.content.decode()
