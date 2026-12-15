"""Society admin: lists, OpeningHours form, price edit, photo upload (AC-17, AC-20, AC-20a)."""

import io
import re
from datetime import date, time

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.society.models import OpeningHours, Person, Telescope
from tests.admin_helpers import assert_yes_no_cells
from tests.html_helpers import parse
from tests.society_factories import (
    image_bytes,
    make_hours,
    make_meeting,
    make_person,
    make_price,
    make_section,
    make_telescope,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

MAX_BYTES = 5 * 1024 * 1024

LIST_COLUMNS = {
    "historysection": ["title", "order"],
    "person": ["name", "role", "year_from", "year_to", "has_photo", "order"],
    "telescope": [
        "name",
        "kind",
        "aperture_mm",
        "focal_length_mm",
        "location",
        "is_public",
        "order",
    ],
    "priceitem": [
        "name",
        "category",
        "price_rsd",
        "unit",
        "valid_from",
        "valid_until",
        "is_active_today",
        "order",
    ],
    "openinghours": ["venue", "weekdays_display", "time_display", "season", "order"],
    "meeting": ["name", "recurrence", "starts_at", "location", "order"],
}


@pytest.fixture
def seeded():
    make_section()
    make_person()
    make_telescope()
    make_price()
    make_hours()
    make_meeting()


@pytest.mark.parametrize("model", list(LIST_COLUMNS))
def test_changelist_with_records_returns_200_and_configured_columns(admin_client, seeded, model):
    r = admin_client.get(reverse(f"admin:society_{model}_changelist"))
    assert r.status_code == 200
    columns = [c for c in r.context["cl"].list_display if c != "action_checkbox"]
    assert columns == LIST_COLUMNS[model]


def test_changelist_shows_computed_columns_for_hours_and_price(admin_client, freeze_summer):
    make_hours(weekdays=[6, 5], opens_at=time(20, 0), closes_at=time(22, 0))
    make_price(valid_until=date(2026, 7, 1))
    admin_client.cookies["django_language"] = "en"
    hours_html = admin_client.get(reverse("admin:society_openinghours_changelist")).content.decode()
    assert "Friday and Saturday" in hours_html
    assert "20:00–22:00" in hours_html
    price = admin_client.get(reverse("admin:society_priceitem_changelist"))
    assert price.status_code == 200


def test_anonymous_cannot_open_society_admin(client):
    r = client.get(reverse("admin:society_priceitem_changelist"))
    assert r.status_code == 302
    assert "login" in r["Location"]


# --- OpeningHours form ------------------------------------------------------------------------


def test_opening_hours_add_form_has_seven_weekday_checkboxes_and_language_tabs(admin_client):
    r = admin_client.get(reverse("admin:society_openinghours_add"))
    assert r.status_code == 200
    html = r.content.decode()
    root = parse(html)
    boxes = [n for n in root.find_all(tag="input") if n.get("type") == "checkbox"]
    ids = {n.get("id") for n in boxes if (n.get("id") or "").startswith("id_weekdays_")}
    assert ids == {f"id_weekdays_{i}" for i in range(7)}
    assert [n.get("value") for n in sorted(boxes, key=lambda n: n.get("id") or "")][:7] == [
        str(i) for i in range(1, 8)
    ]
    assert 'name="note_sr"' in html
    assert 'name="note_en"' in html
    # Tabs are built client-side by modeltranslation's script from these field classes.
    assert "modeltranslation/js/tabbed_translation_fields.js" in html
    note_sr = next(n for n in root.find_all(tag="input") if n.get("name") == "note_sr")
    note_en = next(n for n in root.find_all(tag="input") if n.get("name") == "note_en")
    assert {"mt", "mt-field-note-sr", "mt-default"} <= set((note_sr.get("class") or "").split())
    assert {"mt", "mt-field-note-en"} <= set((note_en.get("class") or "").split())
    assert "mt-default" not in (note_en.get("class") or "").split()


def _hours_payload(**overrides):
    data = {
        "venue": "observatory",
        "weekdays": ["5", "6"],
        "opens_at": "20:00:00",
        "closes_at": "22:00:00",
        "season": "all",
        "note_sr": "",
        "note_en": "",
        "order": "0",
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"closes_at": "20:00:00"}, "closes_at"),
        ({"closes_at": "19:00:00"}, "closes_at"),
        ({"weekdays": []}, "weekdays"),
    ],
    ids=["closes-equal-opens", "closes-before-opens", "no-days"],
)
def test_opening_hours_change_invalid_post_shows_error_and_keeps_record(
    admin_client, overrides, field
):
    hours = make_hours()
    r = admin_client.post(
        reverse("admin:society_openinghours_change", args=[hours.pk]),
        _hours_payload(opens_at="20:00:00", **overrides),
    )
    assert r.status_code == 200
    assert r.context["adminform"].form.errors
    hours.refresh_from_db()
    assert (hours.weekdays, hours.opens_at, hours.closes_at) == ([5, 6], time(20), time(22))


