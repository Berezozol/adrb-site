"""AC-25, AC-27 (ADR 0015): the admin breaks no rule of its Content-Security-Policy.

The collector of ``conftest.COLLECTOR`` records ``securitypolicyviolation`` events of every
document (the frames of related-object modals included) from its first script. The violation
tests read the step from the response header and stay empty in either one (Report-Only reports
``disposition == "report"``, blocking ``"enforce"``); ``test_policy_is_enforced`` (AC-27) is
unconditional: step B is accepted, so a fallback to Report-Only fails it.
"""

import json
from datetime import datetime, timedelta

import pytest
from conftest import COLLECTOR, png_bytes
from playwright.sync_api import Page, expect

from pages.admin_pages import (
    AdminLoginPage,
    EventChangeForm,
    PostChangeForm,
    use_admin_theme,
)

ENFORCE_HEADER = "content-security-policy"
REPORT_HEADER = "content-security-policy-report-only"

THEMES = ["light", "dark"]
LANGUAGES = ["sr", "en"]

pytestmark = [
    pytest.mark.parametrize("theme", THEMES),
    pytest.mark.parametrize("admin_language", LANGUAGES, indirect=True),
]

LIST_AND_ADD_PAGES = {
    "index": "admin:index",
    "event-list": "admin:events_event_changelist",
    "post-list": "admin:blog_post_changelist",
    "person-list": "admin:society_person_changelist",
    "user-list": "admin:auth_user_changelist",
    "event-add": "admin:events_event_add",
    "post-add": "admin:blog_post_add",
    "person-add": "admin:society_person_add",
}


def _collected(page: Page) -> list[dict]:
    """Violations recorded so far by the current document and by every frame inside it."""
    found: list[dict] = []
    for frame in page.frames:
        try:
            found += frame.evaluate("window.__cspViolations || []")
        except Exception:  # noqa: S112 - a frame mid-navigation has no document yet
            continue
    return found


def assert_no_csp_violations(page: Page, where: str) -> None:
    violations = _collected(page)
    assert violations == [], f"{len(violations)} CSP violation(s) on {where}:\n" + "\n".join(
        f"  [{v['disposition']}] {v['violatedDirective']} blocked={v['blockedURI']!r} "
        f"at {v['sourceFile']}:{v['lineNumber']}"
        for v in violations
    )


def _policy_mode(headers: dict[str, str]) -> str | None:
    """``enforce`` | ``report`` | ``None`` for the headers of an admin response (lower-case)."""
    if ENFORCE_HEADER in headers:
        return "enforce"
    if REPORT_HEADER in headers:
        return "report"
    return None


@pytest.fixture
def csp_mode(page, theme, volunteer) -> str:
    """Install the collector, choose the theme, sign in as a volunteer; return the policy mode.

    Signing in goes through the form, so the login page itself is checked too. The mode is
    ``enforce`` or ``report``, read from the header of the login page.
    """
    page.add_init_script(COLLECTOR)
    use_admin_theme(page, theme)
    login = AdminLoginPage(page)
    response = page.goto("/admin/login/")
    assert response is not None
    mode = _policy_mode(response.headers)
    assert mode is not None, f"/admin/login/ has no CSP header: {sorted(response.headers)}"
    expect(login.form).to_be_visible()
    assert_no_csp_violations(page, "/admin/login/")
    login.submit(*volunteer)
    page.wait_for_url("**/admin/")
    return mode


@pytest.fixture
def csp_page(page, csp_mode) -> Page:
    """The signed-in page of ``csp_mode`` (the collector is already installed)."""
    return page


def _open(page: Page, url_name: str, mode: str, *args: object) -> None:
    from django.urls import reverse

    response = page.goto(reverse(url_name, args=args))
    assert response is not None and response.ok, (url_name, response and response.status)
    assert _policy_mode(response.headers) == mode, f"{url_name}: the policy header changed"
    expect(page.get_by_role("heading", level=1)).to_be_visible()


@pytest.mark.parametrize("name", LIST_AND_ADD_PAGES)
def test_admin_page_breaks_no_csp_rule(csp_page, csp_mode, name):
    _open(csp_page, LIST_AND_ADD_PAGES[name], csp_mode)
    assert_no_csp_violations(csp_page, f"{csp_page.url}")


# Admins outside ``TranslatedModelAdmin``: plain Unfold ``ModelAdmin`` classes, the stock-based
# user/group admins and the read-only sources. Lists and add forms (only where add is allowed).
PLAIN_ADMIN_PAGES = {
    "source-status-list": "admin:core_sourcestatus_changelist",
    "group-list": "admin:auth_group_changelist",
    "group-add": "admin:auth_group_add",
    "mars-photo-list": "admin:mars_marsphoto_changelist",
    "forecast-snapshot-list": "admin:sky_forecastsnapshot_changelist",
    "sky-tonight-list": "admin:sky_skytonight_changelist",
    "forecast-record-list": "admin:sky_forecastrecord_changelist",
    "site-settings": "admin:core_sitesettings_changelist",  # redirects to the change form
}


