"""Stage R4: posts about an observing night (AC-44 .. AC-46).

AC-44: an editor writes the post in the admin; the site shows the photos with their credit,
       the card of the night, the author, the blog filter and the link from the sky page.
AC-45: every state of the night card in both themes and both widths: axe, no horizontal scroll,
       touch targets, no request leaves the live server.
AC-46: the verdict of the card is told apart without colour (icon and text).

Rows of the card come from the ORM (``observation_posts``); the photos of the first test are
uploaded through the admin form. Expected texts are the Serbian and English catalogs of the site.
"""

import re
from urllib.parse import urlsplit

import pytest
from conftest import (
    OBSERVATION_EDITOR_FIRST_NAME,
    OBSERVATION_EDITOR_LAST_NAME,
    OBSERVATION_EDITOR_ROLE_EN,
    OBSERVATION_EDITOR_ROLE_SR,
    png_bytes,
    serve_observation_photos,
)
from design_checks import JS_SMALL_TARGETS
from playwright.sync_api import expect
from scenario_data import observations as obs
from scenario_data.sky import VISIBLE_ORDER, event_moment, time_label

from pages.admin_pages import (
    ADMIN_SIDEBAR_MIN_WIDTH,
    AdminLoginPage,
    AdminShell,
    PostChangeForm,
)
from pages.blog_pages import BlogObservationsPage, ObservationPostPage
from pages.sky_pages import SkyPage

MOBILE = {"width": 360, "height": 740}
DESKTOP = {"width": 1280, "height": 900}
TAP_TARGET = 44
LANGS = ["sr", "sr-latn", "en"]
AUTHOR_SR = f"{OBSERVATION_EDITOR_FIRST_NAME} {OBSERVATION_EDITOR_LAST_NAME}"
AUTHOR_WITH_ROLE_SR = f"{AUTHOR_SR} ({OBSERVATION_EDITOR_ROLE_SR})"
POSTS_LINK = "Записи"
TITLE_SR = "Посматрање Сатурна са Калемегдана"
TITLE_EN = "Watching Saturn from Kalemegdan"
PHOTO_ONE = {"alt": "Сатурн кроз рефрактор", "credit": "Марко Илић", "caption": "Сатурн у 21 час"}
PHOTO_TWO = {"alt": "Скуп посматрача", "credit": "Јелена Костић"}


def squash(text: str) -> str:
    """Collapse every kind of whitespace (the site uses no-break spaces in dates and units)."""
    return re.sub(r"\s+", " ", text).strip()


def photo_payload(name: str) -> dict:
    return {"name": name, "mimeType": "image/png", "buffer": png_bytes((640, 480))}


# --- AC-44: the editor writes the post, the site shows it ---------------------------------------