def test_opening_hours_change_valid_post_saves_sorted_weekdays(admin_client):
    hours = make_hours()
    r = admin_client.post(
        reverse("admin:society_openinghours_change", args=[hours.pk]),
        _hours_payload(weekdays=["6", "5", "7"], opens_at="20:30:00"),
    )
    assert r.status_code == 302
    hours.refresh_from_db()
    assert hours.weekdays == [5, 6, 7]
    assert hours.opens_at == time(20, 30)


def test_opening_hours_add_valid_post_creates_record(admin_client):
    r = admin_client.post(reverse("admin:society_openinghours_add"), _hours_payload())
    assert r.status_code == 302
    assert OpeningHours.objects.get().weekdays == [5, 6]


# --- Admin change shows up on public pages (AC-17) --------------------------------------------


def test_price_change_through_admin_form_is_visible_on_prices_page_and_home(
    admin_client, client, freeze_summer
):
    make_hours()  # the home page shows the price only inside the "visit-facts" card
    item = make_price(price_rsd=100, unit_sr="по особи", unit_en="per person")
    payload = {
        "category": "observatory",
        "name_sr": "Одрасли",
        "name_en": "Adults",
        "price_rsd": "150",
        "unit_sr": "по особи",
        "unit_en": "per person",
        "note_sr": "",
        "note_en": "",
        "valid_from": "",
        "valid_until": "",
        "order": "0",
    }
    r = admin_client.post(reverse("admin:society_priceitem_change", args=[item.pk]), payload)
    assert r.status_code == 302
    item.refresh_from_db()
    assert item.price_rsd == 150
    prices = parse(client.get("/sr/cene/").content.decode()).text
    assert "150 дин." in prices
    assert "100 дин." not in prices
    facts = parse(client.get("/sr/").content.decode()).one("visit-facts").text
    assert "150 дин." in facts
    assert "100 дин." not in facts


# --- AC-20: photo upload ----------------------------------------------------------------------


def _person_payload(upload=None):
    data = {
        "name_sr": "Руђер",
        "name_en": "Ruder",
        "role": "founder",
        "year_from": "",
        "year_to": "",
        "bio_sr": "",
        "bio_en": "",
        "order": "0",
    }
    if upload is not None:
        data["photo"] = upload
        data["photo_credit"] = "Test Author"  # a photo needs an author (demo content spec, AC-2)
    return data


def _upload_person(admin_client, upload):
    return admin_client.post(reverse("admin:society_person_add"), _person_payload(upload))


def test_person_photo_png_upload_saves_uuid_name_and_dimensions(admin_client):
    upload = SimpleUploadedFile("Moja slika.png", image_bytes("PNG", (10, 8)), "image/png")
    r = _upload_person(admin_client, upload)
    assert r.status_code == 302
    person = Person.objects.get()
    assert re.fullmatch(r"society/people/[0-9a-f]{32}\.png", person.photo.name)
    assert (person.photo_width, person.photo_height) == (10, 8)


@pytest.mark.parametrize(
    ("filename", "fmt", "ext"),
    [
        ("a.jpg", "JPEG", "jpg"),
        ("a.jpeg", "JPEG", "jpeg"),
        ("a.webp", "WEBP", "webp"),
        ("A.PNG", "PNG", "png"),
    ],
    ids=["jpg", "jpeg", "webp", "uppercase-png"],
)
def test_person_photo_allowed_formats_keep_lowercase_extension(admin_client, filename, fmt, ext):
    upload = SimpleUploadedFile(filename, image_bytes(fmt, (10, 8)))
    assert _upload_person(admin_client, upload).status_code == 302
    assert re.fullmatch(rf"society/people/[0-9a-f]{{32}}\.{ext}", Person.objects.get().photo.name)