@pytest.mark.parametrize("name", PLAIN_ADMIN_PAGES)
def test_plain_admin_page_breaks_no_csp_rule(csp_page, csp_mode, name):
    _open(csp_page, PLAIN_ADMIN_PAGES[name], csp_mode)
    assert_no_csp_violations(csp_page, f"{csp_page.url}")


def _detail_targets() -> dict[str, tuple[str, object]]:
    """``name -> (url name, object)`` of rows the data fixtures created; add is impossible here."""
    from django.contrib.auth.models import Group

    from apps.core.models import SourceStatus
    from apps.mars.models import MarsPhoto
    from apps.sky.models import ForecastSnapshot, SkyTonight

    return {
        "source-status": ("admin:core_sourcestatus_change", SourceStatus.objects.first()),
        "mars-photo": ("admin:mars_marsphoto_change", MarsPhoto.objects.first()),
        "forecast-snapshot": (
            "admin:sky_forecastsnapshot_change",
            ForecastSnapshot.objects.first(),
        ),
        "sky-tonight": ("admin:sky_skytonight_change", SkyTonight.objects.first()),
        "group": ("admin:auth_group_change", Group.objects.first()),
    }


@pytest.mark.parametrize(
    "name", ["source-status", "mars-photo", "forecast-snapshot", "sky-tonight", "group"]
)
def test_plain_admin_rows_break_no_csp_rule(
    csp_page, csp_mode, forecast_stale, mars_fresh, sky_nights, name
):
    """Lists with rows and the detail page of each (read-only ones are view pages, not forms)."""
    url_name, row = _detail_targets()[name]
    assert row is not None, f"the data fixtures created no row for {name}"
    list_name = url_name.removesuffix("_change") + "_changelist"
    _open(csp_page, list_name, csp_mode)
    assert_no_csp_violations(csp_page, f"{csp_page.url} with rows")
    _open(csp_page, url_name, csp_mode, row.pk)
    assert_no_csp_violations(csp_page, f"{csp_page.url}")


def test_mars_photo_form_saves_without_csp_violation(csp_page, csp_mode, mars_fresh):
    """MarsPhoto allows change (hiding a frame): save the form."""
    from apps.mars.models import MarsPhoto

    photo = MarsPhoto.objects.filter(is_hidden=False).first()
    assert photo is not None
    _open(csp_page, "admin:mars_marsphoto_change", csp_mode, photo.pk)
    assert_no_csp_violations(csp_page, "the Mars photo change form")
    csp_page.locator("[name='_save']").click()
    csp_page.wait_for_url("**/admin/mars/marsphoto/")
    assert_no_csp_violations(csp_page, "the Mars photo list after saving")


def test_delete_confirmation_breaks_no_csp_rule(csp_page, csp_mode):
    """``delete_confirmation`` on a throwaway group; confirm, and the list shows no violation."""
    from django.contrib.auth.models import Group

    group = Group.objects.create(name="Throwaway e2e group")
    _open(csp_page, "admin:auth_group_delete", csp_mode, group.pk)
    assert_no_csp_violations(csp_page, "the delete confirmation page")
    csp_page.locator("form button[type=submit], form input[type=submit]").last.click()
    csp_page.wait_for_url("**/admin/auth/group/")
    assert not Group.objects.filter(pk=group.pk).exists()
    assert_no_csp_violations(csp_page, "the group list after deleting")


def test_command_panel_breaks_no_csp_rule(csp_page, csp_mode):
    """Ctrl+K opens Unfold's command panel (Alpine, htmx); a search swaps results in."""
    _open(csp_page, "admin:index", csp_mode)
    csp_page.keyboard.press("Control+k")
    search = csp_page.locator("#search-input-command")
    expect(search).to_be_visible()
    search.press_sequentially("Event")
    expect(csp_page.locator("#command-results-list")).to_be_visible()
    assert_no_csp_violations(csp_page, "the command panel")


def test_event_editor_breaks_no_csp_rule(csp_page, theme):
    """Add an event with text in the editor of both language tabs, save, edit, save again."""
    from apps.events.models import Event

    start = datetime(2027, 3, 5, 19, 0)
    form = EventChangeForm(csp_page).open_add()
    form.fill_event(
        title_sr="Предавање CSP",
        title_en="CSP lecture",
        start=start,
        end=start + timedelta(hours=2),
        description_sr="Опис на српском",
    )
    form.fill_rich_text("description", "en", "Description in English", bold="bold")
    assert_no_csp_violations(csp_page, "the event add form")
    form.save()
    assert_no_csp_violations(csp_page, "the event list after saving")

    event = Event.objects.get(title_sr="Предавање CSP")
    form.open_change(event.pk)
    form.fill_rich_text("description", "sr", " и још једна реченица")
    form.fill_rich_text("description", "en", " and one more sentence")
    assert_no_csp_violations(csp_page, "the event change form")
    form.save()
    assert_no_csp_violations(csp_page, "the event list after the second save")


