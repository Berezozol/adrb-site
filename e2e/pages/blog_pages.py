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


class BlogTagPage(PublicPage):
    root_testid = "page-tag"

    def __init__(self, page: Page, slug: str):
        self.slug = slug
        self.path_template = f"/{{lang}}/blog/tag/{slug}/"
        super().__init__(page)
        self.cards = page.get_by_test_id("post-card")


class BlogPostPage(PublicPage):
    root_testid = "page-post"

    def __init__(self, page: Page, slug: str):
        self.slug = slug
        self.path_template = f"/{{lang}}/blog/{slug}/"
        super().__init__(page)
        self.meta = page.get_by_test_id("post-meta")
        self.body = page.get_by_test_id("post-body")
        self.tags = page.get_by_test_id("post-tags")