def test_telescope_photo_upload_goes_to_telescopes_folder(admin_client):
    upload = SimpleUploadedFile("t.png", image_bytes("PNG", (10, 8)))
    payload = {
        "name_sr": "Рефрактор",
        "name_en": "",
        "kind": "refractor",
        "aperture_mm": "102",
        "focal_length_mm": "1000",
        "mount_sr": "",
        "mount_en": "",
        "year": "",
        "location": "observatory",
        "is_public": "on",
        "description_sr": "",
        "description_en": "",
        "order": "0",
        "photo": upload,
        "photo_credit": "Test Author",
    }
    assert admin_client.post(reverse("admin:society_telescope_add"), payload).status_code == 302
    assert re.fullmatch(r"society/telescopes/[0-9a-f]{32}\.png", Telescope.objects.get().photo.name)


def _png_over_limit() -> bytes:
    # A valid PNG followed by padding: decodes fine, but is larger than 5 MB.
    return image_bytes("PNG") + b"\0" * (MAX_BYTES + 1)


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("big.png", _png_over_limit()),
        ("anim.gif", image_bytes("GIF")),
        ("vector.svg", b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="8"/>'),
        ("fake.png", b"this is plain text, not an image"),
    ],
    ids=["over-5mb", "gif", "svg", "text-named-png"],
)
def test_person_photo_invalid_upload_is_form_error_and_saves_nothing(
    admin_client, filename, content
):
    r = _upload_person(admin_client, SimpleUploadedFile(filename, content))
    assert r.status_code == 200
    assert "photo" in r.context["adminform"].form.errors
    assert Person.objects.count() == 0


def test_person_photo_exactly_at_size_limit_is_accepted(admin_client):
    base = image_bytes("PNG")
    content = base + b"\0" * (MAX_BYTES - len(base))
    assert len(content) == MAX_BYTES
    r = _upload_person(admin_client, SimpleUploadedFile("edge.png", content))
    assert r.status_code == 302


# --- AC-20a: EXIF is stripped and orientation applied -----------------------------------------


def _jpeg_with_exif() -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "TestCamCo"  # Make
    exif[0x0110] = "TestCam 9000"  # Model
    exif[0x0112] = 6  # Orientation: rotate 90 degrees clockwise to display
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (44.0, 49.0, 24.0)
    gps[3] = "E"
    gps[4] = (20.0, 27.0, 1.0)
    buffer = io.BytesIO()
    Image.new("RGB", (10, 8), (10, 120, 200)).save(buffer, format="JPEG", exif=exif.tobytes())
    return buffer.getvalue()


def test_exif_fixture_really_contains_gps_make_model_and_orientation():
    exif = Image.open(io.BytesIO(_jpeg_with_exif())).getexif()
    assert exif[0x010F] == "TestCamCo"
    assert exif[0x0110] == "TestCam 9000"
    assert exif[0x0112] == 6
    assert exif.get_ifd(0x8825).get(1) == "N"


def test_person_photo_jpeg_upload_strips_exif_and_applies_orientation(admin_client):
    upload = SimpleUploadedFile("camera.jpg", _jpeg_with_exif(), "image/jpeg")
    assert _upload_person(admin_client, upload).status_code == 302
    person = Person.objects.get()
    assert (person.photo_width, person.photo_height) == (8, 10)
    with person.photo.open("rb") as stored:
        image = Image.open(io.BytesIO(stored.read()))
    assert image.size == (8, 10)
    exif = image.getexif()
    assert 0x010F not in exif
    assert 0x0110 not in exif
    assert not exif.get_ifd(0x8825)
    assert exif.get(0x0112, 1) == 1