def test_editor_publishes_an_observing_post_with_two_photos(page, urednik, society_content):
    from scenario_data.sky import make_night

    from apps.blog.models import Post
    from apps.sky.models import SkyTonight

    serve_observation_photos(page)
    make_night(obs.NIGHT_NO_GO)
    page.set_viewport_size({"width": ADMIN_SIDEBAR_MIN_WIDTH + 64, "height": 1100})
    AdminLoginPage(page).log_in(*urednik)
    shell = AdminShell(page)
    shell.open_menu_item(POSTS_LINK)
    shell.click_add()

    form = PostChangeForm(page)
    form.fill_post(
        title_sr=TITLE_SR,
        title_en=TITLE_EN,
        body_sr="Сатурн се лепо видео и поред Месеца.",
        kind="blog",
    )
    # The author is the account of the editor by default (spec 6.5).
    expect(form.field("author").locator("option:checked")).to_have_text(AUTHOR_SR)
    form.fill_observing_night(obs.NIGHT_NO_GO)
    form.fill_photo(
        0,
        image=photo_payload("saturn.png"),
        alt_sr=PHOTO_ONE["alt"],
        caption_sr=PHOTO_ONE["caption"],
        credit_sr=PHOTO_ONE["credit"],
    )
    form.add_photo_form()
    form.fill_photo(
        1, image=photo_payload("group.png"), alt_sr=PHOTO_TWO["alt"], credit_sr=PHOTO_TWO["credit"]
    )
    form.save()

    post = Post.objects.get(title_sr=TITLE_SR)
    assert post.observed_night == obs.NIGHT_NO_GO
    assert post.observation_photos.count() == 2
    assert SkyTonight.objects.filter(date=obs.NIGHT_NO_GO).exists()

    # The post: the night, two photos in the order of the form with the credit, the author.
    detail = ObservationPostPage(page, post.slug).open("sr")
    expect(detail.heading).to_have_text(TITLE_SR)
    expect(detail.observed_night).to_contain_text("28. новембар 2026.")
    expect(detail.observed_night.locator("time")).to_have_attribute("datetime", "2026-11-28")
    expect(detail.author).to_have_text(re.compile(re.escape(AUTHOR_WITH_ROLE_SR)))
    expect(detail.photos).to_have_count(2)
    first, second = detail.photo(0), detail.photo(1)
    expect(first.get_by_role("img")).to_have_attribute("alt", PHOTO_ONE["alt"])
    expect(first.get_by_test_id("observation-photo-caption")).to_have_text(PHOTO_ONE["caption"])
    expect(first.get_by_test_id("observation-photo-credit")).to_have_text(
        f"Фото: {PHOTO_ONE['credit']}"
    )
    expect(second.get_by_role("img")).to_have_attribute("alt", PHOTO_TWO["alt"])
    expect(second.get_by_test_id("observation-photo-caption")).to_have_count(0)
    expect(second.get_by_test_id("observation-photo-credit")).to_have_text(
        f"Фото: {PHOTO_TWO['credit']}"
    )
    for photo in (first, second):
        expect(photo.get_by_role("img")).to_have_attribute("width", re.compile(r"^\d+$"))
        expect(photo.get_by_role("img")).to_have_attribute("height", re.compile(r"^\d+$"))
    # The night card: the calculated sky of that night; no forecast was saved for it.
    expect(detail.night).to_be_visible()
    expect(detail.sky).to_have_attribute("data-state", "available")
    expect(detail.forecast).to_have_attribute("data-state", "missing")
    expect(detail.sky_link).to_have_attribute("href", "/sr/nebo/?datum=2026-11-28")

    # The filter of the blog lists it.
    observations = BlogObservationsPage(page).open("sr")
    expect(observations.cards.filter(has_text=TITLE_SR)).to_have_count(1)
    expect(
        observations.cards.filter(has_text=TITLE_SR).get_by_test_id("post-card-author")
    ).to_have_text(AUTHOR_WITH_ROLE_SR)

    # And the sky page of that night links back to it.
    SkyPage(page).open_night("sr", obs.NIGHT_NO_GO)
    link = page.get_by_test_id("sky-observations").get_by_test_id("sky-observation-link")
    expect(link).to_have_count(1)
    expect(link).to_contain_text(TITLE_SR)
    with page.expect_navigation():
        link.click()
    assert urlsplit(page.url).path == f"/sr/blog/{post.slug}/"
    expect(detail.root).to_be_visible()


# --- AC-30 .. AC-37 seen by a visitor: the states of the night card -----------------------------