def test_post_editor_breaks_no_csp_rule(csp_page):
    """Add a post with a bold phrase in both tabs, save, open its change form, save again."""
    from apps.blog.models import Post

    form = PostChangeForm(csp_page).open_add()
    form.fill_post(
        title_sr="Вест CSP",
        title_en="CSP news",
        body_sr="Тело вести ",
        bold_sr="подебљано",
    )
    form.fill_rich_text("body", "en", "News body in English")
    assert_no_csp_violations(csp_page, "the post add form")
    form.save()
    assert_no_csp_violations(csp_page, "the post list after saving")

    post = Post.objects.get(title_sr="Вест CSP")
    form.open_change(post.pk)
    form.fill_rich_text("body", "sr", " и наставак")
    assert_no_csp_violations(csp_page, "the post change form")
    form.save()
    assert_no_csp_violations(csp_page, "the post list after the second save")


def test_person_photo_upload_breaks_no_csp_rule(csp_page):
    from pages.admin_pages import AdminChangeForm

    form = AdminChangeForm(csp_page, "society", "person").open_add()
    form.fill_translated("name", "sr", "Милутин Миланковић")
    form.fill_translated("name", "en", "Milutin Milankovic")
    form.select("role", "founder")
    form.field("photo").set_input_files(
        {"name": "portrait.png", "mimeType": "image/png", "buffer": png_bytes()}
    )
    form.fill("photo_credit", "Jane Doe")  # a photo needs an author (demo content spec, AC-2)
    assert_no_csp_violations(csp_page, "the person add form with a photo chosen")
    form.save()
    assert_no_csp_violations(csp_page, "the person list after saving")


def test_related_object_modal_breaks_no_csp_rule(csp_page):
    """The post form's author link opens the user form in a modal ``<iframe>``; close it."""
    form = PostChangeForm(csp_page).open_add()
    wrapper = csp_page.locator("[data-id='related-widget-wrapper-author']")
    wrapper.get_by_text("more_vert").click()  # Unfold keeps the related-object links in a menu
    csp_page.locator("#add_id_author").click()
    frame = csp_page.locator("iframe").first
    expect(frame).to_be_visible()
    inner = frame.content_frame
    expect(inner.locator("[name='_save']").first).to_be_visible()
    assert_no_csp_violations(csp_page, "the related-object modal")
    csp_page.keyboard.press("Escape")
    expect(frame).to_be_hidden()
    expect(form.save_button).to_be_visible()
    assert_no_csp_violations(csp_page, "the post add form after closing the modal")


def test_related_object_modal_save_breaks_no_csp_rule(csp_page, new_user_password):
    """Create a user in the modal: ``popup_response`` closes the frame and fills the select."""
    from django.contrib.auth import get_user_model

    form = PostChangeForm(csp_page).open_add()
    wrapper = csp_page.locator("[data-id='related-widget-wrapper-author']")
    wrapper.get_by_text("more_vert").click()
    csp_page.locator("#add_id_author").click()
    frame = csp_page.locator("iframe").first
    expect(frame).to_be_visible()
    inner = frame.content_frame
    expect(inner.locator("[name='_save']").first).to_be_visible()
    inner.locator("#id_username").fill("modal-author")
    inner.locator("#id_password1").fill(new_user_password)
    inner.locator("#id_password2").fill(new_user_password)
    inner.locator("[name='_save']").first.click()
    expect(frame).to_be_hidden()
    assert get_user_model().objects.filter(username="modal-author").exists()
    expect(form.field("author").locator("option", has_text="modal-author")).to_have_count(1)
    assert_no_csp_violations(csp_page, "the related-object modal after saving (popup_response)")


@pytest.fixture
def blocked_inline_script(csp_page):
    """Inserts an inline ``<script>`` without a nonce and returns the page."""

    def insert() -> None:
        csp_page.evaluate(
            "() => { const s = document.createElement('script');"
            " s.textContent = 'window.__injected = true'; document.head.appendChild(s); }"
        )

    return insert


def test_collector_sees_a_violation(csp_page, csp_mode, blocked_inline_script):
    """Canary: an inline script without a nonce is reported, so an empty list means something."""
    _open(csp_page, "admin:index", csp_mode)
    blocked_inline_script()
    csp_page.wait_for_function("window.__cspViolations.length > 0")
    violations = _collected(csp_page)
    assert len(violations) == 1, json.dumps(violations)
    assert violations[0]["violatedDirective"].startswith("script-src")
    assert violations[0]["disposition"] == ("enforce" if csp_mode == "enforce" else "report")
    injected = csp_page.evaluate("window.__injected === true")
    assert injected is (csp_mode == "report")


def test_policy_is_enforced(csp_page, csp_mode):
    """AC-27 (step B): the admin sends ``Content-Security-Policy`` and no Report-Only header.

    Unconditional: falling back to Report-Only fails here instead of being skipped.
    """
    assert csp_mode == "enforce", "the admin policy is not blocking (ADR 0015, step B)"
    response = csp_page.goto("/admin/")
    assert response is not None
    assert REPORT_HEADER not in response.headers
    assert "nonce-" in response.headers[ENFORCE_HEADER]
