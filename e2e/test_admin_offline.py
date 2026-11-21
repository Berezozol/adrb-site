"""The admin must not load third-party scripts; translation tabs work with local assets only."""

from urllib.parse import urlparse

from playwright.sync_api import expect

from pages.admin_pages import AdminChangeForm, AdminLoginPage, EventChangeForm, PostChangeForm

LOCAL_SCHEMES = ("data", "blob", "about")


def _track_external_requests(page, base_url: str) -> list[str]:
    host = urlparse(base_url).netloc
    external: list[str] = []

    def on_request(request) -> None:
        parsed = urlparse(request.url)
        if parsed.scheme not in LOCAL_SCHEMES and parsed.netloc != host:
            external.append(request.url)

    page.on("request", on_request)
    return external


def _assert_no_external_scripts(page, base_url: str) -> None:
    host = urlparse(base_url).netloc
    sources = page.eval_on_selector_all("script[src]", "els => els.map(e => e.src)")
    foreign = [src for src in sources if urlparse(src).netloc != host]
    assert not foreign, f"external <script src> in the admin: {foreign}"


def test_admin_forms_use_no_external_hosts(page, volunteer, base_url):
    external = _track_external_requests(page, base_url)
    AdminLoginPage(page).log_in(*volunteer)

    person_form = AdminChangeForm(page, "society", "person").open_add()
    _assert_no_external_scripts(page, base_url)
    person_form.fill_translated("name", "sr", "Тест Особа")
    person_form.fill_translated("name", "en", "Test Person")
    expect(person_form.field("name_en")).to_have_value("Test Person")

    from apps.society.models import OpeningHours

    hours = OpeningHours.objects.create(venue="observatory", weekdays=[5], opens_at="20:00")
    hours_form = AdminChangeForm(page, "society", "openinghours").open_change(hours.pk)
    _assert_no_external_scripts(page, base_url)
    hours_form.fill_translated("note", "en", "Check by phone")
    expect(hours_form.field("note_en")).to_be_visible()

    assert not external, f"requests to external hosts: {external}"


def test_event_and_post_forms_use_no_external_hosts_and_the_editor_works(page, volunteer, base_url):
    external = _track_external_requests(page, base_url)
    AdminLoginPage(page).log_in(*volunteer)

    event_form = EventChangeForm(page).open_add()
    _assert_no_external_scripts(page, base_url)
    event_form.fill_rich_text("description", "sr", "Опис на српском")
    event_form.fill_rich_text("description", "en", "Description in English")
    expect(event_form.rich_text_editor("description", "sr")).to_contain_text("Опис на српском")

    post_form = PostChangeForm(page).open_add()
    _assert_no_external_scripts(page, base_url)
    post_form.fill_post(
        title_sr="Вест",
        title_en="News item",
        body_sr="Обичан ",
        bold_sr="подебљан",
    )
    post_form.fill_rich_text("body", "en", "English body")
    post_form.save()

    from apps.blog.models import Post

    post = Post.objects.get(title_sr="Вест")
    assert "<strong>подебљан</strong>" in post.body_sr
    assert "English body" in post.body_en
    assert "<strong>" not in post.body_en
    assert not external, f"requests to external hosts: {external}"