def test_card_with_sky_and_a_final_forecast(page, observation_posts):
    detail = ObservationPostPage(page, observation_posts["no_go"]).open("sr")
    expect(detail.author).to_have_text(re.compile(re.escape(AUTHOR_WITH_ROLE_SR)))
    expect(detail.photos).to_have_count(2)

    # Order of the blocks (AC-28): body, gallery, night card, tags are siblings in this order.
    order = page.locator("article").evaluate(
        """(article) => ['post-body', 'observation-gallery', 'observation-night']
            .map((id) => [...article.querySelectorAll('*')]
              .indexOf(article.querySelector(`[data-testid=${id}]`)))"""
    )
    assert order == sorted(order) and -1 not in order, order

    expect(detail.sky).to_have_attribute("data-state", "available")
    night = obs.NIGHT_NO_GO
    expect(detail.sky_events).to_have_count(4)
    for kind in ("sunset", "astronomical_dusk", "astronomical_dawn", "sunrise"):
        row = detail.sky_events.and_(page.locator(f'[data-kind="{kind}"]'))
        expect(row).to_have_count(1)
        expect(row).to_contain_text(time_label(event_moment(night, kind)))
    expect(detail.moon).to_have_attribute("data-phase", "waxing_gibbous")
    expect(detail.moon).to_contain_text("Растући Месец")
    expect(detail.moon).to_contain_text("78")
    bodies = detail.planets.evaluate_all("nodes => nodes.map(n => n.dataset.body)")
    assert bodies == VISIBLE_ORDER
    expect(detail.planets_none).to_have_count(0)
    expect(detail.sky_source.get_by_role("link")).to_have_attribute(
        "href", "https://rhodesmill.org/skyfield/"
    )
    expect(detail.sky_link).to_have_attribute("href", "/sr/nebo/?datum=2026-11-28")

    expect(detail.forecast).to_have_attribute("data-state", "available")
    expect(detail.forecast).to_have_attribute("data-final", "true")
    expect(detail.badge).to_have_class(re.compile(r"verdict-no\b"))
    expect(detail.badge).to_contain_text("Не посматрамо")
    assert detail.badge_icon() == "#i-no"
    reason = detail.reasons
    expect(reason).to_have_count(1)
    expect(reason).to_have_attribute("data-code", "cloudy")
    assert squash(reason.inner_text()) == "Облачно: 85% неба (Open-Meteo)."
    assert squash(detail.forecast_window.inner_text()) == "Прогноза за 18:00–21:00"
    assert squash(detail.forecast_computed.inner_text()) == (
        "Последња прогноза пре посматрања: 28. новембар у 17:40"
    )
    expect(detail.forecast_sources).to_have_count(2)
    expect(detail.moon_note).to_have_attribute("data-code", "moon_bright")
    expect(detail.moon_note).to_contain_text("78")


def test_card_with_a_forecast_that_may_still_change(page, observation_posts):
    window = obs.not_final_window()
    detail = ObservationPostPage(page, observation_posts["not_final"]).open("sr")
    expect(detail.forecast).to_have_attribute("data-state", "available")
    expect(detail.forecast).to_have_attribute("data-final", "false")
    assert squash(detail.forecast_computed.inner_text()) == (
        f"Прогноза се може променити до почетка посматрања у {window.start_label}."
    )
    assert squash(detail.forecast_window.inner_text()) == (
        f"Прогноза за {window.start_label}–{window.end_label}"
    )
    expect(detail.sky).to_have_attribute("data-state", "missing")
    expect(detail.sky_message).to_have_text("Небо ове ноћи још није израчунато.")
    expect(detail.sky_link).to_have_count(1)


def test_card_for_a_night_before_the_calculated_range(page, observation_posts):
    detail = ObservationPostPage(page, observation_posts["out_of_range"]).open("sr")
    expect(detail.sky).to_have_attribute("data-state", "out_of_range")
    expect(detail.sky_message).to_have_text(
        "Небо се рачуна за ноћи у периоду 1. јануар 2025 – 30. децембар 2050."
    )
    expect(detail.sky_link).to_have_count(0)
    expect(detail.sky_events).to_have_count(0)


def test_card_for_a_night_without_public_observing(page, observation_posts):
    detail = ObservationPostPage(page, observation_posts["thursday"]).open("sr")
    expect(detail.forecast).to_have_attribute("data-state", "not_observing_day")
    expect(detail.badge).to_have_class(re.compile(r"verdict-neutral\b"))
    expect(detail.badge).to_contain_text("Нема јавног посматрања")
    expect(detail.forecast_message).to_have_text(
        "До 7. децембра 2026. прогноза се чувала само за петак и суботу, "
        "када је опсерваторија отворена."
    )
    expect(detail.forecast_sources).to_have_count(0)


