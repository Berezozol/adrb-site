"""Marker module: English strings of the Unfold package that the site translates itself.

django-unfold ships no ``locale`` directory, so its interface strings stay English on the Serbian
pages. Django gives the project catalog (``LOCALE_PATHS``) priority over package catalogs, so
translating these msgids in ``locale/`` is enough. ``makemessages`` ignores ``.venv``, therefore the
msgids are declared here with ``gettext_noop``: they stay in ``django.po`` and are not marked
obsolete on the next ``/translations`` run. The module does nothing at runtime. Copy msgids
exactly from the package (quotes, apostrophes, dots) when Unfold is upgraded.
"""

from django.utils.translation import gettext_noop

UNFOLD_STRINGS: tuple[str, ...] = (
    # unfold/widgets.py, templates/unfold/widgets/clearable_file_input*.html
    gettext_noop("Choose file to upload"),
    gettext_noop("Date"),
    gettext_noop("Time"),
    gettext_noop("Image preview"),
    gettext_noop("Click to download"),
    gettext_noop("Toggle password visibility"),
    # login, logout, header
    gettext_noop("Welcome back to"),
    gettext_noop("Return to site"),
    gettext_noop("You have been successfully logged out from the administration"),
    gettext_noop("Light"),
    gettext_noop("Dark"),
    gettext_noop("System"),
    # changelist
    gettext_noop("Type to search"),
    gettext_noop("Filters"),
    gettext_noop("Select action to run"),
    gettext_noop("Select action"),
    gettext_noop("Run the selected action"),
    gettext_noop("Select record"),
    gettext_noop("True"),
    gettext_noop("False"),
    gettext_noop("No results found"),
    gettext_noop("This page yielded into no results."),
    gettext_noop("Reset filters"),
    gettext_noop("Models in the %(name)s application"),
    # delete confirmation, user form
    gettext_noop(
        'Are you sure you want to delete the %(object_name)s "%(escaped_object)s"? '
        "All of the following related items will be deleted:"
    ),
    gettext_noop(
        "Deleting the %(object_name)s '%(escaped_object)s' would require deleting "
        "the following protected related objects:"
    ),
    gettext_noop(
        "Deleting the %(object_name)s '%(escaped_object)s' would result in deleting related "
        "objects, but your account doesn't have permission to delete the following types of "
        "objects:"
    ),
    gettext_noop("After you've created a user, you’ll be able to edit more user options."),
    # shortcuts window and command palette
    gettext_noop("Available shortcuts"),
    gettext_noop("Global shortcuts"),
    gettext_noop("Open command tool"),
    gettext_noop("Open shortcuts list"),
    gettext_noop("Toggle sidebar"),
    gettext_noop("Toggle dark/light mode"),
    gettext_noop("Changelist shortcuts"),
    gettext_noop("Toggle filter"),
    gettext_noop("Create new record"),
    gettext_noop("Command tool shortcuts"),
    gettext_noop("Navigate"),
    gettext_noop("Select"),
    gettext_noop("Open selection"),
    gettext_noop("Open selection in new tab"),
    gettext_noop("Nothing matched your search"),
    gettext_noop("Recent searches"),
)
