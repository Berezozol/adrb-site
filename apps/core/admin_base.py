"""Shared base class for the project's model admins: Unfold theme + modeltranslation tabs."""

from __future__ import annotations

from modeltranslation.admin import TabbedTranslationAdmin
from unfold.admin import ModelAdmin


class TranslatedModelAdmin(TabbedTranslationAdmin, ModelAdmin):  # type: ignore[type-arg]
    """Unfold ``ModelAdmin`` with modeltranslation language tabs.

    The order of bases (tabs first) is the one proven by the Unfold spike. Admin CSS is attached
    through ``UNFOLD["STYLES"]`` in the settings, not through ``Media``. Rolling the theme back
    means changing this one base class (plus ``INSTALLED_APPS`` and ``UNFOLD``).
    """
