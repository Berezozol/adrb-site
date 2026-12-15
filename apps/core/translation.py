from modeltranslation.translator import TranslationOptions, register

from .models import SiteSettings, UserProfile


@register(SiteSettings)
class SiteSettingsTranslationOptions(TranslationOptions):
    fields = ("society_name", "address", "directions", "planetarium_address")


@register(UserProfile)
class UserProfileTranslationOptions(TranslationOptions):
    fields = ("role",)
