"""Page objects for the stage 3 blog pages (list, tag, post)."""

from playwright.sync_api import Page

from pages.events_pages import PublicPage


class BlogListPage(PublicPage):
    path_template = "/{lang}/blog/"
    root_testid = "page-blog"

    def __init__(self, page: Page):
        super().__init__(page)
        self.cards = page.get_by_test_id("post-card")
        self.empty = page.get_by_test_id("posts-empty")
        self.tag_list = page.get_by_test_id("tag-list")
        self.tag_links = page.get_by_test_id("tag-link")
        self.filter = page.get_by_test_id("blog-filter")
        self.filter_all = page.get_by_test_id("blog-filter-all")
        self.filter_observations = page.get_by_test_id("blog-filter-observations")
        self.post_list = page.locator("ul.post-list")
        self.pagination = page.get_by_test_id("pagination")
        self.rss = page.get_by_test_id("rss-link")


class BlogTagPage(PublicPage):
    root_testid = "page-tag"

    def __init__(self, page: Page, slug: str):
        self.slug = slug
        self.path_template = f"/{{lang}}/blog/tag/{slug}/"
        super().__init__(page)
        self.cards = page.get_by_test_id("post-card")
        self.post_list = page.locator("ul.post-list")


class BlogPostPage(PublicPage):
    root_testid = "page-post"

    def __init__(self, page: Page, slug: str):
        self.slug = slug
        self.path_template = f"/{{lang}}/blog/{slug}/"
        super().__init__(page)
        self.meta = page.get_by_test_id("post-meta")
        self.body = page.get_by_test_id("post-body")
        self.tags = page.get_by_test_id("post-tags")


class ObservationPostPage(BlogPostPage):
    """A post with an observing night (stage R4): the photos and the card of that night."""

    def __init__(self, page: Page, slug: str):
        super().__init__(page, slug)
        self.author = page.get_by_test_id("post-author")
        self.observed_night = page.get_by_test_id("post-observed-night")
        self.gallery = page.get_by_test_id("observation-gallery")
        self.photos = page.get_by_test_id("observation-photo")
        self.night = page.get_by_test_id("observation-night")
        self.sky = page.get_by_test_id("observation-sky")
        self.sky_message = page.get_by_test_id("observation-sky-message")
        self.sky_events = page.get_by_test_id("observation-sky-event")
        self.moon = page.get_by_test_id("observation-moon")
        self.planets = page.get_by_test_id("observation-planet")
        self.planets_none = page.get_by_test_id("observation-planets-none")
        self.sky_source = page.get_by_test_id("observation-sky-source")
        self.sky_link = page.get_by_test_id("observation-sky-link")
        self.forecast = page.get_by_test_id("observation-forecast")
        self.forecast_window = page.get_by_test_id("observation-forecast-window")
        self.forecast_computed = page.get_by_test_id("observation-forecast-computed")
        self.forecast_message = page.get_by_test_id("observation-forecast-message")
        self.forecast_sources = page.get_by_test_id("observation-forecast-source")
        self.reasons = page.get_by_test_id("observation-reason")
        self.moon_note = page.get_by_test_id("observation-moon-note")
        self.badge = self.forecast.get_by_test_id("verdict-badge")

    def photo(self, index: int):
        return self.photos.nth(index)

    def badge_icon(self) -> str:
        """The sprite id the verdict badge points at, e.g. ``#i-no``."""
        return self.badge.locator("use").first.get_attribute("href") or ""


class BlogObservationsPage(PublicPage):
    """``/blog/posmatranja/``: the blog filtered to posts about an observing."""

    path_template = "/{lang}/blog/posmatranja/"
    root_testid = "page-blog"

    def __init__(self, page: Page):
        super().__init__(page)
        self.cards = page.get_by_test_id("post-card")
        self.post_list = page.locator("ul.post-list")
        self.empty = page.get_by_test_id("blog-observations-empty")
        self.filter = page.get_by_test_id("blog-filter")
        self.filter_all = page.get_by_test_id("blog-filter-all")
        self.filter_observations = page.get_by_test_id("blog-filter-observations")
