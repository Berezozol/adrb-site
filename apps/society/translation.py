from modeltranslation.translator import TranslationOptions, register

from .models import HistorySection, Meeting, OpeningHours, Person, PriceItem, Telescope


@register(HistorySection)
class HistorySectionTranslationOptions(TranslationOptions):
    fields = ("title", "body")


@register(Person)
class PersonTranslationOptions(TranslationOptions):
    fields = ("name", "bio")


@register(Telescope)
class TelescopeTranslationOptions(TranslationOptions):
    fields = ("name", "mount", "description")


@register(PriceItem)
class PriceItemTranslationOptions(TranslationOptions):
    fields = ("name", "unit", "note")


@register(OpeningHours)
class OpeningHoursTranslationOptions(TranslationOptions):
    fields = ("note",)


@register(Meeting)
class MeetingTranslationOptions(TranslationOptions):
    fields = ("name", "recurrence", "location", "description")
