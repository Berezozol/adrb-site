"""Rich-text editor widget for the admin (django-prose-editor; static files come from the package).

The model stores plain HTML in a ``TextField``: the editor is only a form widget, so changing it
never touches migrations. The toolbar equals the white list of ``apps.core.html.sanitize_html``.
"""

from __future__ import annotations

from typing import Any

from django_prose_editor.widgets import AdminProseEditorWidget

EDITOR_EXTENSIONS: dict[str, Any] = {
    "Bold": True,
    "Italic": True,
    "Heading": {"levels": [2, 3]},
    "BulletList": True,
    "OrderedList": True,
    "ListItem": True,
    "Blockquote": True,
    "HardBreak": True,
    "Link": {"enableTarget": False},
    "History": True,
}

# Marker attribute of the widget's <textarea>: data-django-prose-editor-configurable.
EDITOR_MARKER_ATTRIBUTE = "data-django-prose-editor-configurable"


def rich_text_widget() -> AdminProseEditorWidget:
    """A new editor widget instance configured with the toolbar above."""
    return AdminProseEditorWidget(config={"extensions": EDITOR_EXTENSIONS}, preset="configurable")