def test_telescope_photo_jpeg_upload_strips_exif(admin_client):
    payload = {
        "name_sr": "Телескоп",
        "name_en": "",
        "kind": "other",
        "aperture_mm": "",
        "focal_length_mm": "",
        "mount_sr": "",
        "mount_en": "",
        "year": "",
        "location": "observatory",
        "is_public": "on",
        "description_sr": "",
        "description_en": "",
        "order": "0",
        "photo": SimpleUploadedFile("t.jpg", _jpeg_with_exif(), "image/jpeg"),
        "photo_credit": "Test Author",
    }
    assert admin_client.post(reverse("admin:society_telescope_add"), payload).status_code == 302
    telescope = Telescope.objects.get()
    with telescope.photo.open("rb") as stored:
        exif = Image.open(io.BytesIO(stored.read())).getexif()
    assert 0x010F not in exif
    assert not exif.get_ifd(0x8825)


# --- Review round 1: content-based format check, pixel limit, ICC, file cleanup ---------------


def _noise_image(fmt: str, size=(64, 64), mode="RGB") -> bytes:
    import os

    buffer = io.BytesIO()
    Image.frombytes(mode, size, os.urandom(size[0] * size[1] * len(mode))).save(buffer, format=fmt)
    return buffer.getvalue()


_JPEG_NOISE = _noise_image("JPEG")


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("a.jpg", image_bytes("GIF")),
        ("a.png", image_bytes("BMP")),
        ("a.jpg", image_bytes("TIFF")),
        ("a.jpg", image_bytes("PNG")),
        ("a.png", image_bytes("JPEG")),
        ("a.png", image_bytes("WEBP")),
        ("a.jpg", _JPEG_NOISE[: len(_JPEG_NOISE) // 2]),
    ],
    ids=[
        "gif-as-jpg",
        "bmp-as-png",
        "tiff-as-jpg",
        "png-as-jpg",
        "jpeg-as-png",
        "webp-as-png",
        "truncated-jpeg",
    ],
)
def test_person_photo_format_not_matching_extension_is_form_error_not_500(
    admin_client, filename, content
):
    r = _upload_person(admin_client, SimpleUploadedFile(filename, content))
    assert r.status_code == 200
    assert "photo" in r.context["adminform"].form.errors
    assert Person.objects.count() == 0


def test_person_photo_over_pixel_limit_is_form_error(admin_client):
    # 7100 x 7100 = 50.41 Mpx > 50 Mpx; a flat grayscale PNG of that size is tiny in bytes.
    buffer = io.BytesIO()
    Image.new("L", (7100, 7100)).save(buffer, format="PNG")
    assert len(buffer.getvalue()) < MAX_BYTES
    r = _upload_person(admin_client, SimpleUploadedFile("huge.png", buffer.getvalue()))
    assert r.status_code == 200
    assert "photo" in r.context["adminform"].form.errors
    assert Person.objects.count() == 0


def test_person_photo_jpeg_icc_profile_is_preserved(admin_client):
    from PIL import ImageCms

    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    buffer = io.BytesIO()
    Image.new("RGB", (10, 8), (10, 120, 200)).save(buffer, format="JPEG", icc_profile=icc)
    r = _upload_person(admin_client, SimpleUploadedFile("icc.jpg", buffer.getvalue()))
    assert r.status_code == 302
    with Person.objects.get().photo.open("rb") as stored:
        info = Image.open(io.BytesIO(stored.read())).info
    assert info["icc_profile"] == icc


# Old photo files are removed from storage after the transaction commits.


def _person_with_photo(name="Са сликом"):
    from django.core.files.base import ContentFile

    person = make_person(name_sr=name)
    person.photo.save("x.png", ContentFile(image_bytes("PNG")), save=True)
    return person, person.photo.name


def _change_person(admin_client, person, upload=None, **extra):
    data = _person_payload(upload)
    data["name_sr"] = person.name_sr
    data.update(extra)
    return admin_client.post(reverse("admin:society_person_change", args=[person.pk]), data)


def test_photo_replacement_deletes_old_file_and_keeps_new(
    admin_client, django_capture_on_commit_callbacks
):
    from django.core.files.storage import default_storage

    person, old = _person_with_photo()
    assert default_storage.exists(old)
    with django_capture_on_commit_callbacks(execute=True):
        r = _change_person(
            admin_client, person, SimpleUploadedFile("new.png", image_bytes("PNG", (12, 9)))
        )
    assert r.status_code == 302
    person.refresh_from_db()
    assert person.photo.name != old
    assert not default_storage.exists(old)
    assert default_storage.exists(person.photo.name)


