"""Photo authorship rules (demo content spec, 6.1 and 6.2; AC-3) and the attribution value."""

import pytest

from apps.core.licenses import (
    LICENSE_URLS,
    PhotoLicense,
    photo_attribution,
    validate_photo_credit,
)

pytestmark = pytest.mark.unit

HTTPS = "https://commons.wikimedia.org/wiki/File:X.jpg"

# (has photo, credit, license, source_url) -> {field name: error code}; prefix "photo_".
RULES = [
    pytest.param(False, "", "", "", {}, id="no-photo-all-empty"),
    pytest.param(False, "", "cc-by-4.0", "", {}, id="no-photo-license-only"),
    pytest.param(False, "Jane", "cc-by-sa-4.0", "", {}, id="no-photo-cc-without-source"),
    pytest.param(True, "", "", "", {"photo_credit": "photo_credit_required"}, id="no-credit"),
    pytest.param(
        True, "", "cc-by-4.0", HTTPS, {"photo_credit": "photo_credit_required"}, id="no-credit-cc"
    ),
    pytest.param(True, "Jane", "", "", {}, id="own-photo-no-license"),
    pytest.param(True, "Jane", "", HTTPS, {}, id="no-license-with-source"),
    pytest.param(
        True, "Jane", "cc-by-4.0", "", {"photo_source_url": "photo_source_required"}, id="cc-by"
    ),
    pytest.param(
        True, "Jane", "cc-by-sa-3.0", "", {"photo_source_url": "photo_source_required"}, id="cc-sa"
    ),
    pytest.param(True, "Jane", "cc0", "", {"photo_source_url": "photo_source_required"}, id="cc0"),
    pytest.param(True, "Jane", "pd", "", {"photo_source_url": "photo_source_required"}, id="pd"),
    pytest.param(True, "АДРБ", "adrb", "", {}, id="adrb-without-source"),
    pytest.param(True, "АДРБ", "adrb", "https://adrb.org/page/", {}, id="adrb-with-source"),
    pytest.param(True, "Jane", "cc-by-sa-4.0", HTTPS, {}, id="cc-with-https-source"),
    pytest.param(True, "Jane", "cc0", HTTPS, {}, id="cc0-with-https-source"),
    pytest.param(
        True,
        "Jane",
        "cc-by-4.0",
        "http://commons.wikimedia.org/x",
        {"photo_source_url": "photo_source_https"},
        id="cc-http-source",
    ),
    pytest.param(
        True,
        "Jane",
        "",
        "http://example.org/x",
        {"photo_source_url": "photo_source_https"},
        id="no-license-http-source",
    ),
    pytest.param(
        False,
        "",
        "",
        "http://example.org/x",
        {"photo_source_url": "photo_source_https"},
        id="no-photo-http-source",
    ),
    pytest.param(
        True,
        "Jane",
        "pd",
        "ftp://example.org/x",
        {"photo_source_url": "photo_source_https"},
        id="ftp-source",
    ),
    pytest.param(
        True,
        "",
        "adrb",
        "http://adrb.org/x",
        {"photo_credit": "photo_credit_required", "photo_source_url": "photo_source_https"},
        id="two-errors",
    ),
]


@pytest.mark.parametrize(("photo_set", "credit", "license_", "source", "expected"), RULES)
def test_validate_photo_credit_follows_the_table_of_rules(
    photo_set, credit, license_, source, expected
):
    errors = validate_photo_credit(photo_set, credit, license_, source, prefix="photo_")
    assert {field: error.code for field, error in errors.items()} == expected


@pytest.mark.parametrize(
    ("prefix", "credit_key", "source_key"),
    [("photo_", "photo_credit", "photo_source_url"), ("cover_", "cover_credit", "cover_source_url"),
     ("", "credit", "source_url")],
    ids=["person-telescope", "post-cover", "observation-photo"],
)  # fmt: skip
def test_validate_photo_credit_keys_carry_the_prefix_of_the_model(prefix, credit_key, source_key):
    errors = validate_photo_credit(True, "", "cc0", "http://x.example/a", prefix=prefix)
    assert set(errors) == {credit_key, source_key}


# --- attribution value -------------------------------------------------------------------------


def test_license_urls_point_to_the_creative_commons_deeds():
    assert LICENSE_URLS["cc0"] == "https://creativecommons.org/publicdomain/zero/1.0/"
    assert LICENSE_URLS["cc-by-4.0"] == "https://creativecommons.org/licenses/by/4.0/"
    assert LICENSE_URLS["cc-by-2.0"] == "https://creativecommons.org/licenses/by/2.0/"
    assert LICENSE_URLS["cc-by-sa-3.0"] == "https://creativecommons.org/licenses/by-sa/3.0/"
    assert LICENSE_URLS["cc-by-sa-4.0"] == "https://creativecommons.org/licenses/by-sa/4.0/"
    assert "pd" not in LICENSE_URLS and "adrb" not in LICENSE_URLS


def test_photo_license_has_the_nine_codes_of_the_spec():
    assert {choice.value for choice in PhotoLicense} == {
        "cc0", "pd", "cc-by-2.0", "cc-by-3.0", "cc-by-4.0",
        "cc-by-sa-2.0", "cc-by-sa-3.0", "cc-by-sa-4.0", "adrb",
    }  # fmt: skip


def test_photo_attribution_without_credit_is_none():
    assert photo_attribution("", "cc-by-4.0", HTTPS) is None


def test_photo_attribution_of_a_commons_file_has_label_license_url_and_source():
    attribution = photo_attribution("Jane Doe", "cc-by-sa-4.0", HTTPS)
    assert attribution is not None
    assert attribution.credit == "Jane Doe"
    assert attribution.license == "cc-by-sa-4.0"
    assert attribution.license_label == "CC BY-SA 4.0"
    assert attribution.license_url == "https://creativecommons.org/licenses/by-sa/4.0/"
    assert attribution.source_url == HTTPS


def test_photo_attribution_drops_a_source_that_is_not_https():
    attribution = photo_attribution("Jane Doe", "", "http://example.org/x")
    assert attribution is not None and attribution.source_url == ""


@pytest.mark.parametrize("code", ["pd", "adrb"])
def test_photo_attribution_of_pd_and_adrb_has_no_license_url(code):
    attribution = photo_attribution("АДРБ", code, "https://adrb.org/p/")
    assert attribution is not None
    assert attribution.license_url == ""
    assert attribution.license_label != ""


def test_photo_attribution_without_license_has_neither_label_nor_url():
    attribution = photo_attribution("Own photo", "", "")
    assert attribution is not None
    assert (attribution.license, attribution.license_label, attribution.license_url) == ("", "", "")