def test_card_for_an_observing_day_whose_forecast_was_not_saved(page, observation_posts):
    detail = ObservationPostPage(page, observation_posts["unsaved"]).open("sr")
    expect(detail.forecast).to_have_attribute("data-state", "missing")
    expect(detail.badge).to_have_count(0)
    expect(detail.forecast_message).to_have_text("Прогноза за ову ноћ није сачувана.")


def test_post_without_an_observing_night_has_no_card(page, observation_posts):
    """AC-29 on the site: an ordinary post shows neither the night, the gallery nor the card."""
    from conftest import make_observation_post

    post = make_observation_post("e2e-obicna-vest", None)
    detail = ObservationPostPage(page, post.slug).open("sr")
    for locator in (detail.night, detail.gallery, detail.observed_night, detail.sky):
        expect(locator).to_have_count(0)


# --- the filter of the blog and the link from the sky page --------------------------------------


def test_blog_filter_lists_observing_posts_newest_night_first(page, observation_posts):
    observations = BlogObservationsPage(page).open("sr")
    expect(observations.filter_observations).to_have_attribute("aria-current", "page")
    expect(observations.filter_all).not_to_have_attribute("aria-current", "page")
    expect(observations.cards).to_have_count(len(observation_posts))
    nights = observations.cards.get_by_test_id("post-card-observed-night").evaluate_all(
        "nodes => nodes.map(n => n.querySelector('time')?.getAttribute('datetime') ?? '')"
    )
    assert nights == sorted(nights, reverse=True), nights

    observations.filter_all.click()
    page.wait_for_url(re.compile(r"/sr/blog/$"))
    expect(observations.filter_all).to_have_attribute("aria-current", "page")
    expect(observations.filter_observations).not_to_have_attribute("aria-current", "page")
    observations.filter_observations.click()
    page.wait_for_url(re.compile(r"/sr/blog/posmatranja/$"))


def test_blog_filter_without_observing_posts_says_so(page, site_settings):
    observations = BlogObservationsPage(page).open("sr")
    expect(observations.empty).to_be_visible()
    expect(observations.cards).to_have_count(0)


def test_sky_page_links_to_the_post_of_that_night(page, observation_posts):
    sky = SkyPage(page).open_night("sr", obs.NIGHT_NO_GO)
    block = page.get_by_test_id("sky-observations")
    expect(block).to_be_visible()
    expect(block.get_by_test_id("sky-observation-link")).to_have_count(1)
    block.get_by_test_id("sky-observation-link").click()
    page.wait_for_url(re.compile(rf"/sr/blog/{observation_posts['no_go']}/$"))
    # A night with a post but no calculated sky: the block stays, next to the empty note.
    SkyPage(page).open_night("sr", obs.NIGHT_GO)
    expect(page.get_by_test_id("sky-empty")).to_be_visible()
    expect(
        page.get_by_test_id("sky-observations").get_by_test_id("sky-observation-link")
    ).to_have_count(1)

    # A calculated night nobody wrote about has no block.
    from scenario_data.sky import make_night

    make_night(obs.NIGHT_QUIET)
    sky.open_night("sr", obs.NIGHT_QUIET)
    expect(sky.date_label).to_have_attribute("datetime", obs.NIGHT_QUIET.isoformat())
    expect(page.get_by_test_id("sky-observations")).to_have_count(0)


# --- three languages ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "author", "night", "credit_prefix", "forecast"),
    [
        ("sr", AUTHOR_WITH_ROLE_SR, "28. новембар 2026.", "Фото: ", "Не посматрамо"),
        ("sr-latn", "Milica Jovanović (urednica)", "28. novembar 2026.", "Foto: ", "Ne posmatramo"),
        (
            "en",
            f"Milica Jovanović ({OBSERVATION_EDITOR_ROLE_EN})",
            "28 November 2026",
            "Photo by ",
            "Not observing",
        ),
    ],
)
def test_the_post_in_three_languages(
    page, observation_posts, lang, author, night, credit_prefix, forecast
):
    detail = ObservationPostPage(page, observation_posts["no_go"]).open(lang)
    assert detail.html_lang().startswith(lang.split("-")[0])
    expect(detail.author).to_contain_text(author)
    expect(detail.observed_night).to_contain_text(night)
    expect(detail.photo(0).get_by_test_id("observation-photo-credit")).to_contain_text(
        credit_prefix
    )
    expect(detail.badge).to_contain_text(forecast)
    expect(detail.sky_link).to_have_attribute("href", f"/{lang}/nebo/?datum=2026-11-28")
    if lang == "sr-latn":
        assert not re.search("[А-Яа-я]", detail.visible_text())


