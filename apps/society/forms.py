from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import OpeningHours, Weekday


class OpeningHoursAdminForm(forms.ModelForm):  # type: ignore[type-arg]
    """Admin form with one checkbox per weekday (ids ``id_weekdays_0`` .. ``id_weekdays_6``)."""

    weekdays = forms.TypedMultipleChoiceField(
        label=_("Days of the week"),
        coerce=int,
        choices=Weekday.choices,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = OpeningHours
        fields = ("venue", "weekdays", "opens_at", "closes_at", "season", "note", "order")