def test_photo_clear_deletes_file(admin_client, django_capture_on_commit_callbacks):
    from django.core.files.storage import default_storage

    person, old = _person_with_photo()
    with django_capture_on_commit_callbacks(execute=True):
        r = _change_person(admin_client, person, **{"photo-clear": "on"})
    assert r.status_code == 302
    person.refresh_from_db()
    assert not person.photo
    assert not default_storage.exists(old)


def test_record_deletion_deletes_photo_file(admin_client, django_capture_on_commit_callbacks):
    from django.core.files.storage import default_storage

    person, old = _person_with_photo()
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(
            reverse("admin:society_person_delete", args=[person.pk]), {"post": "yes"}
        )
    assert r.status_code == 302
    assert Person.objects.count() == 0
    assert not default_storage.exists(old)


def test_telescope_deletion_deletes_photo_file(admin_client, django_capture_on_commit_callbacks):
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage

    telescope = make_telescope()
    telescope.photo.save("t.png", ContentFile(image_bytes("PNG")), save=True)
    old = telescope.photo.name
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(
            reverse("admin:society_telescope_delete", args=[telescope.pk]), {"post": "yes"}
        )
    assert Telescope.objects.count() == 0
    assert not default_storage.exists(old)


def test_rejected_replacement_keeps_old_file(admin_client, django_capture_on_commit_callbacks):
    from django.core.files.storage import default_storage

    person, old = _person_with_photo()
    with django_capture_on_commit_callbacks(execute=True):
        r = _change_person(admin_client, person, SimpleUploadedFile("bad.png", b"not an image"))
    assert r.status_code == 200
    person.refresh_from_db()
    assert person.photo.name == old
    assert default_storage.exists(old)


# --- MINOR-7, AC-3 (unfold): is_active_today column in the PriceItem changelist --------------


def test_priceitem_changelist_active_today_column_true_for_current_false_for_expired(
    admin_client, freeze_summer
):
    make_price(name_sr="Текућа", valid_from=date(2026, 7, 1))
    make_price(name_sr="Истекла", valid_until=date(2026, 6, 30), order=1)
    response = admin_client.get(reverse("admin:society_priceitem_changelist"))
    assert_yes_no_cells(response, "is_active_today", "name_sr", {"Текућа": True, "Истекла": False})


# --- MINOR-9: bulk deletion through the "delete selected" action ------------------------------


def test_bulk_delete_of_people_deletes_all_photo_files(
    admin_client, django_capture_on_commit_callbacks
):
    from django.core.files.storage import default_storage

    first, first_file = _person_with_photo("Први")
    second, second_file = _person_with_photo("Други")
    assert first_file != second_file
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(
            reverse("admin:society_person_changelist"),
            {"action": "delete_selected", "_selected_action": [first.pk, second.pk], "post": "yes"},
        )
    assert r.status_code == 302
    assert Person.objects.count() == 0
    assert not default_storage.exists(first_file)
    assert not default_storage.exists(second_file)


def test_bulk_delete_of_telescopes_deletes_all_photo_files(
    admin_client, django_capture_on_commit_callbacks
):
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage

    names = []
    telescopes = []
    for label in ("Један", "Два"):
        telescope = make_telescope(name_sr=label)
        telescope.photo.save("t.png", ContentFile(image_bytes("PNG")), save=True)
        names.append(telescope.photo.name)
        telescopes.append(telescope)
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(
            reverse("admin:society_telescope_changelist"),
            {
                "action": "delete_selected",
                "_selected_action": [t.pk for t in telescopes],
                "post": "yes",
            },
        )
    assert r.status_code == 302
    assert Telescope.objects.count() == 0
    assert all(not default_storage.exists(n) for n in names)


def test_person_photo_upload_without_an_author_is_refused_on_the_credit_field(admin_client):
    """A photo needs an author (demo content spec, AC-2): nothing is saved without it."""
    data = _person_payload(SimpleUploadedFile("a.png", image_bytes("PNG"), "image/png"))
    del data["photo_credit"]
    r = admin_client.post(reverse("admin:society_person_add"), data)
    assert r.status_code == 200
    assert "photo_credit" in r.context["adminform"].form.errors
    assert Person.objects.count() == 0