# --- AC-45: every state, both themes, both widths -----------------------------------------------

STATES = ["no_go", "go", "maybe", "not_final", "thursday", "unsaved", "out_of_range"]


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("state", STATES)
def test_post_has_no_serious_a11y_violations(
    page, observation_posts, assert_no_serious_a11y_violations, state, scheme
):
    page.emulate_media(color_scheme=scheme)
    ObservationPostPage(page, observation_posts[state]).open("sr")
    page.wait_for_load_state("networkidle")
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_blog_filter_has_no_serious_a11y_violations(
    page, observation_posts, assert_no_serious_a11y_violations, scheme
):
    page.emulate_media(color_scheme=scheme)
    BlogObservationsPage(page).open("sr")
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_sky_page_with_the_post_block_has_no_serious_a11y_violations(
    page, observation_posts, assert_no_serious_a11y_violations, scheme
):
    page.emulate_media(color_scheme=scheme)
    SkyPage(page).open_night("sr", obs.NIGHT_NO_GO)
    expect(page.get_by_test_id("sky-observations")).to_be_visible()
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("state", STATES)
def test_post_fits_360px_with_tappable_targets(page, observation_posts, state, lang):
    page.set_viewport_size(MOBILE)
    ObservationPostPage(page, observation_posts[state]).open(lang)
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert page.evaluate(JS_SMALL_TARGETS, TAP_TARGET) == []


@pytest.mark.parametrize("lang", LANGS)
def test_blog_filter_and_sky_block_fit_360px(page, observation_posts, lang):
    page.set_viewport_size(MOBILE)
    BlogObservationsPage(page).open(lang)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert page.evaluate(JS_SMALL_TARGETS, TAP_TARGET) == []
    SkyPage(page).open_night(lang, obs.NIGHT_NO_GO)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert page.evaluate(JS_SMALL_TARGETS, TAP_TARGET) == []


def test_observing_pages_request_nothing_from_other_hosts(page, base_url, observation_posts):
    """The card reads the database: no sky/forecast host, no fonts, no remote images."""
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own_host:
            foreign.append(request.url)

    page.on("request", record)
    for state in ("no_go", "unsaved", "out_of_range"):
        detail = ObservationPostPage(page, observation_posts[state]).open("sr")
        expect(detail.night).to_be_visible()
    BlogObservationsPage(page).open("sr")
    SkyPage(page).open_night("sr", obs.NIGHT_NO_GO)
    page.wait_for_load_state("networkidle")
    assert foreign == []


# --- AC-46: the verdict without colour ----------------------------------------------------------


def test_each_verdict_has_its_own_icon_and_text(page, observation_posts):
    seen: dict[str, tuple[str, str]] = {}
    for key, state in (
        ("go", "go"),
        ("maybe", "maybe"),
        ("no_go", "no_go"),
        ("no_session", "thursday"),
    ):
        detail = ObservationPostPage(page, observation_posts[state]).open("sr")
        expect(detail.badge).to_be_visible()
        seen[key] = (detail.badge_icon(), squash(detail.badge.inner_text()))
    icons = [icon for icon, _ in seen.values()]
    texts = [text for _, text in seen.values()]
    assert all(re.fullmatch(r"#i-[\w-]+", icon) for icon in icons), seen
    assert len(set(icons)) == 4, seen
    assert len(set(texts)) == 4 and all(texts), seen
    assert seen["go"][1] == "Посматрамо"
    assert seen["maybe"][1] == "Под знаком питања"
    assert seen["no_go"][1] == "Не посматрамо"
    assert seen["no_session"][1] == "Нема јавног посматрања"
