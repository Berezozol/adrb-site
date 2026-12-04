from modeltranslation.translator import TranslationOptions, register

from .models import ObservationPhoto, Post, Tag


@register(Tag)
class TagTranslationOptions(TranslationOptions):
    fields = ("name",)


@register(Post)
class PostTranslationOptions(TranslationOptions):
    fields = ("title", "author_name", "excerpt", "body", "cover_alt")


@register(ObservationPhoto)
class ObservationPhotoTranslationOptions(TranslationOptions):
    fields = ("caption", "alt", "credit")
